"""What the assistant's questions are asked to: a copy of the universe as it is now, and
the results already found, each behind a handle (« r1 ») it can go on from."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from photospaces.core.elements import Element
from photospaces.core.library import Library
from photospaces.core.photolibrary import snapshot
from photospaces.core.search import Query
from photospaces.core.views import AllSource, View
from photospaces.engine import UNIVERSE_FILE, NewerUniverseError
from photospaces.presentation.originals import Originals
from photospaces.presentation.requests import Request, Requests, readers

from .permission import KEY, NONE, Permission, permission

FOLDERS = "folders"  # In the universe's meta: those the application has opened (quick/folders).


class Refused(Exception):
    """Not answered, and why, in words for the assistant to pass on."""


class Session:
    def __init__(self, data_dir: Path) -> None:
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
        return self._read[1]

    # -- results --------------------------------------------------------------------------

    def find(self, text: str, within: str = "") -> tuple[Request, str, int]:
        """(What was understood, the handle of its photos, how many); the handle is
        empty if nothing says which photos."""
        library = self.library
        request = Requests(readers(library)).photos(text)
        if not request.criteria and (request.unread or request.notes):
            return request, "", 0
        elements = View(AllSource(), Query(request.criteria)).elements(library)
        found = {e.id for e in Originals(library).apply(elements)[0]}  # As the application shows them.
        name = request.subject or "toutes les photos"
        if within:
            above, ids = self._result(within)
            found &= ids
            name = f"{above} · {name}" if request.criteria else above
        self._results.append((name, frozenset(found)))
        return request, f"r{len(self._results)}", len(found)

    def _result(self, handle: str) -> tuple[str, frozenset[str]]:
        n = int(handle[1:]) if handle[:1] == "r" and handle[1:].isdigit() else 0
        if not 1 <= n <= len(self._results):
            raise Refused(f"Le résultat « {handle} » n'existe pas (ou plus) : refaites la recherche.")
        return self._results[n - 1]

    def elements(self, handle: str) -> Sequence[Element]:
        """The photos of a result still there, by date, each once."""
        return sorted(self.library.elements_of(self._result(handle)[1]), key=lambda e: e.sort_key)


__all__ = ["FOLDERS", "Refused", "Session"]
