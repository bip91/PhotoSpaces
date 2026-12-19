"""The single window: views on the left, search on top, the grid in the
middle, the selection and its verbs at the bottom."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QSettings, QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from photospaces.core import (
    AllSource, CheckedSource, CollectionCriterion, CollectionSource, FolderCriterion, FolderSource,
    Library, NotCriterion, Query,
    RecentSource, ThumbnailCache, TrashSource, View,
)

from photospaces.core import traits
from photospaces.core.actions import ActionContext, ActionSuggester, Invocation, remember
from photospaces.core.suggest import Suggester
from photospaces.core.views import collection_members

from .controller import Controller
from .grid import GridModel, GridView
from .panels import ActionBar, ProgressStrip, SearchBar, ViewsPanel
from .text import number, plural, short_date
from .viewer import BigView
from .workers import ThumbnailLoader

FONT_SIZES = (14, 15, 16, 18, 20, 22)
DEFAULT_FONT_SIZE = 16


def view_key(view: View) -> str:
    """The view's line in the left column."""
    return view.source.key


def view_tag(view: View) -> str | None:
    """The tag that stands for the view in the search bar; None for all photos."""
    source = view.source
    if isinstance(source, AllSource):
        return None
    if isinstance(source, FolderSource):
        return f"Dossier : {source.folder.name}"
    return view.label


def collection_tag(collection) -> str:
    return f"{'Album' if collection.is_album else 'Règle'} : {collection.name}"


