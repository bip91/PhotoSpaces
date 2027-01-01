"""« Importer des photos… », for the page: a card or a phone plugged in is looked at and its new
photos offered, a USB stick too if she is in the application then; or a folder she shows. Copied in a new folder of this computer
(core/arrivals), then shown. Nothing is changed nor erased where they come from."""

from __future__ import annotations

import time
from datetime import date, timedelta
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Qt, QTimer, Slot
from PySide6.QtGui import QGuiApplication

from photospaces.core import View
from photospaces.core.arrivals import Arrival, Found, Item, Known, Stopped, Support, room, supports
from photospaces.core.border import A_FOLDER, SETTINGS, Border
from photospaces.core.packaging import clean_name, free_name
from photospaces.core.views import FolderSource
from photospaces.core.volumes import system_mounts
from photospaces.presentation.preferences import Field, Form
from photospaces.quick.batch import Batch
from photospaces.quick.text import number, plural

TITLE = "Importer des photos"
FOLDER = "Photos importées"
LOOK_MS = 4000
JUST_LEFT = 20.0  # Seconds: the system takes a while to show a stick, and opens its own window over ours.
LASTS = (("month", "30 jours", 30), ("week", "7 jours", 7))


class Importing(QObject):
    def __init__(self, page, mounts=system_mounts) -> None:
        super().__init__(page)
        self.page, self.mounts = page, mounts
        self._batch = Batch(self, threads=1)  # One at a time: a card, a phone read no faster.
        self._seeking = Batch(self, threads=1)  # What was plugged in.
        self._arrival: Arrival | None = None
        self._plugged: frozenset[str] = frozenset()
        self._looked_once = False  # What was there before the application was not plugged in before her.
        self._left = float("-inf")  # When she went to another window.
        QGuiApplication.instance().applicationStateChanged.connect(self._state)
        self._looking = QTimer(self, interval=LOOK_MS)
        self._looking.timeout.connect(self.look)
        self._counting = QTimer(self, interval=500)  # While a card, a phone is looked at.

    @property
    def running(self) -> bool:
        return self._batch.running

    def start(self) -> None:
        """Once the page is shown."""
        self._looking.start()
        self.look()

    # -- where they go --------------------------------------------------------------------

    @property
    def folder(self) -> Path:
        kept = self.page.settings.value("import/folder", "")
        if kept:
            return Path(kept)
        pictures = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        return Path(pictures or Path.home()) / FOLDER

    def choose_folder(self) -> None:
        self.page.preferences.choose_folder(
            lambda folder: self.page.settings.setValue("import/folder", str(folder)), among_photos=True)

    @property
    def offers(self) -> bool:
        return str(self.page.settings.value("import/offers", "true")) != "false"

    def set_offers(self, on: bool) -> None:
        self.page.settings.setValue("import/offers", "true" if on else "false")

    # -- a card, a phone, a stick plugged in -------------------------------------------------

    def _state(self, state) -> None:
        if state != Qt.ApplicationState.ApplicationActive:
            self._left = time.monotonic()

    def _is_before_her(self) -> bool:
        """She is in the application, or was a moment ago."""
        return (QGuiApplication.applicationState() == Qt.ApplicationState.ApplicationActive
                or time.monotonic() - self._left < JUST_LEFT)

    def look(self) -> None:
        page = self.page
        if not self.offers or self.running or self._seeking.running or page.questions.waiting or page.slideshow.shown:
            return
        mounts = self.mounts()
        now = frozenset(m.identity for m in mounts)
        new, self._plugged = now - self._plugged, now
        before_her, self._looked_once = self._looked_once and self._is_before_her(), True
        if not new:
            return
        opened = tuple(page.library.roots)

        def seek() -> list[Support]:
            return [s for s in supports(m for m in mounts if m.identity in new)
                    if s.offered(before_her) and not _is_opened(s, opened)]
        self._seeking.start({"": seek}, lambda done, total: None,
                            lambda found: self._look_over(found[""]) if isinstance(found[""], list) else None)

    def _look_over(self, here: list[Support]) -> None:
        """Each in turn, until one has new photos."""
        if here and not self.running:
            support, *others = here
            self._search(support.name, support.folders, lambda found: self._offer(support, found, others))

    def _offer(self, support: Support, there, others: list[Support]) -> None:
        if isinstance(there, Stopped):
            return
        new = [] if isinstance(there, Exception) else there.new  # Taken away meanwhile, or not letting itself be read.
        last = new[-1].mtime if new else 0.0
        left = f"import/left/{support.identity.replace('/', '_')}"  # Declined: until there are later ones.
        if last <= float(self.page.settings.value(left, 0.0)):
            self._look_over(others)
            return
        self.page.questions.question(
            "offer", TITLE, f"{_new(len(new))} sur « {support.name} ».",
            "Elles peuvent être copiées sur cet ordinateur. Rien ne sera effacé là-bas.", "Importer…", "Plus tard", "",
            lambda yes, _: self._ask(support.name, support.folders, support.border, there) if yes
            else self.page.settings.setValue(left, last))

    def _search(self, name: str, folders: tuple[Path, ...], then) -> None:
        """What is new there; said from the start, and how far it is: a camera answers slowly."""
        self._arrival = arrival = Arrival(folders, Known(self.page.library))

        def say() -> None:
            seen = f" {plural(arrival.seen, 'fichier')} vu{'s' if arrival.seen > 1 else ''}" if arrival.seen else ""
            self.page.progress.set(f"« {name} » : recherche des nouvelles photos…{seen}", 0, 0)

        def found(results: dict) -> None:
            self._counting.stop()
            self._counting.timeout.disconnect()
            self.page.progress.set("", 0, 0)
            then(results[""])
        self._counting.timeout.connect(say)
        self._counting.start()
        self._batch.start({"": arrival.look}, lambda done, total: say() if not done else None, found)

    # -- asked ------------------------------------------------------------------------------

    @Slot()
    def ask(self) -> None:
        """From which card, phone or folder."""
        if self._busy():
            return
        mounts = self.mounts()
        self._seeking.start({"": lambda: supports(mounts)}, lambda done, total: None,
                            lambda found: self._which(found[""] if isinstance(found[""], list) else []))

    def _which(self, here: list[Support]) -> None:
        questions = self.page.questions

        def chosen(i: int) -> None:
            if i < len(here):
                self.look_at(here[i].name, here[i].folders, here[i].border)
            else:
                self.page.preferences.choose_folder(lambda f: self.look_at(f.name, (f,), A_FOLDER), among_photos=True)
        questions.choose(TITLE, "D'où viennent ces photos ?" if here else
                         "Aucune carte, aucune clé, aucun téléphone n'est branché. Un téléphone doit être déverrouillé, "
                         "et réglé sur « Transfert de fichiers ».",
                         [*(f"« {s.name} »" for s in here), "D'un dossier…"], "Continuer", chosen)

    def _busy(self) -> bool:
        if self.running:
            self.page.notice.say("Des photos sont déjà recherchées ou importées.")
        return self.running

    def look_at(self, name: str, folders: tuple[Path, ...], border: Border) -> None:
        if self._busy():
            return
        self._search(name, folders, lambda found: self._looked(name, folders, border, found))

    def _looked(self, name: str, folders: tuple[Path, ...], border: Border, found) -> None:
        if isinstance(found, Stopped):
            return
        if isinstance(found, Exception):
            self.page.questions.tell(TITLE, f"« {name} » n'a pas pu être lu.", str(found))
        else:
            self._ask(name, folders, border, found)

    def _ask(self, name: str, folders: tuple[Path, ...], border: Border, found: Found) -> None:
        if self._busy():
            return
        here = _here(found.here)
        if not found.new:
            self.page.questions.tell(TITLE, f"Aucune nouvelle photo sur « {name} ».", here)
            return
        today = date.today()
        kept = {"all": found.new, **{key: found.since(today - timedelta(days=days)) for key, _, days in LASTS}}
        choices = [("all", f"Toutes ({number(len(found.new))})")] + [
            (key, f"{label} ({number(len(kept[key]))})") for key, label, _ in LASTS
            if 0 < len(kept[key]) < len(found.new)]

        def done(values: dict) -> str:
            items = kept.get(values.get("which", "all"), found.new)
            try:
                missing = -room(self.folder, items)
            except OSError as error:
                return f"« {self.folder} » n'est pas accessible : {error.strerror}"
            if missing > 0:
                return f"Il manque {_size(missing)} sur le disque de cet ordinateur."
            passed = border.answered([SETTINGS] if values.get("settings") == "yes" else [])
            title = values.get("name", "").strip()
            if title in ("", _title(found.new)):  # As proposed: what it says follows the choice.
                title = _title(items)
            self._copy(name, folders, passed, items, clean_name(title))
            return ""
        which = [Field("which", "Lesquelles ?", "all", "Les plus récentes seulement, ou toutes.", choices)] if len(choices) > 1 else []
        asked = border.asks(found.new).get(SETTINGS, 0)
        if asked:
            which.append(Field("settings", "Ce que d'autres logiciels en ont fait", "no",
                               f"Des retouches, des réglages, à côté de {plural(asked, 'photo')}.",
                               [("no", "Le laisser là-bas"), ("yes", "Le prendre aussi")]))
        self.page.preferences.fill(Form(
            f"{_new(len(found.new))} sur « {name} »",
            [Field("name", "Nom de leur dossier", _title(found.new),
                   f"Un nouveau dossier, dans « {self.folder} ». Pour les mettre ailleurs : « Réglages », "
                   "« Dossiers et disques »."), *which],
            "Importer", done))

    # -- copied -------------------------------------------------------------------------------

    def _copy(self, name: str, folders: tuple[Path, ...], border: Border, items: list[Item], folder: str) -> None:
        try:
            into = free_name(self.folder, folder, "")
        except OSError as error:
            self.page.questions.tell(TITLE, "Le dossier n'a pas pu être fait : rien n'est copié.", str(error))
            return
        self._arrival = arrival = Arrival(folders, Known(self.page.library))
        self._batch.start(arrival.copies(items, into, border), lambda done, total: self.page.progress.set(
            f"« {name} » : {number(done)} photos importées sur {number(total)}", done, total),
            partial(self._copied, name, into))

    def _copied(self, name: str, into: Path, done: dict) -> None:
        page = self.page
        page.progress.set("", 0, 0)
        copied = sum(1 for r in done.values() if isinstance(r, Path))
        here = sum(1 for r in done.values() if r is None)
        stopped = any(isinstance(r, Stopped) for r in done.values())
        wrong = [(i.path.name, r) for i, r in done.items() if isinstance(r, Exception) and not isinstance(r, Stopped)]
        if copied:
            self._show(into)
        many = "s" if copied > 1 else ""
        text = (f"{plural(copied, 'photo')} importée{many} dans « {into.name} », et vérifiée{many}."
                if copied else "Aucune photo n'a été importée.")
        if stopped:
            text = f"Import arrêté. {text}"
        if wrong:
            text += f" {plural(len(wrong), 'photo')} n'{'ont' if len(wrong) > 1 else 'a'} pas pu l'être : importez de nouveau."
        said = [_here(here), f"Rien n'a été effacé sur « {name} ».", *(f"{n} : {e}" for n, e in wrong[:5])]
        page.questions.tell(TITLE, text, "\n".join(s for s in said if s))

    def _show(self, into: Path) -> None:
        page = self.page
        root = page.library.root_of(into / "x")
        if root is not None:
            page.controller.rescan(root)
        else:
            page.folders.open(self.folder, show=False)
        page.setTab("photos")
        page.set_view(View(FolderSource(into)))

    def stop(self) -> None:
        """« Arrêter »: what is copied stays, whole."""
        if self._arrival is not None:
            self._arrival.stopped = True

    def close(self) -> None:
        self._looking.stop()
        self._counting.stop()
        self.stop()
        self._batch.close()
        self._seeking.close()


def _is_opened(support: Support, roots: tuple[Path, ...]) -> bool:
    """Worked on where it is: nothing to bring."""
    return any(f.is_relative_to(r) or r.is_relative_to(f) for f in support.folders for r in roots)


def _new(n: int) -> str:
    return f"{number(n)} nouvelle{'s' if n > 1 else ''} photo{'s' if n > 1 else ''}"


def _here(n: int) -> str:
    return "" if not n else f"{number(n)} y {'sont' if n > 1 else 'est'} aussi, que vous avez déjà ou avez jetée{'s' if n > 1 else ''}."


def _title(items: list[Item]) -> str:
    """« 2026-12-24 au 2026-12-31 »: folders in the order of time."""
    first, last = items[0].day, items[-1].day
    return f"{first}" if first == last else f"{first} au {last}"


def _size(size: int) -> str:
    return f"{size / 1e9:.1f} Go".replace(".", ",") if size >= 1e9 else f"{max(1, round(size / 1e6))} Mo"


__all__ = ["Importing"]
