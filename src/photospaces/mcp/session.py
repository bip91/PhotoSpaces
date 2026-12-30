"""What the assistant's questions are asked to: a copy of the universe as it is now, and
the results already found, each behind a handle (« r1 ») it can go on from."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path
from typing import NamedTuple

from photospaces.core.elements import Element
from photospaces.core.faces import FaceCache
from photospaces.core.library import Library
from photospaces.core.naming import FaceIndex
from photospaces.core.photolibrary import snapshot
from photospaces.core.search import All, Any, Expression, PersonCriterion, Query
from photospaces.core.views import AllSource, View
from photospaces.engine import UNIVERSE_FILE, NewerUniverseError
from photospaces.presentation.originals import Originals
from photospaces.presentation.requests import Request, Requests, readers

from .mailbox import Mailbox
from .permission import KEY, NONE, Permission, permission

FOLDERS = "folders"  # In the universe's meta: those the application has opened (quick/folders).


class Refused(Exception):
    """Not answered, and why, in words for the assistant to pass on."""


class Found(NamedTuple):
    request: Request
    handle: str = ""  # Of its photos; empty: nothing says which.
    count: int = 0
    recognised: int | None = 0  # Those where someone asked for is recognised, not named; None: not known here.


def _asks_for_someone(criteria: Iterable[Expression]) -> bool:
    return any(isinstance(c, PersonCriterion) or isinstance(c, (All, Any)) and _asks_for_someone(c.parts)
               for c in criteria)


class Session:
    def __init__(self, data_dir: Path, cache_dir: Path | None = None) -> None:
        """``cache_dir``: where the application keeps the faces it found, if it does."""
        self.mailbox = Mailbox(data_dir)
        self._faces_file = Path(cache_dir) / "faces.sqlite" if cache_dir is not None else None
        self._faces: tuple[object, FaceIndex | None] = (None, None)
        self.file = Path(data_dir) / UNIVERSE_FILE
        self._read: tuple[object, Library | None] = (None, None)
        self._results: list[tuple[str, frozenset[str]]] = []  # What each handle is, its photos.

    # -- the universe, never written -----------------------------------------------------

    def _state(self) -> tuple[Permission, tuple]:
        """(What is allowed now; what tells that the universe changed.)"""
        if not self.file.is_file():
            return NONE, ()
        with closing(sqlite3.connect(f"{self.file.as_uri()}?mode=ro", uri=True)) as db:
            meta = dict(db.execute("SELECT key, value FROM meta WHERE key IN (?, ?)", (KEY, FOLDERS)))
            seq = db.execute("SELECT coalesce(max(seq), 0) FROM event").fetchone()[0]
        return permission(meta.get(KEY)), (seq, meta.get(FOLDERS))

    def allowed(self) -> Permission:
        return self._state()[0]

    @property
    def library(self) -> Library:
        """The photos as they are said now."""
        allowed, state = self._state()
        if allowed is NONE:
            raise Refused("L'accès n'est pas autorisé.")
        if self._read[0] != state:
            try:
                library = Library(engine=snapshot(self.file))
            except NewerUniverseError:
                raise Refused("Cette photothèque vient d'une version plus récente du logiciel.") from None
            for folder in json.loads(state[1] or "[]"):
                library.show_known(Path(folder))
            self._read = (state, library)
        self._read[1].faces = self._recognised_faces()
        return self._read[1]

    def _recognised_faces(self) -> FaceIndex | None:
        """The faces the application found, copied, to recognise people as it does."""
        file = self._faces_file
        if file is None or not file.is_file() or find_spec("numpy") is None:
            return None
        stamp = file.stat().st_mtime_ns
        if self._faces[0] != stamp:
            cache = FaceCache()
            with closing(sqlite3.connect(f"{file.absolute().as_uri()}?mode=ro", uri=True)) as source:
                source.backup(cache.db)
            self._faces = (stamp, FaceIndex(cache))
        return self._faces[1]

    # -- results --------------------------------------------------------------------------

    def find(self, text: str, within: str = "") -> Found:
        library = self.library
        request = Requests(readers(library)).photos(text)
        if not request.criteria and (request.unread or request.notes):
            return Found(request)
        found, recognised = self._shown(library, request), 0
        if _asks_for_someone(request.criteria):
            recognised = found - self._named(library, request) if library.faces is not None else None
        name = request.subject or "toutes les photos"
        if within:
            above, ids = self._result(within)
            found &= ids
            name = f"{above} · {name}" if request.criteria else above
        self._results.append((name, frozenset(found)))
        return Found(request, f"r{len(self._results)}", len(found),
                     len(recognised & found) if recognised else recognised if recognised is None else 0)

    @staticmethod
    def _shown(library: Library, request: Request) -> set[str]:
        """The photos the application would show."""
        elements = View(AllSource(), Query(request.criteria)).elements(library)
        return {e.id for e in Originals(library).apply(elements)[0]}

    def _named(self, library: Library, request: Request) -> set[str]:
        """Those found by the person's word alone."""
        faces, library.faces = library.faces, None
        try:
            return self._shown(library, request)
        finally:
            library.faces = faces

    def subject(self, handle: str) -> str:
        """How it was found: « Lucie · 2023 »."""
        return self._result(handle)[0]

    def _result(self, handle: str) -> tuple[str, frozenset[str]]:
        n = int(handle[1:]) if handle[:1] == "r" and handle[1:].isdigit() else 0
        if not 1 <= n <= len(self._results):
            raise Refused(f"Le résultat « {handle} » n'existe pas (ou plus) : refaites la recherche.")
        return self._results[n - 1]

    def elements(self, handle: str) -> Sequence[Element]:
        """The photos of a result still there, by date, each once."""
        return sorted(self.library.elements_of(self._result(handle)[1]), key=lambda e: e.sort_key)


__all__ = ["FOLDERS", "Found", "Refused", "Session"]
