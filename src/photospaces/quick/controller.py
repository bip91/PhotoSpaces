"""The controller: every change goes through here, so that one undo stack
covers actions AND changes of the selection."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from PySide6.QtCore import QObject, QThreadPool, QTimer, Signal
from PySide6.QtGui import QUndoCommand, QUndoStack

from photospaces.core import Collection, Library, Query, Recipe, Selection, TrashEntry, TrashResult
from photospaces.core.collections import Change
from photospaces.core.paths import within

from photospaces.core.replicas import Fingerprinter

from .text import number, plural
from .workers import ComputeJob, DatesJob, FetchJob, LazyFinder, ScanJob



class _AppliedCommand(QUndoCommand):
    """A command whose first ``redo`` is skipped: the change is already made."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self._applied = True

    def redo(self) -> None:
        if self._applied:
            self._applied = False
            return
        self.do()

    def do(self) -> None:
        raise NotImplementedError


class SelectionCommand(_AppliedCommand):
    """``gesture`` groups the steps of one gesture (Shift held with the arrows)
    into a single undo step."""

    MERGE_ID = 1

    def __init__(self, controller: Controller, before, after, text: str, gesture=None,
                 selection=None) -> None:
        super().__init__(text)
        self.controller, self.before, self.after = controller, before, after
        self.gesture = gesture
        # The checks it changes: the photos' (the library's), or a page's own (the faces').
        self.selection = selection if selection is not None else controller.library.selection

    def id(self) -> int:
        return -1 if self.gesture is None else self.MERGE_ID

    def mergeWith(self, other) -> bool:
        if not isinstance(other, SelectionCommand) or other.gesture != self.gesture \
                or other.selection is not self.selection:
            return False
        self.after = other.after
        return True

    def do(self) -> None:
        self.selection.restore(self.after)
        self.controller.selection_changed.emit()

    def undo(self) -> None:
        self.selection.restore(self.before)
        self.controller.selection_changed.emit()


class EngineCommand(_AppliedCommand):
    """An operation of the engine on the undo stack. Undo and redo replay
    the engine's journal (docs/05), external effects included (files moved
    back): a migrated feature needs no command of its own. ``changed``: the
    signal that tells the window what to repaint. ``selection_before``: the
    session's selection, not in the universe, put back on undo."""

    def __init__(self, controller: Controller, operation: int, text: str, changed,
                 selection_before=None) -> None:
        super().__init__(text)
        self.controller, self.operation, self.changed = controller, operation, changed
        self.selection_before = selection_before
        self.undone_by: int | None = None

    def undo(self) -> None:
        lib = self.controller.library
        self.undone_by = lib.undo_operation(self.operation, f"Annuler : {self.text()}")
        if self.selection_before is not None:
            lib.selection.restore(self.selection_before)
            self.controller.selection_changed.emit()
        self.changed.emit()

    def do(self) -> None:
        # Redo is the undo of the undo: a new operation, the journal only grows.
        lib = self.controller.library
        self.operation = lib.undo_operation(self.undone_by, f"Refaire : {self.text()}")
        self.undone_by = None
        if self.selection_before is not None:
            self.controller.selection_changed.emit()
        self.changed.emit()


