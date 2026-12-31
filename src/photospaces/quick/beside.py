"""The recipes beside the photos (core/sidecar.SidecarWriter), for the page:
written a moment after the last gesture on the disks « Aussitôt », every few
minutes on those « De temps en temps », on demand for the rest, and when the
application closes; what could not be written, or differs, said once.

Each disk's policy says when, « Jamais » until the person chooses (the rule of the trial phase
was lifted 2026-12-31); with no writer (a library apart), nothing is written at all."""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject, QTimer

from photospaces.core.edits import Recipe
from photospaces.core.sidecar import read

BATCH_MS = 10 * 60 * 1000  # « De temps en temps »: the recipes written every ten minutes.
KEPT = "sidecars/kept"  # What was beside a photo when the person kept hers: not asked again.
SOON_MS = 2000  # « Aussitôt »: after the last gesture.


class Beside(QObject):
    def __init__(self, page, writer=None) -> None:
        super().__init__(page)
        self.page = page  # Its library, its controller, its questions.
        self.library = page.library
        self.writer = writer  # core/sidecar.SidecarWriter; None: nothing written beside the photos.
        self.timer = QTimer(self)  # « Aussitôt »: a moment after the last gesture.
        self.timer.setSingleShot(True)
        self.timer.setInterval(SOON_MS)
        self.timer.timeout.connect(self.write)
        self._batch = QTimer(self)  # « De temps en temps ».
        self._batch.setInterval(BATCH_MS)
        self._batch.timeout.connect(lambda: self.write(("now", "batch")))
        self._batch.start()
        self._differ_said: set[Path] = set()
        page.controller.writing_changed.connect(self._writing_changed)
        page.controller.sidecars_differ.connect(self._differ)

    def soon(self) -> None:
        """A recipe changed: written in a moment (if anything is written)."""
        if self.writer is not None:
            self.timer.start()

    def waiting(self) -> int:
        """How many recipes wait to be written on demand."""
        return len(self.writer.waiting()) if self.writer is not None else 0

    def write(self, when: tuple[str, ...] = ("now",)) -> int:
        """The recipes changed since the last write, in their sidecars, on the
        disks whose policy is in ``when``; what could not be written is said
        once (the recipe stays in the universe). Returns how many were written."""
        writer = self.writer
        if writer is None:
            return 0
        self.timer.stop()
        known = set(writer.failed)
        written = writer.flush(when)
        new = sorted(set(writer.failed) - known)
        if new:
            n = len(new)
            self.page.questions.tell(
                "Retouche gardée",
                (f"La retouche de {n} photos est gardée dans la photothèque, mais n'a pas pu être écrite "
                 "à côté des photos." if n > 1 else
                 "La retouche est gardée dans la photothèque, mais n'a pas pu être écrite à côté de la photo."),
                "\n".join(f"{p.name} : {writer.failed[p]}" for p in new[:10])
                + (f"\n… et {n - 10} autres" if n > 10 else ""))
        return written

    def stop(self) -> None:
        """Closing: « De temps en temps » written too."""
        self._batch.stop()
        self.write(("now", "batch"))

    def _writing_changed(self) -> None:
        """A disk's policy changed (or was undone): a disk that writes now takes
        all its recipes; « Aussitôt »: written at once."""
        if self.writer is None:
            return
        library = self.library
        for root in library.roots:
            if library.writing_of_root(root) != "off":
                self.writer.take_volume(library.volume_of(root))
        self.write()

    def _differ(self, photos: list) -> None:
        """Recipes beside photos that are not the universe's: which to keep is asked once,
        unless ours waits to be written (it will make them alike)."""
        waiting = self.writer.pending() if self.writer is not None else set()
        kept = json.loads(self.library.engine.meta(KEPT) or "{}")
        beside = {}
        for path in photos:
            element = self.library.get(path)
            if path in self._differ_said or element is None or element.id in waiting:
                continue
            try:
                recipe = Recipe.from_list(read(path).get("recipe") or [])
            except (OSError, ValueError):
                continue
            if kept.get(element.id) != _said(recipe):
                beside[path] = recipe
        if not beside:
            return
        self._differ_said.update(beside)
        n = len(beside)
        names = ", ".join(p.name for p in list(beside)[:5]) + (" …" if n > 5 else "")
        self.page.questions.choose(
            "Retouches différentes",
            (f"La retouche de {n} photos n'est pas la même ici et à côté d'elles" if n > 1 else
             "La retouche d'une photo n'est pas la même ici et à côté d'elle")
            + f" : un autre logiciel ou un autre ordinateur l'a changée ({names}).",
            ["Garder celles d'ici" if n > 1 else "Garder celle d'ici",
             "Prendre celles d'à côté" if n > 1 else "Prendre celle d'à côté"], "Continuer",
            partial(self._settle, beside))

    def _settle(self, beside: dict[Path, Recipe], theirs: int) -> None:
        """Theirs: one step to undo. Ours: written beside, on a disk that writes."""
        if theirs:
            self.page.controller.set_recipes(beside, "Retouches reprises")
            return
        engine = self.library.engine
        ids = {self.library.get(p).id: _said(r) for p, r in beside.items() if self.library.get(p) is not None}
        engine.set_meta(KEPT, json.dumps({**json.loads(engine.meta(KEPT) or "{}"), **ids}))
        if self.writer is not None:
            self.writer.pending().update(ids)
            self.soon()


def _said(recipe: Recipe) -> str:
    return recipe.digest or "original"
