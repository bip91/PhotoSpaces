"""The online accounts the person linked (docs/08): said yes to in her browser, their
address kept in the settings of this device, what opens them in the system's keychain."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from functools import partial

from PySide6.QtCore import QObject, QTimer, QUrl
from PySide6.QtGui import QDesktopServices

from photospaces.core import nextcloud
from photospaces.core.nextcloud import CloudError, Login, Nextcloud
from photospaces.core.vault import Vault
from photospaces.quick.batch import Batch

EVERY_MS = 2_000
WAITING = 20 * 60  # As long as a server waits for her yes.


class Accounts(QObject):
    SETTING = "accounts/nextcloud"

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.vault, self.web = Vault(), nextcloud.web  # Tests: their own.
        self.opener = lambda url: QDesktopServices.openUrl(QUrl(url))
        self._work = Batch(self, threads=1)
        self._aside = Batch(self, threads=1)  # Accounts forgotten: the server told.
        self._again = QTimer(self, singleShot=True, interval=EVERY_MS)
        try:
            self._kept = [(str(s), str(login), str(u)) for s, login, u in
                          json.loads(page.settings.value(self.SETTING, "[]") or "[]")]
        except (TypeError, ValueError):
            self._kept = []

    @property
    def clouds(self) -> list[Nextcloud]:
        return [self._cloud(*kept) for kept in self._kept]

    def _cloud(self, server: str, login: str, user: str) -> Nextcloud:
        return Nextcloud(server, login, user, lambda: self.vault.get(f"{login}@{server}"), self.web)

    def get(self, key: str) -> Nextcloud | None:
        return next((c for c in self.clouds if c.key == key), None)

    # -- linking one ----------------------------------------------------------------------

    def link(self, then: Callable[[Nextcloud], None]) -> None:
        self.page.questions.name(
            "Relier un Nextcloud", "L'adresse de votre Nextcloud, telle que votre navigateur la montre :", "",
            "Continuer", lambda address: self._run(lambda: nextcloud.ask(address, self.web),
                                                   partial(self._asked, then)),
            detail="Votre navigateur s'ouvrira pour que vous donniez votre accord. "
                   "La photothèque ne voit jamais votre mot de passe.")

    def _run(self, work: Callable, then: Callable) -> None:
        self._again.stop()
        self._work.start({"": work}, lambda done, total: None, lambda found: then(found[""]))

    def _asked(self, then, login: Login | Exception) -> None:
        if isinstance(login, Exception):
            self._failed(login)
            return
        self.opener(login.url)
        self.page.notice.say("Dites oui dans votre navigateur, puis revenez ici.")
        self._wait(then, login, time.monotonic() + WAITING)

    def _wait(self, then, login: Login, until: float) -> None:
        def answered(found) -> None:
            if found is None or isinstance(found, CloudError):  # Not yet, or the network gone a moment.
                if time.monotonic() < until:
                    self._wait(then, login, until)
            elif isinstance(found, Exception):
                self._failed(found)
            else:
                self._linked(then, *found)
        self._again.stop()
        self._again = QTimer(self, singleShot=True, interval=EVERY_MS)
        self._again.timeout.connect(lambda: self._run(partial(login.answer, self.web), answered))
        self._again.start()

    def _linked(self, then, cloud: Nextcloud, secret: str) -> None:
        kept = self.vault.put(cloud.key, secret)
        self._keep([k for k in self._kept if self._cloud(*k).key != cloud.key]
                   + [(cloud.server, cloud.login, cloud.user)])
        self._look_again()
        self.page.notice.say(f"{cloud.host} est relié." if kept else
                             f"{cloud.host} est relié, jusqu'à la fermeture : cet ordinateur n'a pas de trousseau.")
        then(self.get(cloud.key))

    def _failed(self, error: Exception) -> None:
        self.page.questions.tell("Relier un Nextcloud", "Il n'a pas pu être relié.", str(error))

    def try_out(self, key: str) -> None:
        cloud = self.get(key)
        if cloud is not None:
            self._aside.start({"": cloud.user_id}, lambda done, total: None, partial(self._tried, cloud))

    def _tried(self, cloud: Nextcloud, found: dict) -> None:
        if isinstance(found[""], Exception):
            self.page.questions.tell("Nextcloud", "Il n'a pas pu être joint.", str(found[""]))
            return
        self._look_again()
        self.page.notice.say(f"{cloud.host} répond : tout va bien.")

    def _look_again(self) -> None:
        """An account answers: its folders opened are looked at now."""
        for access in self.page.library.accesses.values():
            access.again()

    # -- no more --------------------------------------------------------------------------

    def forget(self, key: str) -> None:
        cloud = self.get(key)
        if cloud is None:
            return

        def leave() -> None:
            secret = self.vault.get(key)  # Forgotten here even if the server does not answer.
            self.vault.forget(key)
            Nextcloud(cloud.server, cloud.login, cloud.user, lambda: secret, self.web).leave()

        def go() -> None:
            self._keep([k for k in self._kept if self._cloud(*k).key != key])
            self._aside.start({"": leave}, lambda done, total: None, lambda found: self.page.notice.say(
                f"{cloud.host} n'est plus relié." if not isinstance(found[""], Exception) else
                f"{cloud.host} n'est plus relié ici ; il n'a pas répondu : retirez aussi PhotoSpaces dans ses réglages."))
        self.page.questions.confirm("Oublier un Nextcloud", f"Oublier {cloud.host} ?",
                                    "Les photos déjà envoyées y restent, et leurs liens aussi.",
                                    "Oublier", "Ne rien faire", go)

    def _keep(self, kept: list) -> None:
        self._kept = kept
        self.page.settings.setValue(self.SETTING, json.dumps(kept))
        self.page.actions.refresh()

    def close(self) -> None:
        self._again.stop()
        self._work.close()
        self._aside.close()


__all__ = ["Accounts"]
