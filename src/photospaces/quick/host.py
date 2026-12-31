"""The program's verbs for core.actions (``Host``), as the QML page does them."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

from photospaces.core.border import Border
from photospaces.core.library import STARS
from photospaces.core.classed import THING
from photospaces.core.depicted import DEPICTIVE
from photospaces.core.shown import PICTURING
from photospaces.core.happened import DATABLE
from photospaces.core.events import ROLES
from photospaces.core.located import LOCATABLE
from photospaces.core.subjects import EVENT, MOVABLE
from photospaces.presentation.targets import Target

from photospaces.quick.text import number, plural, short_date


class PageHost:
    def __init__(self, page) -> None:
        self.page = page
        self.controller = page.controller

    def more_stars(self, paths: Sequence[Path]) -> None:
        """One more star than the first photo has; after three, none."""
        if paths:
            library = self.controller.library
            self.controller.set_stars(list(paths), (library.stars(paths[0]) + 1) % (STARS + 1))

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

    def write_sidecars_now(self) -> None:
        """« Écrire les retouches à côté des photos »: what waits, whatever the disk's pace."""
        written = self.page.beside.write(("now", "batch", "manual"))
        self.page.questions.tell("Retouches écrites", f"{plural(written, 'fichier XMP', 'fichiers XMP')} écrit"
                                 f"{'s' if written > 1 else ''} à côté des photos.")

    def save_versions(self, paths: Sequence[Path]) -> None:
        self.page.versions.save(list(paths))

    def correct(self, paths: Sequence[Path]) -> None:
        self.page.correcting.start(paths)

    def output(self, output: str, target: Target) -> None:
        self.page.outputs.start(output, list(target.paths), target.title, target.collection_id)

    def send(self, destination: str, paths: Sequence[Path], border: Border) -> None:
        self.page.sending.send(destination, paths, border)

    def send_files(self, kind: str, target: Target, where: str = "") -> None:
        self.page.sendWindow.open(kind, target.paths, target.title, where)

    def send_online(self, target: Target, account: str = "") -> None:
        if self.page.links.get(account) is not None:
            self.send_files("site", target, account)
        elif account:
            self.send_files("cloud", target, account)
        else:
            self.page.accounts.link(lambda cloud: self.send_files("cloud", target, cloud.key))

    def show_preferences(self, key: str = "") -> None:
        self.page.preferences.open(key)

    def show_first_steps(self) -> None:
        self.page.tutorial.start()

    def show_help(self, key: str = "") -> None:
        self.page.help.open(key)

    def forget_account(self, account: str) -> None:
        self.page.accounts.forget(account)

    def choose_mailer(self) -> None:
        self.page.sending.destinations["mail"].choose()

    def present(self, presentation: str, target: Target) -> None:
        if presentation == "slideshow" and target.one and self.page.viewer.shown:
            self.page.viewer.slideshow()  # Seen large: the same photos, from this one.
            return
        self.page.presenters[presentation].open(list(target.paths), None, target.title,
                                                target.collection_id)

    def open_externally(self, path: Path) -> None:
        self.page.fetching.then([path], lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))))

    def show_folder(self, path: Path) -> None:
        element = self.page.library.get(path)
        there = self.page.library.accesses[element.root].web_address(path) if element is not None else ""
        QDesktopServices.openUrl(QUrl(there) if there else QUrl.fromLocalFile(str(path.parent)))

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

    def look_at(self, recogniser: str, paths: Sequence[Path]) -> None:
        found = [e for e in map(self.page.library.get, paths) if e is not None]
        self.page.fetching.then([e.path for e in found], lambda: self.page.recognisers[recogniser].look_at(found))

    def recognise(self, recogniser: str) -> None:
        work = self.page.recognisers[recogniser]
        self.page.setTab("tags")  # Where what it finds is shown.
        self.page.set_tag_kind(work.recogniser.proposes_to)
        work.start()

    def _faces(self, keys):
        library = self.page.library
        return library.faces.of_keys(library, keys)

    def _say_of_faces(self, keys: Sequence, verb, *args, person: str | None = None) -> None:
        """``person``: whom it says, what proposed her is kept."""
        from photospaces.core.naming import tags
        faces = self._faces(keys)
        if faces:
            with self.page.grid.acting_on(keys):
                self.controller.do_on(verb, tags(faces, person), *args)
            self.page.selection.uncheck(keys)  # Gone from the view: no check left behind.
            self.controller.selection_changed.emit()

    def name_faces(self, keys: Sequence, person: str, new: bool = False) -> None:
        """These faces are ``person`` (an identity; ``new``: a name)."""
        if new and person.strip():
            self._say_of_faces(keys, DEPICTIVE.identify_new, person)
        elif not new:
            self._say_of_faces(keys, DEPICTIVE.identify, person, person=person)

    def not_person(self, keys: Sequence, person_id: str) -> None:
        self._say_of_faces(keys, DEPICTIVE.not_her, person_id)

    def unidentify(self, keys: Sequence) -> None:
        self._say_of_faces(keys, DEPICTIVE.leave_unidentified)

    # The photos checked, things (tab « Étiquettes », « Objets »): ``key`` a category's, or
    # "" for the one each photo is shown under.

    def _say_of_things(self, paths: Sequence, verb, said) -> None:
        """``said``: a category for all, or each photo's own (one with none: nothing said of it)."""
        ids = list(said) if isinstance(said, dict) else self.page.library.ids_of(paths)
        with self.page.grid.acting_on(paths):
            self.controller.do_on(verb, ids, said)
        self._settled(paths)

    def _settled(self, paths: Sequence) -> None:
        if self.page.tab == "tags":  # Settled there: no check left behind.
            self.page.selection.uncheck(paths)
            self.controller.selection_changed.emit()

    def _shown_under(self, paths: Sequence) -> dict[str, str]:
        """The category each photo is shown under, said or proposed."""
        source, elements = self.page.view.source, filter(None, map(self.page.library.get, paths))
        return {e.id: key for e in elements if (key := source.proposed_of(e))}

    def confirm_thing(self, paths: Sequence, key: str) -> None:
        if key:
            self._say_of_things(paths, PICTURING.show, key)
        else:  # « C'est bien cela »: as proposed.
            self._say_of_things(paths, PICTURING.confirm, self._shown_under(paths))

    def say_new_thing(self, paths: Sequence, name: str) -> None:
        """A category of the person's own, in the one shown if the view shows one."""
        ids = self.page.library.ids_of(paths)
        with self.page.grid.acting_on(paths):
            self.controller.do_on(PICTURING.show_new, ids, name, self.page.view.source.thing or "")
        self._settled(paths)

    def add_category(self, parent: str, name: str) -> None:
        """Under ``parent``, whose branch opens: it is seen there."""
        if made := self.do_on(THING.add, [parent], name.strip()):
            self.page.column.reveal(made)

    def move(self, subject: str, parent: str) -> None:
        """A place, an event, a category, elsewhere in its tree: seen there."""
        if moved := self.do_on(MOVABLE.move, [subject], parent):
            things = self.page.library.things
            self.page.column.reveal(things.get(moved).key if things.get(moved) is not None else moved)

    def show_photos_of_thing(self, category: str) -> None:
        self.page.show_thing_photos(category)

    def refuse_thing(self, paths: Sequence, key: str) -> None:
        named = dict.fromkeys(self.page.library.ids_of(paths), key) if key else self._shown_under(paths)
        self._say_of_things(paths, PICTURING.deny, named)

    # -- places (core/places) -------------------------------------------------------------

    def locate_new(self, paths: Sequence, name: str) -> None:
        """At a new place, by its name, made in the place shown if the view shows one
        (« Abbaye » in « Mont-Saint-Michel »); at the top, asked first whether to look
        it up online (to rank it) or keep it as is."""
        name = name.strip()
        if not paths or not name:
            return
        if self.page.online.services.for_data("place-name") is not None \
                and self.page.view.source.place is None:
            # A name typed: a town to put in its place in the base, or a place of one's own?
            service = self.page.online.services.for_data("place-name")

            def chosen(i: int) -> None:
                if i == 0:
                    self.page.online.locate(paths, name)
                else:
                    self.do(LOCATABLE.locate_new, paths, name)
            self.page.questions.choose(
                "Nouveau lieu", f"« {name} » : comment le ranger ?",
                [f"Le chercher en ligne ({service.name}), pour le ranger dans son pays, sa région, "
                 "son département",
                 "Le garder tel quel : un lieu à moi (« chez Mamie »), sans le chercher"], "Continuer", chosen)
            return
        self.do(LOCATABLE.locate_new, paths, name, self.page.view.source.place)

    def locate_online(self, paths: Sequence, text: str) -> None:
        """« Chercher le lieu en ligne… »: warned first, then the places found to choose from."""
        if paths:
            self.page.online.locate(paths, text)

    def put_in_new_event(self, paths: Sequence, name: str) -> None:
        """In a new event, by its name: in the event or category shown, if the view
        shows one; else asked under which category, the one
        its name says first (« Anniversaire de Lucie »: « Anniversaire »)."""
        if not paths:
            return
        events = self.page.library.events
        name, shown = name.strip(), self.page.view.source.event
        if shown is not None:
            self.do(DATABLE.put_in_new, paths, name, None, shown)
            return
        kinds = events.vocabulary
        guessed = kinds.guess(name)
        keys = ([guessed] if guessed else []) + [k.key for k in kinds.roots() if k.key != guessed]
        texts = [" › ".join(k.name for k in kinds.lineage(key)) for key in keys] + ["Sans catégorie"]

        def chosen(i: int) -> None:
            self.do(DATABLE.put_in_new, paths, name, keys[i] if i < len(keys) else None)
        self.page.questions.choose("Nouvel événement", f"« {name} » : de quelle sorte ?", texts, "Créer", chosen)

    def do(self, verb, paths: Sequence, *args) -> str:
        """A gesture of the core (a verb of a trait) on these photos: what it made or related them to."""
        if not paths:
            return ""
        made = self.controller.do(verb, paths, *args)
        self._gone(paths)
        return made

    def do_on(self, verb, ids: Sequence[str], *args) -> str:
        """A gesture of the core on objects themselves (an album, a person)."""
        return self.controller.do_on(verb, self.page.library.things.ensured(ids), *args)

    def ask_outside_assistant(self) -> None:
        self.page.outside.ask()

    def show_photos_of(self, person_id: str) -> None:
        self.page.show_person_photos(person_id)

    def present_kept(self, collection_id: str, presentation: str) -> None:
        self.page.present_kept(collection_id, presentation)

    def browse(self, what: str, place_id: str) -> None:
        {"wikipedia": self.page.online.wikipedia, "map": self.page.online.map}[what](place_id)

    def rank_online(self, place_id: str) -> None:
        self.page.online.rank(place_id)

    def involve(self, event_id: str, person_id: str) -> None:
        """Someone an event is about: asked as what."""
        roles, person = list(ROLES), self.page.library.people.get(person_id)
        self.page.questions.choose("Ajouter une personne", f"{person.name} : à quel titre ?",
                                   [ROLES[r] for r in roles], "Ajouter",
                                   lambda i: self.do_on(EVENT.involve, [event_id], person_id, roles[i]))

    def _gone(self, paths: Sequence) -> None:
        """On « Étiquettes », photos settled that left the view (« À localiser »,
        « Peut-être »): no check left behind. On « Photos », the checks are the person's."""
        if self.page.tab != "tags":
            return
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

    def import_photos(self) -> None:
        self.page.importing.ask()

    def choose_folder(self) -> None:
        self.page.folders.ask()

    def change_font_size(self, step: int) -> None:
        self.page.display.changeFontSize(step)

    def undo(self) -> None:
        self.controller.undo_stack.undo()
