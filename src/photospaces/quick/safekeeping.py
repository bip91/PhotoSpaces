"""The backups of her work, for the page: made each day and copied on a second disk when it is
here (core/safekeeping); taken back (« Reprendre une copie… ») at the next launch."""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject, QTimer

from photospaces.core.safekeeping import SecondDisk, copy, found
from photospaces.engine import (
    backup_aside,
    backups,
    default_backup_policy,
    is_due,
    stage,
    taken_at,
)
from photospaces.quick.batch import Batch
from photospaces.quick.text import plural, short_date

TITLE = "Vos noms, albums et retouches"
LOOK_MS = 60_000  # Is the disk here? Is a day gone by?
LATE = timedelta(days=30)  # Not copied there for that long: said, once a launch.
SHOWN = 12  # The backups offered: the last ones.


def when(backup: Path) -> str:
    at = taken_at(backup)
    return f"{short_date(at)}, {at.hour} h {at:%M}"


class Safekeeping(QObject):
    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.engine = page.library.engine
        universe = str(self.engine.universe_path)
        self.policy = default_backup_policy(Path(universe).parent) if universe != ":memory:" else None
        self.second = SecondDisk(self.engine)
        self._copying = Batch(self, threads=1)
        self._missed: Path | None = None  # A copy that failed: not tried again until the next backup.
        self._looking = QTimer(self, interval=LOOK_MS)
        self._looking.timeout.connect(self.look)

    def start(self) -> None:
        """Once the page is shown."""
        if self.policy is None:
            return
        self._looking.start()
        self.look()
        self._remind()

    def look(self) -> None:
        if self.policy is None or self._copying.running:
            return
        if is_due(self.engine, self.policy):
            self._make(asked=False)
        else:
            self._copy()

    def _make(self, asked: bool) -> None:
        self._copying.start({"": partial(backup_aside, self.engine.universe_path, self.policy)},
                            lambda done, total: None, partial(self._made, asked))

    def _made(self, asked: bool, done: dict) -> None:
        if not isinstance(done[""], Exception):
            self._copy(asked)
        elif asked:  # Else said at the next launch; tried again meanwhile.
            self.page.questions.tell(TITLE, "La copie n'a pas pu être faite.", str(done[""]))

    def _copy(self, asked: bool = False) -> None:
        todo = self.second.to_copy(self.policy.folder)
        if todo is None or (todo[0] == self._missed and not asked):
            if asked:
                self._said_done()
                self.page.preferences.refresh()
            return
        self._copying.start({todo[0]: partial(copy, *todo)}, lambda done, total: None, partial(self._copied, asked))

    def _copied(self, asked: bool, done: dict) -> None:
        (backup, result), = done.items()
        if isinstance(result, Exception):
            self._missed = backup
            self.page.questions.tell(TITLE, f"La copie sur « {self.second.chosen.name} » n'a pas pu être faite.", str(result))
        else:
            self.second.copied(backup)
            if asked:
                self._said_done()
        self.page.preferences.refresh()

    def _said_done(self) -> None:
        there = self.second.chosen if self.second.folder() is not None else None
        self.page.notice.say("Vos noms, albums et retouches sont copiés" + (f", aussi sur « {there.name} »." if there else "."))

    def _remind(self) -> None:
        chosen, last = self.second.chosen, self.second.last
        if chosen is not None and self.second.folder() is None and last is not None and datetime.now() - last > LATE:
            self.page.notice.say(f"Vos noms, albums et retouches ne sont plus copiés sur « {chosen.name} » depuis le {short_date(last)} : "
                                 "pensez à le brancher.")

    def now(self) -> None:
        """« Faire une copie maintenant »."""
        if self._copying.running:
            self.page.notice.say("Une copie est déjà en cours.")
        else:
            self._make(asked=True)

    # -- the second disk ------------------------------------------------------------------

    def choose(self) -> None:
        self.page.preferences.choose_folder(self._chosen)

    def _chosen(self, folder: Path) -> None:
        if not self.second.is_same_disk(folder):
            self._keep(folder)
            return
        self.page.questions.offer(
            TITLE, "Ce dossier est sur le même disque que votre travail.",
            "S'il tombe en panne, les deux sont perdus. Mieux vaut une clé, un disque externe ou un autre ordinateur ; "
            "ou un dossier que votre hébergeur recopie en ligne.", "Le garder quand même", "Choisir plus tard",
            lambda: self._keep(folder))

    def _keep(self, folder: Path) -> None:
        self.second.choose(folder)
        self._missed = None
        self.now()
        self.page.preferences.refresh()

    def forget(self) -> None:
        self.second.choose(None)
        self.page.preferences.refresh()

    # -- taken back -----------------------------------------------------------------------

    def take_back(self) -> None:
        """Those of this computer and of the second disk, or those of a folder she shows."""
        there = self.second.folder()
        self._offer(sorted({p.name: p for d in (there, self.policy.folder) if d for p in backups(d)}.values(),
                           key=lambda p: p.name, reverse=True), True)

    def _offer(self, kept: list[Path], here: bool) -> None:
        kept = kept[:SHOWN]
        if not kept and not here:
            self.page.questions.tell(TITLE, "Aucune copie n'est dans ce dossier.")
            return
        others = ["Chercher dans un autre dossier…"] if here else []

        def chosen(i: int) -> None:
            if i == len(kept):
                self.page.preferences.choose_folder(lambda folder: self._offer(found(folder), False), among_photos=True)
            else:
                self._confirm(kept[i])
        self.page.questions.choose("Reprendre une copie", "Laquelle ?", [f"Celle du {when(p)}" for p in kept] + others,
                                   "Continuer", chosen)

    def _confirm(self, backup: Path) -> None:
        self.page.questions.confirm(
            "Reprendre une copie", f"Revenir à votre travail du {when(backup)} ?",
            "Ce que vous avez dit de vos photos depuis (noms, albums, retouches) ne sera plus montré ; une copie en est "
            "gardée. Vos photos ne changent pas.", "Reprendre", "Ne rien faire", partial(self._stage, backup))

    def _stage(self, backup: Path) -> None:
        try:
            stage(backup, self.engine.universe_path)
        except Exception as error:  # Not a database, a damaged one, a disk gone.
            self.page.questions.tell(TITLE, "Cette copie ne peut pas être reprise : rien n'est changé.", str(error))
            return
        self.page.questions.tell("Reprendre une copie", "Fermez la photothèque, puis ouvrez-la de nouveau : "
                                 f"votre travail du {when(backup)} y sera.")

    # -- in « Réglages » -------------------------------------------------------------------

    def says(self) -> tuple[str, str]:
        """The second disk, and how it is."""
        chosen, last = self.second.chosen, self.second.last
        if chosen is None:
            return "pas encore choisi", "Si le disque de cet ordinateur tombe en panne, ils sont perdus avec lui."
        copied = f"dernière copie le {short_date(last)}" if last else "rien n'y est encore copié"
        here = "" if self.second.folder() is not None else " Il n'est pas branché : la copie se fera à son retour."
        return f"« {chosen.name} »", f"{copied[0].upper()}{copied[1:]}.{here}"

    def kept(self) -> str:
        return plural(len(backups(self.policy.folder)), "gardée")

    def close(self) -> None:
        self._looking.stop()
        self._copying.close()


__all__ = ["Safekeeping"]
