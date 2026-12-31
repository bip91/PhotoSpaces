"""The window before photos go to a folder, a key, a zip, an online account (docs/maquette/Envoyer.html): their
name, their size, what leaves and what does not. The destination was chosen before, in the
menu « Partager »; the last size is kept for each kind.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import Property, QObject, QStandardPaths, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

from photospaces.core.frontier import PHOTO_ONLY
from photospaces.core.paths import within
from photospaces.presentation.sites import SITES
from photospaces.quick.destinations import CloudDestination, FilesDestination, FolderDestination, ZipDestination
from photospaces.quick.sending import Lot
from photospaces.quick.text import short_date, plural

SIZES = {"mail": ("Pour courriel", 1600), "large": ("Grande", 2560), "full": ("Taille réelle", 0)}
FITS = {"mail": "bien pour un message, un écran", "large": "bien pour un grand écran, un petit tirage",
        "full": "pour imprimer en grand"}
BYTES_A_PIXEL = 0.15  # A JPEG as we make them, measured on 40 photos; only to say « environ ».
WHY = {"video": "une vidéo peut dire où elle a été prise", "other": "ce n'est pas une photo",
       "away": "son disque n'est pas branché"}


LASTS = {"week": ("Une semaine", 7), "month": ("Un mois", 30), "year": ("Un an", 365)}


class Way:
    """What the window says and asks for one kind of destination, and the destination it makes."""

    key = ""  # Its last choices are kept under it.
    kind: type[FilesDestination]
    online = False  # By a link: how long, a password.
    go = ""
    says = ""

    def __init__(self, page) -> None:
        self.page = page
        self.folder: Path | None = None

    def title(self, photos: str) -> str:
        raise NotImplementedError

    def missing(self) -> str:
        """Why it cannot be now; "" if it can."""
        return ""

    def made(self, window: SendWindow, name: str, side: int) -> FilesDestination:
        return self.kind(self.folder, name, side, self.done)

    def done(self, package) -> None:
        made = package.target
        self.page.questions.confirm(
            self.kind.name, f"C'est prêt : « {made.name} ».", f"Dans « {made.parent} ».{self.after}", "Voir", "Fermer",
            lambda: self.page.sendWindow.opener(str(made if made.is_dir() else made.parent)))

    after = ""


class ToFolder(Way):
    key = "folder"
    kind = FolderDestination
    says = "Un nouveau dossier à ce nom y sera fait. Rien n'y est remplacé."
    after = "\nSi c'est une clé, éjectez-la avant de la retirer."

    def __init__(self, page, folder: str) -> None:
        super().__init__(page)
        self.folder = Path(folder) if folder else None

    def title(self, photos):
        return f"Copier {photos} dans « {self.folder.name} »" if self.folder else f"Copier {photos} dans un dossier"

    @property
    def go(self) -> str:
        return "Copier" if self.folder else "Choisir le dossier…"

    def missing(self):
        return "" if self.folder is None or self.folder.is_dir() else \
            f"« {self.folder.name} » n'est pas là.\nSi c'est une clé ou un disque, branchez-le, puis recommencez."

    def done(self, package):
        self.page.sending.used(package.target.parent)
        super().done(package)


class ToZip(Way):
    """In « Sorties », or where the person put the last one, if it is there."""

    key = "zip"
    kind = ZipDestination
    go = "Faire le fichier"
    after = "\nIl est aussi copié : « Coller » (Ctrl+V) le met dans un dossier, ou dans un message qui l'accepte."
    says = "Un seul fichier, prêt à joindre à un message ou à déposer. Rien n'est remplacé."

    def __init__(self, page, _="") -> None:
        super().__init__(page)
        kept = page.settings.value(f"send/{self.key}/folder", "")
        self.folder = Path(kept) if kept and Path(kept).is_dir() else self.usual()

    def usual(self) -> Path:
        return self.page.outputs.folder

    def title(self, photos):
        return f"Faire un fichier de {photos}"

    def made(self, window, name, side):
        self.page.settings.setValue(f"send/{self.key}/folder", str(self.folder))
        return super().made(window, name, side)

    def done(self, package):
        self.page.sending.destinations["clipboard"].copy_file(package.target)
        super().done(package)


class ToSite(ToZip):
    """A zip the person puts herself on a site's page, opened in her browser."""

    key = "site"

    def __init__(self, page, site: str) -> None:
        super().__init__(page)
        self.site = next(s for s in SITES if s.key == site)

    def usual(self) -> Path:
        """« Téléchargements »: found at once from a browser, which may be kept from the rest (snap)."""
        folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or "")
        return folder if folder.is_absolute() and folder.is_dir() else super().usual()

    def title(self, photos):
        return f"Préparer {photos} pour {self.site.name}"

    @property
    def says(self) -> str:
        return (f"Un seul fichier (zip), que vous déposerez vous-même sur la page de {self.site.name}. "
                "Rien ne part sans vous.")

    def done(self, package):
        made, site = package.target, self.site
        self.page.sending.destinations["clipboard"].copy_file(made)
        heavy = "" if package.weight <= site.most else \
            (f"\nAttention : il pèse {package.weight // 1_000_000} Mo, et sans abonnement ce site s'arrête à "
             f"{site.most // 1_000_000} Mo par envoi.")
        self.page.questions.confirm(
            site.name, f"« {made.name} » est prêt.",
            f"La page va s'ouvrir dans votre navigateur, et le dossier où est le fichier.\n{site.steps.format(made.name)} "
            "Il est aussi copié, si la page accepte « Coller » (Ctrl+V)."
            f"{heavy}", "Ouvrir la page", "Fermer", lambda: self.go(made))

    def go(self, made: Path) -> None:
        self.page.sendWindow.opener(str(made.parent))
        self.page.sendWindow.opener(self.site.address)


