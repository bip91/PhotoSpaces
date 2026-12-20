"""Faces to name (lot 4, decided 2026-12-20): looked for on demand, named
on a card.

« Reconnaître les visages » (an action, and the line « Visages à nommer »
of the column before anything was looked at): the first time, a question
says what will be downloaded (the models, once); then the photos not
looked at yet are analysed in the background (Controller.find_faces), the
band says how far, « Arrêter » keeps what was found.

The card shows one group of faces that look like one person at a time
(core/naming.to_name), largest first: a click on a face puts it aside (not
this person), « Nommer » makes them a person (one undo step), « Plus
tard » goes on to the next group. The name proposed is the person named
they look like. « Non identifié » (decided 2026-12-20): the faces are
nobody to name (a stranger in the background), never asked about again.
The faces seen once, like no one named, come last, all together: a click
on one takes it out to be named alone, « Non identifiés » leaves the rest.
The QML only draws (FacesCard.qml).
"""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from photospaces.ui.text import number, plural

COUNT_DELAY_MS = 1500  # The column's count, worked out again at most this often while looking.
PEOPLE_SHOWN = 12  # Names offered as buttons, the most tagged first; typing filters them all.


class FacesCard(QObject):
    changed = Signal()  # The card: shown, the group, the names.
    countChanged = Signal()  # Faces to name (the column's line).
    peopleChanged = Signal()  # The names offered, as the name is typed.

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.controller = page.controller
        self._shown = False
        self._groups: list = []
        self._index = 0
        self._aside: set = set()
        self._naming = False
        self._stopped = False  # « Arrêter »: no new look until asked again.
        self.count: int | None = None  # Faces found and not named; None: not worked out yet.
        self._typed = ""  # What is typed in « Nom » : it filters the names offered.
        self.changed.connect(self.peopleChanged)
        self._timer = QTimer(self, singleShot=True, interval=COUNT_DELAY_MS)
        self._timer.timeout.connect(self.recount)
        c = self.controller
        c.faces_found.connect(self._timer.start)
        c.faces_done.connect(self._done)
        c.models_fetched.connect(self._fetched)
        c.people_changed.connect(self._people_changed)
        c.progress.connect(self._progress)

    # -- what the rest of the page asks --------------------------------------------------

    @property
    def offered(self) -> bool:
        return self.controller.faces_offered()

    def looked_at(self) -> bool:
        """Some photos were looked at already."""
        return self.offered and self.controller.faces.count()[0] > 0

    def recount(self) -> None:
        """The faces found and not named (the column's count)."""
        from photospaces.core.naming import sort_out
        if not self.offered:
            return
        unnamed, _ = sort_out(self.controller.faces.everything(), self.page.library)
        if unnamed and len(unnamed) == self.count:
            return
        self.count = len(unnamed)
        self.countChanged.emit()

    # -- looking for faces ---------------------------------------------------------------

    def start(self) -> None:
        """« Reconnaître les visages »: the models first if they are not
        there, then the photos not looked at yet; nothing new to look at:
        the card."""
        if not self.offered:
            self.page.questions.tell("Reconnaître les visages",
                                     "La reconnaissance des visages n'est pas installée sur cet ordinateur.")
            return
        if self.controller.looking_for_faces():
            self.open()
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

    def line(self) -> dict | None:
        """The column's line under « Personnes »: to start, or the faces to name."""
        if not self.offered or not self.page.library.roots:
            return None
        if not self.looked_at() and not self.controller.looking_for_faces():
            return {"key": "faces:start", "label": "Reconnaître les visages…", "count": None,
                    "tooltip": "Chercher les visages sur les photos, pour nommer les personnes"}
        if self.count is None:
            self.recount()
        if not self.count and not self.controller.looking_for_faces():
            return None
        return {"key": "faces:name", "label": "Visages à nommer", "count": self.count or 0,
                "tooltip": "Les visages trouvés, par groupes qui se ressemblent : dites qui c'est"}

    def choose(self, key: str) -> None:
        if key == "faces:start":
            self._stopped = False
            self.start()
        else:
            self.open()

    def _look(self) -> None:
        started = self.controller.find_faces(list(self.page.library.elements()))
        if not started:
            self.open()

    def _done(self) -> None:
        self.recount()
        self.page.column.rebuild()

    # -- the card ------------------------------------------------------------------------

    def open(self) -> None:
        from photospaces.core.naming import to_name
        if not self.offered:
            return
        self._groups = to_name(self.controller.faces.everything(), self.page.library,
                               frozenset(self._aside))
        self._index = 0
        if not self._groups:
            looking = self.controller.looking_for_faces()
            self.page.questions.tell(
                "Visages à nommer", "Aucun visage à nommer pour le moment.",
                "La recherche des visages continue : revenez plus tard." if looking else "")
            return
        self._shown = True
        self.changed.emit()

    @Slot()
    def close(self) -> None:
        self._shown = False
        self.changed.emit()
        self.recount()

    def _group(self):
        return self._groups[self._index] if self._index < len(self._groups) else None

    @Slot(str)
    def name(self, text: str) -> None:
        """These faces are ``text``: a person, new or already named."""
        from photospaces.core.naming import tags
        group, name = self._group(), text.strip()
        if group is None or not name:
            return
        self._naming = True
        try:
            self.controller.name_faces(name, tags(group.faces, self.page.library))
        finally:
            self._naming = False
        del self._groups[self._index]
        self._after()

    @Slot()
    def unidentify(self) -> None:
        """« Non identifié »: the faces of the group, not asked about again."""
        from photospaces.core.naming import tags
        group = self._group()
        if group is None:
            return
        self._naming = True
        try:
            self.controller.leave_unidentified(tags(group.faces, self.page.library))
        finally:
            self._naming = False
        del self._groups[self._index]
        self._after()

    @Slot(int)
    def clickFace(self, i: int) -> None:
        """A click on a face: among the faces seen once, take it out to name
        it alone; in a group, put it aside (not this person)."""
        group = self._group()
        if group is not None and group.alone:
            self.pick(i)
        else:
            self.putAside(i)

    def pick(self, i: int) -> None:
        """One of the faces seen once, shown alone to be named; the others after."""
        from dataclasses import replace
        group = self._group()
        if group is None or not 0 <= i < len(group.faces):
            return
        rest = group.faces[:i] + group.faces[i + 1:]
        one = replace(group, faces=(group.faces[i],), alone=False)
        self._groups[self._index:self._index + 1] = [one] + ([replace(group, faces=rest)] if rest else [])
        self.changed.emit()

    @Slot(int)
    def putAside(self, i: int) -> None:
        """« Pas cette personne »: the face leaves the group, until next time."""
        group = self._group()
        if group is None or not 0 <= i < len(group.faces):
            return
        from dataclasses import replace
        self._aside.add(group.faces[i].key)
        faces = group.faces[:i] + group.faces[i + 1:]
        if faces:
            self._groups[self._index] = replace(group, faces=faces)
        else:
            del self._groups[self._index]
        self._after()

    @Slot()
    def later(self) -> None:
        self._index += 1
        self._after()

    @Slot()
    def previous(self) -> None:
        if self._index > 0:
            self._index -= 1
            self.changed.emit()

    def _after(self) -> None:
        self._index = min(self._index, len(self._groups))
        self.changed.emit()

    def _people_changed(self) -> None:
        """An undo, a rename: the groups are worked out again (not after a
        naming of the card's own: it took the group away itself)."""
        if self._naming:
            self._timer.start()
            return
        if self._shown:
            index = self._index
            self.open()
            self._index = min(index, len(self._groups))
            self.changed.emit()
        self._timer.start()

    # -- for QML -------------------------------------------------------------------------

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        return self._shown

    @Property(bool, notify=changed)
    def finished(self) -> bool:
        """Every group seen: the card says so."""
        return self._shown and self._group() is None

    @Property(str, notify=changed)
    def where(self) -> str:
        n = len(self._groups)
        if self._group() is None:
            return plural(n, "groupe") + " laissé" + ("s" if n > 1 else "") + " pour plus tard" if n else ""
        if self._group().alone:
            return "Visages vus une seule fois"
        return f"Groupe {number(self._index + 1)} sur {number(n)}"

    @Property(str, notify=changed)
    def question(self) -> str:
        group = self._group()
        if group is None:
            return ""
        n = len(group.faces)
        if group.alone:
            return ("Ce visage n'apparaît qu'une fois." if n == 1
                    else f"Ces {number(n)} visages n'apparaissent qu'une fois chacun.")
        if n == 1:
            return "Qui est-ce ?"
        return f"Ces {number(n)} visages semblent être la même personne. Qui est-ce ?"

    @Property(str, notify=changed)
    def hint(self) -> str:
        group = self._group()
        if group is None:
            return ""
        if group.alone:
            return ("Vous en reconnaissez un ? Cliquez dessus pour le nommer. "
                    "Les autres : « Non identifiés », on ne vous les montrera plus.")
        if len(group.faces) > 1:
            return "Un visage qui n'est pas cette personne ? Cliquez dessus : il est mis de côté."
        return ""

    @Property(bool, notify=changed)
    def alone(self) -> bool:
        """The faces seen once, together: no name to give them all."""
        group = self._group()
        return group is not None and group.alone

    @Property(str, notify=changed)
    def unidentifyText(self) -> str:
        group = self._group()
        return "Non identifiés" if group is not None and len(group.faces) > 1 else "Non identifié"

    @Property(str, notify=changed)
    def suggestion(self) -> str:
        group = self._group()
        return group.suggestion.name if group is not None and group.suggestion else ""

    @Property("QVariantList", notify=changed)
    def faces(self):
        group = self._group()
        if group is None:
            return []
        keys = self.page.keys
        return [{"src": f"image://face/{keys(f.path)}/" + ",".join(f"{v:.4f}" for v in f.face.region),
                 "tip": f.path.name} for f in group.faces]

    # -- the name: typed, filtering the people already named --------------------------

    @Slot(str)
    def typed(self, text: str) -> None:
        self._typed = text
        self.peopleChanged.emit()

    def _matching(self) -> list:
        """The people named whose name has every word typed (accents and
        case aside), the one the faces look like first, then the most tagged."""
        from photospaces.core.folding import fold
        people, group = self.page.library.people, self._group()
        words = fold(self._typed).split()
        found = [p for p in people if all(w in fold(p.name) for w in words)]
        proposed = group.suggestion.id if group is not None and group.suggestion else None
        return sorted(found, key=lambda p: (p.id != proposed, -len(people.tags(p.id)), p.name.casefold()))

    @Property("QVariantList", notify=peopleChanged)
    def people(self):
        """The names already given that match what is typed: a click names."""
        return [p.name for p in self._matching()[:PEOPLE_SHOWN]]

    @Property(str, notify=peopleChanged)
    def morePeople(self) -> str:
        n = len(self._matching()) - PEOPLE_SHOWN
        return f"et {plural(n, 'autre')} : tapez le début du nom" if n > 0 else ""

    @Property(str, notify=peopleChanged)
    def nameButton(self) -> str:
        """« Nommer » a person already named; else it says a new one is made."""
        typed = self._typed.strip()
        if typed and self.page.library.people.find(typed) is None:
            return f"Nouvelle personne « {typed} »"
        return "Nommer"

    @Slot()
    def accept(self) -> None:
        """Entrée: the one person that matches what is typed, if there is just
        one; else the name typed (a new person if nobody has it)."""
        typed = self._typed.strip()
        if not typed:
            return
        matching = self._matching()
        exact = self.page.library.people.find(typed)
        self.name(exact.name if exact else matching[0].name if len(matching) == 1 else typed)

    @Property(bool, notify=changed)
    def canGoBack(self) -> bool:
        return self._index > 0
