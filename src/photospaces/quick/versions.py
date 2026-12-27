"""« Enregistrer comme version » (core/versions.py) from the page: the
recipes read here, on the main thread; the pictures made in a worker thread;
then the folder looked at again, so the version shows beside its original.

Beside the original only where writing beside the photos is allowed (the
page's SidecarWriter: « --xmp DOSSIER » for now); elsewhere, in the
application's « Sorties », said so.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from photospaces.core.versions import save_version


class _Signals(QObject):
    done = Signal(object, object)  # [(original, version)], [(original, reason)]


class _Job(QRunnable):
    def __init__(self, work: list) -> None:
        super().__init__()
        self.work = work  # [(original, recipe, folder or None)]
        self.signals = _Signals()

    def run(self) -> None:
        made, failed = [], []
        for original, recipe, folder in self.work:
            try:
                if folder is not None:
                    folder.mkdir(parents=True, exist_ok=True)
                made.append((original, save_version(original, recipe, folder)))
            except Exception as error:  # Unreadable, the disk full: said, not hidden.
                failed.append((original, str(error)))
        self.signals.done.emit(made, failed)


class Versions(QObject):
    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._jobs: set[_Job] = set()
        self.last: list[Path] = []  # What the last save made (tests).

    def beside(self, path: Path) -> bool:
        writer = self.page.beside.writer
        return writer is not None and writer.writes_beside(path)

    def save(self, paths) -> None:
        """Each photo with a recipe, as a version; the others said."""
        page, edits = self.page, self.page.library.edits
        work, plain = [], []
        for path in paths:
            recipe = edits.get(path)
            if recipe:
                work.append((path, recipe, None if self.beside(path) else page.outputs.folder))
            else:
                plain.append(path)
        if not work:
            page.questions.tell("Enregistrer comme version",
                                "Ces photos ne sont pas retouchées : leur version serait l'original."
                                if len(plain) > 1 else "Cette photo n'est pas retouchée : sa version serait l'original.")
            return
        job = _Job(work)
        job.signals.done.connect(self._done)
        self._jobs.add(job)
        QThreadPool.globalInstance().start(job)

    def _done(self, made: list, failed: list) -> None:
        page = self.page
        self._jobs = {j for j in self._jobs if j.signals is not self.sender()}
        self.last = [version for _, version in made]
        roots = {r for _, version in made for r in page.library.roots if version.is_relative_to(r)}
        for root in roots:  # Beside its original: shown there.
            page.controller.rescan(root)
        lines = []
        for original, version in made:
            where = "à côté de l'original" if version.parent == original.parent else f"dans « {version.parent} »"
            lines.append(f"{version.name}, {where}")
        lines += [f"{original.name} : {reason}" for original, reason in failed]
        title = "Version enregistrée" if len(made) == 1 and not failed else "Versions enregistrées"
        if not made:
            title = "Version non enregistrée"
        text = ("L'original n'est pas modifié. La version est une image à part : sa retouche "
                "continue de vivre sur l'original." if made else "Aucune version n'a pu être écrite.")
        page.questions.tell(title, text, "\n".join(lines))

    def wait(self) -> None:
        """Tests and closing: let the writing end."""
        QThreadPool.globalInstance().waitForDone()
