"""The window before photos go to a folder, a key, a zip (docs/maquette/Envoyer.html): their
name, their size, what leaves and what does not. The destination was chosen before, in the
menu « Partager »; the last size is kept for each kind.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from photospaces.core.frontier import PHOTO_ONLY
from photospaces.core.paths import within
from photospaces.quick.destinations import FilesDestination, FolderDestination, ZipDestination
from photospaces.quick.sending import Lot
from photospaces.quick.text import plural

SIZES = {"mail": ("Pour courriel", 1600), "large": ("Grande", 2560), "full": ("Taille réelle", 0)}
FITS = {"mail": "bien pour un message, un écran", "large": "bien pour un grand écran, un petit tirage",
        "full": "pour imprimer en grand"}
BYTES_A_PIXEL = 0.15  # A JPEG as we make them, measured on 40 photos; only to say « environ ».
WHY = {"video": "une vidéo peut dire où elle a été prise", "other": "ce n'est pas une photo",
       "away": "son disque n'est pas branché"}


class SendWindow(QObject):
    changed = Signal()
    opened = Signal()
    chooseFolder = Signal()  # The system's dialog; back by ``toFolder``.

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._lot = Lot()
        self._kind: type[FilesDestination] = ZipDestination
        self._folder: Path | None = None
        self._name = ""
        self._size = "large"

    def open(self, kind: str, paths: Sequence[Path], title: str, folder: str = "") -> None:
        """``kind``: « folder » (``folder``: which; "": to choose), « zip »."""
        sending = self.page.sending
        if sending.busy():
            return
        self._kind = {"folder": FolderDestination, "zip": ZipDestination}[kind]
        self._folder = Path(folder) if folder else None
        self._lot, self._name = sending.lot(paths), title
        if self._folder is not None and not self._folder.is_dir():
            self.page.questions.tell(self._kind.name, f"« {self._folder.name} » n'est pas là.",
                                     "Si c'est une clé ou un disque, branchez-le, puis recommencez.")
            return
        if not self._lot.photos:
            self.page.notice.say(f"{self._kind.nothing}. {self._lot.aside}".strip())
            return
        kept = self.page.settings.value(f"send/{kind}/size", "")
        self._size = kept if kept in SIZES else self._kind.size
        self.changed.emit()
        self.opened.emit()

    @Property(str, notify=changed)
    def title(self) -> str:
        n = plural(len(self._lot.photos), "photo")
        if self._kind is ZipDestination:
            return f"Faire un fichier de {n}"
        return f"Copier {n} dans « {self._folder.name} »" if self._folder else f"Copier {n} dans un dossier"

    @Property(str, notify=changed)
    def go(self) -> str:
        if self._kind is ZipDestination:
            return "Faire le fichier"
        return "Copier" if self._folder else "Choisir le dossier…"

    @Property(str, notify=changed)
    def name(self) -> str:
        return self._name

    @Property("QVariantList", constant=True)
    def sizes(self):
        return [{"key": k, "label": label} for k, (label, _) in SIZES.items()]

    @Property(str, notify=changed)
    def size(self) -> str:
        return self._size

    @Slot(str)
    def setSize(self, key: str) -> None:
        self._size = key
        self.changed.emit()

    @Property(str, notify=changed)
    def weight(self) -> str:
        """« Environ 20 Mo en tout : bien pour un écran »."""
        side, pixels = SIZES[self._size][1], 0.0
        for e in self._lot.photos:
            w, h = (e.width or 4000), (e.height or 3000)
            shrunk = min(1.0, side / max(w, h)) if side else 1.0
            pixels += w * h * shrunk * shrunk
        mega = pixels * BYTES_A_PIXEL / 1e6
        said = f"environ {mega / 1000:.1f} Go".replace(".", ",") if mega >= 1000 else \
            f"environ {max(1, round(mega))} Mo"
        return f"{said[0].upper()}{said[1:]} en tout : {FITS[self._size]}."

    @Property(str, notify=changed)
    def where(self) -> str:
        if self._kind is ZipDestination:
            return "Il sera dans « Sorties », prêt à joindre à un message."
        return "Un nouveau dossier à ce nom y sera fait. Rien n'y est remplacé."

    @Property(str, notify=changed)
    def aside(self) -> str:
        return self._lot.aside

    @Property("QStringList", notify=changed)
    def left(self):
        shown = [f"{e.name} : {WHY[why]}" for e, why in self._lot.left[:8]]
        return shown + (["…"] if len(self._lot.left) > 8 else [])

    @Slot(str)
    def accept(self, name: str) -> None:
        self._name = name.strip() or "Photos"
        self.page.settings.setValue(f"send/{self._kind.key}/size", self._size)
        side = SIZES[self._size][1]
        if self._kind is ZipDestination:
            to = ZipDestination(self.page.outputs.folder, self._name, side, self._show)
        elif self._folder is None:
            self.chooseFolder.emit()
            return
        else:
            to = FolderDestination(self._folder, self._name, side, self._show)
        self.page.sending.start(to, self._lot, PHOTO_ONLY)

    @Slot(QUrl)
    def toFolder(self, url: QUrl) -> None:
        folder = Path(url.toLocalFile())
        inside = next((r for r in self.page.library.roots if within(r)(folder)), None)
        if not url.isLocalFile() or inside is not None:  # Nothing is written among her photos (CLAUDE.md).
            self.page.questions.tell(
                self._kind.name, "Choisissez un autre dossier.",
                f"Celui-ci est dans « {inside.name} », parmi vos photos : la photothèque n'y écrit rien."
                if inside is not None else "Celui-ci n'est pas sur cet ordinateur.")
            return
        self._folder = folder
        self.accept(self._name)

    def _show(self, made: Path) -> None:
        """Done: offered to see."""
        if self._kind is FolderDestination:
            self.page.sending.used(made.parent)
        text, detail = (f"C'est prêt : « {made.name} ».", f"Dans « {made.parent} ».")
        if self._kind is FolderDestination:
            detail += "\nSi c'est une clé, éjectez-la avant de la retirer."
        self.page.questions.confirm(
            self._kind.name, text, detail, "Voir", "Fermer",
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(made if made.is_dir() else made.parent))))


__all__ = ["SendWindow"]
