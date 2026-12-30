"""Looking at the photos with a recogniser (core/recognition), for the tab
« Étiquettes »: one ``Recognising`` per recogniser the application made.

« Reconnaître … » (an action, and the line at the foot of the column of
the tab): the first time, a question says what will be downloaded (its
models, once); then the photos it has not seen yet are analysed in the
background (Controller.recognise), the band says how far, « Arrêter »
keeps what was found. Once it has run, new photos are looked at as soon as
nothing else is going on.

What it finds is shown by the views of the tab (core/naming for faces,
core/things for objects); nothing is drawn here.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

FOUND_DELAY_MS = 1500  # While looking, what is shown is worked out again at most this often.
MANY = 200  # So many photos are not asked one by one whether they were looked at.


class Recognising(QObject):
    found = Signal()  # More found, or the look ended: the tab's views and counts change.

    def __init__(self, page, recogniser) -> None:
        super().__init__(page)
        self.page = page
        self.recogniser = recogniser
        self.key = recogniser.key
        self.controller = page.controller
        self._stopped = False  # « Arrêter »: no new look until asked again.
        self._wanted: list | None = None  # Asked on some photos (the sheet's): those, once the models are here.
        self._timer = QTimer(self, singleShot=True, interval=FOUND_DELAY_MS)
        self._timer.timeout.connect(self.found)
        c = self.controller
        c.recognised.connect(lambda key: self._timer.start() if key == self.key else None)
        c.recognition_done.connect(lambda key: self.found.emit() if key == self.key else None)
        c.models_fetched.connect(self._fetched)
        c.progress.connect(self._progress)

    @property
    def offered(self) -> bool:
        return self.controller.offered(self.key)

    @property
    def running(self) -> bool:
        return self.controller.recognising(self.key)

    def looked_at(self) -> bool:
        """Some photos were looked at already."""
        return self.offered and self.recogniser.cache.analysed() > 0

    def start(self) -> None:
        """« Reconnaître … »: the models first if they are not there, then
        the photos not looked at yet."""
        self._stopped = False
        self._wanted = None
        title = self.recogniser.verb
        if not self.offered:
            self.page.questions.tell(title, "La reconnaissance n'est pas installée sur cet ordinateur.")
            return
        if self.running:
            return
        missing = self.controller.models_missing(self.key)
        if missing:
            self.page.questions.confirm(
                title,
                f"Il faut d'abord télécharger le modèle de reconnaissance ({round(missing / 1e6)} Mo), "
                "une fois pour toutes.",
                "Seuls les modèles viennent d'Internet : les photos, elles, ne quittent pas "
                "l'ordinateur, et l'analyse se fait ici.",
                "Télécharger", "Pas maintenant", lambda: self.controller.fetch_models(self.key))
            return
        self._look()

    def unseen(self, elements: list) -> bool:
        """Some of these are still to look at (many: supposed so, not read one by one)."""
        return len(elements) > MANY or not all(map(self.recogniser.cache.seen, elements))

    def look_at(self, elements: list) -> None:
        """« Reconnaître … » on these photos alone (the sheet's): the models
        first if they are not there, as ``start``."""
        title = self.recogniser.verb
        if not self.offered:
            self.page.questions.tell(title, "La reconnaissance n'est pas installée sur cet ordinateur.")
            return
        if self.controller.models_missing(self.key):
            self.start()  # The question of the download; then these photos only.
            self._wanted = list(elements)
            return
        if self.running:
            self.page.questions.tell(title, "La reconnaissance regarde déjà les photos : "
                                            f"{'celles-ci viendront à leur' if len(elements) > 1 else 'celle-ci viendra à son'} tour.")
            return
        if not self.controller.recognise(self.key, list(elements)):
            self.page.questions.tell(title, "Ces photos ont déjà été regardées." if len(elements) > 1
                                     else "Cette photo a déjà été regardée.",
                                     "Ce qui y est probable est proposé dans la fiche.")

    def _look(self) -> None:
        wanted, self._wanted = self._wanted, None
        if wanted is not None:
            self.controller.recognise(self.key, wanted)
            return
        if not self.controller.recognise(self.key, list(self.page.library.elements())):
            self.page.questions.tell(self.recogniser.verb, "Toutes les photos ont déjà été regardées.")

    def _fetched(self, key: str, error: str) -> None:
        if key != self.key:
            return
        if error:
            self.page.questions.tell(
                self.recogniser.verb, "Le téléchargement du modèle n'a pas abouti.",
                "Vérifiez la connexion à Internet, puis recommencez. Rien n'a été gardé.")
        else:
            self._look()

    def stop(self) -> None:
        self._stopped = True
        self.controller.stop_recognising(self.key)

    def _progress(self, text: str, done: int, total: int) -> None:
        """Nothing else going on (a folder opened, its dates read): once it
        has run, the new photos are looked at too."""
        if (not text and not self._stopped and self.looked_at()
                and not self.controller.models_missing(self.key)):
            self.controller.recognise(self.key, list(self.page.library.elements()))