class ToCloud(Way):
    key = "cloud"
    kind = CloudDestination
    online = True
    go = "Envoyer"

    def __init__(self, page, account: str) -> None:
        super().__init__(page)
        self.cloud = page.accounts.get(account)

    def title(self, photos):
        return f"Envoyer {photos} sur {self.cloud.host}"

    @property
    def says(self) -> str:
        return (f"Elles partent sur Internet, chez {self.cloud.host}. Vous recevrez un lien à donner : "
                "qui a ce lien peut voir et prendre les photos.")

    def made(self, window, name, side):
        self._until = date.today() + timedelta(days=LASTS[window.lasts][1])
        return CloudDestination(self.cloud, name, side, self.done, self._until, window.password)

    def done(self, package):
        self.page.questions.confirm(
            self.kind.name, f"C'est en ligne : « {package.name} ».",
            f"{package.link}\nCe lien marche jusqu'au {short_date(self._until)}.", "Copier le lien", "Fermer",
            lambda: (QGuiApplication.clipboard().setText(package.link),
                     self.page.notice.say("Lien copié : collez-le dans un message.")))


class SendWindow(QObject):
    changed = Signal()
    opened = Signal()
    chooseFolder = Signal()  # The system's dialog; back by ``toFolder``.
    WAYS = {way.key: way for way in (ToFolder, ToZip, ToSite, ToCloud)}

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._lot = Lot()
        self.way: Way = ToFolder(page, "")
        self._name = ""
        self._size, self.lasts, self.password = "large", "month", ""
        self._going = False  # The folder chosen, it goes at once.
        # A folder or a page, by the system (tests: their own).
        self.opener = lambda where: QDesktopServices.openUrl(QUrl.fromUserInput(where))

    def open(self, kind: str, paths: Sequence[Path], title: str, where: str = "") -> None:
        """``kind``: of ``WAYS``; ``where``: the folder (« »: to choose), the account."""
        sending = self.page.sending
        if sending.busy():
            return
        self.way = self.WAYS[kind](self.page, where)
        self._lot, self._name = sending.lot(paths), title
        if why := self.way.missing():
            self.page.questions.tell(self.way.kind.name, *why.split("\n"))
            return
        if not self._lot.photos:
            self.page.notice.say(f"{self.way.kind.nothing}. {self._lot.aside}".strip())
            return
        kept = self.page.settings.value(f"send/{kind}/size", "")
        self._size = kept if kept in SIZES else self.way.kind.size
        kept = self.page.settings.value(f"send/{kind}/lasts", "")
        self.lasts, self.password = kept if kept in LASTS else "month", ""
        self.changed.emit()
        self.opened.emit()

    title = Property(str, lambda self: self.way.title(plural(len(self._lot.photos), "photo")), notify=changed)
    go = Property(str, lambda self: self.way.go, notify=changed)
    where = Property(str, lambda self: self.way.says, notify=changed)
    online = Property(bool, lambda self: self.way.online, notify=changed)
    name = Property(str, lambda self: self._name, notify=changed)
    size = Property(str, lambda self: self._size, notify=changed)
    lasting = Property(str, lambda self: self.lasts, notify=changed)
    aside = Property(str, lambda self: self._lot.aside, notify=changed)
    sizes = Property("QVariantList", lambda self: _choices(SIZES), constant=True)
    lastings = Property("QVariantList", lambda self: _choices(LASTS), constant=True)

    @Property(str, notify=changed)
    def place(self) -> str:
        """The folder it goes to, as the person knows it; « »: none yet, or none to choose."""
        folder = self.way.folder
        return "" if folder is None else "Sorties" if folder == self.page.outputs.folder else str(folder)

    @Slot(str)
    def setSize(self, key: str) -> None:
        self._size = key
        self.changed.emit()

    @Slot(str)
    def setLasting(self, key: str) -> None:
        self.lasts = key
        self.changed.emit()

    @Slot(str)
    def setPassword(self, text: str) -> None:
        self.password = text.strip()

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

    @Property("QStringList", notify=changed)
    def left(self):
        shown = [f"{e.name} : {WHY[why]}" for e, why in self._lot.left[:8]]
        return shown + (["…"] if len(self._lot.left) > 8 else [])

    @Slot(str)
    def accept(self, name: str) -> None:
        self._name = name.strip() or "Photos"
        if self.way.folder is None and not self.way.online:
            self._going = True
            self.chooseFolder.emit()
            return
        settings, key = self.page.settings, self.way.key
        settings.setValue(f"send/{key}/size", self._size)
        settings.setValue(f"send/{key}/lasts", self.lasts)
        self.page.sending.start(self.way.made(self, self._name, SIZES[self._size][1]), self._lot, PHOTO_ONLY)

    @Slot()
    def change(self) -> None:
        """« Changer… »: another folder, the window still there."""
        self._going = False
        self.chooseFolder.emit()

    @Slot(QUrl)
    def toFolder(self, url: QUrl) -> None:
        folder = Path(url.toLocalFile())
        inside = next((r for r in self.page.library.roots if within(r)(folder)), None)
        if not url.isLocalFile() or inside is not None:  # Nothing is written among her photos (CLAUDE.md).
            self.page.questions.tell(
                self.way.kind.name, "Choisissez un autre dossier.",
                f"Celui-ci est dans « {inside.name} », parmi vos photos : la photothèque n'y écrit rien."
                if inside is not None else "Celui-ci n'est pas sur cet ordinateur.")
            return
        self.way.folder = folder
        self.changed.emit()
        if self._going:
            self._going = False
            self.accept(self._name)


def _choices(said: dict) -> list[dict]:
    return [{"key": key, "label": label} for key, (label, _) in said.items()]


__all__ = ["SendWindow"]
