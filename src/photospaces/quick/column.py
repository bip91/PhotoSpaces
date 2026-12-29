"""The column of views: its lines (core/containers.column), the branches
opened or closed, choosing a view, and the verbs of the chosen entry
(remove a folder from the list, rename or delete a collection)."""

from __future__ import annotations

from datetime import date

from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core import AllSource, View
from photospaces.core.actions import Invocation
from photospaces.core.containers import column
from photospaces.core.sidecar import POLICIES
from photospaces.core.viewers import VIEWERS
from photospaces.quick.text import number, plural


def _line(kind: str, label: str = "", **values) -> dict:
    line = {"kind": kind, "key": "", "label": label, "depth": 0, "count": "", "icon": "",
            "tooltip": "", "emphasis": False, "children": False, "open": False, "hint": "", "menu": False,
            "menuTip": "", "note": "", "add": ""}
    line.update(values)
    line.setdefault("line", line["key"])  # Which line: a category under two parents is two lines.
    return line


class Column(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._expanded: set[str] = set()
        self._collapsed: set[str] = set()
        self._lines: list[dict] = []
        self._end: list[dict] = []
        self.entries: dict = {}

    def rebuild(self) -> None:
        lines, end, entries = [], [], {}

        def add(target, entry, depth, above=""):
            line = entry.key if entry.key not in entries else f"{above}>{entry.key}"
            entries[line] = entry
            entries.setdefault(entry.key, entry)
            open_ = bool(entry.children) and (
                line in self._expanded
                or (entry.expanded and line not in self._collapsed))
            target.append(_line(
                "entry", entry.label, key=entry.key, line=line, depth=depth,
                count=number(entry.count) if entry.count is not None else "",
                icon=entry.icon or "", tooltip=entry.tooltip, emphasis=entry.emphasis,
                children=bool(entry.children), open=open_, menu=entry.menu, note=entry.note,
                menuTip=self._menu_tip(entry) if entry.menu else ""))
            if open_:
                for child in entry.children:
                    add(target, child, depth + 1, line)

        page = self.page
        if page.tab != "tags":
            sections = column(page.library)
        else:  # Each kind its own column (core/tags.TagKind.column).
            work = page.recognising
            sections = page.kind.column(page.library, work.recogniser if work is not None else None)
        for section, section_entries in sections:
            target = end if section.key == "end" else lines
            if section.label and (section_entries or section.empty_hint):
                target.append(_line("section", section.label, add=section.add, tooltip=section.add_tip))
                if not section_entries and section.empty_hint:
                    hint = section.empty_hint.replace("« ", "« ").replace(" »", " »")
                    target.append(_line("hint", hint, tooltip=section.hint_tooltip))
            for entry in section_entries:
                add(target, entry, 0)
        work = page.recognising if page.tab == "tags" else None
        if work is not None and work.offered:  # Not a container: a verb (quick/recognising.py).
            end.append(_line("entry", f"{work.recogniser.what}…" if work.running
                             else f"{work.recogniser.verb}…", key="recognise", icon="faces",
                             tooltip="Regarder les photos qui ne l'ont pas encore été"))
        self._lines, self._end, self.entries = lines, end, entries
        self.changed.emit()

    def chosen_changed(self) -> None:
        """Another view: only which line is chosen changes, not the counts
        (rebuilding read the trash and every collection: perf review)."""
        if self.entries:
            self.changed.emit()
        else:
            self.rebuild()

    @Property("QVariantList", notify=changed)
    def lines(self):
        return self._lines

    @Property("QVariantList", notify=changed)
    def end(self):
        return self._end

    @Property(str, notify=changed)
    def currentKey(self) -> str:
        return self.page.view.source.key

    def chosen(self):
        return self.entries.get(self.page.view.source.key)

    @Property(bool, notify=changed)
    def folderChosen(self) -> bool:
        entry = self.chosen()
        return entry is not None and "close" in entry.verbs

    @Property(bool, notify=changed)
    def collectionChosen(self) -> bool:
        """An entry one can rename (a collection, a person): its verbs under the list."""
        entry = self.chosen()
        return entry is not None and "rename" in entry.verbs

    @Property(bool, notify=changed)
    def canDelete(self) -> bool:
        entry = self.chosen()
        return entry is not None and "delete" in entry.verbs

    # -- a line's own « … » menu (a place's: core/places.PlaceStore.row_verbs) ------------------

    def _menu_tip(self, entry) -> str:
        """What its « … » holds, said on hover: the verbs of what the line stands for."""
        if "close" in entry.verbs:  # An opened folder.
            return "Relire le dossier, écrire les retouches à côté des photos, retirer de la liste…"
        subject, kind = entry.source.subject, self.page.kind
        if subject is None or kind is None:
            return ""
        texts = [text.rstrip("…") for _key, text, _possible in kind.row_verbs(subject)]
        said = ", ".join([texts[0]] + [t[0].lower() + t[1:] for t in texts[1:]]) if texts else ""
        return said + "…" if said else ""

    @Slot(str, result="QVariantList")
    def lineMenu(self, line: str):
        """« … » or a right click on a line: the verbs of what it stands for."""
        page = self.page
        page.menus.start()
        entry = self.entries.get(line)
        if entry is not None and "close" in entry.verbs:
            return self._folder_menu(entry.source.folder)
        subject = entry.source.subject if entry is not None else None
        kind = page.kind
        if subject is None or kind is None:
            return []
        deeds = {"wikipedia": lambda: page.online.wikipedia(subject),
                 "map": lambda: page.online.map(subject),
                 "rank": lambda: page.online.rank(subject),
                 "rename": lambda: self._rename(kind, subject),
                 "dates": lambda: self._event_dates(subject),
                 "person": lambda: self._event_person(subject),
                 "born": lambda: self._born(subject),
                 "delete": lambda: self._delete_person(subject)}
        return [page.menus.item(text, deeds[key], possible)
                for key, text, possible in kind.row_verbs(subject)]

    def _delete_person(self, person_id: str) -> None:
        """« Supprimer… »: at once when she is on no photo (a mistake), asked first otherwise."""
        page, people = self.page, self.page.library.people
        person = people.get(person_id)
        if person is None:
            return
        photos = len(set(people.tagged(person_id)))
        if not photos:
            page.controller.delete_person(person_id)
            return
        page.questions.confirm(
            "Supprimer", f"Supprimer le nom « {person.name} », dit sur {plural(photos, 'photo')} ?",
            "Aucune photo n'est touchée. Ses visages reviennent dans « À nommer ».",
            "Supprimer", "Garder", lambda: page.controller.delete_person(person_id))

    def _event_dates(self, event_id: str) -> None:
        """« Dates… »: its day, or from one day to another; empty, read from its photos again."""
        from photospaces.core.events import parse_period, say_day
        page, events = self.page, self.page.library.events
        event = events.get(event_id)
        if event is None:
            return
        said = ""
        if event.start:
            start, end = (date.fromisoformat(d) for d in (event.start, event.end or event.start))
            said = say_day(start) if start == end else f"{say_day(start)} – {say_day(end)}"

        def chosen(text: str) -> None:
            if not text.strip():
                page.controller.set_event_dates(event_id, None, None)
                return
            period = parse_period(text)
            if period is None:
                page.questions.tell("Dates", f"« {text} » n'est pas une date comprise.",
                                    "Par exemple : 14/07/2024, ou 14/07/2024 – 20/07/2024.")
            else:
                page.controller.set_event_dates(event_id, *period)
        page.questions.question("name", "Dates de l'événement",
                                f"« {event.name} » : le jour (14/07/2024), ou du premier au dernier jour "
                                "(14/07/2024 – 20/07/2024).\nVide : d'après ses photos.", "", "Enregistrer",
                                "Ne rien faire", said, lambda ok, text: chosen(text) if ok else None)

    def _event_person(self, event_id: str) -> None:
        """« Ajouter une personne… »: who, then as what."""
        from photospaces.core.events import ROLES
        page = self.page
        people = sorted(page.library.people, key=lambda p: p.name.casefold())
        if not people:
            page.questions.tell("Ajouter une personne", "Personne n'est encore nommé.",
                                "Nommez d'abord des visages, dans « Étiquettes », « Personnes ».")
            return
        roles = list(ROLES)

        def person_chosen(i: int) -> None:
            page.questions.choose("Ajouter une personne", f"{people[i].name} : à quel titre ?",
                                  [ROLES[r] for r in roles], "Ajouter",
                                  lambda j: page.controller.involve(event_id, people[i].id, roles[j]))
        page.questions.choose("Ajouter une personne", "Qui concerne cet événement ?",
                              [p.name for p in people], "Continuer", person_chosen)

    def _born(self, person_id: str) -> None:
        """« Date de naissance… »: her birth event's date."""
        from photospaces.core.events import parse_day, say_day
        page = self.page
        person = page.library.people.get(person_id)
        if person is None:
            return
        born = page.library.events.born(person_id)

        def chosen(text: str) -> None:
            day = parse_day(text)
            if day is None:
                page.questions.tell("Date de naissance", f"« {text} » n'est pas une date comprise.",
                                    "Par exemple : 14/06/1975, ou 14 juin 1975.")
            else:
                page.controller.set_born(person_id, day)
        page.questions.name("Date de naissance", f"Date de naissance de {person.name}\n"
                            "(14/06/1975, ou 14 juin 1975) :", say_day(born) if born else "", "Enregistrer", chosen)

    def _rename(self, kind, subject_id: str) -> None:
        page = self.page
        subject = kind.get(subject_id)
        if subject is not None:
            page.questions.name("Renommer", "Nouveau nom :", subject.name, "Renommer",
                                lambda name: page.controller.rename_tag(kind.key, subject_id, name))

    # -- the kind of tag (tab « Étiquettes ») ------------------------------------------

    @Property(str, notify=changed)
    def tagKind(self) -> str:
        return next(label for key, label, _ in self.page.tag_kinds if key == self.page.tag_kind)

    @Slot(result="QVariantList")
    def tagKindMenu(self):
        """The kinds of tag, a list (there may be many); those to come greyed."""
        menus = self.page.menus
        menus.start()
        return [menus.item(("✓ " if key == self.page.tag_kind else "") + label
                           + ("" if ready else "  (bientôt)"),
                           lambda key=key: self.page.set_tag_kind(key), ready)
                for key, label, ready in self.page.tag_kinds]

    @Property(bool, notify=changed)
    def personChosen(self) -> bool:
        """A person's faces: « Voir ses photos » under the list."""
        entry = self.chosen()
        return entry is not None and entry.source.person_id is not None

    @Slot()
    def showPersonPhotos(self) -> None:
        entry = self.chosen()
        if entry is not None and entry.source.person_id:
            self.page.show_person_photos(entry.source.person_id)

    @Slot(str)
    def choose(self, key: str) -> None:
        if key == "recognise":
            if self.page.recognising is not None:
                self.page.recognising.start()
            return
        entry = self.entries.get(key)
        if entry is None:
            return
        line = next((l for l in self._lines if l["line"] == key), None)
        if self._one_gesture and line is not None and line["children"]:
            # The tree of categories (docs/05, A16): a click shows the photos and
            # opens the branch; a click on the line shown, open, closes it.
            if line["open"] and entry.key == self.page.view.source.key:
                self._expanded.discard(key)
            else:
                self._expanded.add(key)
            if entry.key != self.page.view.source.key:
                self.page.set_view(View(entry.source))
            self.rebuild()
            return
        self.page.set_view(View(entry.source))

    @property
    def _one_gesture(self) -> bool:
        return self.page.tab == "tags" and self.page.kind.opens_by_click

    @Slot(str)
    def toggleOpen(self, key: str) -> None:
        line = next((l for l in self._lines if l["line"] == key), None)
        if line is None:
            return
        if line["open"]:
            self._expanded.discard(key)
            self._collapsed.add(key)
        else:
            self._collapsed.discard(key)
            self._expanded.add(key)
        self.rebuild()

    @Slot()
    def closeChosenFolder(self) -> None:
        entry = self.chosen()
        if entry is not None and "close" in entry.verbs:
            self._close(entry.source.folder)

    def _folder_menu(self, folder: Path) -> list[dict]:
        """An opened folder's « … » (and right click): read it again; when the
        retouches are written beside the photos of its disk (an XMP file each,
        which other programs read); out of the list."""
        page, menus = self.page, self.page.menus
        library = page.library
        root = library.root_of(folder)
        if root is None:
            return []
        disk = library.engine.get(library.volume_of(root)).attributes.get("name", "") or root.name
        writer = page.beside.writer
        allowed = writer is not None and writer.allowed(root / "x")
        items = [menus.item("Relire le dossier", lambda: page.controller.reindex(root),
                            root not in library.unplugged),
                 menus.heading(f"Retouches à côté des photos · « {disk} »")]
        if not allowed:
            items.append(menus.heading("Pendant la phase d'essai, seulement dans le dossier d'essai"))
        now = library.writing_of_root(root)
        items += [menus.item(text, (lambda key=key: page.controller.set_writing(root, key)) if allowed else None,
                             icon="check" if key == now else "", indent=key != now)
                  for key, text in POLICIES.items()]
        waiting = page.beside.waiting()
        if waiting:
            items.append(menus.item(f"Écrire maintenant ({waiting})",
                                    lambda: page.actions.run(Invocation("write_sidecars"))))
        items.append(menus.item("Retirer de la liste…", lambda: self._close(root)))
        return items

    def _close(self, root: Path) -> None:
        page = self.page

        def close() -> None:
            page.controller.close_folder(root)
            page.folders.save()
            page.set_view(View(AllSource()))
        page.questions.confirm("Retirer le dossier", f"Retirer « {root.name} » de la liste ?",
                               "Le dossier et ses photos restent sur le disque, intacts. "
                               "Vous pourrez l'ouvrir de nouveau plus tard.", "Retirer", "Garder",
                               close)

    @Slot(str)
    def sectionAdd(self, verb: str) -> None:
        """A section's « + »: « Ajouter un dossier… »."""
        if verb == "open_folder":
            self.page.folders.ask()

    def _chosen_collection(self):
        entry = self.chosen()
        if entry is not None and "rename" in entry.verbs and entry.source.collection_id:
            return self.page.library.collections.get(entry.source.collection_id)
        return None

    @Property("QVariantList", notify=changed)
    def views(self):
        """The views kept of the collection chosen (« Diaporama », « Livre »):
        a button each under the list, which shows it as it was kept."""
        collection = self._chosen_collection()
        if collection is None:
            return []
        return [{"key": k, "label": VIEWERS[k].label} for k in VIEWERS
                if k in collection.views and k in self.page.presenters]

    @Slot(str)
    def showChosen(self, presentation: str) -> None:
        """The collection itself, whatever is checked: as its view was kept."""
        if self._chosen_collection() is not None:
            self.page.present_view(presentation)

    @Slot()
    def renameChosen(self) -> None:
        collection, page = self._chosen_collection(), self.page
        entry = self.chosen()
        if collection is None and entry is not None and entry.source.person_id:
            person = page.library.people.get(entry.source.person_id)
            page.questions.name("Renommer", "Nouveau nom de la personne :", person.name, "Renommer",
                                lambda name: page.controller.rename_person(person.id, name)
                                if name.strip() and name != person.name else None)
            return
        if collection is None:
            return
        kind = "l'album" if collection.is_album else "la règle"
        page.questions.name("Renommer", f"Nouveau nom de {kind} :", collection.name, "Renommer",
                            lambda name: page.controller.rename_collection(collection.id, name)
                            if name != collection.name else None)

    @Slot()
    def deleteChosen(self) -> None:
        collection, page = self._chosen_collection(), self.page
        if collection is None:
            return
        kind = "l'album" if collection.is_album else "la règle"
        page.questions.confirm(
            "Supprimer", f"Supprimer {kind} « {collection.name} » ?",
            "Ses photos restent en place, intactes. « Annuler » en haut le remet si besoin.",
            "Supprimer", "Garder", lambda: page.controller.delete_collection(collection.id))
