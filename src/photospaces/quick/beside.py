"""The recipes beside the photos (core/sidecar.SidecarWriter), for the page:
written a moment after the last gesture on the disks « Aussitôt », every few
minutes on those « De temps en temps », on demand for the rest, and when the
application closes; what could not be written, or differs, said once.

The phase's rule stands above: with no writer (no ``--xmp``), nothing is
written beside the photos."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QTimer

BATCH_MS = 10 * 60 * 1000  # « De temps en temps »: the recipes written every ten minutes.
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
        """Recipes beside photos that are not the universe's: said once each, unless
        ours waits to be written (it will make them alike)."""
        waiting = self.writer.pending() if self.writer is not None else set()
        library = self.library
        new = [p for p in photos if p not in self._differ_said
               and (library.get(p) is None or library.get(p).id not in waiting)]
        if not new:
            return
        self._differ_said.update(new)
        n = len(new)
        self.page.questions.tell(
            "Retouches différentes",
            (f"La retouche de {n} photos n'est pas la même dans leur fichier XMP" if n > 1 else
             "La retouche d'une photo n'est pas la même dans son fichier XMP")
            + " : un autre logiciel ou un autre ordinateur l'a changée. La photothèque garde la sienne.",
            ", ".join(p.name for p in new[:10]) + (f" … et {n - 10} autres" if n > 10 else ""))
