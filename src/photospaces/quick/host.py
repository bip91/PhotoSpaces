"""The program's verbs for core.actions (``Host``), as the QML page does them."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

from photospaces.core.library import STARS
from photospaces.core.located import LOCATABLE
from photospaces.core.targets import Target

from photospaces.quick.text import number, plural, short_date


class PageHost:
    def __init__(self, page) -> None:
        self.page = page
        self.controller = page.controller

    def set_stars(self, paths: Sequence[Path], stars: int) -> None:
        self.controller.set_stars(list(paths), stars)

    def more_stars(self, paths: Sequence[Path]) -> None:
        """One more star than the first photo has; after three, none."""
        if paths:
            library = self.controller.library
            self.controller.set_stars(list(paths), (library.stars(paths[0]) + 1) % (STARS + 1))

    def add_to_album(self, album_id: str, paths: Sequence[Path]) -> None:
        self.controller.add_to_album(album_id, list(paths))

    def create_album(self, name: str, paths: Sequence[Path]) -> tuple[str, str]:
        album = self.controller.create_album(name, list(paths))
        return album.id, album.name

    def remove_from_album(self, album_id: str, paths: Sequence[Path]) -> None:
        self.controller.remove_from_album(album_id, list(paths))

    def check_all(self) -> None:
        self.controller.check_all((e.key for e in self.page.grid.members), self.page.selection)

    def invert(self) -> None:
        self.controller.invert((e.key for e in self.page.grid.members), self.page.selection)

    def clear_checks(self) -> None:
        self.controller.clear_selection(self.page.selection)

    def trash(self, paths: Sequence[Path]) -> None:
        if not paths:
            return
        result = self.controller.trash(list(paths))
        if result.failed:
            lines = "\n".join(f"{p.name} : {why}" for p, why in result.failed[:10])
            self.page.questions.tell("Corbeille", f"{plural(len(result.failed), 'fichier')} n'ont "
                                     "pas pu être mis à la corbeille :", lines)

    def restore(self, paths: Sequence[Path] | None) -> None:
        """Put back the given trash items (their stored paths), or all of them."""
        entries = [entry for entry, element in self.page.library.trashed()
                   if paths is None or element.path in paths]
        if entries:
            self.controller.restore(entries)

    def empty_trash(self) -> None:
        self.controller.empty_trash()

    def show_large(self, target: Target) -> None:
        if target.whole_view:  # The page's display « En grand ».
            self.page.show_as("large")
        elif target.one:
            self.page.open_large(target.paths[0])
        elif target.paths:
            self.page.viewer.open(list(target.paths), None, target.title)

    def retouch(self, target: Target) -> None:
        self.page.retouch.on_photos(list(target.paths), target.title, target.one)

    def person_on(self, paths: Sequence[Path], person: str, new: bool = False) -> None:
        """Someone on these photos, without saying where: a face named later places her."""
        from photospaces.core.people import Tag
        name = person if new else getattr(self.page.library.people.get(person), "name", "")
        if paths and name.strip():
            self.controller.name_faces(name, [Tag(i) for i in self.page.library.ids_of(paths)])

    def choose_thing(self, paths: Sequence[Path]) -> None:
        self.page.sheet.choose_thing(list(paths))

    def write_sidecars_now(self) -> None:
        """« Écrire les retouches à côté des photos »: what waits, whatever the disk's pace."""
        written = self.page.beside.write(("now", "batch", "manual"))
        self.page.questions.tell("Retouches écrites", f"{plural(written, 'fichier XMP', 'fichiers XMP')} écrit"
                                 f"{'s' if written > 1 else ''} à côté des photos.")

    def save_versions(self, paths: Sequence[Path]) -> None:
        self.page.versions.save(list(paths))

    def output(self, output: str, target: Target) -> None:
        self.page.outputs.start(output, list(target.paths), target.title, target.collection_id)

    def present(self, presentation: str, target: Target) -> None:
        if presentation == "slideshow" and target.one and self.page.viewer.shown:
            self.page.viewer.slideshow()  # Seen large: the same photos, from this one.
            return
        self.page.presenters[presentation].open(list(target.paths), None, target.title,
                                                target.collection_id)

    def open_externally(self, path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def show_folder(self, path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

    def show_map(self, target: Target) -> None:
        if target.whole_view:  # The page's display « Carte ».
            self.page.show_as("map")
        else:
            self.page.map.open(target.paths, target.title)

    def check_days(self, paths: Sequence[Path]) -> None:
        days = {e.day for e in map(self.page.library.get, paths) if e is not None}
        self.controller.check_all((e.path for e in self.page.grid.members if e.day in days),
                                  self.page.selection)

    def show_info(self, path: Path) -> None:
        element = self.page.library.get(path)
        if element is None:
            return
        size = element.size / 1_000_000
        size_text = f"{size:.1f} Mo".replace(".", ",") if size >= 0.1 else \
            f"{number(element.size // 1000)} ko"
        when = element.date
        source = "date de prise de vue" if element.taken_at else "date du fichier"
        self.page.questions.tell("Informations", element.name,
                                 f"{short_date(when.date())} à {when:%H:%M} ({source})\n"
                                 f"Taille : {size_text}\nDossier : {element.folder}")

    def show_checked(self) -> None:
        self.page.showChecked()

    def save_search(self) -> None:
        self.page.search.save()

    def find_faces(self) -> None:
        self.page.setTab("tags")
        self.page.set_tag_kind("people")
        self.page.recognisers["faces"].start()

    # The faces checked (the tab « Étiquettes »): ``keys`` are their keys (core/naming.FaceKey).

    def _faces(self, keys):
        library = self.page.library
        return library.faces.of_keys(library, keys)

    def name_faces(self, keys: Sequence, person: str, new: bool = False) -> None:
        """These faces are ``person`` (an identity; ``new``: a name)."""
        from photospaces.core.naming import tags
        faces = self._faces(keys)
        name = person if new else getattr(self.page.library.people.get(person), "name", "")
        if not faces or not name.strip():
            return
        with self.page.grid.acting_on(keys):
            self.controller.name_faces(name, tags(faces, None if new else person))
        self.page.selection.uncheck(keys)  # Gone from the view: no check left behind.
        self.controller.selection_changed.emit()

    def not_person(self, keys: Sequence, person_id: str) -> None:
        from photospaces.core.naming import tags
        faces = self._faces(keys)
        if faces:
            with self.page.grid.acting_on(keys):
                self.controller.not_person(person_id, tags(faces))
            self.page.selection.uncheck(keys)
            self.controller.selection_changed.emit()

    def unidentify(self, keys: Sequence) -> None:
        from photospaces.core.naming import tags
        faces = self._faces(keys)
        if faces:
            with self.page.grid.acting_on(keys):
                self.controller.leave_unidentified(tags(faces))
            self.page.selection.uncheck(keys)
            self.controller.selection_changed.emit()

    # The photos checked, things (tab « Étiquettes », « Objets »): ``key`` a thing's key, or
    # "" for what each photo is proposed as (« À confirmer »).

    def _things(self, paths: Sequence, key: str) -> dict[str, list]:
        source = self.page.view.source
        found: dict[str, list] = {}
        for path in paths:
            element = self.page.library.get(path)
            thing = key or (source.proposed_of(element) if element is not None else None)
            if thing:
                found.setdefault(thing, []).append(path)
        return found

    def confirm_thing(self, paths: Sequence, key: str) -> None:
        recogniser = self.page.recognising.recogniser
        with self.page.grid.acting_on(paths):
            for thing, chosen in self._things(paths, key).items():  # « C'est bien cela »: as proposed.
                self.controller.confirm_thing(thing, recogniser.thing(thing).name, chosen,
                                              recogniser.provenance if not key else None)
        self.page.selection.uncheck(paths)
        self.controller.selection_changed.emit()

    def refuse_thing(self, paths: Sequence, key: str) -> None:
        recogniser = self.page.recognising.recogniser
        with self.page.grid.acting_on(paths):
            for thing, chosen in self._things(paths, key).items():
                self.controller.refuse_thing(thing, recogniser.thing(thing).name, chosen)
        self.page.selection.uncheck(paths)
        self.controller.selection_changed.emit()

    # -- places (core/places) -------------------------------------------------------------

    def locate(self, paths: Sequence, place: str, new: bool = False) -> None:
        """At a place known (its identity), or at a new one (``new``: its name), made in
        the place shown if the view shows one (« Abbaye » in « Mont-Saint-Michel »);
        at the top, asked first whether to look it up online (to rank it) or keep it as is."""
        if not paths:
            return
        if new and self.page.online.services.for_data("place-name") is not None \
                and self.page.view.source.place is None:
            # A name typed: a town to put in its place in the base, or a place of one's own?
            name = place.strip()
            service = self.page.online.services.for_data("place-name")

            def chosen(i: int) -> None:
                if i == 0:
                    self.page.online.locate(paths, name)
                else:
                    self.controller.do(LOCATABLE.locate_new, paths, name)
                    self._gone(paths)
            self.page.questions.choose(
                "Nouveau lieu", f"« {name} » : comment le ranger ?",
                [f"Le chercher en ligne ({service.name}), pour le ranger dans son pays, sa région, "
                 "son département",
                 "Le garder tel quel : un lieu à moi (« chez Mamie »), sans le chercher"], "Continuer", chosen)
            return
        if new:
            shown = self.page.view.source.place
            self.controller.do(LOCATABLE.locate_new, paths, place, shown)
        else:
            self.controller.do(LOCATABLE.locate, paths, place)
        self._gone(paths)

    def locate_online(self, paths: Sequence, text: str) -> None:
        """« Chercher le lieu en ligne… »: warned first, then the places found to choose from."""
        if paths:
            self.page.online.locate(paths, text)

    def add_to_event(self, paths: Sequence, event: str, new: bool = False) -> None:
        """In an event known (its identity), or a new one (``new``: its name): in the event
        or category shown, if the view shows one; else asked under which category, the one
        its name says first (« Anniversaire de Lucie »: « Anniversaire »)."""
        if not paths:
            return
        events = self.page.library.events
        if not new:
            self.controller.add_to_event(paths, event)
            self._gone(paths)
            return
        name, shown = event.strip(), self.page.view.source.event
        if shown is not None:
            self.controller.new_event(paths, name, None, shown)
            self._gone(paths)
            return
        kinds = events.vocabulary
        guessed = kinds.guess(name)
        keys = ([guessed] if guessed else []) + [k.key for k in kinds.roots() if k.key != guessed]
        texts = [" › ".join(k.name for k in kinds.lineage(key)) for key in keys] + ["Sans catégorie"]

        def chosen(i: int) -> None:
            self.controller.new_event(paths, name, keys[i] if i < len(keys) else None)
            self._gone(paths)
        self.page.questions.choose("Nouvel événement", f"« {name} » : de quelle sorte ?", texts, "Créer", chosen)

    def confirm_events(self, paths: Sequence) -> None:
        if paths:
            self.controller.confirm_events(paths)
            self._gone(paths)

    def refuse_events(self, paths: Sequence) -> None:
        if paths:
            self.controller.refuse_events(paths)
            self._gone(paths)

    def remove_from_event(self, paths: Sequence, event_id: str) -> None:
        if paths and event_id:
            self.controller.remove_from_event(paths, event_id)
            self._gone(paths)

    def unlocate(self, paths: Sequence) -> None:
        if paths:
            self.controller.do(LOCATABLE.deny, paths)
            self._gone(paths)

    def locate_proposed(self, paths: Sequence) -> None:
        if paths:
            self.controller.do(LOCATABLE.confirm, paths)
            self._gone(paths)

    def _gone(self, paths: Sequence) -> None:
        """Photos that left the view (« À localiser », « Peut-être »): no check left behind."""
        shown = {e.path for e in self.page.grid.members}
        gone = [p for p in paths if p not in shown]
        if gone:
            self.page.selection.uncheck(gone)
            self.controller.selection_changed.emit()

    # -- cameras (core/records): their keys are CameraKey(model) --------------------------

    def set_camera_owner(self, keys: Sequence, person: str, new: bool = False) -> None:
        """Whose these cameras are: a person's identity, a new name (``new``), or « » (not identified)."""
        models = [k.model for k in keys]
        if models:
            self.controller.set_camera_owner(models, None if new else (person or None),
                                             person if new else "")

    def set_camera_clock(self, keys: Sequence, text: str) -> None:
        from photospaces.core.cameras import read_offset
        seconds = read_offset(text)
        if seconds is None:
            self.page.questions.tell("Corriger l'horloge", f"« {text} » ne dit pas un décalage.",
                                     "Écrivez par exemple « +1 h », « −30 min » ou « 0 » (à l'heure).")
            return
        self.controller.set_camera_clock([k.model for k in keys], seconds)

    def rename_camera(self, keys: Sequence, name: str) -> None:
        if keys:
            self.controller.rename_camera(keys[0].model, name)

    def show_camera_photos(self, keys: Sequence) -> None:
        """« Voir ses photos »: the tab « Photos », found by « Appareil : … »."""
        from photospaces.core.search import ChoiceCriterion, Query
        from photospaces.core.views import AllSource, View
        if not keys:
            return
        self.page.setTab("photos")
        query = Query()
        for key in keys:
            query = query.add(ChoiceCriterion(key.model, "Captured.camera", "Appareil"))
        self.page.query = query
        self.page.set_view(View(AllSource()))

    def show_face_photo(self, key) -> None:
        self.page.open_large(key.path)

    def choose_folder(self) -> None:
        self.page.folders.ask()

    def change_font_size(self, step: int) -> None:
        self.page.display.changeFontSize(step)

    def undo(self) -> None:
        self.controller.undo_stack.undo()
