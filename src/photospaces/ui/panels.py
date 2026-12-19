"""Side column (list of views), search bar with tags, and the action bar."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QProgressBar, QPushButton, QSizePolicy,
    QToolButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from photospaces.core import (
    CollectionSource, FolderSource, Kind, KindCriterion, Library, Query, View, parse_term,
)
from photospaces.core.containers import Entry, column
from photospaces.core.search import KIND_LABELS_FR, ExtensionCriterion

from . import icons, style
from .actionline import ActionLine
from .suggestions import SuggestionList
from .text import number, plural

ROW_HEIGHT = 34  # A line of the column of views: easy to aim at.
SECTION_HEIGHT = 38  # A section title, with air above it.
VIEW_ROLE = Qt.ItemDataRole.UserRole + 1
KEY_ROLE = Qt.ItemDataRole.UserRole + 2
ENTRY_ROLE = Qt.ItemDataRole.UserRole + 3


class ViewsPanel(QWidget):
    """The left column: a list of views, each a source of photos."""

    view_chosen = Signal(object)  # View
    open_folder = Signal()
    close_folder = Signal(object)  # Path of an opened folder
    rename_collection = Signal(str)  # Collection id
    delete_collection = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedWidth(264)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 12)
        layout.setSpacing(8)

        # The views, then the end of the list (the trash) kept at the bottom,
        # under a rule, as in the mockup: two lists, one current line.
        self.tree = self._make_tree()
        layout.addWidget(self.tree, 1)
        self.end_tree = self._make_tree()
        self.end_tree.setObjectName("viewsEnd")
        self.end_tree.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.end_tree)
        self._chosen: QTreeWidgetItem | None = None
        self._dot = icons.make_icon(icons.dot, style.ACCENT, 14)

        self.close_button = QPushButton("Retirer ce dossier de la liste")
        self.close_button.setObjectName("small")
        self.close_button.setToolTip("Le dossier et ses photos restent sur le disque, intacts.")
        self.close_button.clicked.connect(self._close_current)
        self.close_button.hide()
        layout.addWidget(self.close_button)

        # A collection chosen: its own verbs, visible (no right click needed).
        self.collection_buttons = QWidget()
        row = QHBoxLayout(self.collection_buttons)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        rename = QPushButton("Renommer…")
        rename.setObjectName("small")
        rename.clicked.connect(lambda: self._collection_verb(self.rename_collection))
        row.addWidget(rename)
        delete = QPushButton("Supprimer")
        delete.setObjectName("small")
        delete.setToolTip("Supprime la collection seulement : ses photos restent en place.")
        delete.clicked.connect(lambda: self._collection_verb(self.delete_collection))
        row.addWidget(delete)
        self.collection_buttons.hide()
        layout.addWidget(self.collection_buttons)
        # The icons a container kind may name (Entry.icon).
        self._icons = {"album": icons.make_icon(icons.album, style.ACCENT_DARK),
                       "rule": icons.make_icon(icons.rule, style.ACCENT_DARK)}

        button = QPushButton("Ouvrir un dossier…")
        button.clicked.connect(self.open_folder)
        layout.addWidget(button)
        self._expanded: set[str] = set()

    def _make_tree(self) -> QTreeWidget:
        tree = QTreeWidget()
        tree.setObjectName("views")
        tree.setHeaderHidden(True)
        tree.setColumnCount(2)
        tree.setIndentation(16)
        tree.setRootIsDecorated(False)  # Sections are titles, not folds.
        tree.header().setStretchLastSection(False)
        tree.header().setSectionResizeMode(0, tree.header().ResizeMode.Stretch)
        tree.header().setSectionResizeMode(1, tree.header().ResizeMode.ResizeToContents)
        tree.itemClicked.connect(self._clicked)
        tree.currentItemChanged.connect(lambda item, _: self._clicked(item))
        return tree

    def _trees(self) -> tuple[QTreeWidget, QTreeWidget]:
        return self.tree, self.end_tree

    def _clicked(self, item: QTreeWidgetItem | None) -> None:
        if item is not None and item.data(0, VIEW_ROLE) is not None:
            self._choose(item)
            self._update_close_button()
            self.view_chosen.emit(item.data(0, VIEW_ROLE))
        else:
            self._update_close_button()

    def _choose(self, item: QTreeWidgetItem) -> None:
        """One current line for both lists."""
        self._chosen = item
        for tree in self._trees():
            if tree is not item.treeWidget() and tree.currentItem() is not None:
                tree.blockSignals(True)
                tree.setCurrentItem(None)
                tree.clearSelection()
                tree.blockSignals(False)

    def _current_entry(self) -> Entry | None:
        item = self._chosen
        return item.data(0, ENTRY_ROLE) if item is not None else None

    def _current_root(self) -> Path | None:
        entry = self._current_entry()
        if entry is not None and "close" in entry.verbs and isinstance(entry.source, FolderSource):
            return entry.source.folder
        return None

    def _current_collection(self) -> str | None:
        entry = self._current_entry()
        if entry is not None and "rename" in entry.verbs and isinstance(entry.source, CollectionSource):
            return entry.source.collection_id
        return None

    def _collection_verb(self, signal) -> None:
        collection_id = self._current_collection()
        if collection_id is not None:
            signal.emit(collection_id)

    def _update_close_button(self) -> None:
        self.close_button.setVisible(self._current_root() is not None)
        self.collection_buttons.setVisible(self._current_collection() is not None)

    def _close_current(self) -> None:
        root = self._current_root()
        if root is not None:
            self.close_folder.emit(root)

    def _item(self, parent, text: str, view: View | None, key: str, count: int | None = None):
        item = QTreeWidgetItem(parent, [text, number(count) if count is not None else ""])
        item.setData(0, VIEW_ROLE, view)
        item.setData(0, KEY_ROLE, key)
        item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        item.setForeground(1, QColor(style.MUTED))
        item.setSizeHint(0, QSize(0, ROW_HEIGHT))
        if view is None:  # A section title: small capitals, grey, not a view.
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            font = QFont(self.font())
            font.setBold(True)
            font.setPixelSize(12)
            font.setCapitalization(QFont.Capitalization.AllUppercase)
            font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 106)
            item.setFont(0, font)
            item.setForeground(0, QColor(style.MUTED))
            item.setTextAlignment(0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
            item.setSizeHint(0, QSize(0, SECTION_HEIGHT))
        return item

    def _entry_item(self, parent, entry: Entry) -> QTreeWidgetItem:
        item = self._item(parent, entry.label, View(entry.source), entry.key, entry.count)
        item.setData(0, ENTRY_ROLE, entry)
        if entry.icon in self._icons:
            item.setIcon(0, self._icons[entry.icon])
        if entry.tooltip:
            item.setToolTip(0, entry.tooltip)
        if entry.emphasis:  # « Photos cochées »: the blue of the checks, and its dot.
            item.setForeground(0, QColor(style.ACCENT_DARK))
            item.setIcon(0, self._dot)
            font = QFont(self.font())
            font.setWeight(QFont.Weight.DemiBold)
            item.setFont(0, font)
        for child in entry.children:
            self._entry_item(item, child)
        item.setExpanded(entry.expanded or entry.key in self._expanded)
        return item

    def rebuild(self, library: Library, current_key: str | None) -> None:
        """Rebuild the list from the space's containers (core.containers),
        keeping what was open and what was chosen."""
        for tree in self._trees():
            for i in range(tree.topLevelItemCount()):
                self._remember(tree.topLevelItem(i))
            tree.blockSignals(True)
            tree.clear()
        self._chosen = None

        for section, entries in column(library):
            parent = self.end_tree if section.key == "end" else self.tree
            if section.label:
                parent = self._item(self.tree, section.label, None, section.key)
                parent.setExpanded(True)
            for entry in entries:
                self._entry_item(parent, entry)
            if section.label and not entries and section.empty_hint:
                hint = QTreeWidgetItem(parent, [section.empty_hint])
                hint.setFlags(Qt.ItemFlag.NoItemFlags)
                hint.setToolTip(0, section.hint_tooltip)

        lines = self.end_tree.topLevelItemCount()
        self.end_tree.setFixedHeight(lines * ROW_HEIGHT + 2 * self.end_tree.frameWidth() + 6)
        self.end_tree.setVisible(lines > 0)

        target = self._find(current_key) if current_key else None
        if target is not None:
            target.treeWidget().setCurrentItem(target)
            self._choose(target)
        for tree in self._trees():
            tree.blockSignals(False)
        self._update_close_button()

    def _remember(self, item: QTreeWidgetItem) -> None:
        key = item.data(0, KEY_ROLE)
        if item.isExpanded():
            self._expanded.add(key)
        else:
            self._expanded.discard(key)
        for i in range(item.childCount()):
            self._remember(item.child(i))

    def _find(self, key: str) -> QTreeWidgetItem | None:
        stack = [tree.topLevelItem(i) for tree in self._trees()
                 for i in range(tree.topLevelItemCount())]
        while stack:
            item = stack.pop()
            if item.data(0, KEY_ROLE) == key:
                return item
            stack.extend(item.child(i) for i in range(item.childCount()))
        return None

    def set_checked_count(self, count: int) -> None:
        """After a change of the checks, only this number changes: no rebuild."""
        item = self._find("checked")
        if item is not None:
            item.setText(1, number(count))

    def select(self, key: str) -> None:
        item = self._find(key)
        if item is not None:
            item.treeWidget().setCurrentItem(item)


class SearchBar(QFrame):
    """Search and filters in one bar: every criterion is a tag with a cross."""

    query_changed = Signal(object)  # Query
    view_removed = Signal()  # The cross on the view's tag: search everywhere.
    cleared = Signal()  # « Tout effacer »: the view's tag goes too.
    save_search = Signal()  # « Enregistrer »: the tags become a rule.

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("searchBox")
        self.query = Query()
        self.view_label: str | None = None  # None: all photos, no tag.
        # Set by the window: the suggester for the photos shown (core.suggest).
        self.suggester_provider = None
        self._popup: SuggestionList | None = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 6, 2)
        layout.setSpacing(6)
        self.tags = QHBoxLayout()
        self.tags.setSpacing(6)
        layout.addLayout(self.tags)

        self.input = QLineEdit()
        self.input.setObjectName("searchInput")
        self.input.setPlaceholderText("Chercher : nom, 2024, juillet 2024, vidéos… ; -nom pour exclure")
        self.input.setAccessibleName("Rechercher ou filtrer")
        self.input.setMinimumWidth(200)  # Tags never squeeze the typing space away.
        self.input.returnPressed.connect(self._add_typed)
        self.input.textChanged.connect(self._update_suggestions)
        self.input.installEventFilter(self)
        layout.addWidget(self.input, 1)

        self.kind_button = QPushButton("Type")
        self.kind_button.setObjectName("menuButton")
        self.kind_menu = QMenu(self.kind_button)
        self.kind_menu.aboutToShow.connect(self._fill_type_menu)
        self.kind_button.setMenu(self.kind_menu)
        layout.addWidget(self.kind_button)

        self.count = QLabel()
        self.count.setObjectName("muted")
        layout.addWidget(self.count)

        self.save_button = QPushButton("Enregistrer")
        self.save_button.setObjectName("small")
        self.save_button.setToolTip("Garder cette recherche dans les collections : une règle, "
                                    "qui se remplit toute seule")
        self.save_button.clicked.connect(self.save_search)
        self.save_button.hide()
        layout.addWidget(self.save_button)

        self.clear_button = QPushButton("Tout effacer")
        self.clear_button.setObjectName("small")
        self.clear_button.clicked.connect(self.clear)
        layout.addWidget(self.clear_button)
        self.can_save = False  # Set by the window: albums and the trash can't be rules.

    # -- suggestions while typing ---------------------------------------------

    def popup(self) -> SuggestionList:
        if self._popup is None:
            self._popup = SuggestionList(self.window())
            self._popup.chosen.connect(self._choose)
        return self._popup

    def _suggester(self):
        return self.suggester_provider() if self.suggester_provider else None

    def _update_suggestions(self, text: str, force: bool = False) -> None:
        """While typing; and on an empty field only when asked (click, ↓):
        then the list shows the kinds of filters there are."""
        suggester = self._suggester()
        if suggester is None or not (text.strip() or force):
            if self._popup is not None:
                self._popup.hide()
            return
        window = self.window()
        top_left = self.mapTo(window, QPoint(0, 0))
        self.popup().show_suggestions(suggester.suggest(text), QRect(top_left, self.size()))

    def _choose(self, suggestion) -> None:
        if suggestion.criterion is None:
            # A kind of filter: write « Dossier : » and list its values.
            self.input.setText(suggestion.fill)
            self.input.setFocus()
            self._update_suggestions(suggestion.fill, force=True)
            return
        self.input.clear()
        self.add(suggestion.criterion)

    def _add_typed(self) -> None:
        """Enter: the suggestion highlighted in the list, or what was typed."""
        popup = self._popup
        suggestion = popup.current_suggestion() if popup is not None and popup.isVisible() else None
        if suggestion is not None:
            self._choose(suggestion)
            return
        criterion = parse_term(self.input.text())
        if criterion is not None:
            self.input.clear()
            self.add(criterion)

    def eventFilter(self, watched, event) -> bool:
        if watched is self.input:
            popup = self._popup
            shown = popup is not None and popup.isVisible()
            if event.type() == QEvent.Type.KeyPress:
                key = event.key()
                if shown and key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                    popup.move_current(1 if key == Qt.Key.Key_Down else -1)
                    return True
                if key == Qt.Key.Key_Down:  # Hidden: show what can be searched.
                    self._update_suggestions(self.input.text(), force=True)
                    return True
                if key == Qt.Key.Key_Escape:
                    if shown:
                        popup.hide()
                    else:
                        self.input.clear()
                    return True
                if key == Qt.Key.Key_Backspace and not self.input.text() and self.query:
                    self.set_query(self.query.remove(self.query.criteria[-1]))
                    return True
            elif event.type() == QEvent.Type.MouseButtonPress and not shown:
                # A click in the field shows the kinds of filters there are.
                QTimer.singleShot(0, lambda: self._update_suggestions(self.input.text(), force=True))
            elif event.type() == QEvent.Type.FocusOut and shown:
                popup.hide()
        return super().eventFilter(watched, event)

    def _fill_type_menu(self) -> None:
        """Types, then the file extensions present among the photos shown."""
        menu = self.kind_menu
        menu.clear()
        suggester = self._suggester()
        for kind in Kind:
            count = f"  ({number(suggester.kinds[kind])})" if suggester else ""
            menu.addAction(KIND_LABELS_FR[kind] + count,
                           lambda k=kind: self.add(KindCriterion(k)))
        if suggester and suggester.extension_counts():
            menu.addSection("Par extension")
            for extension, n in suggester.extension_counts():
                menu.addAction(f"{extension}  ({number(n)})",
                               lambda e=extension: self.add(ExtensionCriterion(e)))

    def add(self, criterion) -> None:
        if self._popup is not None:
            self._popup.hide()
        self.set_query(self.query.add(criterion))

    def clear(self) -> None:
        self.input.clear()
        self.set_query(Query())
        self.cleared.emit()

    def set_view_label(self, label: str | None) -> None:
        """The view chosen on the left, shown as the first tag."""
        self.view_label = label
        self._rebuild_tags()

    def _tag(self, text: str, family: str, tooltip: str, on_remove) -> QPushButton:
        background, colour = style.FAMILY_COLOURS[family]
        tag = QPushButton(f"{text}  ×")
        tag.setToolTip(tooltip)
        tag.setAccessibleName(f"Retirer {text}")
        tag.setStyleSheet(
            f"QPushButton {{ background: {background}; color: {colour}; border: 0;"
            f" border-radius: 14px; min-height: 28px; padding: 0 12px; font-weight: 500; }}")
        tag.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)  # Never stretched.
        tag.clicked.connect(on_remove)
        return tag

    def set_query(self, query: Query) -> None:
        self.query = query
        self._rebuild_tags()
        self.query_changed.emit(query)

    def _rebuild_tags(self) -> None:
        query = self.query
        while self.tags.count():
            widget = self.tags.takeAt(0).widget()
            if widget is not None:
                widget.hide()  # Gone at once, not when Qt gets round to deleting it.
                widget.deleteLater()
        if self.view_label is not None:
            self.tags.addWidget(self._tag(
                self.view_label, "view", "Retirer : chercher dans toutes les photos",
                lambda _=False: self.view_removed.emit()))
        for criterion in query.criteria:
            self.tags.addWidget(self._tag(
                criterion.label, criterion.family.value, "Retirer ce critère",
                lambda _=False, c=criterion: self.set_query(self.query.remove(c))))
        self.clear_button.setEnabled(
            bool(query) or bool(self.input.text()) or self.view_label is not None)
        tagged = bool(query) or self.view_label is not None
        self.save_button.setVisible(tagged and self.can_save)
        self.input.setPlaceholderText(
            "Ajouter un critère… (-texte pour exclure)" if tagged
            else "Chercher : nom, 2024, juillet 2024, vidéos… ; -nom pour exclure")

    def set_count(self, shown: int, total: int) -> None:
        self.count.setText(f"{number(shown)} sur {number(total)}" if self.query else "")


class ProgressStrip(QWidget):
    """A thin bar for every wait, with what is going on in plain words.
    Shown only when the wait lasts, so that short ones don't flicker."""

    DELAY_MS = 300

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("progressStrip")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 6, 20, 6)
        layout.setSpacing(14)
        self.label = QLabel()
        self.label.setObjectName("muted")
        layout.addWidget(self.label)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        layout.addWidget(self.bar, 1)
        self.percent = QLabel()
        self.percent.setObjectName("muted")
        self.percent.setMinimumWidth(48)
        self.percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.percent)
        self._delay = QTimer(self, singleShot=True, interval=self.DELAY_MS)
        self._delay.timeout.connect(self.show)
        self.hide()

    def set_progress(self, text: str, done: int, total: int) -> None:
        if not text:
            self._delay.stop()
            self.hide()
            return
        self.label.setText(text)
        if total > 0:
            self.bar.setRange(0, total)
            self.bar.setValue(min(done, total))
            self.percent.setText(f"{done * 100 // total} %")
        else:
            self.bar.setRange(0, 0)  # Unknown length: the bar moves to and fro.
            self.percent.setText("")
        if self.isHidden() and not self._delay.isActive():
            self._delay.start()