class Controller(QObject):
    selection_changed = Signal()
    content_changed = Signal()  # Elements added, removed, or their dates changed.
    marks_changed = Signal()
    collections_changed = Signal()
    layouts_changed = Signal()  # The person's page templates.
    people_changed = Signal()  # Who is on the photos (core/people).
    things_changed = Signal()  # What they show (core/things).
    records_changed = Signal()  # The other data (core/records: cameras) and the places (core/places).
    edits_changed = Signal()
    writing_changed = Signal()  # The writing policy of a disk (core/sidecar.POLICIES).
    sidecars_differ = Signal(list)  # Photos whose recipe beside them is not the universe's.
    # A folder read again (``reindex``), its photos' headers too: (root, files found
    # elsewhere in it, photos whose header says another photo than before).
    reread = Signal(object, int, list)
    # Any wait: text ("" when nothing is going on), done, total (0: unknown).
    progress = Signal(str, int, int)
    # An analysis gave results (core/origins.Computed): the attribute's key.
    analysed = Signal(str)
    # Recognisers (core/recognition): more photos looked at by one, its key;
    # its look ended (finished or stopped); its models fetched ("" or what went wrong).
    recognised = Signal(str)
    recognition_done = Signal(str)
    models_fetched = Signal(str, str)

    def __init__(self, library: Library, parent=None, recognition=None) -> None:
        """``recognition``: the recognisers the application made, and the
        folder of their models (core/recognition.Recognition); without it,
        nothing is recognised."""
        super().__init__(parent)
        self.library = library
        self.recognition = recognition
        self.recognise_pool = QThreadPool(self)  # Recognition takes long: several threads, their own.
        self.recognise_pool.setMaxThreadCount(max(1, QThreadPool.globalInstance().maxThreadCount() // 2))
        self._recognising: dict[str, list[ComputeJob]] = {}
        self._fetching: tuple[str, int, int] | None = None
        self.undo_stack = QUndoStack(self)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self._jobs: set = set()
        self._dates_job: DatesJob | None = None
        self._scanning = 0
        # New files get their identity in the universe by batches, on the
        # main thread (the engine's connection lives there), between events.
        self._identity_roots: list[Path] = []
        self._identity_done = 0
        self._identity_total = 0
        # Around each photo looked at (quick/workers.LazyFinder): by the images' providers.
        self.before_look = None
        self.after_look: dict[str, object] = {}
        self._stopped = False
        self._dates_total = 0
        self._dates_done = 0
        self._analyses: dict[str, list] = {}  # Key -> [job, done, total, label].
        # The files that look the same, read whole, then made one photo (core/replicas): last of
        # all, when nothing else goes on. ``before_uniting``: a backup of the universe, once.
        self.copies_pool = QThreadPool(self)
        self.copies_pool.setMaxThreadCount(1)
        self._comparing: tuple | None = None  # (job, done, total)
        self._uniting: list = []
        self.before_uniting: Callable[[], bool] | None = None
        self._rereading: dict[Path, int] = {}  # Folders read again: how many files were found moved.
        # A disk plugged back is scanned again; one unplugged keeps its photos (core/library).
        self._disks = QTimer(self)
        self._disks.setInterval(self.DISKS_LOOK)
        self._disks.timeout.connect(self.look_for_disks)
        self._disks.start()

    # -- selection ----------------------------------------------------------

    # ``selection``: the checks a gesture changes; the photos' by default (the
    # library's), a page's own for the faces (quick/page.py, kind « tags »).

    def change_selection(self, text: str, change: Callable[[Selection], None],
                         gesture=None, selection: Selection | None = None) -> None:
        selection = selection if selection is not None else self.library.selection
        before = selection.snapshot()
        change(selection)
        after = selection.snapshot()
        if before != after:
            self.undo_stack.push(SelectionCommand(self, before, after, text, gesture, selection))
            self.selection_changed.emit()

    def toggle(self, path: Path, selection: Selection | None = None) -> None:
        self.change_selection("Coche", lambda s: s.toggle(path), selection=selection)

    def set_checked(self, path: Path, checked: bool, selection: Selection | None = None) -> None:
        self.change_selection("Coche", lambda s: s.set_checked(path, checked), selection=selection)

    def check_all(self, paths: Iterable[Path], selection: Selection | None = None) -> None:
        paths = list(paths)
        self.change_selection("Tout cocher", lambda s: s.check_all(paths), selection=selection)

    def set_selection(self, checked: frozenset[Path], text: str, gesture=None,
                      selection: Selection | None = None) -> None:
        """Replace the checks at once; steps of the same gesture undo together."""
        self.change_selection(text, lambda s: s.restore(frozenset(checked)), gesture, selection)

    def uncheck(self, paths: Iterable[Path], selection: Selection | None = None) -> None:
        paths = list(paths)
        self.change_selection("Décocher", lambda s: s.uncheck(paths), selection=selection)

    def invert(self, paths: Iterable[Path], selection: Selection | None = None) -> None:
        paths = list(paths)
        self.change_selection("Inverser", lambda s: s.invert(paths), selection=selection)

    def clear_selection(self, selection: Selection | None = None) -> None:
        self.change_selection("Tout décocher", lambda s: s.clear(), selection=selection)

    # -- the one way a change of the universe goes on the undo stack ---------

    def _applied(self, operation, text: str, signal, before=None) -> bool:
        """An operation of the engine done: one undo step (Annuler, Refaire
        replay the journal), ``signal`` said now and at each replay; ``before``:
        the checks to give back. False if nothing changed."""
        if operation is None:
            return False
        self.undo_stack.push(EngineCommand(self, operation, text, signal, before))
        signal.emit()
        return True

    def _change(self, signal, change: Change, text: str) -> None:
        """What a store returns (core: ``Change(id, operation)``)."""
        self._applied(change.operation, text, signal)

    # -- actions ------------------------------------------------------------

    def trash(self, paths: Iterable[Path]) -> TrashResult:
        before = self.library.selection.snapshot()
        result = self.library.trash(list(paths))
        if self._applied(result.operation, f"Corbeille ({plural(len(result.entries), 'élément')})",
                         self.content_changed, before):
            self.selection_changed.emit()
        return result

    def restore(self, entries: list[TrashEntry]) -> list[Path]:
        result = self.library.restore_entries(entries)
        self._applied(result.operation, f"Restauration ({plural(len(result.paths), 'élément')})",
                      self.content_changed)
        return result.paths

    def set_stars(self, paths: Iterable[Path], stars: int) -> None:
        operation = self.library.set_stars(list(paths), stars)
        text = f"Note : {stars} étoile{'s' if stars > 1 else ''}" if stars else "Retrait de la note"
        self._applied(operation, text, self.marks_changed)

    # -- collections ----------------------------------------------------------

    # -- the person's page templates (core/layouts) ------------------------------

    def create_layout(self, name: str, layout) -> str:
        change = self.library.layouts.create(name, layout)
        self._change(self.layouts_changed, change, f"Nouveau gabarit « {name.strip()} »")
        return change.id

    def rename_layout(self, template_id: str, name: str) -> None:
        self._change(self.layouts_changed, self.library.layouts.rename(template_id, name), f"Renommer « {name.strip()} »")

    def delete_layout(self, template_id: str) -> None:
        name = self.library.layouts.get(template_id).name
        self._change(self.layouts_changed, self.library.layouts.delete(template_id), f"Supprimer le gabarit « {name} »")

    def name_faces(self, name: str, tags) -> str:
        """These faces are ``name`` (core/people.Tag); the person's identity."""
        change = self.library.people.name(name, tags)
        self._change(self.people_changed, change, f"Nommer « {name.strip()} »")
        return change.id

    def leave_unidentified(self, tags) -> None:
        """« Non identifié »: faces not asked about again (core/people)."""
        change = self.library.people.leave_unidentified(tags)
        self._change(self.people_changed, change, f"Non identifiés ({plural(len(tags), 'visage')})")

    def not_person(self, person_id: str, tags) -> None:
        """« Pas Lucie »: these faces are not her, never proposed again (core/people)."""
        person = self.library.people.get(person_id)
        change = self.library.people.not_person(person_id, tags)
        self._change(self.people_changed, change, f"Pas « {person.name if person else ''} »")

    def confirm_thing(self, key: str, name: str, paths: Iterable[Path], by: str | None = None) -> None:
        """« C'est : Bateau »: these photos show it (core/things); ``by``: what proposed it."""
        change = self.library.things.confirm(key, name, self.library.ids_of(paths), by)
        self._change(self.things_changed, change, f"C'est : {name}")

    def refuse_thing(self, key: str, name: str, paths: Iterable[Path]) -> None:
        """« Pas : Bateau »: never proposed on these photos again."""
        change = self.library.things.refuse(key, name, self.library.ids_of(paths))
        self._change(self.things_changed, change, f"Pas : {name}")

    def locate(self, paths, place_id: str | None, name: str = "", parent: str | None = None) -> None:
        """These photos were taken at a place known, or at a new one ``name`` (in ``parent``)."""
        change = self.library.places.locate(self.library.ids_of(paths), place_id, name, parent)
        place = self.library.places.get(change.id)
        self._change(self.records_changed, change, f"Localiser : {place.name if place else name}")

    def locate_found(self, paths, found, by: str | None = None, place_id: str | None = None) -> None:
        """A place found online (core/online.Candidate), put in the base, these photos there;
        ``place_id``: that place is the one found (ranked)."""
        change = self.library.places.locate_found(self.library.ids_of(paths), found, by, place_id)
        self._change(self.records_changed, change, f"Localiser : {found.name}")

    def rename_tag(self, kind: str, subject_id: str, name: str) -> None:
        """A place's, an event's name (the line's « … » menu)."""
        self._change(self.records_changed, self.library.tags.get(kind).rename(subject_id, name), f"Renommer « {name.strip()} »")

    def add_to_event(self, paths, event_id: str) -> None:
        change = self.library.events.add(self.library.ids_of(paths), event_id)
        self._change(self.records_changed, change, f"Événement : {self.library.events.get(event_id).name}")

    def new_event(self, paths, name: str, category: str | None = None, parent: str | None = None) -> None:
        change = self.library.events.create(self.library.ids_of(paths), name, category, parent)
        self._change(self.records_changed, change, f"Nouvel événement : {name.strip()}")

    def _proposed_events(self, paths) -> list:
        events = self.library.events
        proposed = events.proposals(self.library)
        return [proposed[i] for i in self.library.ids_of(paths) if i in proposed]

    def confirm_events(self, paths) -> None:
        """« C'est bien cela »: each photo in the event proposed to it."""
        self._change(self.records_changed, self.library.events.confirm(self._proposed_events(paths)), "C'est bien cela")

    def refuse_events(self, paths) -> None:
        """« Pas cet événement »: never proposed again."""
        self._change(self.records_changed, self.library.events.refuse(self._proposed_events(paths)), "Pas cet événement")

    # -- the episodes (core/episodes): each gesture makes or extends an event -------------------

    def name_episode(self, episode, name: str) -> None:
        self._change(self.records_changed, self.library.episodes.name(episode, name), f"Nommer l'épisode « {name} »")

    def join_episodes(self, first, second, name: str | None = None) -> None:
        self._change(self.records_changed, self.library.episodes.join(first, second, name), "Rattacher deux épisodes")

    def cut_episode(self, episode, at: int, before: str, after: str) -> None:
        self._change(self.records_changed, self.library.episodes.cut(episode, at, before, after),
                             f"Couper : « {before} », « {after} »")

    def set_event_dates(self, event_id: str, start, end) -> None:
        self._change(self.records_changed, self.library.events.set_dates(event_id, start, end),
                             f"Dates : {self.library.events.get(event_id).name}")

    def involve(self, event_id: str, person_id: str, role: str) -> None:
        self._change(self.records_changed, self.library.events.involve(event_id, person_id, role),
                             f"{self.library.events.get(event_id).name} : {self.library.people.get(person_id).name}")

    def set_born(self, person_id: str, day) -> None:
        """Her birth event's date (core/events): the people's column and the birthdays proposed change."""
        name = self.library.people.get(person_id).name
        self._change(self.records_changed, self.library.events.set_born(person_id, day, name), f"Naissance de {name}")

    def remove_from_event(self, paths, event_id: str) -> None:
        change = self.library.events.remove(self.library.ids_of(paths), event_id)
        self._change(self.records_changed, change, f"Retirer de « {self.library.events.get(event_id).name} »")

    def unlocate(self, paths) -> None:
        """« Pas ici »: a place said is withdrawn, a place proposed refused."""
        places = self.library.places
        change = places.not_here(self.library.ids_of(paths), proposed=places.proposals(self.library))
        self._change(self.records_changed, change, "Pas ici")

    def locate_proposed(self, paths) -> None:
        """« C'est bien ici »: each photo at the place proposed to it, the outing kept as provenance."""
        places = self.library.places
        proposed, by_place = places.proposals(self.library), {}
        for element_id in self.library.ids_of(paths):
            if element_id in proposed:
                by_place.setdefault(proposed[element_id].subject, []).append(element_id)
        self._change(self.records_changed, places.locate_each(by_place), "C'est bien ici")

    def set_camera_owner(self, models, person_id: str | None, new_name: str = "") -> None:
        """Whose these cameras are (None, no new name: not identified)."""
        change = self.library.cameras.set_owner(models, person_id, self.library.people, new_name)
        self._change(self.records_changed, change, "Propriétaire de l'appareil")
        if new_name.strip() and change.operation is not None:
            self.people_changed.emit()

    def set_camera_clock(self, models, seconds: int) -> None:
        self._change(self.records_changed, self.library.cameras.set_offset(models, seconds), "Corriger l'horloge")

    def rename_camera(self, model: str, name: str) -> None:
        self._change(self.records_changed, self.library.cameras.rename(model, name), f"Renommer « {model} »")

    def untag_person(self, person_id: str, paths: Iterable[Path]) -> None:
        person = self.library.people.get(person_id)
        change = self.library.people.untag(person_id, self.library.ids_of(paths))
        self._change(self.people_changed, change, f"Retirer « {person.name if person else ''} »")

    def rename_person(self, person_id: str, name: str) -> None:
        change = self.library.people.rename(person_id, name)
        self._change(self.people_changed, change, f"Renommer « {name.strip()} »")

    def delete_person(self, person_id: str) -> None:
        person = self.library.people.get(person_id)
        change = self.library.people.delete(person_id)
        self._change(self.people_changed, change, f"Supprimer « {person.name if person else ''} »")

    def create_album(self, name: str, paths: Iterable[Path] = (), shown: dict | None = None) -> Collection:
        """``shown``: how it is played, when a slideshow is kept as an album."""
        change = self.library.collections.create_album(name, self.library.ids_of(paths), shown=shown)
        album = self.library.collections.get(change.id)
        self._change(self.collections_changed, change, f"Nouvel album « {album.name} »")
        return album

    def create_rule(self, name: str, query: Query, base: str = "all") -> Collection:
        change = self.library.collections.create_rule(name, query, base)
        rule = self.library.collections.get(change.id)
        self._change(self.collections_changed, change, f"Nouvelle règle « {rule.name} »")
        return rule

    def reorder_album(self, album_id: str, members: list[str]) -> None:
        """The album's photos in this order (its book: « Avant », « Après »)."""
        change = self.library.collections.reorder(album_id, members)
        name = self.library.collections.get(album_id).name
        self._change(self.collections_changed, change, f"Changer l'ordre de « {name} »")

    def present_collection(self, collection_id: str, presentation: str, **settings) -> None:
        """Keep one view of a collection (its slideshow, its book)."""
        change = self.library.collections.present(collection_id, presentation, **settings)
        name = self.library.collections.get(collection_id).name
        what = {"slideshow": "le diaporama", "book": "le livre"}.get(presentation, "la vue")
        self._change(self.collections_changed, change, f"Garder {what} de « {name} »")

    def set_caption(self, collection_id: str, path: Path, caption: str) -> None:
        """A photo's words in an album (on the link: another album may say otherwise)."""
        store = self.library.collections
        ids = self.library.ids_of([path])
        if not ids:
            return
        change = store.set_caption(collection_id, ids[0], caption)
        self._change(self.collections_changed, change, f"Légende dans « {store.get(collection_id).name} »")

    def rename_collection(self, collection_id: str, name: str) -> None:
        change = self.library.collections.rename(collection_id, name)
        self._change(self.collections_changed, change, f"Renommer « {name.strip()} »")

    def delete_collection(self, collection_id: str) -> None:
        name = self.library.collections.get(collection_id).name
        change = self.library.collections.delete(collection_id)
        self._change(self.collections_changed, change, f"Supprimer « {name} »")

    def add_to_album(self, collection_id: str, paths: Iterable[Path]) -> int:
        store = self.library.collections
        before = len(store.get(collection_id).members)
        change = store.add(collection_id, self.library.ids_of(paths))
        after = store.get(collection_id)
        added = len(after.members) - before
        self._change(self.collections_changed, change, f"Ajouter {plural(added, 'photo')} à « {after.name} »")
        return added

    def remove_from_album(self, collection_id: str, paths: Iterable[Path]) -> int:
        store = self.library.collections
        before = len(store.get(collection_id).members)
        change = store.remove(collection_id, self.library.ids_of(paths))
        after = store.get(collection_id)
        removed = before - len(after.members)
        self._change(self.collections_changed, change, f"Retirer {plural(removed, 'photo')} de « {after.name} »")
        return removed

    # -- edits ----------------------------------------------------------------

    def edit(self, paths: Iterable[Path], change: Callable[[Recipe], Recipe], text: str) -> int:
        """Change the recipe of each photo; the originals are never touched.
        Returns how many photos changed."""
        edits = self.library.edits
        after = {p: change(edits.get(p)) for p in paths}
        after = {p: r for p, r in after.items() if r != edits.get(p)}
        return len(after) if self._applied(edits.put(after, text), text, self.edits_changed) else 0

    def empty_trash(self) -> int:
        """Destructive: the caller has asked for confirmation. Older steps
        could refer to destroyed files, so the undo history is cleared."""
        count = self.library.empty_trash()
        self.undo_stack.clear()
        self.content_changed.emit()
        return count

    # -- folders and background work ----------------------------------------

    DISKS_LOOK = 4000  # ms between two looks at the opened folders' disks.

    def _lost(self, paths: Iterable[Path]) -> set[Path]:
        """Of the photos nothing could be read of, those whose disk was pulled out
        meanwhile: nothing is noted of them, they wait for it (noted as unreadable,
        they would never be looked at again)."""
        missing = [p for p in paths if not p.exists()]
        if not missing:
            return set()
        changed = self.look_for_disks()
        elements = [e for e in map(self.library.get, missing) if e is not None]
        return {e.path for e in elements if e.root in changed or self.library.is_unplugged(e)}

    def look_for_disks(self) -> set[Path]:
        """The opened folders whose disks came or went since the last look."""
        if self._stopped:
            return set()
        back, gone = self.library.look_for_disks()
        for root in back:
            self.rescan(root)
        if gone:
            self.content_changed.emit()
        return {*back, *gone}

    def open_folder(self, folder: Path, shown: bool = True) -> Path | None:
        """Show what the universe knows at once, then scan in the background.
        ``shown`` False: several opened in a row, whoever opens them shows them."""
        root = self.library.add_folder(folder)
        if root is None:
            return None
        if shown:
            self.content_changed.emit()
        job = ScanJob(self.library.accesses[root])
        job.signals.scanned.connect(self._on_scanned)
        self._jobs.add(job)
        self._scanning += 1
        self._update_status()
        self.pool.start(job)
        return root

    def rescan(self, root: Path) -> None:
        """Look at an opened folder again (a file written there: a version)."""
        if root not in self.library.roots or any(getattr(j, "root", None) == root for j in self._jobs):
            return
        job = ScanJob(self.library.accesses[root])
        job.signals.scanned.connect(self._on_scanned)
        self._jobs.add(job)
        self._scanning += 1
        self._update_status()
        self.pool.start(job)

    def close_folder(self, root: Path) -> None:
        self.library.close_folder(root)
        self.undo_stack.clear()
        self.content_changed.emit()
        self.selection_changed.emit()

    def _on_scanned(self, root: Path, files: list, ours: list = ()) -> None:
        self._jobs = {j for j in self._jobs if getattr(j, "root", None) != root}
        self._scanning -= 1
        if root in self.library.roots:
            result = self.library.refresh(root, files=files)
            if root in self._rereading:
                self._rereading[root] += result.moved
            if ours and not result.unplugged:
                operation, differing = self.library.take_up_sidecars(ours)
                if operation is not None:
                    self.edits_changed.emit()
                if differing:
                    self.sidecars_differ.emit(differing)
            self.content_changed.emit()
            self._start_identities(root)
        else:
            self._start_dates()
        self._update_status()

    IDENTITY_BATCH = 250  # ~80 ms a batch on the main thread at 50 000 files (perf review, 2026-12-24).

    def _start_identities(self, root: Path) -> None:
        pending = len(self.library.pending_identities(root))
        if not pending:
            self._start_dates()
            return
        self._identity_total += pending
        if root not in self._identity_roots:
            self._identity_roots.append(root)
        if len(self._identity_roots) == 1:
            QTimer.singleShot(0, self._identity_step)

    def _identity_step(self) -> None:
        """One batch, then let the window breathe before the next one."""
        if self._stopped:
            return
        while self._identity_roots:
            root = self._identity_roots[0]
            done = self.library.register_identities(root, self.IDENTITY_BATCH) \
                if root in self.library.roots else 0
            if done:
                self._identity_done += done
                self._update_status()
                QTimer.singleShot(0, self._identity_step)
                return
            self._identity_roots.pop(0)
        self._identity_done = self._identity_total = 0
        self.content_changed.emit()
        self._start_dates()
        self._update_status()

    def _start_dates(self) -> None:
        if self._dates_job is not None:
            return
        pending = self.library.pending_dates()
        if not pending:
            self._dates_total = self._dates_done = 0
            self._reread_done()
            self._start_comparing()
            return
        self._dates_total, self._dates_done = len(pending), 0
        job = DatesJob(pending)
        job.signals.batch.connect(self._on_dates)
        job.signals.finished.connect(self._on_dates_finished)
        self._dates_job = job
        self.pool.start(job)

    def _on_dates(self, batch: list) -> None:
        lost = self._lost(path for path, _, size, *_ in batch if size is None)
        self.library.apply_dates([said for said in batch if said[0] not in lost])
        self._dates_done += len(batch)
        # The grid is not reordered batch after batch: photos would move under
        # the user's eyes. It is reordered once, when every date is read.
        self._update_status()

    def _on_dates_finished(self) -> None:
        self._dates_job = None
        self.content_changed.emit()
        self._start_dates()  # Folders opened meanwhile.
        self._update_status()

    COMPARE_BATCH = 20
    UNITE_BATCH = 25  # Photos made one at a time on the main thread, then the window breathes.

    def _start_comparing(self) -> None:
        """Read whole the files that look the same as another, if nothing else goes on."""
        if self._comparing is not None or self._uniting or self._stopped or self.busy():
            return
        pending = self.library.replicas.pending()
        if not pending:
            self._start_uniting()
            return
        read = Fingerprinter(self.before_look)
        job = ComputeJob(read, pending, self.COMPARE_BATCH)
        self._comparing = (job, 0, len(pending))
        job.signals.batch.connect(self._on_compared)
        job.signals.finished.connect(self._on_compared_all)
        self.copies_pool.start(job)
        self._update_status()

    def _on_compared(self, batch: list) -> None:
        if self._stopped:
            return
        lost = self._lost(path for path, found in batch if found is None)
        self.library.replicas.apply([one for one in batch if one[0] not in lost])
        if self._comparing is not None:
            job, done, total = self._comparing
            self._comparing = (job, done + len(batch), total)
        self._update_status()

    def _on_compared_all(self) -> None:
        self._comparing = None
        self._update_status()
        if not self._stopped:
            self._start_uniting()

    def _start_uniting(self) -> None:
        self._uniting = self.library.replicas.alike()
        if not self._uniting:
            return
        if self.before_uniting is not None and not self.before_uniting():
            self._uniting = []  # No backup, nothing changed: another time.
            return
        self._united = 0
        QTimer.singleShot(0, self._unite_step)

    def _unite_step(self) -> None:
        if self._stopped:
            return
        some, self._uniting = self._uniting[:self.UNITE_BATCH], self._uniting[self.UNITE_BATCH:]
        # Steps still to undo speak of the photos worked on: those wait for the next start.
        self._united += self.library.replicas.unite(some, everything=self.undo_stack.count() == 0)
        if self._uniting:
            QTimer.singleShot(0, self._unite_step)
        elif self._united:
            self.content_changed.emit()

    @property
    def comparing(self) -> bool:
        """Files that look the same are being read, or made one photo (not ``busy``: it can take long)."""
        return self._comparing is not None or bool(self._uniting)

    def set_writing(self, root: Path, policy: str) -> None:
        """When the universe is written beside the photos of the folder's disk."""
        self._applied(self.library.set_writing(root, policy), "Écriture à côté des photos", self.writing_changed)

    def reindex(self, root: Path) -> None:
        """Read an opened folder again, its photos' headers too: ``reread`` says
        what was found once it is done."""
        if root not in self.library.roots or root in self.library.unplugged:
            return
        self.library.reindex(root)
        self._rereading.setdefault(root, 0)
        self.rescan(root)

    def _reread_done(self) -> None:
        if not self._rereading or self._jobs or self._identity_roots:
            return
        differing, self.library.differing = self.library.differing, []
        for root, moved in list(self._rereading.items()):
            del self._rereading[root]
            inside = within(root)
            self.reread.emit(root, moved, [p for p in differing if inside(p)])

    # -- analyses (attributes worked out from the files) ----------------------

    def analyse(self, key: str, origin, elements) -> None:
        """Work out attribute ``key`` for the elements not analysed yet, in
        the background; ``analysed`` says when results come, the progress
        bar how far it is."""
        if key in self._analyses:
            return
        pending = origin.pending(self._readable(elements))
        if not pending:
            return
        job = ComputeJob(origin.compute, pending)
        self._analyses[key] = [job, 0, len(pending), origin.label]

        def batch(results, key=key, origin=origin) -> None:
            origin.apply(results)
            self._analyses[key][1] += len(results)
            self._update_status()
            self.analysed.emit(key)

        def finished(key=key) -> None:
            self._analyses.pop(key, None)
            self._update_status()

        job.signals.batch.connect(batch)
        job.signals.finished.connect(finished)
        self.pool.start(job)
        self._update_status()

    # -- recognition (core/recognition: a computation; core/people, things: the facts) --

    @property
    def faces(self):
        """The cache of the faces found, if faces are recognised."""
        recogniser = self.recognition.get("faces") if self.recognition is not None else None
        return recogniser.cache if recogniser is not None else None

    def offered(self, key: str) -> bool:
        """``key`` can be recognised: made by the application, OpenCV installed."""
        return (self.recognition is not None and self.recognition.get(key) is not None
                and self.recognition.available())

    def models_missing(self, key: str) -> int:
        """Bytes still to download before ``key`` can run (0: ready)."""
        return self.recognition.missing(key) if self.recognition is not None else 0

    def fetch_models(self, key: str) -> None:
        """Download ``key``'s models, in the background; ``models_fetched`` at the end."""
        if self._fetching is not None or not self.offered(key):
            return
        recogniser = self.recognition.get(key)
        job = FetchJob(self.recognition.models, recogniser.models)
        self._fetching = (key, 0, self.models_missing(key))

        def progress(done: int, total: int) -> None:
            self._fetching = (key, done, total)
            self._update_status()

        def finished(error: str) -> None:
            self._fetching = None
            self._update_status()
            self.models_fetched.emit(key, error)

        job.signals.progress.connect(progress)
        job.signals.finished.connect(finished)
        self._jobs.add(job.signals)  # Kept alive until it ends.
        self.recognise_pool.start(job)
        self._update_status()

    def recognising(self, key: str | None = None) -> bool:
        """``key`` (any recogniser if None) is looking at photos."""
        return bool(self._recognising.get(key)) if key else bool(self._recognising)

    def _readable(self, elements: Iterable) -> list:
        """Those whose file can be read now: an unplugged disk's wait for it
        (an analysis of a missing file would be kept as « nothing found »)."""
        return [e for e in elements if not self.library.is_unplugged(e)]

    def _once_each(self, pending: list) -> list:
        """One file of each photo, none if another of its files was looked at."""
        shared = self.library.shared()
        if not shared:
            return pending
        waiting, taken, found = {e.path for e in pending}, set(), []
        for e in pending:
            if e.id in shared:
                if e.id in taken or any(f.path not in waiting for f in shared[e.id]
                                        if not self.library.is_unplugged(f)):
                    continue
                taken.add(e.id)
            found.append(e)
        return found

    def recognise(self, key: str, elements: Iterable) -> int:
        """Let ``key`` look at the photos it has not seen yet, on several
        threads; what it finds goes into its cache. Returns how many photos."""
        if key in self._recognising or not self.offered(key) or self.models_missing(key):
            return 0
        recogniser = self.recognition.get(key)
        pending = recogniser.cache.pending(  # The raw file of a shot whose JPEG is here: the same faces twice.
            e for e in self._readable(elements) if self.library.picture_of(e) is None)
        pending = self._once_each(pending)
        if not pending:
            return 0
        by_path = {e.path: e for e in pending}
        threads = self.recognise_pool.maxThreadCount()
        chunks = [pending[i::threads] for i in range(threads) if pending[i::threads]]
        jobs = [ComputeJob(LazyFinder(recogniser, self.recognition.models, self.before_look,
                                      self.after_look.get(key)), [e.path for e in chunk],
                           recogniser.batch) for chunk in chunks]
        self._recognising[key] = list(jobs)
        self._analyses[key] = [jobs, 0, len(pending), recogniser.what]

        def batch(results) -> None:
            if key not in self._analyses:
                return
            lost = self._lost(path for path, found in results if found is None)
            recogniser.cache.put([(by_path[path], found) for path, found in results if path not in lost])
            self._analyses[key][1] += len(results)
            self._update_status()
            self.recognised.emit(key)

        def finished(job) -> None:
            running = self._recognising.get(key, [])
            if job in running:
                running.remove(job)
            if not running:
                self._recognising.pop(key, None)
                self._analyses.pop(key, None)
                self._update_status()
                self.recognition_done.emit(key)
                self._start_comparing()

        for job in jobs:
            job.signals.batch.connect(batch)
            job.signals.finished.connect(lambda job=job: finished(job))
            self.recognise_pool.start(job)
        self._update_status()
        return len(pending)

    def stop_recognising(self, key: str | None = None) -> None:
        """« Arrêter »: what is found so far stays; the rest another time."""
        for k, jobs in self._recognising.items():
            if key is None or k == key:
                for job in jobs:
                    job.cancelled = True

    @property
    def scanning(self) -> bool:
        """Some opened folder is being read (a disk back: its photos are not readable yet)."""
        return self._scanning > 0

    def busy(self) -> bool:
        return (self._scanning > 0 or self._dates_job is not None or bool(self._identity_roots)
                or bool(self._analyses))

    def stop(self) -> None:
        self._stopped = True
        self._disks.stop()
        self._identity_roots.clear()
        if self._dates_job is not None:
            self._dates_job.cancelled = True
        for key, (job, *_) in self._analyses.items():
            for one in job if key in self._recognising else [job]:
                one.cancelled = True
        self._uniting = []
        if self._comparing is not None:
            self._comparing[0].cancelled = self._comparing[0].compute.cancelled = True
        self.copies_pool.clear()
        self.copies_pool.waitForDone()
        self.pool.clear()
        self.pool.waitForDone()
        self.recognise_pool.clear()
        self.recognise_pool.waitForDone()

    def _update_status(self) -> None:
        if self._identity_roots and self._identity_total:
            self.progress.emit("Enregistrement des nouvelles photos dans la photothèque",
                               self._identity_done, self._identity_total)
        elif self._scanning:
            self.progress.emit("Recherche des photos dans le dossier…", 0, 0)
        elif self._dates_job is not None and self._dates_total:
            self.progress.emit("Lecture des dates de prise de vue, les photos se rangeront ensuite",
                               self._dates_done, self._dates_total)
        elif self._fetching is not None:
            key, done, total = self._fetching
            self.progress.emit(f"Téléchargement des modèles de reconnaissance ({self.recognition.get(key).label.lower()}), "
                               "une fois pour toutes", done, total)
        elif self._recognising:
            _, done, total, label = self._analyses[next(iter(self._recognising))]
            self.progress.emit(f"{label} : {number(done)} photos regardées sur {number(total)}, "
                               "à confirmer ensuite", done, total)
        elif self._analyses:
            _, done, total, label = next(iter(self._analyses.values()))
            self.progress.emit(f"{label} : les photos trouvées s'ajoutent au fil de l'analyse",
                               done, total)
        elif self._comparing is not None:
            _, done, total = self._comparing
            self.progress.emit("Comparaison des photos en plusieurs exemplaires", done, total)
        else:
            self.progress.emit("", 0, 0)
