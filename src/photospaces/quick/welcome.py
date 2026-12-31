"""The first launch: one window, two questions (the applications' menu, the first gestures),
asked once; both stay in « Réglages », « Démarrage »."""

from __future__ import annotations

from PySide6.QtCore import QObject

from photospaces.core.menuentry import MenuEntry
from photospaces.presentation.preferences import Field, Form

YES, NO = "yes", "no"
SEEN = "welcome/seen"


class Welcome(QObject):
    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.entry = MenuEntry()  # The application gives its own (quick/__main__).

    def start(self, entry: MenuEntry) -> None:
        self.entry = entry
        try:
            entry.follow()
        except OSError:
            pass  # Said when she asks for it.
        self.offer()

    def offer(self) -> None:
        settings, new = self.page.settings, not self.page.library.roots
        if settings.value(SEEN) is not None:
            return
        fields = []
        if self.entry.possible and self.entry.program is None:
            fields.append(Field("menu", "Mettre PhotoSpaces dans le menu des applications ?", YES,
                                "Vous l'ouvrirez de là, sans rechercher son fichier. Laissez ensuite ce fichier où il est.",
                                ((YES, "Oui"), (NO, "Non"))))
        if new and settings.value("tutorial/seen") is None:
            fields.append(Field("tutorial", "Apprendre les premiers gestes ?", YES,
                                "Quelques minutes, pas à pas, sur vos propres photos. Plus tard : « Aide », ou « Réglages ».",
                                ((YES, "Oui"), (NO, "Plus tard"))))
        settings.setValue(SEEN, "true")
        if fields:
            self.page.preferences.fill(Form("Bienvenue dans PhotoSpaces" if new else "PhotoSpaces, toujours sous la main",
                                            fields, "Continuer", self._done, no="Fermer"))

    def _done(self, values: dict[str, str]) -> str:
        if values.get("menu") == YES:
            self.add()
        if values.get("tutorial") == YES:
            self.page.tutorial.start()
        return ""

    # -- the menu ---------------------------------------------------------------------------------

    def add(self) -> None:
        self._change(self.entry.add, "PhotoSpaces est dans le menu des applications.")

    def remove(self) -> None:
        self._change(self.entry.remove, "PhotoSpaces n'est plus dans le menu des applications.")

    def _change(self, do, said: str) -> None:
        try:
            do()
        except OSError as error:
            self.page.questions.tell("Menu des applications", "Le menu n'a pas pu être changé.", str(error))
        else:
            self.page.notice.say(said)
        self.page.preferences.refresh()


__all__ = ["Welcome"]
