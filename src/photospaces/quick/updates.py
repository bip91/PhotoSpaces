"""New versions: looked for once a day, said once each, taken after « Oui » (core/releases)."""

from __future__ import annotations

import time
from datetime import date
from functools import partial

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication

from photospaces.core.download import Stopped
from photospaces.core.releases import THIS, Installation, Release, newer, written
from photospaces.engine import backup_aside
from photospaces.quick.batch import Batch

TITLE = "Nouvelle version"
LOOK_MS = 3_600_000  # It may stay open for days: each hour, is a day gone?
NOTES = 700  # Characters of what changes: the rest on its page.


class Updates(QObject):
    progressed = Signal(int)  # Bytes, from the worker thread.

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.installation = Installation()  # The application gives its own (quick/__main__).
        self.newer = newer  # Tests: their own.
        self.opener = QDesktopServices.openUrl
        self.restarting = False  # Asked for: started again once this one is closed (quick/__main__).
        self._looking, self._taking = Batch(self, threads=1), Batch(self, threads=1)
        self._stopped = False
        self._done = self._size = 0
        self._timer = QTimer(self, interval=LOOK_MS)
        self._timer.timeout.connect(self._look_daily)
        self.progressed.connect(self._say)

    # -- looked for -------------------------------------------------------------------------

    @property
    def daily(self) -> bool:
        return str(self.page.settings.value("updates/daily", "true")) != "false"

    def set_daily(self, on: bool) -> None:
        self.page.settings.setValue("updates/daily", "true" if on else "false")

    def start(self, installation: Installation) -> None:
        """Once the page is shown."""
        self.installation = installation
        self._timer.start()
        self._look_daily()

    def _look_daily(self) -> None:
        if self.daily and self.page.settings.value("updates/looked") != date.today().isoformat() \
                and not self.page.questions.waiting and not self.page.slideshow.shown:
            self.look()

    def look(self, asked: bool = False) -> None:
        if self._looking.running or self._taking.running:
            return
        if asked:
            self.page.notice.say("Je regarde s'il y a une nouvelle version…")
        self._looking.start({"": lambda: self.newer()}, lambda done, total: None, partial(self._looked, asked))

    def _looked(self, asked: bool, found: dict) -> None:
        release, questions = found[""], self.page.questions
        if isinstance(release, Exception):
            if asked:
                questions.tell(TITLE, "La page du projet ne répond pas. Réessayez plus tard.", str(release))
            return  # Else tried again in an hour.
        self.page.settings.setValue("updates/looked", date.today().isoformat())
        if release is None:
            if asked:
                self.page.notice.say(f"Vous avez la dernière version, {written(THIS)}.")
        elif asked or self.page.settings.value("updates/declined") != release.number:
            self._offer(release)

    # -- offered, taken -----------------------------------------------------------------------

    def _offer(self, release: Release) -> None:
        file = self.installation.file(release)
        notes = release.notes.replace("\r", "").replace("**", "").replace("`", "").strip()
        if len(notes) > NOTES:
            notes = notes[:NOTES].rsplit(" ", 1)[0] + "…"
        how = f"{round(file.size / 1e6)} Mo à télécharger. Vos noms, albums et retouches sont copiés d'abord ; vos photos " \
              "ne sont pas touchées." if file else "Elle se télécharge sur la page du projet."

        def answered(yes: bool, _: str) -> None:
            if not yes:
                self.page.settings.setValue("updates/declined", release.number)
            elif file:
                self._take(release, file.size)
            else:
                self.opener(QUrl(release.page))
        self.page.questions.question(
            "offer", TITLE, f"La version {release.number} est là. Vous avez la {written(THIS)}.",
            "\n\n".join(filter(None, (notes, how))), "Mettre à jour" if file else "Voir la page", "Plus tard", "", answered)

    @property
    def running(self) -> bool:
        return self._taking.running

    def _take(self, release: Release, size: int) -> None:
        self._stopped, self._done, self._size = False, 0, size
        policy, universe = self.page.safekeeping.policy, self.page.library.engine.universe_path
        said = [0.0, 0]

        def progress(more: int) -> None:
            if self._stopped:
                raise Stopped
            said[1] += more
            if time.monotonic() - said[0] > 0.2:
                self.progressed.emit(said[1])
                said[0] = time.monotonic()

        def work() -> None:
            if policy is not None:  # As it is with this version: one could come back to it.
                backup_aside(universe, policy)
            self.installation.take(release, progress)
        self._taking.start({"": work}, lambda done, total: None, partial(self._taken, release))
        self._say(0)

    def _say(self, done: int) -> None:
        if self.running and not self._stopped:
            self.page.progress.set(f"Nouvelle version : {round(done / 1e6)} Mo sur {round(self._size / 1e6)}", done, self._size)

    def _taken(self, release: Release, found: dict) -> None:
        self.page.progress.set("", 0, 0)
        self.page.preferences.refresh()
        error = found[""]
        if isinstance(error, Stopped):
            return
        if isinstance(error, Exception):
            self.page.questions.tell(TITLE, "La mise à jour n'a pas pu se faire. Vous gardez votre version.", str(error))
            return
        self._propose_restart(f"La version {release.number} est prête.")

    def _propose_restart(self, text: str) -> None:
        self.page.questions.offer(TITLE, text, "Elle servira au prochain lancement.", "Relancer maintenant", "Plus tard",
                                  self.restart)

    def restart(self) -> None:
        self.restarting = True
        QGuiApplication.quit()

    def stop(self) -> None:
        """« Arrêter »: nothing is replaced."""
        if self.running:
            self._stopped = True
            self._taking.stop()
            self.page.progress.set("", 0, 0)

    def close(self) -> None:
        self._timer.stop()
        self._stopped = True
        self._looking.close()
        self._taking.close()

    # -- back to the one before ------------------------------------------------------------------

    def go_back(self) -> None:
        version = written(self.installation.previous)
        self.page.questions.offer(
            TITLE, f"Revenir à la version {version} ?",
            "Si celle-ci a changé la façon de garder votre travail, l'ancienne ne pourra pas l'ouvrir, et le dira : "
            "rien n'est perdu.", "Revenir", "Non", partial(self._back, version))

    def _back(self, version: str) -> None:
        try:
            self.installation.go_back()
        except OSError as error:
            self.page.questions.tell(TITLE, "L'ancienne version n'a pas pu être remise.", str(error))
            return
        self.page.settings.setValue("updates/declined", written(THIS))  # Not offered again at once.
        self._propose_restart(f"La version {version} est remise.")


__all__ = ["Updates"]
