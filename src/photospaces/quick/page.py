"""The main page, for QML: it puts the zones together and holds what they
share, the view shown (source + query) and the grid.

Each zone is its own object, with its own state, exposed as a property
of the page: ``display`` (text and photos' size), ``column`` (the views),
``search`` (the bar), ``checks`` (the bottom bar's count), ``actions``
(buttons, action line, menus of actions); and the services they use:
``questions`` to the person, ``menus``, ``suggestions``, ``progress``.
Every change goes through the ``Controller`` (quick/controller.py) and its
undo stack.
"""

from __future__ import annotations


from pathlib import Path

from PySide6.QtCore import Property, QObject, QSettings, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from photospaces.core.cloudfiles import Mirror
from photospaces.core.thumbnails import default_cache_dir
from photospaces.core.commented import COMMENTABLE
from photospaces.core import (
    AllSource, CheckedSource, CollectionSource, Library,
    Query, View,
)
from photospaces.presentation.links import Links
from photospaces.presentation.actions import Invocation, find
from photospaces.presentation.targets import One
from photospaces.core.naming import FaceIndex, FacesSource
from photospaces.presentation.perspectives import Perspective, key_of
from photospaces.quick.online import Online
from photospaces.core.selection import Selection
from photospaces.core.subjects import about
from photospaces.quick.controller import Controller
from photospaces.quick.grouping import FaceGrouping
from photospaces.quick.preparing import Preparing
from photospaces.quick.backs import BacksShown
from photospaces.quick.theme import ThemeShown

from photospaces.presentation.kinds import the_kinds

from .accounts import Accounts
from .actions import Actions
from .checks import Checks
from .column import Column
from .display import Display
from .drill import Drill
from .originals import OriginalsShown
from .episodes import EpisodeMenu
from .assistant import Assistant
from .outside import OutsideAssistant
from .proposals import Proposals
from .beside import Beside
from .fetching import Fetching
from .safekeeping import Safekeeping
from .takingup import TakingUp
from .tutorial import Tutorial
from .updates import Updates
from .welcome import Welcome
from .folders import Folders
from .grid import GridModel
from .pagedisplays import PageDisplays
from .gridmodes import EpisodesMode
from .importing import Importing
from .menus import Menus
from .progress import Progress
from .providers import LargeImages, ThumbKeys
from .book import BookView
from .outputs import OutputsView
from .recognising import Recognising
from .slideshow import SlideshowView
from .mapview import MapView
from .retouch import Retouch
from .versions import Versions
from .correcting import Correcting
from .notice import Notice
from .sending import Sending
from .sendwindow import SendWindow
from .help import HelpView
from .preferences import PreferencesView
from .sheet import Sheet
from .viewer import Viewer
from .questions import Questions
from .search import Search
from .suggestions import Suggestions




