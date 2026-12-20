"""« Fiche » (docs/05, « Accès aux vues », docs/maquette/VueEnGrand.html): a
panel on the right (key I) that says and writes the facts of the current
photo, and of it alone: when, where, events, people, things, its stars, its
albums, its file. Each fact is written here (a chip and its cross, « Ajouter… »),
a proposal settled (« C'est cela », « Pas cela »); each gesture one undo step,
on this photo only. The other checked photos are only mentioned: writing on
several is the bottom bar's (« Écrire sur les 6… » opens its menus).

The same sheet in the grid (closed at first) and in the big view (open at
first); each keeps whether it is shown. All the deciding is here, testable
without QML; QML draws the sections and passes clicks on.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from photospaces.core.actions import Invocation, Target
from photospaces.core.attributes import day_title
from photospaces.core.metadata import read_info
from photospaces.ui.text import number
from photospaces.ui.viewerpanels import describe_file

# Shown at first: in the big view yes, in the grid no (decided 2026-12-20).
SHOWN_AT_FIRST = {"grid": False, "large": True}


class Sheet(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self.settings = page.settings
        self._infos: dict[Path, object] = {}
        self._file_open = False
        self._faces: list = []  # The faces shown, by their place in the section.
        # A gesture sends several signals: worked out once, said once a turn (as quick/checks).
        self._sections: list | None = None
        self._soon = QTimer(self)
        self._soon.setSingleShot(True)
        self._soon.setInterval(0)
        self._soon.timeout.connect(self.changed)

    # -- shown or not, by display -------------------------------------------------------

    def _display(self) -> str:
        return self.page.display_kind

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        kind = self._display()
        if kind not in SHOWN_AT_FIRST:
            return False  # The map: no photo of its own.
        value = self.settings.value(f"sheet/{kind}", SHOWN_AT_FIRST[kind])
        return value in (True, "true", "1", 1)

    @Slot()
    def toggle(self) -> None:
        """« Fiche » (I): shown or hidden, kept for this display."""
        kind = self._display()
        if kind in SHOWN_AT_FIRST:
            self.settings.setValue(f"sheet/{kind}", not self.shown)
            self._now()

    def refresh(self) -> None:
        """Something changed: worked out again when read, said on the next turn."""
        self._sections = None
        self._soon.start()

    def _now(self) -> None:
        self._sections = None
        self._soon.stop()
        self.changed.emit()

    # -- its photo: the current one, of the big view or of the grid ------------------------

    def element(self):
        viewer = self.page.viewer
        if viewer.shown:
            return viewer.presentation.current_element()
        found = self.page.grid.element(self.page.grid.current)
        found = getattr(found, "element", found)  # A face: its photo.
        return self.library.get(found.path) if found is not None else None

    def _target(self) -> Target | None:
        element = self.element()
        return Target((element.path,), one=True) if element is not None else None

    @Property(str, notify=changed)
    def title(self) -> str:
        element = self.element()
        return element.name if element is not None and self.shown else ""

    @Property(str, notify=changed)
    def image(self) -> str:
        element = self.element()
        return self.page.keys.address(element.path) if element is not None and self.shown else ""

    @Property(int, notify=changed)
    def others(self) -> int:
        """The other checked photos: mentioned, not written on here."""
        element = self.element()
        n = len(self.library.selection)
        return n - 1 if element is not None and element.path in self.library.selection else n

    @Property(str, notify=changed)
    def othersText(self) -> str:
        others = self.others
        if not others:
            return ""
        total = others + (1 if self.element() is not None and self.element().path in self.library.selection else 0)
        word = "autre photo cochée" if others == 1 else "autres photos cochées"
        return (f"{number(others)} {word}. Ce qui s'écrit ici ne va qu'à cette photo ; "
                f"pour écrire sur les {number(total)} : la barre du bas.")

    # -- what it says ---------------------------------------------------------------------

    @Property("QVariantList", notify=changed)
    def sections(self):
        """[{key, title, add, text, sub, chips: [{id, text}], maybe: [{id, text}],
        faces: [{image, name, unnamed}], stars, rows: [{label, value}]}]."""
        if self._sections is None:
            self._sections = self._work_out()
        return self._sections

    def _work_out(self) -> list[dict]:
        if not self.shown:
            return []
        element = self.element()
        if element is None:
            return []
        library = self.library
        found = [self._when(element), self._where(element), self._events(element), self._people(element)]
        things = self._things(element)
        if things is not None:
            found.append(things)
        found += [self._section("stars", "Note", stars=library.stars(element.path)), self._albums(element)]
        versions = self._versions(element)
        if versions is not None:
            found.append(versions)
        found.append(self._file(element))
        return found

    @staticmethod
    def _section(key: str, title: str, add: str = "", **more) -> dict:
        found = {"key": key, "title": title, "add": add, "text": "", "sub": "", "chips": [], "maybe": [],
                 "faces": [], "stars": -1, "rows": [], "open": True}
        found.update(more)
        return found

    def _when(self, element) -> dict:
        taken = element.date
        text = f"{day_title(taken.date())}, {taken.hour} h {taken.minute:02}" if taken else "Date inconnue"
        sub = ""
        camera = getattr(element, "camera", None)
        if camera:
            cameras = self.library.cameras
            known = cameras.get(camera)
            sub = known.name if known is not None else camera
            said, person = cameras.owner(camera, self.library.people)
            if person is not None:
                sub += f" · appareil de {person.name}"
        return self._section("when", "Quand", text=text, sub=sub)

    def _where(self, element) -> dict:
        places = self.library.places
        place = places.located().get(element.id)
        chips = [{"id": place, "text": places.title(place)}] if place else []
        maybe = []
        if not place:
            proposal = places.proposals(self.library).get(element.id)
            if proposal is not None:
                maybe.append({"id": "place", "text": proposal.name})
        return self._section("where", "Où", "Localiser…", chips=chips, maybe=maybe)

    def _events(self, element) -> dict:
        events = self.library.events
        chips = [{"id": e, "text": events.title(e)} for e in sorted(events.said().get(element.id, ()),
                                                                    key=events.title)]
        maybe = []
        proposal = events.proposals(self.library).get(element.id)
        if proposal is not None:
            maybe.append({"id": "event", "text": proposal.name})
        return self._section("events", "Événements", "Ajouter…", chips=chips, maybe=maybe)

    def _people(self, element) -> dict:
        """Its faces, named or to name (each its own menu: the bar's « Nommer ▾ »
        on that face alone); without faces found, the people said to be on it."""
        page, faces, self._faces = self.page, [], []
        index = getattr(self.library, "faces", None)
        members = [m for m in index.members(self.library) if m.element.id == element.id] if index else []
        shown = {"named", "unnamed"}
        for member in members:
            if member.state not in shown:
                continue  # « Non identifié »: set aside, not shown again.
            named = member.state == "named"
            self._faces.append(member)
            faces.append({"id": len(self._faces) - 1, "image": page._face_picture(member),
                          "name": member.person.name if named else "À nommer", "unnamed": not named})
        if not members:
            for person, tag in self.library.people.on(element.id):
                image = ""
                if tag.region:
                    x, y, w, h = tag.region
                    image = f"image://face/{page.keys(element.path)}/{x:.4f},{y:.4f},{w:.4f},{h:.4f}"
                faces.append({"id": -1, "person": person.id, "image": image, "name": person.name,
                              "unnamed": False})
        return self._section("people", "Personnes", faces=faces)

    @Slot(int, result="QVariantList")
    def faceMenu(self, i: int):
        """A click on a face: the bar's « Nommer ▾ », on this face alone."""
        if not 0 <= i < len(self._faces):
            return []
        member, actions, menus = self._faces[i], self.page.actions, self.page.menus
        target = Target((member.key,))
        menus.start()
        items = []

        def run(action, argument="", name=""):
            return lambda: actions.run(Invocation(action, argument, name), target)
        proposal = member.proposal
        if member.state == "unnamed" and proposal is not None:
            items += [menus.item(f"C'est {proposal.name}", run("confirm_person", proposal.subject, proposal.name)),
                      menus.item(f"Pas {proposal.name}", run("not_person", proposal.subject, proposal.name))]
        if member.state == "named":
            items.append(menus.item(f"Pas {member.person.name}",
                                    run("not_person", member.person.id, member.person.name)))
        items.append(menus.item("Nommer…", run("name_new", "", "Nommer")))  # Completes the people named.
        people = [(p, n) for p, n in actions._people()
                  if member.person is None or p != member.person.id]
        if people:
            items.append(menus.heading("C'est…"))
            items += [menus.item(n, run("name_person", p, f"Nommer : {n}"), indent=True) for p, n in people[:12]]
        if member.state == "unnamed":
            items.append(menus.item("Non identifié", run("unidentify")))
        return items

    def _things(self, element) -> dict | None:
        things = self.library.things
        confirmed, _ = things.said()
        keys = confirmed.get(element.id, set())
        if not keys and not any(key == "things" and ready for key, _, ready in self.page.tag_kinds):
            return None  # Nothing said, nothing to propose: not a fact of this library yet.
        categories = things.categories
        chips = [{"id": k, "text": categories.get(k).name if categories.get(k) is not None else k}
                 for k in sorted(keys)]
        return self._section("things", "Objets", chips=chips)

    def _albums(self, element) -> dict:
        albums = [a for a in self.library.collections.albums() if element.id in a.members]
        return self._section("albums", "Albums", "Ajouter…",
                             chips=[{"id": a.id, "text": a.name} for a in albums])

    def _versions(self, element) -> dict | None:
        """A version: the photo it was made from; an original: its versions.
        A click on one shows it (``goTo``); none to take away."""
        library = self.library
        original = library.original_of(element)
        if original is not None:
            return self._section("versions", "Version de", chips=[{"id": str(original.path), "text": original.name,
                                                                   "go": True}],
                                 sub="Une image à part, faite d'après l'original.")
        if element.derived_from:  # Says it comes from a photo not here.
            return self._section("versions", "Version de", text=Path(element.derived_from).name,
                                 sub="L'original n'est pas dans la photothèque.")
        versions = library.versions_of(element)
        if not versions:
            return None
        return self._section("versions", "Versions", chips=[{"id": str(v.path), "text": v.name, "go": True}
                                                            for v in versions])

    @Slot(str)
    def goTo(self, path: str) -> None:
        """A version or its original, shown: in the big view if it is there,
        else the grid's current photo, when the view holds it."""
        page, target = self.page, Path(path)
        viewer = page.viewer
        if viewer.shown and viewer.presentation is not None:
            elements = viewer.presentation.elements
            index = next((i for i, e in enumerate(elements) if e.path == target), -1)
            if index >= 0:
                viewer.showAt(index)
                return
        index = page.grid.index_of(target)
        if index >= 0:
            page.grid.set_current(index)

    def _file(self, element) -> dict:
        """« Propriétés du fichier »: what the file says of itself, folded at first."""
        rows = []
        if self._file_open:
            path = element.path
            if path not in self._infos:
                try:
                    self._infos[path] = read_info(path)
                except OSError:
                    self._infos[path] = None
            info = self._infos[path]
            if info is None:
                rows = [{"label": "", "value": "Ce fichier n'a pas pu être lu."}]
            else:
                for title, lines in describe_file(info):
                    rows.append({"label": "", "value": title, "heading": True})
                    rows += [{"label": label, "value": value, "heading": False} for label, value in lines]
        return self._section("file", "Propriétés du fichier", rows=rows, open=self._file_open)

    @Slot()
    def toggleFile(self) -> None:
        self._file_open = not self._file_open
        self._now()

    # -- what it writes, on this photo alone ----------------------------------------------

    @Slot(str, result="QVariantList")
    def addMenu(self, key: str):
        """« Localiser… », « Ajouter… »: the bar's menu, on this photo alone."""
        target, actions = self._target(), self.page.actions
        if target is None:
            return []
        if key == "where":
            return actions.place_menu(target)
        if key == "events":
            return actions.event_menu(target)
        if key == "albums":
            return actions.album_menu(target)
        return []

    @Slot(str, str)
    def remove(self, key: str, subject: str) -> None:
        """A chip's cross: this photo out of it (nothing destroyed)."""
        element = self.element()
        if element is None:
            return
        paths, c = [element.path], self.page.controller
        if key == "where":
            c.unlocate(paths)
        elif key == "events":
            c.remove_from_event(paths, subject)
        elif key == "people":  # Said without a face found.
            c.untag_person(subject, paths)
        elif key == "things":
            entry = self.library.things.categories.get(subject)
            c.refuse_thing(subject, entry.name if entry is not None else subject, paths)
        elif key == "albums":
            c.remove_from_album(subject, paths)

    @Slot(str, bool)
    def settle(self, kind: str, yes: bool) -> None:
        """A proposal: « C'est cela » or « Pas cela »."""
        element = self.element()
        if element is None:
            return
        paths, c = [element.path], self.page.controller
        if kind == "place":
            c.locate_proposed(paths) if yes else c.unlocate(paths)
        elif kind == "event":
            c.confirm_events(paths) if yes else c.refuse_events(paths)

    @Slot(int)
    def setStars(self, stars: int) -> None:
        """A click on a star: that many; on the one it has, none."""
        element = self.element()
        if element is None:
            return
        now = self.library.stars(element.path)
        self.page.controller.set_stars([element.path], 0 if stars == now else stars)

    @Slot(result="QVariantList")
    def writeMenu(self):
        """« Écrire sur les 6… »: the bar's menus, on the checked photos."""
        actions, menus = self.page.actions, self.page.menus
        menus.start()
        items = []
        for heading, made in (("Localiser", actions.place_menu), ("Événement", actions.event_menu),
                              ("Album", actions.album_menu)):
            items += [menus.heading(heading)] + [i for i in made(fresh=False) if not i["heading"]][:6]
        items.append(menus.heading("Noter"))
        items += [menus.item(word, lambda n=n: actions.run(Invocation("rate", str(n), word)))
                  for n, word in ((1, "★"), (2, "★★"), (3, "★★★"), (0, "Retirer la note"))]
        return items
