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

from PySide6.QtCore import Property, QObject, QSettings, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from photospaces.core import (
    AllSource, CheckedSource, CollectionCriterion, CollectionSource, FolderSource, Library,
    Query, View,
)
from photospaces.core.actions import Invocation, Target
from photospaces.core.naming import FaceIndex, FacesSource
from photospaces.core.perspectives import Perspective, key_of
from photospaces.quick.online import Online
from photospaces.core.selection import Selection
from photospaces.quick.controller import Controller
from photospaces.quick.text import plural

from .actions import Actions
from .checks import Checks
from .column import Column
from .display import Display
from .drill import Drill
from .originals import OriginalsShown
from .episodes import EpisodeMenu
from .grid import GridModel
from .gridmodes import EpisodesMode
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
from .sheet import Sheet
from .viewer import Viewer
from .questions import Questions
from .search import Search
from .suggestions import Suggestions



BATCH_MS = 10 * 60 * 1000  # « De temps en temps »: the recipes written every ten minutes.

class MainPage(QObject):
    viewChanged = Signal()  # The photos shown.
    searchChanged = Signal()  # The view or the query.
    stateChanged = Signal()  # Checks, marks, what the bar offers.
    undoChanged = Signal()
    folderDialog = Signal(str)  # Folder to start from.
    gridReset = Signal(bool)  # The rows changed; True: keep the place in the list.
    tabChanged = Signal()  # « Photos » or « Étiquettes ».
    benchFinished = Signal()

    def __init__(self, library: Library, keys: ThumbKeys | None = None,
                 settings: QSettings | None = None, parent=None, outputs: Path | None = None,
                 recognition=None, online=None, map_cache: Path | None = None, sidecars=None) -> None:
        """``outputs``: where PDFs and Web pages are written (by default the
        application's « Sorties », never next to the photos); ``recognition``:
        the recognisers the application made (core/recognition; without it,
        nothing is recognised); ``online``: the person's online services
        (core/online.OnlineServices; without them, nothing is sent)."""
        super().__init__(parent)
        self.library = library
        self.settings = settings if settings is not None else QSettings()
        self.controller = Controller(library, self, recognition)
        self.controller.reread.connect(self._reread)
        faces = recognition.get("faces") if recognition is not None else None
        if faces is not None:
            library.faces = FaceIndex(faces.cache, faces.provenance)  # The faces found, as members of views (core/naming).
        # Two tabs (decided 2026-12-20): « Photos », and « Étiquettes ». What one
        # works in is a perspective (core/perspectives): a view, its query, its
        # checks; one per tab and per kind of tag, kept as left; one undo stack.
        self.tab = "photos"
        self.perspective = Perspective("photos", View(AllSource()), Query(), library.selection)
        self.perspectives: dict[str, Perspective] = {"photos": self.perspective}
        # The kinds of tag the tab shows: those of the tree of tags (core/tags), ready when
        # something proposes to them; the other data (core/records); then all the tags (to come).
        proposed = {r.proposes_to for r in (recognition or ())}
        self._kinds = {k.key: k for k in (*library.tags, library.records)}
        self.tag_kinds = [(k.key, k.label, k.key in proposed or k.ready_alone) for k in library.tags] \
            + [("all", "Toutes les étiquettes", False), (library.records.key, library.records.label, True)]
        self.tag_kind = next((key for key, _, ready in self.tag_kinds if ready), self.tag_kinds[0][0])
        self._recognition = recognition
        self.keys = keys or ThumbKeys()
        self.keys.recipe_of = library.edits.shown  # The thumbnails as edited.
        self.keys.stamp_of = library.stamp  # Kept ones, for a disk unplugged.
        self.large_images = LargeImages(self.keys)
        self.grid = GridModel(lambda: self.selection, library.stars, self.keys, self, library.is_unplugged)
        self.grid.picture = self._face_picture
        self.grid.edited = library.edits.recipes  # A tile as its photo is edited.
        episodes = EpisodesMode(self.grid, library)  # A cell per episode (core/episodes).
        self.grid.offer(episodes)
        # The recipes beside the photos (core/sidecar.SidecarWriter): written a
        # moment after the last gesture, and when the application closes.
        self.sidecars = sidecars
        self._sidecar_timer = QTimer(self)
        self._sidecar_timer.setSingleShot(True)
        self._sidecar_timer.setInterval(2000)
        self._sidecar_timer.timeout.connect(self.write_sidecars)
        # « De temps en temps »: the disks whose policy says so, every few minutes (and at closing).
        self._batch_timer = QTimer(self)
        self._batch_timer.setInterval(BATCH_MS)
        self._batch_timer.timeout.connect(lambda: self.write_sidecars(("now", "batch")))
        self._batch_timer.start()
        self.controller.writing_changed.connect(self._writing_changed)
        self.controller.sidecars_differ.connect(self._sidecars_differ)
        self._differ_said: set[Path] = set()
        self.total = 0  # Elements of the view, before the query.
        # Services the zones use.
        self._questions = Questions(self)
        self.online = Online(self, online)  # « Chercher le lieu en ligne… » (quick/online.py).
        self._menus = Menus(self)
        self._suggestions = Suggestions(self)
        self._progress = Progress(self, self.controller.recognising)
        # The zones.
        self._originals = OriginalsShown(library, self.settings, self.grid, self)  # Under their version.
        self._originals.changed.connect(self.refresh)
        self._display = Display(self.settings, self.grid, self._menus, self._originals, self)
        self._drill = Drill(self, self._display, self)  # An episode's cell: its photos, and back (quick/drill.py).
        self._display.regrouping.connect(self._drill.forget)
        self._episodes = EpisodeMenu(self, episodes, self._drill, self)  # What the person says on a cell.
        self._column = Column(self)
        self._search = Search(self)
        self._checks = Checks(self)
        self._actions = Actions(self)
        self._viewer = Viewer(self, self.large_images)
        self._slideshow = SlideshowView(self, self.large_images)
        self._book = BookView(self, self.large_images)
        self._map = MapView(self, map_cache)  # « Carte »: the photos by their places.
        self._sheet = Sheet(self)  # « Fiche »: the current photo's facts, said and written.
        self._retouch = Retouch(self)  # « Retouche »: a display, the current photo and its tools.
        # « Grille | En grand | Carte »: one display at a time, the other closed when it opens.
        self._viewer.shownChanged.connect(lambda: self._viewer.shown and self._map.close())
        self._map.shownChanged.connect(lambda: self._map.shown and self._viewer.close())
        self._viewer.shownChanged.connect(lambda: self._viewer.shown or self._retouch.close())
        for shown in (self._viewer.shownChanged, self._map.shownChanged, self._retouch.shownChanged,
                      self.viewChanged):
            shown.connect(self._display.changed)
        for moved in (self._display.changed, self._viewer.changed, self.grid.currentRowChanged,
                      self.stateChanged, self.viewChanged):
            moved.connect(self._sheet.refresh)
            moved.connect(self._retouch.refresh)
        # Each presentation one can open on the page's photos (core/viewers.VIEWERS).
        self.presenters = {"slideshow": self._slideshow, "book": self._book}
        self._outputs = OutputsView(self, outputs)
        self.versions = Versions(self)  # « Enregistrer comme version » (core/versions.py).
        # Looking at the photos, one per recogniser (quick/recognising.py).
        self.recognisers = {r.key: Recognising(self, r) for r in (recognition or ())}
        for work in self.recognisers.values():
            work.found.connect(self._found)
            work.found.connect(self._sheet.refresh)  # What it proposes on the photo shown.
        self._connect()
        self.set_view(self.view)

    def _connect(self) -> None:
        c, g = self.controller, self.grid
        c.selection_changed.connect(self._selection_changed)
        c.content_changed.connect(self._content_changed)
        c.marks_changed.connect(self._marks_changed)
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
        g.trash_one.connect(lambda p: self._actions.run(Invocation("trash"), Target((p,), one=True)))
        self._display.rowsChanged.connect(lambda: self.gridReset.emit(True))

    # -- the zones and services, for QML ----------------------------------------------

    display = Property(QObject, lambda self: self._display, constant=True)
    drill = Property(QObject, lambda self: self._drill, constant=True)
    episodes = Property(QObject, lambda self: self._episodes, constant=True)
    originals = Property(QObject, lambda self: self._originals, constant=True)
    column = Property(QObject, lambda self: self._column, constant=True)
    viewer = Property(QObject, lambda self: self._viewer, constant=True)
    slideshow = Property(QObject, lambda self: self._slideshow, constant=True)
    book = Property(QObject, lambda self: self._book, constant=True)
    map = Property(QObject, lambda self: self._map, constant=True)
    sheet = Property(QObject, lambda self: self._sheet, constant=True)
    retouch = Property(QObject, lambda self: self._retouch, constant=True)
    outputs = Property(QObject, lambda self: self._outputs, constant=True)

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
    def recognising(self) -> Recognising | None:
        """What recognises the kind of tag shown, if anything."""
        return next((w for w in self.recognisers.values() if w.recogniser.proposes_to == self.tag_kind), None)

    @property
    def kind(self):
        """What takes care of the kind of tag shown (core/tags.TagKind)."""
        return self._kinds.get(self.tag_kind)

    @Slot(str)
    def setTab(self, tab: str) -> None:
        if tab == self.tab or tab not in ("photos", "tags"):
            return
        self.tab = tab
        self.perspective = self._perspective(key_of(tab, self.tag_kind))
        self._suggestions.hide()
        self._column.entries = {}  # Another column.
        self.tabChanged.emit()
        self.set_view(self.view)

    def tag_view(self, kind: str) -> View:
        """What a kind of tag shows first (its ``first_source``: faces to name, things to confirm)."""
        recogniser = next((r for r in (self._recognition or ()) if r.proposes_to == kind), None)
        return View(self._kinds[kind].first_source(recogniser))

    def set_tag_kind(self, kind: str) -> None:
        if kind == self.tag_kind or kind not in {key for key, _, ready in self.tag_kinds if ready}:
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

    def _face_picture(self, member) -> str:
        """A member's picture: a face's extract, or (a camera) its photo's thumbnail."""
        if not hasattr(member, "region"):
            return self.keys.address(member.element.path)
        x, y, w, h = member.region
        return f"image://face/{self.keys(member.element.path)}/{x:.4f},{y:.4f},{w:.4f},{h:.4f}"

    def _found(self) -> None:
        if self.tab == "tags":
            self.refresh()
            self._column.rebuild()

    @Slot()
    def stopWork(self) -> None:
        """« Arrêter » in the band: the recognisers' look (what is found stays)."""
        for work in self.recognisers.values():
            work.stop()

    def present_view(self, presentation: str) -> None:
        """The view shown, by a presentation; an album or a rule as its view was kept."""
        collection = self.collection_of(self.view)
        self.presenters[presentation].open(
            [e.path for e in self.grid.members], None,
            collection.name if collection is not None else self.view.label,
            collection.id if collection is not None else None)

    def write_caption(self, album_id: str, path: Path) -> None:
        """Ask for a photo's words in an album (on the link: one album each)."""
        album, element = self.library.collections.get(album_id), self.library.get(path)
        if album is None or element is None:
            return
        before = self.library.collections.captions(album.id).get(element.id, "")
        self.questions.question(
            "name", "Légende", f"Ce que dit cette photo dans « {album.name} » :", "",
            "Garder", "Ne rien faire", before,
            lambda ok, text: self.controller.set_caption(album.id, element.path, text)
            if ok and text.strip() != before else None)
    search = Property(QObject, lambda self: self._search, constant=True)
    checks = Property(QObject, lambda self: self._checks, constant=True)
    actions = Property(QObject, lambda self: self._actions, constant=True)
    questions = Property(QObject, lambda self: self._questions, constant=True)
    menus = Property(QObject, lambda self: self._menus, constant=True)
    suggestions = Property(QObject, lambda self: self._suggestions, constant=True)
    progress = Property(QObject, lambda self: self._progress, constant=True)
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
        self.grid.checks = not self.trash_mode  # The checks do not reach into the trash.
        self.grid.own_groups = view.source if view.source.keeps_order else None
        self.refresh(keep_position=False)
        self._column.chosen_changed()
        self.searchChanged.emit()
        self._follow_view()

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
        self._follow_view()

    def refresh(self, keep_position: bool = True) -> None:
        """Show the current view again; keep the current photo if asked."""
        current = self.grid.element(self.grid.current)
        source_elements = list(self.view.source.elements(self.library))  # Read once.
        elements = self.view.with_query(self.query).elements(self.library, source_elements)
        elements, self.grid.versions = self._originals.apply(elements)  # Originals under their version.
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

    # -- folders ------------------------------------------------------------------------

    @Slot()
    def askFolder(self) -> None:
        start = self.library.roots[-1].parent if self.library.roots else Path.home()
        self.folderDialog.emit(QUrl.fromLocalFile(str(start)).toString())

    @Slot(str)
    def openFolderUrl(self, url: str) -> None:
        path = QUrl(url).toLocalFile() if "://" in url else url
        if path:
            self.open_folder(Path(path))

    def open_folder(self, folder: Path, show: bool = True) -> None:
        if not folder.is_dir():
            return
        root = self.controller.open_folder(folder)
        self.save_folders()
        if root is not None and show:
            self.set_view(View(FolderSource(root)))
        else:
            self.refresh()
            self._column.rebuild()

    def restore_folders(self) -> None:
        folders = self.settings.value("folders", []) or []
        if isinstance(folders, str):
            folders = [folders]
        for folder in folders:
            if Path(folder).is_dir():
                self.controller.open_folder(Path(folder))
        self.set_view(self.view)

    def save_folders(self) -> None:
        self.settings.setValue("folders", [str(r) for r in self.library.roots])

    # -- seeing large: in this window (quick/viewer.py) ---------------------------------

    def open_large(self, path: Path) -> None:
        if self.trash_mode:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            return
        self._open_viewer(path, "one")

    # -- the displays of the page: « Grille | En grand | Carte », the same view --------------

    @property
    def display_kind(self) -> str:
        if self._viewer.shown:
            return "retouch" if self._retouch.on else "large"
        if self._map.shown:
            return "map"
        return "grid"

    def show_as(self, kind: str) -> None:
        """Show the view as a grid, large (from the current photo, the last
        template chosen) or on the map (warned first); the column, the search
        and the bars stay."""
        if kind == self.display_kind or self.display_refused(kind):
            return
        if kind == "retouch":
            self._retouch.open()
        elif kind == "large" and self.display_kind == "retouch":
            self._retouch.close()
        elif kind == "grid":
            self._viewer.close()
            self._map.close()
        elif kind == "large":
            current = self.grid.element(self.grid.current)
            if current is None or self.trash_mode:
                return
            self._open_viewer(current.path, "")
        elif kind == "map":
            paths = self._view_photos()
            if paths:
                self._map.open(paths, self.view.label)  # Warned first.

    def _edits_changed(self) -> None:
        """A new recipe, a new image: in the big view, the strip and the grid's tiles."""
        self._viewer.marks_changed()
        self._viewer._strip.images_changed()
        self.grid.edits_changed()
        if self.sidecars is not None:
            self._sidecar_timer.start()

    def _grid_mode_changed(self) -> None:
        """The grid shows another way (quick/gridmodes): if it cannot be in the
        display showing (the episodes, from « En grand »), the grid shows."""
        if self.display_kind not in self.grid.mode.displays:
            self.show_as("grid")

    def display_refused(self, kind: str) -> str:
        """Why a display cannot show now (greyed, its reason said); "" if it can."""
        if kind not in self.grid.mode.displays:
            return self.grid.mode.elsewhere
        if kind == "retouch":
            if self.display_kind == "map":
                return "La carte n'a pas de photo courante : passez par « Grille » ou « En grand »"
            if self.trash_mode or not self.grid.members:
                return "Aucune photo à retoucher ici"
        return ""

    def _view_photos(self) -> list[Path]:
        return list(dict.fromkeys(e.path for e in self.view.source.photos_of(self.grid.members)))

    def _open_viewer(self, start: Path | None, template: str) -> None:
        collection = self.collection_of(self.view)
        paths = list(dict.fromkeys(e.path for e in self.grid.members))  # A photo once, for its faces.
        self._viewer.open(paths, start, self.view.label, template,
                          collection.id if collection is not None else None)

    def _follow_view(self) -> None:
        """Another view or search: the display shown shows it in its turn."""
        if self._viewer.shown:
            if self.trash_mode or not self.grid.members:
                self._viewer.close()
            else:
                current = self.grid.element(self.grid.current)
                self._open_viewer(current.path if current is not None else None, self._viewer.template)
        elif self._map.shown:
            paths = self._view_photos()
            if paths:
                self._map.show(paths, self.view.label)
            else:
                self._map.close()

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
        if self.tab == "tags" or self.grid.summarised or {"Located.places", "Happened.events"} & self._attributes():
            self.refresh()
        self._column.rebuild()
        self._map.update()  # A place said: its point.
        self.stateChanged.emit()

    def _things_changed(self) -> None:
        """A thing confirmed or refused: its photos and the counts change."""
        self._search.forget()
        if self.tab == "tags" or "Shows.things" in self._attributes():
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

    def _reread(self, root: Path, moved: int, differing: list) -> None:
        """A folder read again (« Relire le dossier »): what was found, said."""
        said = []
        if moved:
            said.append(f"{plural(moved, 'photo')} déplacée{'s' if moved > 1 else ''} ou "
                        f"renommée{'s' if moved > 1 else ''} : retrouvée{'s' if moved > 1 else ''}, "
                        "avec leur travail (notes, albums, retouches).")
        if differing:
            n = len(differing)
            said.append(f"{plural(n, 'photo')} ne {'sont' if n > 1 else 'est'} plus "
                        f"{'celles' if n > 1 else 'celle'} qu'on connaissait : même nom, mais une autre "
                        "date de prise de vue. Ce que vous y aviez fait les suit encore : regardez-les.")
        names = ", ".join(p.name for p in differing[:8]) + (" …" if len(differing) > 8 else "")
        self.questions.tell("Dossier relu", f"« {root.name} » a été relu. "
                            + (" ".join(said) if said else "Rien n'a changé."), names)

    def _sidecars_differ(self, photos: list) -> None:
        """Recipes beside photos that are not the universe's: said once each, unless
        ours waits to be written (it will make them alike)."""
        waiting = self.sidecars.pending() if self.sidecars is not None else set()
        new = [p for p in photos if p not in self._differ_said
               and (self.library.get(p) is None or self.library.get(p).id not in waiting)]
        if not new:
            return
        self._differ_said.update(new)
        n = len(new)
        self.questions.tell(
            "Retouches différentes",
            (f"La retouche de {n} photos n'est pas la même dans leur fichier XMP" if n > 1 else
             "La retouche d'une photo n'est pas la même dans son fichier XMP")
            + " : un autre logiciel ou un autre ordinateur l'a changée. La photothèque garde la sienne.",
            ", ".join(p.name for p in new[:10]) + (f" … et {n - 10} autres" if n > 10 else ""))

    def _writing_changed(self) -> None:
        """A disk's policy changed (or was undone): a disk that writes now takes
        all its recipes; « Aussitôt »: written at once."""
        if self.sidecars is not None:
            for root in self.library.roots:
                if self.library.writing_of_root(root) != "off":
                    self.sidecars.take_volume(self.library.volume_of(root))
            self.write_sidecars()
        self.column.rebuild()
        self.stateChanged.emit()

    def write_sidecars(self, when: tuple[str, ...] = ("now",)) -> int:
        """The recipes changed since the last write, in their sidecars, on the
        disks whose policy is in ``when``; what could not be written is said
        once (the recipe stays in the universe). Returns how many were written."""
        if self.sidecars is None:
            return 0
        self._sidecar_timer.stop()
        known = set(self.sidecars.failed)
        written = self.sidecars.flush(when)
        new = sorted(set(self.sidecars.failed) - known)
        if new:
            n = len(new)
            self.questions.tell(
                "Retouche gardée",
                (f"La retouche de {n} photos est gardée dans la photothèque, mais n'a pas pu être écrite "
                 "à côté des photos." if n > 1 else
                 "La retouche est gardée dans la photothèque, mais n'a pas pu être écrite à côté de la photo."),
                "\n".join(f"{p.name} : {self.sidecars.failed[p]}" for p in new[:10])
                + (f"\n… et {n - 10} autres" if n > 10 else ""))
        return written

    def stop(self) -> None:
        self._batch_timer.stop()
        self.write_sidecars(("now", "batch"))  # Closing: « De temps en temps » too.
        self._slideshow.timer.stop()
        self._outputs.stop()
        self._outputs.wait()
        self.controller.stop()
