"""Looking for faces (lot 4, decided 2026-12-20), for the tab « Étiquettes ».

« Reconnaître les visages… » (an action, and the line at the foot of the
column of the tab): the first time, a question says what will be
downloaded (the models, once); then the photos not looked at yet are
analysed in the background (Controller.find_faces), the band says how far,
« Arrêter » keeps what was found. Once faces were looked for, new photos
are looked at as soon as nothing else is going on.

The faces found are members of the views of the tab (core/naming): named
there with the main page's gestures; nothing is drawn here.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

FOUND_DELAY_MS = 1500  # While looking, the faces shown are worked out again at most this often.


class FaceWork(QObject):
    found = Signal()  # More faces found, or the look ended: the tab's views and counts change.

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.controller = page.controller
        self._stopped = False  # « Arrêter »: no new look until asked again.
        self._timer = QTimer(self, singleShot=True, interval=FOUND_DELAY_MS)
        self._timer.timeout.connect(self.found)
        c = self.controller
        c.faces_found.connect(self._timer.start)
        c.faces_done.connect(self.found)
        c.models_fetched.connect(self._fetched)
        c.progress.connect(self._progress)

    @property
    def offered(self) -> bool:
        return self.controller.faces_offered()

    def looked_at(self) -> bool:
        """Some photos were looked at already."""
        return self.offered and self.controller.faces.count()[0] > 0

    def start(self) -> None:
        """« Reconnaître les visages »: the models first if they are not
        there, then the photos not looked at yet."""
        self._stopped = False
        if not self.offered:
            self.page.questions.tell("Reconnaître les visages",
                                     "La reconnaissance des visages n'est pas installée sur cet ordinateur.")
            return
        if self.controller.looking_for_faces():
            return
        missing = self.controller.models_missing()
        if missing:
            self.page.questions.confirm(
                "Reconnaître les visages",
                f"Pour reconnaître les visages, il faut d'abord télécharger deux modèles "
                f"({round(missing / 1e6)} Mo), une fois pour toutes.",
                "Seuls les modèles viennent d'Internet : les photos, elles, ne quittent pas "
                "l'ordinateur, et l'analyse se fait ici.",
                "Télécharger", "Pas maintenant", self.controller.fetch_models)
            return
        self._look()

    def _look(self) -> None:
        if not self.controller.find_faces(list(self.page.library.elements())):
            self.page.questions.tell("Reconnaître les visages",
                                     "Toutes les photos ont déjà été regardées.")

    def _fetched(self, error: str) -> None:
        if error:
            self.page.questions.tell(
                "Reconnaître les visages", "Le téléchargement des modèles n'a pas abouti.",
                "Vérifiez la connexion à Internet, puis recommencez. Rien n'a été gardé.")
        else:
            self._look()

    def stop(self) -> None:
        self._stopped = True
        self.controller.stop_faces()

    def _progress(self, text: str, done: int, total: int) -> None:
        """Nothing else going on (a folder opened, its dates read): once the
        person has had faces looked for, the new photos are looked at too."""
        if not text and not self._stopped and self.looked_at() and not self.controller.models_missing():
            self.controller.find_faces(list(self.page.library.elements()))