class MainWindow(QMainWindow):
    def __init__(self, library: Library, thumbnails: ThumbnailCache) -> None:
        super().__init__()
        self.setWindowTitle("Photothèque")
        self.settings = QSettings()
        self.library = library
        self.controller = Controller(library, self)
        self.loader = ThumbnailLoader(thumbnails, parent=self)
        self.view = View(AllSource())
        self.query = Query()
        self._big_view: BigView | None = None

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        # As the mockup: a band across the top, the bar across the bottom, the
        # column of views and the photos between them.
        main = QVBoxLayout(central)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        self.panel = ViewsPanel()
        self.panel.view_chosen.connect(self.set_view)
        self.panel.open_folder.connect(self.ask_folder)
        self.panel.close_folder.connect(self.close_folder)

        top = QWidget()
        top.setObjectName("topBar")
        top.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        top_layout = QHBoxLayout(top)
        top_layout.setContentsMargins(20, 10, 20, 10)
        top_layout.setSpacing(12)
        title = QLabel("Photothèque")
        title.setObjectName("appTitle")
        title.setFixedWidth(self.panel.width() - 32)  # Above the column of views.
        top_layout.addWidget(title)
        self.search = SearchBar()
        self.search.query_changed.connect(self.set_query)
        self._suggester: Suggester | None = None
        self.search.suggester_provider = self.suggester
        # The view chosen on the left is the first tag; its cross searches everywhere.
        self.search.view_removed.connect(lambda: self.set_view(View(AllSource())))
        self.search.cleared.connect(lambda: self.set_view(View(AllSource())))
        top_layout.addWidget(self.search, 1)
        self.undo_button = QPushButton("Annuler")
        self.undo_button.setAccessibleName("Annuler la dernière action")
        self.undo_button.clicked.connect(self.controller.undo_stack.undo)
        top_layout.addWidget(self.undo_button)
        smaller = QPushButton("A−")
        smaller.setObjectName("quiet")
        smaller.setToolTip("Texte plus petit")
        smaller.setAccessibleName("Texte plus petit")
        smaller.clicked.connect(lambda: self.change_font_size(-1))
        top_layout.addWidget(smaller)
        bigger = QPushButton("A+")
        bigger.setObjectName("quiet")
        bigger.setToolTip("Texte plus grand")
        bigger.setAccessibleName("Texte plus grand")
        bigger.clicked.connect(lambda: self.change_font_size(1))
        top_layout.addWidget(bigger)
        main.addWidget(top)
        self.progress = ProgressStrip()
        main.addWidget(self.progress)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.panel)
        main.addLayout(body, 1)

        self.stack = QStackedWidget()
        self.empty = self._make_empty_page()
        self.stack.addWidget(self.empty)
        self.grid = GridView(self.loader, lambda: self.library.selection, self.library.is_favorite)
        self.model = GridModel(self.grid)  # Destroyed after the view, never before.
        self.grid.setModel(self.model)
        self.stack.addWidget(self.grid)
        self.nothing = QLabel()
        self.nothing.setObjectName("muted")
        self.nothing.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.nothing.setWordWrap(True)
        self.stack.addWidget(self.nothing)
        body.addWidget(self.stack, 1)

        self.actions = ActionBar()
        main.addWidget(self.actions)

        self._connect()
        self._update_undo()
        self.set_view(self.view)

    def _make_empty_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addStretch()
        text = QLabel("Pour commencer, choisissez le dossier où sont vos photos.\n"
                      "Elles restent où elles sont : rien n'est copié ni modifié.")
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(text)
        button = QPushButton("Ouvrir un dossier…")
        button.setObjectName("primary")
        button.setMinimumHeight(48)
        button.clicked.connect(self.ask_folder)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button)
        row.addStretch()
        layout.addLayout(row)
        layout.addStretch()
        return page

    def _connect(self) -> None:
        c = self.controller
        c.selection_changed.connect(self._selection_changed)
        c.content_changed.connect(self._content_changed)
        c.marks_changed.connect(self._marks_changed)
        c.collections_changed.connect(self._collections_changed)
        self.panel.rename_collection.connect(self.rename_collection)
        self.panel.delete_collection.connect(self.delete_collection)
        self.search.save_search.connect(self.save_search)
        c.progress.connect(self.progress.set_progress)
        stack = c.undo_stack
        stack.canUndoChanged.connect(self._update_undo)
        stack.undoTextChanged.connect(self._update_undo)

        undo = QShortcut(QKeySequence.StandardKey.Undo, self)
        undo.setContext(Qt.ShortcutContext.ApplicationShortcut)
        undo.activated.connect(stack.undo)
        redo = QShortcut(QKeySequence.StandardKey.Redo, self)
        redo.setContext(Qt.ShortcutContext.ApplicationShortcut)
        redo.activated.connect(stack.redo)
        to_actions = QShortcut(QKeySequence("Ctrl+K"), self)
        to_actions.setContext(Qt.ShortcutContext.ApplicationShortcut)
        to_actions.activated.connect(lambda: self.actions.action_line.input.setFocus())

        g = self.grid
        g.toggle_one.connect(c.toggle)
        g.apply_selection.connect(c.set_selection)
        g.favorite_one.connect(lambda p: c.set_favorite([p], not self.library.is_favorite(p)))
        g.trash_one.connect(lambda p: self.trash([p]))
        g.restore_one.connect(lambda p: self.restore([p]))
        g.open_large.connect(self.open_large)
        g.more.connect(self.more_menu)
        g.day_clicked.connect(self._day_clicked)

        a = self.actions
        a.check_all.connect(lambda: c.check_all(e.path for e in self.model.elements()))
        a.invert.connect(lambda: c.invert(e.path for e in self.model.elements()))
        a.clear.connect(c.clear_selection)
        a.show_checked.connect(lambda: self.panel.select("checked"))
        a.large.connect(self.open_checked_large)
        a.favorite.connect(self.favorite_checked)
        a.trash.connect(lambda: self.trash(list(self.library.selection)))
        a.restore.connect(lambda: self.restore(None))
        a.empty_trash.connect(self.empty_trash)
        a.add_to_album.connect(self.add_to_album)
        a.remove_from_album.connect(self.remove_checked_from_album)
        a.action_line.suggester_provider = self.action_suggester
        a.action_line.run.connect(self.run_action)
        self.action_history = self._load_action_history()

    # -- views --------------------------------------------------------------

    @property
    def trash_mode(self) -> bool:
        return isinstance(self.view.source, TrashSource)

    def set_view(self, view: View) -> None:
        self.view = view
        self.loader.cancel_pending()
        source = view.source
        self.search.can_save = not isinstance(source, TrashSource) and not (
            isinstance(source, CollectionSource) and self._collection_of(view).is_album)
        collection = self._collection_of(view)
        self.search.set_view_label(collection_tag(collection) if collection else view_tag(view))
        self.grid.trash_mode = self.trash_mode
        self.refresh(keep_position=False)
        self.panel.rebuild(self.library, view_key(view))

    def set_query(self, query: Query) -> None:
        self.query = query
        self.loader.cancel_pending()
        self.refresh(keep_position=False)

    def refresh(self, keep_position: bool = True) -> None:
        """Show the current view again, keeping the current photo and the scroll."""
        current = self.grid.current_element()
        scroll = self.grid.verticalScrollBar().value()
        # Where the current photo is on screen, to put it back at the same place
        # if the photos have been reordered (dates read in the background).
        old_top = None
        if current is not None:
            rect = self.grid.visualRect(self.model.index_of(current.path))
            if rect.intersects(self.grid.viewport().rect()):
                old_top = rect.top()
        elements = self.view.with_query(self.query).elements(self.library)
        self.model.set_elements(elements)
        self._suggester = None  # Made again, from these elements, at the next keystroke.
        self.search.set_count(len(elements), len(list(self.view.source.elements(self.library))))
        if not self.library.roots:
            self.stack.setCurrentWidget(self.empty)
        elif not elements:
            self.nothing.setText(self._nothing_text())
            self.stack.setCurrentWidget(self.nothing)
        else:
            self.stack.setCurrentWidget(self.grid)
        if keep_position:
            index = self.model.index_of(current.path) if current is not None else None
            if index is not None and index.isValid():
                self.grid.setCurrentIndex(index)
            QTimer.singleShot(0, lambda: self._restore_position(index, old_top, scroll))
        else:
            first = next((i for i, r in enumerate(self.model.rows) if not r.is_header), None)
            if first is not None:
                self.grid.setCurrentIndex(self.model.index(first))
            self.grid.scrollToTop()
        self._update_actions()

    def suggester(self) -> Suggester:
        """Suggestions count among the photos shown now."""
        if self._suggester is None:
            # Albums with their photos (a read of their links); rules unbound:
            # their photos are looked for when chosen, not to count them.
            collections = [
                CollectionCriterion(c.id, c.name, c.is_album,
                                    collection_members(self.library, c.id) if c.is_album else frozenset())
                for c in self.library.collections
            ]
            elements = self.model.elements()
            self._suggester = Suggester(elements, collections,
                                        traits.element_traits(self.library, elements))
        return self._suggester

    def _restore_position(self, index, old_top: int | None, scroll: int) -> None:
        bar = self.grid.verticalScrollBar()
        if index is not None and index.isValid() and old_top is not None:
            self.grid.doItemsLayout()
            bar.setValue(bar.value() + self.grid.visualRect(index).top() - old_top)
        else:
            bar.setValue(scroll)

    def _nothing_text(self) -> str:
        if self.query:
            return "Aucune photo ne correspond à la recherche.\nRetirez un critère pour en voir plus."
        if self.trash_mode:
            return "La corbeille est vide."
        if isinstance(self.view.source, CheckedSource):
            return "Aucune photo cochée.\nCliquez sur la pastille ronde d'une photo pour la cocher."
        if isinstance(self.view.source, RecentSource):
            return "Aucune photo ajoutée ces 30 derniers jours."
        return "Ce dossier ne contient aucun fichier."

    def _update_actions(self) -> None:
        selection = self.library.selection
        shown = [e.path for e in self.model.elements()]
        checked = [p for p in selection if self.library.get(p) is not None]
        all_favorite = bool(checked) and all(self.library.is_favorite(p) for p in checked)
        self.actions.update_state(len(checked), selection.count_outside(shown), all_favorite,
                                  self.trash_mode, self.library.trash_count())
        current = self._collection_of(self.view)
        self.actions.set_albums(self.library.collections.albums(),
                                current.id if current is not None and current.is_album else None)
        if hasattr(self, "action_history"):
            self.actions.action_line.refresh()

    def _update_undo(self, *_args) -> None:
        stack = self.controller.undo_stack
        self.undo_button.setEnabled(stack.canUndo())
        text = stack.undoText()
        self.undo_button.setToolTip(f"Annuler : {text} (Ctrl-Z)" if text else "Rien à annuler")

    # -- reactions to the controller ------------------------------------------

    def _selection_changed(self) -> None:
        # « Photos cochées » keeps what was unchecked until it is opened again:
        # nothing disappears under the user's hand, and a click puts it back.
        self.model.repaint_all()
        self._update_actions()
        self.panel.set_checked_count(len(self.library.checked()))

    def _content_changed(self) -> None:
        self.refresh()
        self.panel.rebuild(self.library, view_key(self.view))

    def _marks_changed(self) -> None:
        self.model.repaint_all()
        self._update_actions()

    def _day_clicked(self, row) -> None:
        paths = [e.path for e in row.day_elements]
        selection = self.library.selection
        if all(p in selection for p in paths):
            self.controller.uncheck(paths)
        else:
            self.controller.check_all(paths)

    # -- folders ------------------------------------------------------------

    def ask_folder(self) -> None:
        start = str(self.library.roots[-1].parent) if self.library.roots else str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "Ouvrir un dossier de photos", start)
        if folder:
            self.open_folder(Path(folder))

    def open_folder(self, folder: Path, show: bool = True) -> None:
        if not folder.is_dir():
            return
        root = self.controller.open_folder(folder)
        self._save_folders()
        if root is not None and show:
            self.set_view(View(FolderSource(root)))

    def close_folder(self, root: Path) -> None:
        answer = QMessageBox.question(
            self, "Retirer le dossier",
            f"Retirer « {root.name} » de la liste ?\n\n"
            "Le dossier et ses photos restent sur le disque, intacts. "
            "Vous pourrez l'ouvrir de nouveau plus tard.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.controller.close_folder(root)
        self._save_folders()
        self.set_view(View(AllSource()))

    def _save_folders(self) -> None:
        self.settings.setValue("folders", [str(r) for r in self.library.roots])

    def restore_folders(self) -> None:
        folders = self.settings.value("folders", []) or []
        if isinstance(folders, str):
            folders = [folders]
        for folder in folders:
            self.open_folder(Path(folder), show=False)
        self.set_view(self.view)

    # -- actions ------------------------------------------------------------

    def trash(self, paths: list[Path]) -> None:
        if not paths:
            return
        result = self.controller.trash(paths)
        if result.failed:
            lines = "\n".join(f"{p.name} : {why}" for p, why in result.failed[:10])
            QMessageBox.warning(self, "Corbeille",
                                f"{plural(len(result.failed), 'fichier')} n'ont pas pu être mis "
                                f"à la corbeille :\n\n{lines}")

    def restore(self, stored: list[Path] | None) -> None:
        """Put back the given trash items (their stored paths), or all of them."""
        entries = [entry for entry, element in self.library.trashed()
                   if stored is None or element.path in stored]
        if entries:
            self.controller.restore(entries)

    def empty_trash(self) -> None:
        count = self.library.trash_count()
        if not count:
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Vider la corbeille")
        box.setText(f"Détruire définitivement {plural(count, 'élément')} ?")
        box.setInformativeText("Après cela, on ne peut plus les récupérer.")
        destroy = box.addButton("Vider la corbeille", QMessageBox.ButtonRole.DestructiveRole)
        keep = box.addButton("Ne pas vider", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.exec()
        if box.clickedButton() is destroy:
            self.controller.empty_trash()

    def favorite_checked(self) -> None:
        checked = [p for p in self.library.selection if self.library.get(p) is not None]
        if checked:
            all_favorite = all(self.library.is_favorite(p) for p in checked)
            self.controller.set_favorite(checked, not all_favorite)

    def open_large(self, path: Path) -> None:
        if self.trash_mode:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            return
        paths = [e.path for e in self.model.elements()]
        self._show_big(paths, path, self.view.label, per_page=1)  # One photo, from a thumbnail.

    def open_checked_large(self) -> None:
        checked = View(CheckedSource()).elements(self.library)
        if checked:
            self._show_big([e.path for e in checked], None, "Photos cochées")

    def _show_big(self, paths: list[Path], start: Path | None, title: str,
                  per_page: int | None = None) -> None:
        big = BigView(self.controller, paths, start, title, self, per_page=per_page)
        big.setWindowModality(Qt.WindowModality.ApplicationModal)
        big.finished.connect(lambda _: self._big_closed(big))
        self._big_view = big
        big.showMaximized()

    def _big_closed(self, big: BigView) -> None:
        # Come back on the last photo seen.
        if big.first is not None:
            index = self.model.index_of(big.first)
            if index.isValid():
                self.grid.setCurrentIndex(index)
                self.grid.scrollTo(index)
        self._big_view = None
        big.deleteLater()

    def more_menu(self, path: Path, position) -> None:
        element = self.library.get(path)
        if element is None:
            return
        menu = QMenu(self)
        album = self._collection_of(self.view)
        if album is not None and album.is_album:
            menu.addAction(f"Retirer de l'album « {album.name} »",
                           lambda: self.controller.remove_from_album(album.id, [path]))
            menu.addSeparator()
        menu.addAction("Ouvrir avec l'application habituelle",
                       lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))))
        menu.addAction("Montrer le dossier",
                       lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent))))
        menu.addAction("Cocher toute la journée", lambda: self.controller.check_all(
            e.path for e in self.model.elements() if e.date.date() == element.date.date()))
        menu.addSeparator()
        menu.addAction("Informations…", lambda: self._info(path))
        menu.exec(position)

    def _info(self, path: Path) -> None:
        element = self.library.get(path)
        if element is None:
            return
        size = element.size / 1_000_000
        size_text = f"{size:.1f} Mo".replace(".", ",") if size >= 0.1 else \
            f"{number(element.size // 1000)} ko"
        when = element.date
        source = "date de prise de vue" if element.taken_at else "date du fichier"
        box = QMessageBox(self)
        box.setWindowTitle("Informations")
        box.setText(element.name)
        box.setInformativeText(
            f"{short_date(when.date())} à {when:%H:%M} ({source})\n"
            f"Taille : {size_text}\n"
            f"Dossier : {element.folder}")
        box.addButton("Fermer", QMessageBox.ButtonRole.AcceptRole)
        box.exec()

    # -- the action line --------------------------------------------------------

    def _load_action_history(self) -> list[Invocation]:
        try:
            items = json.loads(self.settings.value("actions/history", "[]") or "[]")
            return [Invocation.from_dict(item) for item in items]
        except (ValueError, KeyError, TypeError):
            return []

    def action_suggester(self) -> ActionSuggester:
        current = self._collection_of(self.view)
        checked = [e for e in map(self.library.get, self.library.selection) if e is not None]
        # The objects in play: the checked photos, or else those shown (their
        # verbs show, greyed until some are checked).
        chosen = checked or self.model.elements()
        context = ActionContext(
            checked=len(checked),
            trash_mode=self.trash_mode,
            albums=tuple((a.id, a.name) for a in self.library.collections.albums()),
            current_album=(current.id, current.name) if current is not None and current.is_album
            else None,
            can_save_search=self.search.save_button.isVisibleTo(self.search),
            can_undo=self.controller.undo_stack.canUndo(),
            traits=traits.in_play(self.library, chosen),
        )
        return ActionSuggester(context, self.action_history)

    def run_action(self, invocation: Invocation) -> None:
        """Run what the action line, its menu or a quick button chose."""
        c, paths = self.controller, self._checked_paths()
        action, argument = invocation.action, invocation.argument
        remembered: Invocation | None = invocation
        if action == "large":
            self.open_checked_large()
        elif action == "show_checked":
            self.panel.select("checked")
        elif action in ("favorite", "unfavorite"):
            c.set_favorite(paths, action == "favorite")
        elif action == "album_add":
            c.add_to_album(argument, paths)
        elif action == "album_new":
            name = argument or self._ask_name(
                "Nouvel album", f"Nom de l'album ({plural(len(paths), 'photo')}) :", "",
                "Créer l'album")
            remembered = None
            if name:
                album = c.create_album(name, paths)
                # Again later means « add to this album », not a second album.
                remembered = Invocation("album_add", album.id, f"Ajouter à « {album.name} »")
        elif action == "album_remove":
            c.remove_from_album(argument, paths)
        elif action == "save_search":
            self.save_search()
        elif action == "check_all":
            c.check_all(e.path for e in self.model.elements())
        elif action == "invert":
            c.invert(e.path for e in self.model.elements())
        elif action == "clear":
            c.clear_selection()
        elif action == "trash":
            self.trash(list(self.library.selection))
        elif action == "restore":
            self.restore(None)
        elif action == "empty_trash":
            self.empty_trash()
        elif action == "open_folder":
            self.ask_folder()
        elif action in ("bigger", "smaller"):
            self.change_font_size(1 if action == "bigger" else -1)
        elif action == "undo":
            c.undo_stack.undo()
            remembered = None
        if remembered is not None:
            self.action_history = remember(self.action_history, remembered)
            self.settings.setValue("actions/history",
                                   json.dumps([i.to_dict() for i in self.action_history]))
        self.actions.action_line.refresh()

    # -- collections ----------------------------------------------------------

    def _collection_of(self, view: View):
        source = view.source
        if isinstance(source, CollectionSource):
            return self.library.collections.get(source.collection_id)
        return None

    def _ask_name(self, title: str, label: str, text: str, ok: str) -> str | None:
        dialog = QInputDialog(self)
        dialog.setWindowTitle(title)
        dialog.setLabelText(label)
        dialog.setTextValue(text)
        dialog.setOkButtonText(ok)
        dialog.setCancelButtonText("Ne rien faire")
        dialog.setTextEchoMode(QLineEdit.EchoMode.Normal)
        if dialog.exec() and dialog.textValue().strip():
            return dialog.textValue().strip()
        return None

    def _checked_paths(self) -> list[Path]:
        return [e.path for e in View(CheckedSource()).elements(self.library)]

    def add_to_album(self, album_id: str | None) -> None:
        paths = self._checked_paths()
        if not paths:
            return
        if album_id is None:
            name = self._ask_name("Nouvel album", f"Nom de l'album ({plural(len(paths), 'photo')}) :",
                                  "", "Créer l'album")
            if name:
                self.controller.create_album(name, paths)
        else:
            self.controller.add_to_album(album_id, paths)

    def remove_checked_from_album(self) -> None:
        album = self._collection_of(self.view)
        if album is not None and album.is_album:
            self.controller.remove_from_album(album.id, self._checked_paths())

    def save_search(self) -> None:
        """The tags become a rule: its base is the view, folders become criteria."""
        source, query = self.view.source, self.query
        base = "all"
        if isinstance(source, RecentSource):
            base = "recent"
        elif isinstance(source, CheckedSource):
            base = "checked"
        elif isinstance(source, FolderSource):
            query = query.add(FolderCriterion(source.folder))
        elif isinstance(source, CollectionSource):
            rule = self._collection_of(self.view)
            base = rule.base
            for criterion in rule.query.criteria:
                query = query.add(criterion)
        default = ", ".join(c.label.split(" : ", 1)[-1] for c in query.criteria) or "Ma recherche"
        name = self._ask_name("Enregistrer la recherche",
                              "Nom de la règle (elle se remplira toute seule) :", default,
                              "Enregistrer")
        if not name:
            return
        rule = self.controller.create_rule(name, query, base)
        self.search.set_query(Query())
        self.set_view(View(CollectionSource(rule.id, rule.name)))

    def rename_collection(self, collection_id: str) -> None:
        collection = self.library.collections.get(collection_id)
        if collection is None:
            return
        kind = "l'album" if collection.is_album else "la règle"
        name = self._ask_name("Renommer", f"Nouveau nom de {kind} :", collection.name, "Renommer")
        if name and name != collection.name:
            self.controller.rename_collection(collection_id, name)

    def delete_collection(self, collection_id: str) -> None:
        collection = self.library.collections.get(collection_id)
        if collection is None:
            return
        kind = "l'album" if collection.is_album else "la règle"
        box = QMessageBox(self)
        box.setWindowTitle("Supprimer")
        box.setText(f"Supprimer {kind} « {collection.name} » ?")
        box.setInformativeText("Ses photos restent en place, intactes. "
                               "« Annuler » en haut le remet si besoin.")
        delete = box.addButton("Supprimer", QMessageBox.ButtonRole.DestructiveRole)
        keep = box.addButton("Garder", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.exec()
        if box.clickedButton() is delete:
            self.controller.delete_collection(collection_id)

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
        labels = lambda q: [c.label for c in q]  # noqa: E731
        if labels(criteria) == labels(self.query.criteria):
            return None
        return Query(criteria)

    def _collections_changed(self) -> None:
        self._suggester = None
        query = self._current_collection_tags()
        if query is not None:
            self.search.set_query(query)  # Refreshes the grid.
        elif any(isinstance(c, (CollectionCriterion, NotCriterion)) for c in self.query.criteria):
            self.refresh()  # An album in the search gained or lost photos.
        source = self.view.source
        if isinstance(source, CollectionSource):
            collection = self._collection_of(self.view)
            if collection is None:  # Deleted.
                self.set_view(View(AllSource()))
                return
            self.view = View(CollectionSource(collection.id, collection.name), self.view.query)
            self.search.set_view_label(collection_tag(collection))
            self.refresh()
        self.panel.rebuild(self.library, view_key(self.view))
        self._update_actions()

    # -- text size ----------------------------------------------------------

    def change_font_size(self, step: int) -> None:
        current = int(self.settings.value("font_size", DEFAULT_FONT_SIZE))
        i = min(range(len(FONT_SIZES)), key=lambda k: abs(FONT_SIZES[k] - current))
        size = FONT_SIZES[max(0, min(len(FONT_SIZES) - 1, i + step))]
        self.settings.setValue("font_size", size)
        apply_font_size(size)

    # -- closing ------------------------------------------------------------

    def closeEvent(self, event) -> None:
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.controller.stop()
        self.loader.cancel_pending()
        self.loader.wait(3000)
        super().closeEvent(event)


def apply_font_size(size: int) -> None:
    app = QApplication.instance()
    font = app.font()
    font.setPixelSize(size)
    app.setFont(font)
