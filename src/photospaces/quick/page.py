"""The main page, for QML: it puts the zones together and holds what they
share, the view shown (source + query) and the grid.

Each zone is its own object, with its own state, exposed as a property
of the page: ``display`` (text and photos' size), ``column`` (the views),
``search`` (the bar), ``checks`` (the bottom bar's count), ``actions``
(buttons, action line, menus of actions); and the services they use:
``questions`` to the person, ``menus``, ``suggestions``, ``progress``.
Every change goes through the same ``Controller`` and its undo stack as
``ui/``.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, QSettings, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from photospaces.core import (
    AllSource, CheckedSource, CollectionCriterion, CollectionSource, FolderSource, Library,
    Query, RecentSource, TrashSource, View,
)
from photospaces.core.actions import Invocation, Target
from photospaces.core.search import NotCriterion
from photospaces.ui.controller import Controller

from .actions import Actions
from .checks import Checks
from .column import Column
from .display import Display
from .grid import GridModel
from .menus import Menus
from .progress import Progress
from .providers import ThumbKeys
from .questions import Questions
from .search import Search
from .suggestions import Suggestions


class MainPage(QObject):
    viewChanged = Signal()  # The photos shown.
    searchChanged = Signal()  # The view or the query.
    stateChanged = Signal()  # Checks, marks, what the bar offers.
    undoChanged = Signal()
    folderDialog = Signal(str)  # Folder to start from.
    gridReset = Signal(bool)  # The rows changed; True: keep the place in the list.
    benchFinished = Signal()

    def __init__(self, library: Library, keys: ThumbKeys | None = None,
                 settings: QSettings | None = None, parent=None) -> None:
        super().__init__(parent)
        self.library = library
        self.settings = settings if settings is not None else QSettings()
        self.controller = Controller(library, self)
        self.keys = keys or ThumbKeys()
        self.grid = GridModel(lambda: self.library.selection, library.is_favorite, self.keys, self)
        self.view = View(AllSource())
        self.query = Query()
        self.total = 0  # Elements of the view, before the query.
        self.big_view = None
        # Services the zones use.
        self._questions = Questions(self)
        self._menus = Menus(self)
        self._suggestions = Suggestions(self)
        self._progress = Progress(self)
        # The zones.
        self._display = Display(self.settings, self.grid, self)
        self._column = Column(self)
        self._search = Search(self)
        self._checks = Checks(self)
        self._actions = Actions(self)
        self._connect()
        self.set_view(self.view)

    def _connect(self) -> None:
        c, g = self.controller, self.grid
        c.selection_changed.connect(self._selection_changed)
        c.content_changed.connect(self._content_changed)
        c.marks_changed.connect(self._marks_changed)
        c.collections_changed.connect(self._collections_changed)
        c.progress.connect(self._progress.set)
        c.undo_stack.canUndoChanged.connect(self.undoChanged)
        c.undo_stack.undoTextChanged.connect(self.undoChanged)
        c.undo_stack.canUndoChanged.connect(self.stateChanged)
        g.toggle_one.connect(c.toggle)
        g.apply_selection.connect(c.set_selection)
        g.open_large.connect(self.open_large)
        g.trash_one.connect(lambda p: self._actions.run(Invocation("trash"), Target((p,), one=True)))
        self._display.rowsChanged.connect(lambda: self.gridReset.emit(True))

    # -- the zones and services, for QML ----------------------------------------------

    display = Property(QObject, lambda self: self._display, constant=True)
    column = Property(QObject, lambda self: self._column, constant=True)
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
        return isinstance(self.view.source, TrashSource)

    def collection_of(self, view: View):
        if isinstance(view.source, CollectionSource):
            return self.library.collections.get(view.source.collection_id)
        return None

    def set_view(self, view: View) -> None:
        self.view = view
        self.grid.trash_mode = self.trash_mode
        self.refresh(keep_position=False)
        self._column.rebuild()
        self.searchChanged.emit()

    def set_query(self, query: Query) -> None:
        self.query = query
        self.refresh(keep_position=False)
        self.searchChanged.emit()

    def refresh(self, keep_position: bool = True) -> None:
        """Show the current view again; keep the current photo if asked."""
        current = self.grid.element(self.grid.current)
        elements = self.view.with_query(self.query).elements(self.library)
        self.grid.set_elements(elements, current.path if keep_position and current else None)
        self.total = len(list(self.view.source.elements(self.library)))
        self._search.forget()
        self.gridReset.emit(keep_position)
        self.viewChanged.emit()
        self.stateChanged.emit()

    @Property(str, notify=viewChanged)
    def screen(self) -> str:
        """What the middle shows: « empty » (no folder yet), « nothing », « grid »."""
        if not self.library.roots:
            return "empty"
        return "grid" if self.grid.elements else "nothing"

    @Property(str, notify=viewChanged)
    def nothingText(self) -> str:
        if self.query:
            return "Aucune photo ne correspond à la recherche.\nRetirez un critère pour en voir plus."
        if self.trash_mode:
            return "La corbeille est vide."
        if isinstance(self.view.source, CheckedSource):
            return "Aucune photo cochée.\nCliquez sur la pastille ronde d'une photo pour la cocher."
        if isinstance(self.view.source, RecentSource):
            return "Aucune photo ajoutée ces 30 derniers jours."
        return "Ce dossier ne contient aucun fichier."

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

    # -- seeing large (still the Widgets viewer, until its QML turn) ------------------

    def open_large(self, path: Path) -> None:
        if self.trash_mode:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            return
        self._show_big([e.path for e in self.grid.elements], path, self.view.label, per_page=1)

    def _show_big(self, paths: list[Path], start: Path | None, title: str,
                  per_page: int | None = None) -> None:
        from PySide6.QtCore import Qt

        from photospaces.ui.viewer import BigView

        big = BigView(self.controller, paths, start, title, None, per_page=per_page)
        big.setWindowModality(Qt.WindowModality.ApplicationModal)
        big.finished.connect(lambda _: self._big_closed(big))
        self.big_view = big
        big.showMaximized()

    def _big_closed(self, big) -> None:
        if big.first is not None:  # Come back on the last photo seen.
            self.grid.set_current(self.grid.index_of(big.first))
        self.big_view = None
        big.deleteLater()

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
        self._column.rebuild()
        self.stateChanged.emit()

    def _content_changed(self) -> None:
        self.refresh()
        self._column.rebuild()

    def _marks_changed(self) -> None:
        self.grid.marks_changed()
        self.stateChanged.emit()

    def _collections_changed(self) -> None:
        self._search.forget()
        query = self._current_collection_tags()
        if query is not None:
            self.query = query
            self.searchChanged.emit()
            self.refresh()
        elif any(isinstance(c, (CollectionCriterion, NotCriterion)) for c in self.query.criteria):
            self.refresh()  # An album in the search gained or lost photos.
        if isinstance(self.view.source, CollectionSource):
            collection = self.collection_of(self.view)
            if collection is None:  # Deleted.
                self.set_view(View(AllSource()))
                return
            self.view = View(CollectionSource(collection.id, collection.name), self.view.query)
            self.searchChanged.emit()
            self.refresh()
        self._column.rebuild()
        self.stateChanged.emit()

    def _current_collection_tags(self) -> Query | None:
        """The query with collection tags renamed, and those of deleted
        collections gone; None if nothing changes."""
        store = self.library.collections

        def updated(criterion):
            if isinstance(criterion, NotCriterion):
                inner = updated(criterion.inner)
                return NotCriterion(inner) if inner is not None else None
            if isinstance(criterion, CollectionCriterion):
                collection = store.get(criterion.collection_id)
                if collection is None:
                    return None
                return CollectionCriterion(collection.id, collection.name, collection.is_album)
            return criterion

        criteria = tuple(c for c in map(updated, self.query.criteria) if c is not None)
        if [c.label for c in criteria] == [c.label for c in self.query.criteria]:
            return None
        return Query(criteria)

    # -- the end -------------------------------------------------------------------------

    @Slot()
    def benchDone(self) -> None:
        self.benchFinished.emit()

    def stop(self) -> None:
        self.controller.stop()