class ActionBar(QWidget):
    """Bottom bar: the selection, its tools, then its verbs; trash always on the right."""

    check_all = Signal()
    invert = Signal()
    clear = Signal()
    show_checked = Signal()
    large = Signal()
    favorite = Signal()
    trash = Signal()
    restore = Signal()
    empty_trash = Signal()
    add_to_album = Signal(object)  # Album id, or None for a new album.
    remove_from_album = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("actionBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 10)
        layout.setSpacing(20)

        summary = QVBoxLayout()
        summary.setSpacing(6)
        self.count = QLabel()
        self.count.setObjectName("bigCount")
        summary.addWidget(self.count)
        outside = QHBoxLayout()
        self.outside = QLabel()
        self.outside.setObjectName("warning")
        outside.addWidget(self.outside)
        self.see_checked = QPushButton("les voir")
        self.see_checked.setObjectName("link")
        self.see_checked.setCursor(Qt.CursorShape.PointingHandCursor)
        self.see_checked.clicked.connect(self.show_checked)
        outside.addWidget(self.see_checked)
        outside.addStretch()
        summary.addLayout(outside)
        # The tools of the selection: small words, as in the mockup; the
        # verbs on the right are what matters.
        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.check_all_button = _small("Tout cocher", "Cocher toutes les photos affichées")
        self.invert_button = _small("Inverser", "Cocher celles qui ne le sont pas, décocher les autres")
        self.clear_button = _small("Tout décocher", "Ne plus rien cocher, nulle part")
        for button, signal in ((self.check_all_button, self.check_all),
                               (self.invert_button, self.invert), (self.clear_button, self.clear)):
            button.clicked.connect(signal)
            tools.addWidget(button)
        tools.addStretch()
        summary.addLayout(tools)
        summary.addStretch()  # Count, note, tools: together at the top, as in the mockup.
        summary_widget = QWidget()
        summary_widget.setLayout(summary)
        summary_widget.setMinimumWidth(summary_widget.sizeHint().width())
        summary_widget.setMaximumWidth(360)
        layout.addWidget(summary_widget)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.VLine)
        line.setStyleSheet(f"color: {style.BORDER};")
        layout.addWidget(line)

        # The verbs of the selection: an icon and a short word under it,
        # nothing hidden behind a hover.
        right = QVBoxLayout()
        right.setSpacing(6)
        self.action_line = ActionLine()
        right.addWidget(self.action_line)
        buttons = QHBoxLayout()
        buttons.setSpacing(2)
        self.large_button = _tool("En grand", icons.large, "Voir les photos cochées en grand")
        self.large_button.clicked.connect(self.large)
        buttons.addWidget(self.large_button)
        self.favorite_button = _tool("Préférées", icons.favorite, "Marquer les photos cochées ★")
        self.favorite_button.clicked.connect(self.favorite)
        buttons.addWidget(self.favorite_button)
        self.album_button = _tool("Album ▾", icons.album,
                                  "Ajouter les photos cochées à un album, ou en créer un")
        self.album_menu = QMenu(self.album_button)
        self.album_button.setMenu(self.album_menu)
        self.album_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        buttons.addWidget(self.album_button)
        self.remove_album_button = _tool("Retirer", icons.album_remove,
                                         "Retirer de cet album : les photos restent partout "
                                         "ailleurs, intactes")
        self.remove_album_button.clicked.connect(self.remove_from_album)
        self.remove_album_button.hide()
        buttons.addWidget(self.remove_album_button)
        self.more_button = _tool("Autres ▾", icons.dots, "Toutes les actions, par thème")
        self.more_button.setMenu(self.action_line.menu)
        self.more_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        buttons.addWidget(self.more_button)
        self.restore_button = _tool("Tout remettre", icons.restore_arrow,
                                    "Remettre en place tout ce qui est dans la corbeille")
        self.restore_button.clicked.connect(self.restore)
        buttons.addWidget(self.restore_button)
        buttons.addStretch()
        self.trash_button = _tool("Corbeille", icons.trash, "Mettre les photos cochées à la corbeille "
                                  "(récupérables)", style.TRASH_DARK)
        self.trash_button.setObjectName("toolTrash")
        self.trash_button.clicked.connect(self.trash)
        buttons.addWidget(self.trash_button)
        self.empty_button = _tool("Vider…", icons.trash, "Vider la corbeille : détruit "
                                  "définitivement, après confirmation", style.TRASH_DARK)
        self.empty_button.setObjectName("toolTrash")
        self.empty_button.clicked.connect(self.empty_trash)
        buttons.addWidget(self.empty_button)
        right.addLayout(buttons)
        layout.addLayout(right, 1)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def update_state(self, checked: int, outside: int, all_favorite: bool, trash_mode: bool,
                     trash_count: int) -> None:
        if trash_mode:
            self.count.setText(plural(trash_count, "élément") + " dans la corbeille")
            self.outside.setText("Rien n'est détruit avant « Vider ».")
            self.see_checked.hide()
        else:
            self.count.setText(f"{plural(checked, 'photo')} {'cochées' if checked > 1 else 'cochée'}")
            self.outside.setText(f"dont {number(outside)} hors de cette vue" if outside else "")
            self.see_checked.setVisible(outside > 0)
        self.outside.setVisible(bool(self.outside.text()))  # Empty: no blank line.
        for button in (self.check_all_button, self.invert_button, self.clear_button,
                       self.large_button, self.favorite_button, self.trash_button,
                       self.album_button):
            button.setVisible(not trash_mode)
        self.restore_button.setVisible(trash_mode)
        self.empty_button.setVisible(trash_mode)
        self.empty_button.setEnabled(trash_count > 0)
        self.clear_button.setEnabled(checked > 0)
        for button in (self.large_button, self.favorite_button, self.trash_button,
                       self.album_button, self.remove_album_button):
            button.setEnabled(checked > 0)
        unmark = bool(checked) and all_favorite
        self.favorite_button.setText("Plus ★" if unmark else "Préférées")
        self.favorite_button.setToolTip("Retirer la ★ des photos cochées" if unmark
                                        else "Marquer les photos cochées ★")

    def set_albums(self, albums: list, current_album: str | None) -> None:
        """The « Album » menu: existing albums, then a new one. In an album,
        « Retirer de l'album » appears."""
        menu = self.album_menu
        menu.clear()
        menu.addAction("Nouvel album avec ces photos…", lambda: self.add_to_album.emit(None))
        if albums:
            menu.addSeparator()
            for album in albums:
                menu.addAction(f"Ajouter à « {album.name} »",
                               lambda a=album.id: self.add_to_album.emit(a))
        self.remove_album_button.setVisible(current_album is not None)


def _small(text: str, tooltip: str) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("small")
    button.setToolTip(tooltip)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def _tool(text: str, draw, tooltip: str, colour: str = style.TEXT) -> QToolButton:
    """An action of the bottom bar: its icon, and its word under it."""
    button = QToolButton()
    button.setObjectName("tool")
    button.setText(text)
    button.setToolTip(tooltip)
    button.setIcon(icons.make_icon(draw, colour, 26))
    button.setIconSize(QSize(26, 26))
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button
