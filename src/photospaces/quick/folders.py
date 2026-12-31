"""The folders opened (« Dossiers » of the column), for the page: asked by
the dialog, opened, kept in the settings from one launch to the next, read
again and what was found said."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal, Slot

from photospaces.core import View
from photospaces.core.cloudfiles import listed
from photospaces.core.folding import fold
from photospaces.core.views import FolderSource
from photospaces.mcp.session import FOLDERS
from photospaces.quick.batch import Batch
from photospaces.quick.text import plural


class Folders(QObject):
    dialog = Signal(str)  # The folder to start from (QML opens its dialog).

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page  # Its library, its controller, its views, its questions.
        page.controller.reread.connect(self._reread)
        self._looking = Batch(self, threads=1)

    @Slot()
    def ask(self) -> None:
        clouds = self.page.accounts.clouds
        if not clouds:
            self._ask_here()
            return
        self.page.questions.choose(
            "Ouvrir un dossier", "Où sont ces photos ?",
            ["Sur cet ordinateur, ou un disque branché", *(f"Sur {c.host}" for c in clouds)], "Continuer",
            lambda i: self.browse(clouds[i - 1]) if i else self._ask_here())

    def add(self) -> None:
        """« + »: photos left where they are, or copied here."""
        self.page.questions.choose(
            "Ajouter des photos", "Où sont ces photos ?",
            ["Dans un dossier ou sur un disque : les voir là où elles sont",
             "Sur une carte ou un téléphone : les copier sur cet ordinateur",
             *(f"Sur {c.host} : les voir là où elles sont" for c in self.page.accounts.clouds)], "Continuer",
            lambda i: (self._ask_here, self.page.importing.ask,
                       *(lambda c=c: self.browse(c) for c in self.page.accounts.clouds))[i]())

    def _ask_here(self) -> None:
        library = self.page.library
        roots = [r for r in library.roots if not library.accesses[r].read_only]
        start = roots[-1].parent if roots else Path.home()
        self.dialog.emit(QUrl.fromLocalFile(str(start)).toString())

    def browse(self, cloud, *names: str) -> None:
        """The folders of an account, one level at a time, until the person takes one."""
        self._looking.start({"": lambda: listed(cloud, *names)}, lambda done, total: None,
                            lambda found: self._browsed(cloud, names, found[""]))

    def _browsed(self, cloud, names: tuple[str, ...], found) -> None:
        questions = self.page.questions
        if isinstance(found, Exception):
            questions.tell("Ouvrir un dossier", f"{cloud.host} n'a pas montré ses dossiers.", str(found))
            return
        inside = sorted(found.folders, key=fold)
        whole = f"Ouvrir « {names[-1]} », et tout ce qu'il contient" if names else "Ouvrir tout le compte"

        def chosen(i: int) -> None:
            if i:
                self.browse(cloud, *names, inside[i - 1])
                return
            place = self.page.mirror.path_of(cloud, *names)
            place.mkdir(parents=True, exist_ok=True)
            self.open(place)
        questions.choose("Ouvrir un dossier", " › ".join((cloud.host, *names)),
                         [whole, *(f"Regarder dans « {name} »" for name in inside)], "Continuer", chosen)

    def close(self) -> None:
        self._looking.close()

    @Slot(str)
    def openUrl(self, url: str) -> None:
        path = QUrl(url).toLocalFile() if "://" in url else url
        if path:
            self.open(Path(path))

    def open(self, folder: Path, show: bool = True) -> None:
        if not folder.is_dir():
            return
        page = self.page
        root = page.controller.open_folder(folder)
        self.save()
        if root is not None and show:
            page.set_view(View(FolderSource(root)))
        else:
            page.refresh()
            page.column.rebuild()

    def restore(self) -> None:
        """The folders of the last launch, those whose disk is away too: they show
        what the universe knows; only the person takes one off the list."""
        page = self.page
        folders = page.settings.value("folders")
        if folders is None:  # A backup taken back on a new computer: those it knew.
            folders = json.loads(page.library.engine.meta(FOLDERS) or "[]")
        folders = folders or []
        if isinstance(folders, str):
            folders = [folders]
        for folder in folders:
            page.controller.open_folder(Path(folder), shown=False)
        self._note()
        page.set_view(page.view)
        page.column.rebuild()  # Shown once, not once a folder.

    def save(self) -> None:
        self.page.settings.setValue("folders", [str(r) for r in self.page.library.roots])
        self._note()

    def _note(self) -> None:
        """In the universe too, for what reads it without these settings (photospaces.mcp)."""
        engine, opened = self.page.library.engine, json.dumps([str(r) for r in self.page.library.roots])
        if engine.meta(FOLDERS) != opened:
            engine.set_meta(FOLDERS, opened)

    def _reread(self, root: Path, moved: int, differing: list) -> None:
        """A folder read again (« Relire le dossier »): what was found, said."""
        said = []
        if moved:
            said.append(f"{plural(moved, 'photo')} déplacée{'s' if moved > 1 else ''} ou "
                        f"renommée{'s' if moved > 1 else ''} : retrouvée{'s' if moved > 1 else ''}, "
                        "avec leur travail (notes, albums, retouches).")
        if differing:
            n = len(differing)
            said.append(f"{plural(n, 'photo')} ne {'sont' if n > 1 else 'est'} plus "
                        f"{'celles' if n > 1 else 'celle'} qu'on connaissait : même nom, mais une autre "
                        "date de prise de vue. Ce que vous y aviez fait les suit encore : regardez-les.")
        names = ", ".join(p.name for p in differing[:8]) + (" …" if len(differing) > 8 else "")
        self.page.questions.tell("Dossier relu", f"« {root.name} » a été relu. "
                                 + (" ".join(said) if said else "Rien n'a changé."), names)
