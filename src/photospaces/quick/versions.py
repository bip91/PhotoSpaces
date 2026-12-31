"""« Enregistrer comme version » (core/versions.py) from the page: the
recipes read here, on the main thread; the pictures made in a worker thread;
then the folder looked at again, so the version shows beside its original.

Beside the original only where writing beside the photos is allowed (the
page's SidecarWriter: « --xmp DOSSIER » for now); elsewhere, in the
application's « Sorties », said so.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject

from photospaces.core.versions import save_version
from photospaces.quick.batch import Batch
from photospaces.quick.text import number


class Versions(QObject):
    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.batch = Batch(self, threads=1)  # One after the other: each takes the next free name.
        self.last: list[Path] = []  # What the last save made (tests).

    def beside(self, path: Path) -> bool:
        writer = self.page.beside.writer
        return writer is not None and writer.writes_beside(path)

    def save(self, paths) -> None:
        """Each photo with a recipe, as a version; the others said."""
        self.page.fetching.then(paths, lambda: self._save(paths))

    def _save(self, paths) -> None:
        page, edits = self.page, self.page.library.edits
        if self.batch.running:
            page.questions.tell("Enregistrer comme version", "Des versions sont en train d'être enregistrées.",
                                "Attendez qu'elles soient finies.")
            return
        works, plain = {}, []
        for path in paths:
            recipe = edits.get(path)
            if recipe:
                works[path] = partial(save_version, path, recipe, None if self.beside(path) else page.outputs.folder)
            else:
                plain.append(path)
        if not works:
            page.questions.tell("Enregistrer comme version",
                                "Ces photos ne sont pas retouchées : leur version serait l'original."
                                if len(plain) > 1 else "Cette photo n'est pas retouchée : sa version serait l'original.")
            return
        self.batch.start(works, self._say, self._done)

    def _say(self, done: int, total: int) -> None:
        self.page.progress.set(f"Versions : {number(done)} enregistrées sur {number(total)}", done, total)

    def _done(self, found: dict) -> None:
        page = self.page
        page.progress.set("", 0, 0)
        made = [(original, v) for original, v in found.items() if not isinstance(v, Exception)]
        failed = [(original, v) for original, v in found.items() if isinstance(v, Exception)]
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
        self.batch.pool.waitForDone()