class MainPage(QObject):
    viewChanged = Signal()  # The photos shown.
    searchChanged = Signal()  # The view or the query.
    stateChanged = Signal()  # Checks, marks, what the bar offers.
    undoChanged = Signal()
    asideChanged = Signal()  # « Réglages » or « Aide », shown or closed.
    gridReset = Signal(bool)  # The rows changed; True: keep the place in the list.
    tabChanged = Signal()  # « Photos » or « Étiquettes ».
    benchFinished = Signal()

    def __init__(self, library: Library, keys: ThumbKeys | None = None,
                 settings: QSettings | None = None, parent=None, outputs: Path | None = None,
                 recognition=None, online=None, map_cache: Path | None = None, sidecars=None,
                 sent: Path | None = None, online_files: Path | None = None) -> None:
        """``outputs``: where PDFs and Web pages are written (by default the
        application's « Sorties », never next to the photos); ``recognition``:
        the recognisers the application made (core/recognition; without it,
        nothing is recognised); ``sent``: where the photos made to go out wait
        (by default in the cache); ``online``: the person's online services
        (core/online.OnlineServices; without them, nothing is sent);
        ``online_files``: where the photos of a server come (by default in the cache)."""
        super().__init__(parent)
        self.library = library
        self.settings = settings if settings is not None else QSettings()
        self.controller = Controller(library, self, recognition)
        faces = recognition.get("faces") if recognition is not None else None
        if faces is not None:
            library.faces = FaceIndex(faces.cache, faces.provenance)  # The faces found, as members of views (core/naming).
        self._grouping = FaceGrouping(library.faces, self) if faces is not None else None
        # Two tabs (decided 2026-12-20): « Photos », and « Étiquettes ». What one
        # works in is a perspective (presentation/perspectives): a view, its query, its
        # checks; one per tab and per kind of tag, kept as left; one undo stack.
        self.tab = "photos"
        self.perspective = Perspective("photos", View(AllSource()), Query(), library.selection)
        self.perspectives: dict[str, Perspective] = {"photos": self.perspective}
        # The kinds of tag the tab shows: those of the tree of tags (core/tags), ready when
        # something proposes to them; the other data (core/records); then all the tags (to come).
        for r in recognition or ():
            library.tags.get(r.proposes_to).recogniser = r
        self.kinds = {k.key: k for k in the_kinds(library)}
        self.tag_kind = next(k.key for k in self.kinds.values() if k.ready)
        self.keys = keys or ThumbKeys()
        self.keys.recipe_of = library.edits.shown  # The thumbnails as edited.
        self.keys.stamp_of = library.stamp  # Kept ones, for a disk unplugged.
        self.large_images = LargeImages(self.keys)
        self.grid = GridModel(lambda: self.selection, library.stars, self.keys, self, library.is_unplugged)
        self.grid.edited = library.edits.recipes  # A tile as its photo is edited.
        episodes = EpisodesMode(self.grid, library)  # A cell per episode (core/episodes).
        self.grid.offer(episodes)
        self.beside = Beside(self, sidecars)  # The recipes beside the photos (quick/beside.py).
        self._folders = Folders(self)  # The folders opened (quick/folders.py).
        self.controller.writing_changed.connect(self._writing_changed)
        self.total = 0  # Elements of the view, before the query.
        # Services the zones use.
        self._questions = Questions(self)
        self.online = Online(self, online)  # « Chercher le lieu en ligne… » (quick/online.py).
        self.outside = OutsideAssistant(self)  # What it may know (quick/outside.py).
        self._menus = Menus(self)
        self.theme = ThemeShown(self.settings, self)  # What all is drawn with (quick/theme.py).
        self._suggestions = Suggestions(self)
        self._progress = Progress(self, lambda: self.controller.recognising() or self.correcting.running
                                  or self.sending.batch.running or self.fetching.batch.running
                                  or self.importing.running or self.taking_up.running or self.updates.running)
        self._notice = Notice(self)  # A word in passing (quick/notice.py).
        # The zones.
        self._originals = OriginalsShown(library, self.settings, self.grid, self)  # Under their version.
        self._originals.changed.connect(self.refresh)
        self._display = Display(self.settings, self.grid, self._menus, self._originals, self)
        self._drill = Drill(self, self._display, self)  # An episode's cell: its photos, and back (quick/drill.py).
        self._display.regrouping.connect(self._regrouping)
        self._episodes = EpisodeMenu(self, episodes, self._drill, self)  # What the person says on a cell.
        self._backs = BacksShown(self)  # The back of a photo, where one turns it (quick/backs.py).
        self._column = Column(self)
        self._search = Search(self)
        self._checks = Checks(self)
        self._actions = Actions(self)
        self._assistant = Assistant(self)  # « ! » in the action line (quick/assistant.py).
        self._proposals = Proposals(self)  # What an outside assistant proposes (quick/proposals.py).
        self._viewer = Viewer(self, self.large_images)
        self._slideshow = SlideshowView(self, self.large_images)
        self._book = BookView(self, self.large_images)
        self._map = MapView(self, map_cache)  # « Carte »: the photos by their places.
        self._sheet = Sheet(self)  # « Fiche »: the current photo's facts, said and written.
        self._retouch = Retouch(self)  # « Retouche »: a display, the current photo and its tools.
        self.displays = PageDisplays(self)  # « Grille | En grand | Carte | Retouche » (quick/pagedisplays.py).
        # « Grille | En grand | Carte »: one display at a time, the other closed when it opens.
        self._viewer.shownChanged.connect(lambda: self._viewer.shown and self._map.close())
        self._map.shownChanged.connect(lambda: self._map.shown and self._viewer.close())
        self._viewer.shownChanged.connect(lambda: self._viewer.shown or self._retouch.close())
        for shown in (self._viewer.shownChanged, self._map.shownChanged, self._retouch.shownChanged,
                      self.viewChanged):
            shown.connect(self._display.changed)
        # Seen large with nothing checked, the bar acts on the photo on the screen.
        self._viewer.changed.connect(lambda: self._checks.count or self._actions.refresh())
        self._viewer.shownChanged.connect(self._actions.refresh)
        self._viewer.changed.connect(self._checks.soon)
        self._viewer.shownChanged.connect(self._checks.soon)
        for moved in (self._display.changed, self._viewer.changed, self.grid.currentRowChanged,
                      self.stateChanged, self.viewChanged):
            moved.connect(self._sheet.refresh)
            moved.connect(self._retouch.refresh)
        # Each presentation one can open on the page's photos (presentation/viewers.VIEWERS).
        self.presenters = {"slideshow": self._slideshow, "book": self._book}
        self._outputs = OutputsView(self, outputs)
        self.correcting = Correcting(self)  # « Corriger automatiquement ».
        self.taking_up = TakingUp(self)  # What was said of them there (quick/takingup.py).
        self._importing = Importing(self)  # From a card, a phone, a folder (quick/importing.py).
        self.safekeeping = Safekeeping(self)  # The backups of her work (quick/safekeeping.py).
        self.welcome = Welcome(self)  # The first launch (quick/welcome.py).
        self.updates = Updates(self)  # New versions of the application (quick/updates.py).
        self.fetching = Fetching(self)  # Photos on a server, brought when needed (quick/fetching.py).
        self.large_images.want = self.fetching.want
        for shown in (self._viewer.changed, self._slideshow.changed, self._book.changed, self._retouch.changed,
                      self._sheet.refresh):
            self.fetching.arrived.connect(shown)
        self.sending = Sending(self, sent)  # « Copier », « Joindre à un courriel ».
        # The pages that take photos, given or hers (presentation/links).
        self.links = Links(self.settings.value("links", ""), lambda said: self.settings.setValue("links", said))
        self.accounts = Accounts(self)  # A Nextcloud, linked.
        # Where its photos have their place here, once a folder of it is opened (core/cloudfiles).
        self.mirror = Mirror(online_files or default_cache_dir() / "en-ligne", lambda: self.accounts.clouds)
        library.reach = self.mirror.access
        self._send_window = SendWindow(self)  # Before a folder, a key, a zip, an account.
        self.versions = Versions(self)  # « Enregistrer comme version » (core/versions.py).
        # Looking at the photos, one per recogniser (quick/recognising.py).
        self.recognisers = {r.key: Recognising(self, r) for r in (recognition or ())}
        for work in self.recognisers.values():
            work.found.connect(self._found)
            work.found.connect(self._sheet.refresh)  # What it proposes on the photo shown.
        if self._grouping is not None:
            self._grouping.ready.connect(self._found)
            self._grouping.ready.connect(self._sheet.refresh)
        self.preparing = Preparing(library, [w for w in (library.faces if faces is not None else None, library.things) if w],
                                   lambda: any(w.running for w in self.recognisers.values()), self)
        self.preparing.ready.connect(self._sheet.refresh)
        for changed in (self.stateChanged, self.controller.progress, self.grid.scrolled):
            changed.connect(self.preparing.soon)
        self._preferences = PreferencesView(self)  # « Réglages ».
        self._help = HelpView(self)  # « Aide », « À propos ».
        self.sides = (self._preferences, self._help)  # The pages over this one, one at a time.
        self._tutorial = Tutorial(self)  # « Premiers gestes ».
        self._connect()
        self.set_view(self.view)

    def _connect(self) -> None:
        c, g = self.controller, self.grid
        c.selection_changed.connect(self._selection_changed)
        c.content_changed.connect(self._content_changed)
        c.marks_changed.connect(self._marks_changed)
        c.taken_up.connect(self._marks_changed)
        c.taken_up.connect(self._collections_changed)
        c.taken_up.connect(self._edits_changed)
        c.taken_up.connect(self._people_changed)
        c.analysed.connect(self._analysed)
        c.edits_changed.connect(self._edits_changed)
        c.collections_changed.connect(self._collections_changed)
        c.people_changed.connect(self._people_changed)
        c.things_changed.connect(self._things_changed)
        c.records_changed.connect(self._records_changed)
        c.progress.connect(self._progress.set)
        c.undo_stack.canUndoChanged.connect(self.undoChanged)
        c.undo_stack.undoTextChanged.connect(self.undoChanged)
        c.undo_stack.canUndoChanged.connect(self.stateChanged)
        g.toggle_one.connect(lambda key: c.toggle(key, self.selection))
        g.apply_selection.connect(lambda keys, text, gesture: c.set_selection(keys, text, gesture,
                                                                              self.selection))
        g.open_large.connect(self.open_large)
        g.drilled.connect(self._drill.down)
        g.modeChanged.connect(self._grid_mode_changed)
        g.trash_one.connect(lambda p: self._actions.run(Invocation("trash"), One((p,))))
        self._display.rowsChanged.connect(lambda: self.gridReset.emit(True))

    # -- the zones and services, for QML ----------------------------------------------

    display = Property(QObject, lambda self: self._display, constant=True)
    drill = Property(QObject, lambda self: self._drill, constant=True)
    episodes = Property(QObject, lambda self: self._episodes, constant=True)
    originals = Property(QObject, lambda self: self._originals, constant=True)
    column = Property(QObject, lambda self: self._column, constant=True)
    viewer = Property(QObject, lambda self: self._viewer, constant=True)
    slideshow = Property(QObject, lambda self: self._slideshow, constant=True)
    importing = Property(QObject, lambda self: self._importing, constant=True)
    book = Property(QObject, lambda self: self._book, constant=True)
    map = Property(QObject, lambda self: self._map, constant=True)
    backs = Property(QObject, lambda self: self._backs, constant=True)
    sheet = Property(QObject, lambda self: self._sheet, constant=True)
    retouch = Property(QObject, lambda self: self._retouch, constant=True)
    outputs = Property(QObject, lambda self: self._outputs, constant=True)
    proposals = Property(QObject, lambda self: self._proposals, constant=True)
    folders = Property(QObject, lambda self: self._folders, constant=True)

    # -- the tabs -------------------------------------------------------------------------

    @property
    def view(self) -> View:
        return self.perspective.view

    @view.setter
    def view(self, view: View) -> None:
        self.perspective.view = view

    @property
    def query(self) -> Query:
        return self.perspective.query

    @query.setter
    def query(self, query: Query) -> None:
        self.perspective.query = query
        self._drill.follow()  # A period's condition gone: back up the path.

    @property
    def selection(self) -> Selection:
        """The checks of the perspective shown: the photos' (the library's), or a kind of tag's."""
        return self.perspective.selection

    def _perspective(self, key: str) -> Perspective:
        """The perspective ``key``, made the first time (a kind of tag: its first view)."""
        found = self.perspectives.get(key)
        if found is None:
            found = self.perspectives[key] = Perspective(key, self.tag_view(key.split(":", 1)[1]))
        return found

    @property
    def shows_faces(self) -> bool:
        return self.view.source.shows_faces

    @Property(str, notify=tabChanged)
    def currentTab(self) -> str:
        return self.tab

    @Property(str, notify=tabChanged)
    def shownKind(self) -> str:
        """The kind of tag the page works on (« places », « events »), or « » on « Photos »."""
        return self.tag_kind if self.tab == "tags" else ""

    @property
    def topic(self):
        """What the kind of tag worked on lets one say (presentation/topics), or None on « Photos »."""
        return self.kind.topic if self.tab == "tags" else None

    @property
    def recognising(self) -> Recognising | None:
        """What recognises the kind of tag shown, if anything."""
        return next((w for w in self.recognisers.values() if w.recogniser.proposes_to == self.tag_kind), None)

    @property
    def kind(self):
        """What takes care of the kind of tag shown (presentation/kinds)."""
        return self.kinds.get(self.tag_kind)

    @Slot(str)
    def setTab(self, tab: str) -> None:
        if tab == self.tab or tab not in ("photos", "tags"):
            return
        self.tab = tab
        self.perspective = self._perspective(key_of(tab, self.tag_kind))
        self._suggestions.hide()
        self._column.entries = {}  # Another column.
        self.tabChanged.emit()
        self._show_view()  # As it was left: an episode opened there stays opened.

    def tag_view(self, kind: str) -> View:
        """What a kind of tag shows first (its ``first_source``: faces to name, things to confirm)."""
        return View(self.kinds[kind].first_source())

    def set_tag_kind(self, kind: str) -> None:
        if kind == self.tag_kind or kind not in {k.key for k in self.kinds.values() if k.ready}:
            return
        self.tag_kind = kind
        self._column.entries = {}
        self.tabChanged.emit()  # ``shownKind``.
        if self.tab == "tags":  # Its perspective, as it was left.
            self.perspective = self._perspective(key_of("tags", kind))
            self.set_view(self.view)

    def show_person_photos(self, person_id: str) -> None:
        """« Voir ses photos »: the tab « Photos », found by the filter « Personne : … »."""
        from photospaces.core.search import PersonCriterion
        person = self.library.people.get(person_id)
        if person is None:
            return
        self.setTab("photos")
        self.query = Query().add(PersonCriterion(person.id, person.name))
        self.set_view(View(AllSource()))

    def show_thing_photos(self, category: str) -> None:
        """The same, found by the filter « Objet : … »."""
        from photospaces.core.search import ThingCriterion
        thing = self.library.things.get(category)
        if thing is None:
            return
        self.setTab("photos")
        self.query = Query().add(ThingCriterion(thing.id, thing.name))
        self.set_view(View(AllSource()))

    def _found(self) -> None:
        if self.tab == "tags" or "Depicts.people" in self._attributes():  # Recognised on more photos.
            self.refresh()
        if self.tab == "tags":
            self._column.rebuild()

    @Slot()
    def stopWork(self) -> None:
        """« Arrêter » in the band: the recognisers' look (what is found stays), a correction, a copy (nothing done)."""
        self.correcting.stop()
        self.fetching.stop()
        self.sending.stop()
        self.importing.stop()
        self.taking_up.stop()
        self.updates.stop()
        for work in self.recognisers.values():
            work.stop()

    @Slot()
    def copy(self) -> None:
        """Ctrl+C: what is checked (or alone on the screen), else the current photo."""
        spec = find("copy")
        target = self.actions.bar_target(spec.verb.behind)
        if not spec.takes(target):
            current = self.grid.element(self.grid.current)
            if current is None or self.trash_mode:
                return
            target = One((self.view.source.photos_of([current])[0].path,))
        self.actions.run(Invocation(spec.id, "", spec.name), target)

    def present_view(self, presentation: str) -> None:
        """The view shown, by a presentation; an album or a rule as its view was kept."""
        collection = self.collection_of(self.view)
        self.presenters[presentation].open(
            [e.path for e in self.grid.members], None,
            collection.name if collection is not None else self.view.label,
            collection.id if collection is not None else None)

    def present_kept(self, collection_id: str, presentation: str) -> None:
        """An album or a rule itself, whatever is checked: as its view was kept."""
        collection = self.library.collections.get(collection_id)
        elements = View(CollectionSource(collection.id, collection.name)).elements(self.library)
        self.presenters[presentation].open([e.path for e in elements], None, collection.name, collection.id)

    def write_caption(self, album_id: str, path: Path) -> None:
        """Ask for a photo's words in an album (on the link: one album each)."""
        album, element = self.library.collections.get(album_id), self.library.get(path)
        if album is None or element is None:
            return
        before = self.library.collections.captions(album.id).get(element.id, "")
        self.questions.question(
            "name", "Légende", f"Ce que dit cette photo dans « {album.name} » :",
            "" if before or not COMMENTABLE.said(self.library, [element.id]) else
            "Laissez vide pour montrer son commentaire.",
            "Garder", "Ne rien faire", before,
            lambda ok, text: self.controller.set_caption(album.id, element.path, text)
            if ok and text.strip() != before else None)
    search = Property(QObject, lambda self: self._search, constant=True)
    checks = Property(QObject, lambda self: self._checks, constant=True)
    actions = Property(QObject, lambda self: self._actions, constant=True)
    assistant = Property(QObject, lambda self: self._assistant, constant=True)
    bar = Property(QObject, lambda self: self._actions.bar_zone, constant=True)
    questions = Property(QObject, lambda self: self._questions, constant=True)
    menus = Property(QObject, lambda self: self._menus, constant=True)
    suggestions = Property(QObject, lambda self: self._suggestions, constant=True)
    progress = Property(QObject, lambda self: self._progress, constant=True)
    preferences = Property(QObject, lambda self: self._preferences, constant=True)
    help = Property(QObject, lambda self: self._help, constant=True)
    tutorial = Property(QObject, lambda self: self._tutorial, constant=True)
    # One of them is shown: no photo to act on.
    aside = Property(bool, lambda self: any(s.shown for s in self.sides), notify=asideChanged)
    sendWindow = Property(QObject, lambda self: self._send_window, constant=True)
    notice = Property(QObject, lambda self: self._notice, constant=True)
    rows = Property(QObject, lambda self: self.grid, constant=True)

    # -- the view shown -----------------------------------------------------------------

    @property
    def trash_mode(self) -> bool:
        return self.view.source.in_trash

    def collection_of(self, view: View):
        collection_id = view.source.collection_id
        return self.library.collections.get(collection_id) if collection_id else None

    def set_view(self, view: View) -> None:
        self.view = view
        self._drill.forget()
        self._show_view()

    def _regrouping(self) -> None:
        """The person regroups or asks the episodes: out of an episode opened."""
        if self._drill.forget():
            self.refresh()
            self.searchChanged.emit()

    def _show_view(self) -> None:
        view = self.view
        self.grid.checks = not self.trash_mode  # The checks do not reach into the trash.
        self.grid.own_groups = view.source if view.source.keeps_order else None
        self.grid.by_episodes = view.source.by_episodes
        self.refresh(keep_position=False)
        self._column.chosen_changed()
        self.searchChanged.emit()
        self.displays.follow()

    @Slot(int)
    def showGroup(self, row: int) -> None:
        """A group's title clicked: only its photos (« Mois : juillet 2024 »),
        in place of what was asked of the same attribute."""
        group = self.grid.group_of(row)
        condition = group.condition if group is not None else None
        if condition is None:  # Faces alike: a group, not a criterion; a band of episodes.
            return
        kept = tuple(c for c in self.query.criteria if c.attribute != condition.attribute)
        self.set_query(Query(kept).add(condition))

    def set_query(self, query: Query) -> None:
        self.query = query
        self.refresh(keep_position=False)
        self.searchChanged.emit()
        self.displays.follow()

    def refresh(self, keep_position: bool = True) -> None:
        """Show the current view again; keep the current photo if asked."""
        current = self.grid.element(self.grid.current)
        source_elements = list(self.view.source.elements(self.library))  # Read once.
        elements = self.view.with_query(self.query).elements(self.library, source_elements)
        self.grid.versions, self.grid.copies, self.grid.under = {}, {}, {}
        if self.view.source.stacked:  # Originals under their version, copies under the one shown.
            elements, self.grid.versions = self._originals.apply(elements)
            self.grid.copies, self.grid.under = self._originals.originals.copies, self._originals.originals.under
        self.grid.set_elements(elements, current if keep_position else None)
        self.total = len(source_elements)
        self._analyse(source_elements)
        self._search.forget()
        self.gridReset.emit(keep_position)
        self.viewChanged.emit()
        self.stateChanged.emit()

    @Property(str, notify=viewChanged)
    def screen(self) -> str:
        """What the middle shows: « empty » (no folder yet), « nothing », « grid »."""
        if not self.library.roots:
            return "empty"
        return "grid" if self.grid.members else "nothing"

    @Property(str, notify=viewChanged)
    def nothingText(self) -> str:
        if self.query:
            what = "Aucun visage" if self.shows_faces else "Aucune photo"
            return f"{what} ne correspond à la recherche.\nRetirez un critère pour en voir plus."
        return self.view.source.empty_text(self.library)

    @Property(bool, notify=viewChanged)
    def trashMode(self) -> bool:
        return self.trash_mode

    @Slot()
    def showChecked(self) -> None:
        self.set_view(View(CheckedSource()))

    # -- seeing large: in this window (quick/viewer.py) ---------------------------------

    def open_large(self, path: Path) -> None:
        if self.trash_mode:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            return
        self.open_viewer(path, "one")

    # -- the displays of the page: « Grille | En grand | Carte », the same view --------------

    @property
    def display_kind(self) -> str:
        return self.displays.shown.key

    def show_as(self, kind: str) -> None:
        """Show the view as a grid, large (from the current photo, the last
        template chosen), on the map (warned first) or to retouch; the
        column, the search and the bars stay (quick/pagedisplays)."""
        display = self.displays.of(kind)
        if display is not None:
            self.displays.show(display)

    def _edits_changed(self) -> None:
        """A new recipe, a new image: in the big view, the strip and the grid's tiles."""
        self._viewer.marks_changed()
        self._viewer._strip.images_changed()
        self.grid.edits_changed()
        self.gridReset.emit(True)  # Its rows made again: the place kept.
        self.beside.soon()

    def _grid_mode_changed(self) -> None:
        """The grid shows another way (quick/gridmodes): if it cannot be in the
        display showing (the episodes, from « En grand »), the grid shows."""
        if self.displays.refused(self.displays.shown):
            self.displays.show(self.displays.grid)

    def display_refused(self, kind: str) -> str:
        """Why a display cannot show now (greyed, its reason said); "" if it can."""
        display = self.displays.of(kind)
        return self.displays.refused(display) if display is not None else ""

    def view_photos(self) -> list[Path]:
        return list(dict.fromkeys(e.path for e in self.view.source.photos_of(self.grid.members)))

    def open_viewer(self, start: Path | None, template: str) -> None:
        collection = self.collection_of(self.view)
        paths = list(dict.fromkeys(e.path for e in self.grid.members))  # A photo once, for its faces.
        self._viewer.open(paths, start, self.view.label, template,
                          collection.id if collection is not None else None)

    # -- undo -------------------------------------------------------------------------------

    @Slot()
    def undo(self) -> None:
        self.controller.undo_stack.undo()

    @Slot()
    def redo(self) -> None:
        self.controller.undo_stack.redo()

    @Property(bool, notify=undoChanged)
    def canUndo(self) -> bool:
        return self.controller.undo_stack.canUndo()

    @Property(str, notify=undoChanged)
    def undoTip(self) -> str:
        text = self.controller.undo_stack.undoText()
        return f"Annuler : {text} (Ctrl-Z)" if text else "Rien à annuler"

    # -- reactions to the controller ------------------------------------------------------

    def _selection_changed(self) -> None:
        # « Photos cochées » keeps what was unchecked until it is opened again:
        # nothing disappears under the user's hand, and a click puts it back.
        self.grid.marks_changed()
        self._viewer.marks_changed()
        self._map.marks_changed()
        self._column.rebuild()
        self.stateChanged.emit()

    def _content_changed(self) -> None:
        self.refresh()
        self._column.rebuild()
        self._viewer.update()
        self._map.update()
        self._slideshow.update()
        self._book.update()

    def _analyse(self, elements) -> None:
        """The attributes the search uses that are worked out from the files
        (core/origins.Computed): analysed in the background, if not yet."""
        from photospaces.core.origins import origin_of
        for key in self._attributes():
            origin = origin_of(key)
            if origin.kind == "computed":
                self.controller.analyse(key, origin, elements)

    def _analysed(self, key: str) -> None:
        """Results of an analysis: the photos found so far come in."""
        if key in self._attributes():
            self.refresh()

    def _attributes(self) -> frozenset[str]:
        """What the view's elements are found by: the search, and a rule's criteria."""
        return self.query.expression.attributes() | self.view.source.attributes(self.library)

    def _marks_changed(self) -> None:
        self._viewer.marks_changed()
        self._slideshow.update()  # A comment: its words under the photo.
        self._book.update()
        if self.query.follows_marks or self.view.source.follows_marks(self.library):
            self.refresh()  # « Note : au moins ★★ »: a photo may come in or go.
        else:
            self._search.forget()  # The counts of « Note ».
            self.grid.marks_changed()
            self.stateChanged.emit()

    def _collections_changed(self) -> None:
        self._search.forget()
        if self.query.follows_collections:  # Renamed, gone, or other photos now.
            self.query = self.query.followed(self.library.collections)
            self.searchChanged.emit()
            self.refresh()
        if self.view.source.collection_id is not None:
            collection = self.collection_of(self.view)
            if collection is None:  # Deleted.
                self.set_view(View(AllSource()))
                return
            self.view = View(CollectionSource(collection.id, collection.name), self.view.query)
            self.searchChanged.emit()
            self.refresh()
        self._column.rebuild()
        self._viewer.update()  # Its captions.
        self._map.update()
        self._slideshow.update()
        self._book.update()
        self.stateChanged.emit()

    def _records_changed(self) -> None:
        """A camera's owner, clock or name changed, or photos located: what shows them."""
        self._search.forget()
        source = self.view.source
        if source.subject is not None and about(self.library, source.subject) is None:  # Deleted.
            self.set_view(View(self.kind.first_source() if self.tab == "tags" else AllSource()))
        elif self.tab == "tags" or self.grid.summarised or {"Located.places", "Happened.events"} & self._attributes():
            self.refresh()
        self._column.rebuild()
        self._map.update()  # A place said: its point.
        self.stateChanged.emit()

    def _things_changed(self) -> None:
        """A thing confirmed or refused, a category made, moved, gone: its photos and the counts change."""
        self._search.forget()
        shown = self.view.source.thing
        if shown is not None and shown not in self.library.things.categories:  # Deleted.
            self.set_view(View(self.kind.first_source()))
        elif self.tab == "tags" or "Shows.things" in self._attributes():
            self.refresh()
        self._column.rebuild()
        self.stateChanged.emit()

    def _people_changed(self) -> None:
        """Someone named, renamed, or no longer on some photos."""
        self._search.forget()
        person_id = self.view.source.person_id
        if self.shows_faces and person_id is not None and self.library.people.get(person_id) is None:
            self.set_view(View(FacesSource("unnamed")))  # The naming undone.
        elif self.shows_faces:
            self.refresh()
        elif person_id is not None and self.library.people.get(person_id) is None:
            self.set_view(View(AllSource()))  # The naming undone.
        elif person_id is not None or "Depicts.people" in self._attributes():
            self.searchChanged.emit()
            self.refresh()
        self._column.rebuild()
        self.stateChanged.emit()

    # -- the end -------------------------------------------------------------------------

    @Slot()
    def benchDone(self) -> None:
        self.benchFinished.emit()

    def _writing_changed(self) -> None:
        """A disk's policy changed (or was undone): its line says it (quick/beside writes)."""
        self.column.rebuild()
        self.stateChanged.emit()

    def stop(self) -> None:
        self._tutorial.close()
        self.beside.stop()
        self._proposals.stop()
        self._slideshow.timer.stop()
        self._outputs.stop()
        self.correcting.batch.close()
        self.fetching.close()
        self.taking_up.close()
        self.updates.close()
        self.safekeeping.close()
        self.importing.close()
        self._folders.close()
        self.sending.close()
        self.accounts.close()
        self.versions.wait()  # Those asked for are written.
        self._outputs.wait()
        self.controller.stop()
        self.preparing.stop()
        if self._grouping is not None:
            self._grouping.stop()
