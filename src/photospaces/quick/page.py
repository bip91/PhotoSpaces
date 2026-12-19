"""The main page's logic, for QML: what `ui/window.py` does, without widgets.

QML reads the properties and calls the slots; questions to the person
(a name, a confirmation) go out by `ask` and come back by `answer`. Every
change goes through the same `Controller` and its undo stack as `ui/`.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Property, QObject, QSettings, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from photospaces.core import (
    AllSource, CheckedSource, CollectionCriterion, CollectionSource, FolderCriterion,
    FolderSource, KindCriterion, Library, Query, RecentSource, TrashSource, View,
)
from photospaces.core import traits
from photospaces.core.actions import ActionContext, ActionSuggester, Invocation, find, remember
from photospaces.core.containers import column
from photospaces.core.elements import Kind
from photospaces.core.search import KIND_LABELS_FR, ExtensionCriterion, NotCriterion, parse_term
from photospaces.core.suggest import Suggester, Suggestion
from photospaces.core.views import collection_members
from photospaces.ui import style
from photospaces.ui.controller import Controller
from photospaces.ui.text import number, plural, short_date

from photospaces.core.displays import DISPLAYS

from .grid import GRID_STEP, MAX_ROW_HEIGHT, MIN_ROW_HEIGHT, ROW_HEIGHT, GridModel
from .providers import ThumbKeys

FONT_SIZES = (14, 15, 16, 18, 20, 22)
DEFAULT_FONT_SIZE = 16
PROGRESS_DELAY_MS = 300  # Short waits don't flicker.
SEARCH_HINT = "Chercher : nom, 2024, juillet 2024, vidéos… ; -nom pour exclure"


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


class MainPage(QObject):
    viewChanged = Signal()
    columnChanged = Signal()
    searchChanged = Signal()
    suggestionsChanged = Signal()
    stateChanged = Signal()  # Checks, marks, what the bar offers.
    undoChanged = Signal()
    fontSizeChanged = Signal()
    displayChanged = Signal()
    progressChanged = Signal()
    # A question: token, kind (« name », « confirm », « message »), title,
    # text, detail, the yes button, the no button, the name proposed.
    ask = Signal(int, str, str, str, str, str, str, str)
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
        self._suggester: Suggester | None = None
        self._suggestions: list = []
        self._suggestions_mode = ""  # « search », « action » or nothing shown.
        self._menu: dict[int, Callable[[], None]] = {}
        self._questions: dict[int, Callable[[bool, str], None]] = {}
        self._token = 0
        self._expanded: set[str] = set()
        self._collapsed: set[str] = set()
        self._column: list[dict] = []
        self._column_end: list[dict] = []
        self._entries: dict = {}
        self._progress = ("", 0, 0)
        self._progress_shown = False
        self._progress_timer = QTimer(self, singleShot=True, interval=PROGRESS_DELAY_MS)
        self._progress_timer.timeout.connect(self._show_progress)
        self.big_view = None
        self.action_history = self._load_action_history()
        self._apply_sizes()
        self._connect()
        self.set_view(self.view)

    def _connect(self) -> None:
        c, g = self.controller, self.grid
        c.selection_changed.connect(self._selection_changed)
        c.content_changed.connect(self._content_changed)
        c.marks_changed.connect(self._marks_changed)
        c.collections_changed.connect(self._collections_changed)
        c.progress.connect(self._set_progress)
        c.undo_stack.canUndoChanged.connect(self.undoChanged)
        c.undo_stack.undoTextChanged.connect(self.undoChanged)
        c.undo_stack.canUndoChanged.connect(self.stateChanged)
        g.toggle_one.connect(c.toggle)
        g.apply_selection.connect(c.set_selection)
        g.open_large.connect(self.open_large)
        g.trash_one.connect(lambda p: self.trash([p]))

    # -- views --------------------------------------------------------------------

    @property
    def trash_mode(self) -> bool:
        return isinstance(self.view.source, TrashSource)

    def _collection_of(self, view: View):
        if isinstance(view.source, CollectionSource):
            return self.library.collections.get(view.source.collection_id)
        return None

    def set_view(self, view: View) -> None:
        self.view = view
        self.grid.trash_mode = self.trash_mode
        self.refresh(keep_position=False)
        self._rebuild_column()
        self.viewChanged.emit()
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
        self._total = len(list(self.view.source.elements(self.library)))
        self._suggester = None  # Made again, from these elements, at the next keystroke.
        self.gridReset.emit(keep_position)
        self.viewChanged.emit()
        self.stateChanged.emit()

    @Property(QObject, constant=True)
    def rows(self):
        return self.grid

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

    # -- the column of views --------------------------------------------------------

    def _rebuild_column(self) -> None:
        lines, end, entries = [], [], {}
        current = self.view.source.key

        def add(target, entry, depth):
            entries[entry.key] = entry
            open_ = bool(entry.children) and (
                entry.key in self._expanded
                or (entry.expanded and entry.key not in self._collapsed))
            target.append({
                "kind": "entry", "key": entry.key, "label": entry.label, "depth": depth,
                "count": number(entry.count) if entry.count is not None else "",
                "icon": entry.icon or "", "tooltip": entry.tooltip, "emphasis": entry.emphasis,
                "children": bool(entry.children), "open": open_, "hint": "",
            })
            if open_:
                for child in entry.children:
                    add(target, child, depth + 1)

        for section, section_entries in column(self.library):
            target = end if section.key == "end" else lines
            if section.label:
                target.append({"kind": "section", "key": "", "label": section.label, "depth": 0,
                               "count": "", "icon": "", "tooltip": "", "emphasis": False,
                               "children": False, "open": False, "hint": ""})
                if not section_entries and section.empty_hint:
                    hint = section.empty_hint.replace("« ", "«\u00a0").replace(" »", "\u00a0»")
                    target.append({"kind": "hint", "key": "", "label": hint,
                                   "depth": 0, "count": "", "icon": "",
                                   "tooltip": section.hint_tooltip, "emphasis": False,
                                   "children": False, "open": False, "hint": ""})
            for entry in section_entries:
                add(target, entry, 0)
        self._column, self._column_end, self._entries = lines, end, entries
        self._current_key = current
        self.columnChanged.emit()

    @Property("QVariantList", notify=columnChanged)
    def column(self):
        return self._column

    @Property("QVariantList", notify=columnChanged)
    def columnEnd(self):
        return self._column_end

    @Property(str, notify=columnChanged)
    def currentKey(self) -> str:
        return self.view.source.key

    def _chosen_entry(self):
        return self._entries.get(self.view.source.key)

    @Property(bool, notify=columnChanged)
    def folderChosen(self) -> bool:
        entry = self._chosen_entry()
        return entry is not None and "close" in entry.verbs

    @Property(bool, notify=columnChanged)
    def collectionChosen(self) -> bool:
        entry = self._chosen_entry()
        return entry is not None and "rename" in entry.verbs

    @Slot(str)
    def chooseView(self, key: str) -> None:
        entry = self._entries.get(key)
        if entry is not None:
            self.set_view(View(entry.source))

    @Slot(str)
    def toggleOpen(self, key: str) -> None:
        line = next((l for l in self._column if l["key"] == key), None)
        if line is None:
            return
        if line["open"]:
            self._expanded.discard(key)
            self._collapsed.add(key)
        else:
            self._collapsed.discard(key)
            self._expanded.add(key)
        self._rebuild_column()

    @Slot()
    def showChecked(self) -> None:
        self.set_view(View(CheckedSource()))

    # -- folders ----------------------------------------------------------------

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
        self._save_folders()
        if root is not None and show:
            self.set_view(View(FolderSource(root)))
        else:
            self.refresh()
            self._rebuild_column()

    def restore_folders(self) -> None:
        folders = self.settings.value("folders", []) or []
        if isinstance(folders, str):
            folders = [folders]
        for folder in folders:
            if Path(folder).is_dir():
                self.controller.open_folder(Path(folder))
        self.set_view(self.view)

    def _save_folders(self) -> None:
        self.settings.setValue("folders", [str(r) for r in self.library.roots])

    @Slot()
    def closeChosenFolder(self) -> None:
        entry = self._chosen_entry()
        if entry is None or not isinstance(entry.source, FolderSource):
            return
        root = entry.source.folder

        def done(yes: bool, _text: str) -> None:
            if yes:
                self.controller.close_folder(root)
                self._save_folders()
                self.set_view(View(AllSource()))
        self._ask("confirm", "Retirer le dossier", f"Retirer « {root.name} » de la liste ?",
                  "Le dossier et ses photos restent sur le disque, intacts. "
                  "Vous pourrez l'ouvrir de nouveau plus tard.", "Retirer", "Garder", "", done)

    # -- questions to the person ---------------------------------------------------

    def _ask(self, kind: str, title: str, text: str, detail: str, yes: str, no: str,
             value: str, then: Callable[[bool, str], None]) -> None:
        self._token += 1
        self._questions[self._token] = then
        self.ask.emit(self._token, kind, title, text, detail, yes, no, value)

    @Slot(int, bool, str)
    def answer(self, token: int, yes: bool, text: str) -> None:
        then = self._questions.pop(token, None)
        if then is not None:
            then(yes, text.strip())

    def _ask_name(self, title: str, label: str, value: str, yes: str,
                  then: Callable[[str], None]) -> None:
        self._ask("name", title, label, "", yes, "Ne rien faire", value,
                  lambda ok, text: then(text) if ok and text else None)

    def _tell(self, title: str, text: str, detail: str = "") -> None:
        self._ask("message", title, text, detail, "Fermer", "", "", lambda *_: None)

    # -- the search bar -------------------------------------------------------------

    @Property("QVariantList", notify=searchChanged)
    def tags(self):
        """The view first (its cross searches everywhere), then the criteria."""
        tags = []
        collection = self._collection_of(self.view)
        label = collection_tag(collection) if collection else view_tag(self.view)
        if label is not None:
            background, colour = style.FAMILY_COLOURS["view"]
            tags.append({"index": -1, "label": label, "background": background, "colour": colour,
                         "tooltip": "Retirer : chercher dans toutes les photos"})
        for i, criterion in enumerate(self.query.criteria):
            background, colour = style.FAMILY_COLOURS.get(criterion.family.value,
                                                          style.FAMILY_COLOURS["name"])
            tags.append({"index": i, "label": criterion.label, "background": background,
                         "colour": colour, "tooltip": "Retirer ce critère"})
        return tags

    @Property(str, notify=searchChanged)
    def searchHint(self) -> str:
        tagged = bool(self.query) or view_tag(self.view) is not None
        return "Ajouter un critère… (-texte pour exclure)" if tagged else SEARCH_HINT

    @Property(str, notify=viewChanged)
    def searchCount(self) -> str:
        if not self.query:
            return ""
        return f"{number(len(self.grid.elements))} sur {number(self._total)}"

    @Property(bool, notify=searchChanged)
    def canSave(self) -> bool:
        source = self.view.source
        if isinstance(source, TrashSource):
            return False
        collection = self._collection_of(self.view)
        if collection is not None and collection.is_album:
            return False
        return bool(self.query) or view_tag(self.view) is not None

    @Property(bool, notify=searchChanged)
    def canClear(self) -> bool:
        return bool(self.query) or view_tag(self.view) is not None

    @Slot(int)
    def removeTag(self, index: int) -> None:
        if index < 0:
            self.set_view(View(AllSource()))
        elif index < len(self.query.criteria):
            self.set_query(self.query.remove(self.query.criteria[index]))

    @Slot()
    def removeLastTag(self) -> None:
        if self.query:
            self.set_query(self.query.remove(self.query.criteria[-1]))

    @Slot()
    def clearSearch(self) -> None:
        self.query = Query()
        self.hideSuggestions()
        self.set_view(View(AllSource()))

    def suggester(self) -> Suggester:
        """Suggestions count among the photos shown now."""
        if self._suggester is None:
            collections = [
                CollectionCriterion(c.id, c.name, c.is_album,
                                    collection_members(self.library, c.id) if c.is_album
                                    else frozenset())
                for c in self.library.collections
            ]
            elements = self.grid.elements
            self._suggester = Suggester(elements, collections,
                                        traits.element_traits(self.library, elements))
        return self._suggester

    @Slot(str, bool)
    def searchTyped(self, text: str, force: bool) -> None:
        """While typing; an empty field only when asked (click, ↓): then the
        kinds of filters there are."""
        if not (text.strip() or force):
            self.hideSuggestions()
            return
        self._show_suggestions("search", self.suggester().suggest(text))

    @Slot(str, result=str)
    def searchEnter(self, text: str) -> str:
        """Enter with nothing highlighted: what was typed becomes a tag.
        Returns the text to leave in the field."""
        criterion = parse_term(text)
        if criterion is None:
            return text
        self.hideSuggestions()
        self.set_query(self.query.add(criterion))
        return ""

    @Slot(result="QVariantList")
    def typeMenu(self):
        suggester = self.suggester()
        items = []
        for kind in Kind:
            items.append(self._menu_item(
                f"{KIND_LABELS_FR[kind]}  ({number(suggester.kinds[kind])})",
                lambda k=kind: self.set_query(self.query.add(KindCriterion(k)))))
        extensions = suggester.extension_counts()
        if extensions:
            items.append({"id": -1, "text": "Par extension", "enabled": False, "heading": True,
                          "indent": False})
            for extension, n in extensions:
                items.append(self._menu_item(
                    f"{extension}  ({number(n)})",
                    lambda e=extension: self.set_query(self.query.add(ExtensionCriterion(e)))))
        return items

    @Slot()
    def saveSearch(self) -> None:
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

        def save(name: str) -> None:
            rule = self.controller.create_rule(name, query, base)
            self.query = Query()
            self.set_view(View(CollectionSource(rule.id, rule.name)))
        self._ask_name("Enregistrer la recherche", "Nom de la règle (elle se remplira toute seule) :",
                       default, "Enregistrer", save)

    # -- the list of suggestions (search and actions) ----------------------------------

    def _show_suggestions(self, mode: str, suggestions: list) -> None:
        self._suggestions_mode = mode if suggestions else ""
        self._suggestions = suggestions
        self.suggestionsChanged.emit()

    @Slot()
    def hideSuggestions(self) -> None:
        if self._suggestions_mode:
            self._suggestions_mode = ""
            self._suggestions = []
            self.suggestionsChanged.emit()

    @Property(str, notify=suggestionsChanged)
    def suggestionsFor(self) -> str:
        return self._suggestions_mode

    @Property("QVariantList", notify=suggestionsChanged)
    def suggestions(self):
        lines = []
        for s in self._suggestions:
            if isinstance(s, Suggestion):
                facet = s.criterion is None
                colour = style.TEXT if facet else style.FAMILY_COLOURS.get(
                    s.criterion.family.value, ("", style.TEXT))[1]
                count = "›" if facet else (number(s.count) if s.count is not None else "")
                detail = s.detail if facet or not s.detail else f"dans {s.detail}"
                lines.append({"text": s.text, "detail": detail, "count": count, "colour": colour,
                              "bold": facet, "enabled": True})
            else:
                lines.append({"text": s.text, "detail": s.detail, "count": "", "colour":
                              style.TEXT if s.enabled else style.MUTED, "bold": False,
                              "enabled": s.enabled})
        return lines

    @Slot(int, result=str)
    def chooseSuggestion(self, i: int) -> str:
        """A line of the list chosen; returns the text to leave in the field."""
        if not 0 <= i < len(self._suggestions):
            return ""
        s, mode = self._suggestions[i], self._suggestions_mode
        if mode == "search":
            if s.criterion is None:  # A kind of filter: « Dossier : », then its values.
                self.searchTyped(s.fill, True)
                return s.fill
            self.hideSuggestions()
            self.set_query(self.query.add(s.criterion))
            return ""
        if not s.enabled:
            return ""  # Greyed: its reason is written beside it.
        self.hideSuggestions()
        self.run_action(s.invocation)
        return ""

    # -- actions ---------------------------------------------------------------------

    def _load_action_history(self) -> list[Invocation]:
        try:
            items = json.loads(self.settings.value("actions/history", "[]") or "[]")
            return [Invocation.from_dict(item) for item in items]
        except (ValueError, KeyError, TypeError):
            return []

    def action_suggester(self) -> ActionSuggester:
        current = self._collection_of(self.view)
        checked = [e for e in map(self.library.get, self.library.selection) if e is not None]
        chosen = checked or self.grid.elements
        context = ActionContext(
            checked=len(checked),
            trash_mode=self.trash_mode,
            albums=tuple((a.id, a.name) for a in self.library.collections.albums()),
            current_album=(current.id, current.name) if current is not None and current.is_album
            else None,
            can_save_search=self.canSave,
            can_undo=self.controller.undo_stack.canUndo(),
            traits=traits.in_play(self.library, chosen),
        )
        return ActionSuggester(context, self.action_history)

    @Slot(str, bool)
    def actionTyped(self, text: str, force: bool) -> None:
        if not (text.strip() or force):
            self.hideSuggestions()
            return
        self._show_suggestions("action", self.action_suggester().suggest(text))

    def _checked_paths(self) -> list[Path]:
        return [e.path for e in View(CheckedSource()).elements(self.library)]

    def run_action(self, invocation: Invocation) -> None:
        """Run what the action line, a menu or a button chose."""
        c, paths = self.controller, self._checked_paths()
        action, argument = invocation.action, invocation.argument
        remembered: Invocation | None = invocation
        if action == "large":
            self.openCheckedLarge()
        elif action == "show_checked":
            self.showChecked()
        elif action in ("favorite", "unfavorite"):
            c.set_favorite(paths, action == "favorite")
        elif action == "album_add":
            c.add_to_album(argument, paths)
        elif action == "album_new":
            remembered = None
            if argument:
                self._new_album(argument, paths)
            else:
                self._ask_name("Nouvel album", f"Nom de l'album ({plural(len(paths), 'photo')}) :",
                               "", "Créer l'album", lambda name: self._new_album(name, paths))
        elif action == "album_remove":
            c.remove_from_album(argument, paths)
        elif action == "save_search":
            self.saveSearch()
        elif action == "check_all":
            self.checkAll()
        elif action == "invert":
            self.invert()
        elif action == "clear":
            c.clear_selection()
        elif action == "trash":
            self.trash(list(self.library.selection))
        elif action == "restore":
            self.restoreAll()
        elif action == "empty_trash":
            self.emptyTrash()
        elif action == "open_folder":
            self.askFolder()
        elif action in ("bigger", "smaller"):
            self.changeFontSize(1 if action == "bigger" else -1)
        elif action == "undo":
            c.undo_stack.undo()
            remembered = None
        if remembered is not None:
            self._remember(remembered)
        self.stateChanged.emit()

    def _remember(self, invocation: Invocation) -> None:
        self.action_history = remember(self.action_history, invocation)
        self.settings.setValue("actions/history",
                               json.dumps([i.to_dict() for i in self.action_history]))

    def _new_album(self, name: str, paths: list[Path]) -> None:
        album = self.controller.create_album(name, paths)
        # Again later means « add to this album », not a second album.
        self._remember(Invocation("album_add", album.id, f"Ajouter à « {album.name} »"))
        self.stateChanged.emit()

    def _last_action(self):
        recent = self.action_suggester().recent(1)
        return recent[0] if recent else None

    @Property(str, notify=stateChanged)
    def repeatText(self) -> str:
        last = self._last_action()
        return f"Répéter : {last.text}" if last else "Répéter"

    @Property(str, notify=stateChanged)
    def repeatTooltip(self) -> str:
        last = self._last_action()
        if last is None:
            return ("Rien à répéter pour l'instant : chaque action faite ici "
                    "pourra être refaite sur d'autres photos cochées.")
        return f"{last.text}, avec les photos cochées maintenant" if last.enabled \
            else f"{last.text} : {last.detail}"

    @Property(bool, notify=stateChanged)
    def canRepeat(self) -> bool:
        last = self._last_action()
        return last is not None and last.enabled

    @Slot()
    def repeat(self) -> None:
        last = self._last_action()
        if last is not None and last.enabled:
            self.run_action(last.invocation)

    # -- menus -------------------------------------------------------------------------

    def _menu_item(self, text: str, do: Callable[[], None] | None, enabled: bool = True,
                   indent: bool = False) -> dict:
        key = len(self._menu) + 1
        if do is not None:
            self._menu[key] = do
        return {"id": key, "text": text, "enabled": enabled and do is not None, "heading": False,
                "indent": indent}

    @staticmethod
    def _heading(text: str) -> dict:
        return {"id": -1, "text": text, "enabled": False, "heading": True, "indent": False}

    def _invocation_item(self, suggestion, indent: bool = False) -> dict:
        text = suggestion.text if suggestion.enabled else f"{suggestion.text}  ({suggestion.detail})"
        invocation = suggestion.invocation
        return self._menu_item(text, (lambda: self.run_action(invocation)) if invocation else None,
                               suggestion.enabled, indent)

    @Slot(int)
    def runMenuItem(self, key: int) -> None:
        do = self._menu.get(key)
        self._menu.clear()
        if do is not None:
            do()

    @Slot(result="QVariantList")
    def repeatMenu(self):
        self._menu.clear()
        items = [self._heading("Répéter, avec les photos cochées :")]
        items += [self._invocation_item(s) for s in self.action_suggester().recent(8)]
        return items

    @Slot(result="QVariantList")
    def allActionsMenu(self):
        """« Autres » : every action, by theme."""
        self._menu.clear()
        items, group, in_albums = [], None, False
        for suggestion in self.action_suggester().all():
            spec = find(suggestion.spec_id)
            if spec.group != group:
                group, in_albums = spec.group, False
                items.append(self._heading(group))
            if spec.values is not None and spec.id == "album_add":  # A long list: indented.
                if not in_albums:
                    items.append(self._menu_item(spec.name, None, False))
                    in_albums = True
                items.append(self._invocation_item(suggestion, indent=True))
            else:
                items.append(self._invocation_item(suggestion))
        return items

    @Slot(result="QVariantList")
    def albumMenu(self):
        self._menu.clear()
        paths = self._checked_paths()
        items = [self._menu_item("Nouvel album avec ces photos…", lambda: self.run_action(
            Invocation("album_new", None, "Nouvel album")))]
        albums = self.library.collections.albums()
        if albums:
            items.append(self._heading("Ajouter à un album"))
            for album in albums:
                items.append(self._menu_item(
                    f"Ajouter à « {album.name} »",
                    lambda a=album: self.run_action(
                        Invocation("album_add", a.id, f"Ajouter à « {a.name} »")),
                    bool(paths)))
        return items

    @Slot(int, result="QVariantList")
    def tileMenu(self, i: int):
        """« … » of the current photo."""
        self._menu.clear()
        element = self.grid.element(i)
        if element is None:
            return []
        path, items = element.path, []
        album = self._collection_of(self.view)
        if album is not None and album.is_album:
            items.append(self._menu_item(f"Retirer de l'album « {album.name} »",
                                         lambda: self.controller.remove_from_album(album.id, [path])))
        items.append(self._menu_item("Ouvrir avec l'application habituelle",
                                     lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))))
        items.append(self._menu_item("Montrer le dossier", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(path.parent)))))
        day = element.day
        items.append(self._menu_item("Cocher toute la journée", lambda: self.controller.check_all(
            e.path for e in self.grid.elements if e.day == day)))
        items.append(self._menu_item("Informations…", lambda: self._info(path)))
        return items

    def _info(self, path: Path) -> None:
        element = self.library.get(path)
        if element is None:
            return
        size = element.size / 1_000_000
        size_text = f"{size:.1f} Mo".replace(".", ",") if size >= 0.1 else \
            f"{number(element.size // 1000)} ko"
        when = element.date
        source = "date de prise de vue" if element.taken_at else "date du fichier"
        self._tell("Informations", element.name,
                   f"{short_date(when.date())} à {when:%H:%M} ({source})\n"
                   f"Taille : {size_text}\nDossier : {element.folder}")

    # -- the checks and the bottom bar ------------------------------------------------

    @Property(int, notify=stateChanged)
    def checkedCount(self) -> int:
        return sum(1 for p in self.library.selection if self.library.get(p) is not None)

    @Property(str, notify=stateChanged)
    def checkedText(self) -> str:
        if self.trash_mode:
            return plural(self.library.trash_count(), "élément") + " dans la corbeille"
        n = self.checkedCount
        return f"{plural(n, 'photo')} {'cochées' if n > 1 else 'cochée'}"

    @Property(str, notify=stateChanged)
    def outsideText(self) -> str:
        if self.trash_mode:
            return "Rien n'est détruit avant « Vider »."
        shown = [e.path for e in self.grid.elements]
        outside = self.library.selection.count_outside(shown)
        return f"dont {number(outside)} hors de cette vue" if outside else ""

    @Property(bool, notify=stateChanged)
    def allFavorite(self) -> bool:
        checked = [p for p in self.library.selection if self.library.get(p) is not None]
        return bool(checked) and all(self.library.is_favorite(p) for p in checked)

    @Property(int, notify=stateChanged)
    def trashCount(self) -> int:
        return self.library.trash_count()

    @Property(bool, notify=stateChanged)
    def inAlbum(self) -> bool:
        current = self._collection_of(self.view)
        return current is not None and current.is_album

    @Slot()
    def checkAll(self) -> None:
        self.controller.check_all(e.path for e in self.grid.elements)

    @Slot()
    def invert(self) -> None:
        self.controller.invert(e.path for e in self.grid.elements)

    @Slot()
    def clearChecks(self) -> None:
        self.controller.clear_selection()

    @Slot(int)
    def toggleDay(self, row: int) -> None:
        paths = self.grid.day_paths(row)
        if all(p in self.library.selection for p in paths):
            self.controller.uncheck(paths)
        else:
            self.controller.check_all(paths)

    @Slot()
    def favoriteChecked(self) -> None:
        self.run_action(Invocation("unfavorite" if self.allFavorite else "favorite", None,
                                   "Retirer la ★" if self.allFavorite else "Marquer ★"))

    @Slot()
    def trashChecked(self) -> None:
        self.run_action(Invocation("trash", None, "Mettre à la corbeille"))

    @Slot()
    def removeFromAlbum(self) -> None:
        album = self._collection_of(self.view)
        if album is not None and album.is_album:
            self.controller.remove_from_album(album.id, self._checked_paths())

    def trash(self, paths: list[Path]) -> None:
        if not paths:
            return
        result = self.controller.trash(paths)
        if result.failed:
            lines = "\n".join(f"{p.name} : {why}" for p, why in result.failed[:10])
            self._tell("Corbeille", f"{plural(len(result.failed), 'fichier')} n'ont pas pu être "
                       "mis à la corbeille :", lines)

    @Slot()
    def restoreAll(self) -> None:
        self.restore(None)

    def restore(self, stored: list[Path] | None) -> None:
        """Put back the given trash items (their stored paths), or all of them."""
        entries = [entry for entry, element in self.library.trashed()
                   if stored is None or element.path in stored]
        if entries:
            self.controller.restore(entries)

    @Slot()
    def emptyTrash(self) -> None:
        count = self.library.trash_count()
        if not count:
            return
        self._ask("confirm", "Vider la corbeille", f"Détruire définitivement {plural(count, 'élément')} ?",
                  "Après cela, on ne peut plus les récupérer.", "Vider la corbeille", "Ne pas vider",
                  "", lambda yes, _: self.controller.empty_trash() if yes else None)

    # -- one photo: the bar of the current photo -----------------------------------------

    def _path(self, i: int) -> Path | None:
        element = self.grid.element(i)
        return element.path if element is not None else None

    @Slot(int)
    def trashOne(self, i: int) -> None:
        path = self._path(i)
        if path is not None:
            self.trash([path])

    @Slot(int)
    def favoriteOne(self, i: int) -> None:
        path = self._path(i)
        if path is not None:
            self.controller.set_favorite([path], not self.library.is_favorite(path))

    @Slot(int)
    def restoreOne(self, i: int) -> None:
        path = self._path(i)
        if path is not None:
            self.restore([path])

    @Slot(int)
    def largeOne(self, i: int) -> None:
        path = self._path(i)
        if path is not None:
            self.open_large(path)

    # -- seeing large (still the Widgets viewer, until its QML turn) ------------------

    def open_large(self, path: Path) -> None:
        if self.trash_mode:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            return
        self._show_big([e.path for e in self.grid.elements], path, self.view.label, per_page=1)

    @Slot()
    def openCheckedLarge(self) -> None:
        checked = View(CheckedSource()).elements(self.library)
        if checked:
            self._show_big([e.path for e in checked], None, "Photos cochées")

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

    # -- undo, text size ------------------------------------------------------------------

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
    def undoTooltip(self) -> str:
        text = self.controller.undo_stack.undoText()
        return f"Annuler : {text} (Ctrl-Z)" if text else "Rien à annuler"

    @Property(int, notify=fontSizeChanged)
    def fontSize(self) -> int:
        return int(self.settings.value("font_size", DEFAULT_FONT_SIZE))

    # -- the « Affichage » zone: text, photos' size, kind of display ----------------------

    @Property(int, notify=displayChanged)
    def photoSize(self) -> int:
        """Height of a row of photos, in pixels."""
        return self.grid.row_height

    @Property(int, constant=True)
    def photoSizeMin(self) -> int:
        return MIN_ROW_HEIGHT

    @Property(int, constant=True)
    def photoSizeMax(self) -> int:
        return MAX_ROW_HEIGHT

    @Slot(int)
    def setPhotoSize(self, height: int) -> None:
        height = max(MIN_ROW_HEIGHT, min(MAX_ROW_HEIGHT, round(height / GRID_STEP) * GRID_STEP))
        self.settings.setValue("display/photo_size", height)
        self._apply_sizes()

    @Slot(int)
    def stepPhotoSize(self, step: int) -> None:
        """Ctrl + wheel, Ctrl + / Ctrl −: one notch bigger or smaller."""
        self.setPhotoSize(self.grid.row_height + step * GRID_STEP)

    def _apply_sizes(self) -> None:
        """The rows follow the photos' size and the text's (a day's card)."""
        height = int(self.settings.value("display/photo_size", ROW_HEIGHT))
        header = 64 + 2 * (self.fontSize - DEFAULT_FONT_SIZE)
        if self.grid.set_sizes(height, header):
            self.gridReset.emit(True)
        self.displayChanged.emit()

    @Property("QVariantList", constant=True)
    def displays(self):
        """The kinds of display there are (core/displays.DISPLAYS): the choice
        shows only when there is more than one."""
        return [{"key": d.key, "label": d.label} for d in DISPLAYS.values()]

    @Property(str, notify=displayChanged)
    def display(self) -> str:
        return "grid"

    @Slot(int)
    def changeFontSize(self, step: int) -> None:
        current = self.fontSize
        i = min(range(len(FONT_SIZES)), key=lambda k: abs(FONT_SIZES[k] - current))
        size = FONT_SIZES[max(0, min(len(FONT_SIZES) - 1, i + step))]
        self.settings.setValue("font_size", size)
        self.fontSizeChanged.emit()
        self._apply_sizes()
        try:  # The Widgets viewer follows.
            from photospaces.ui.window import apply_font_size
            apply_font_size(size)
        except Exception:  # noqa: BLE001  Not in a QApplication: nothing to follow.
            pass

    # -- waits ------------------------------------------------------------------------------

    def _set_progress(self, text: str, done: int, total: int) -> None:
        self._progress = (text, done, total)
        if not text:
            self._progress_timer.stop()
            self._progress_shown = False
        elif not self._progress_shown and not self._progress_timer.isActive():
            self._progress_timer.start()
        self.progressChanged.emit()

    def _show_progress(self) -> None:
        self._progress_shown = bool(self._progress[0])
        self.progressChanged.emit()

    @Property(bool, notify=progressChanged)
    def progressShown(self) -> bool:
        return self._progress_shown

    @Property(str, notify=progressChanged)
    def progressText(self) -> str:
        return self._progress[0]

    @Property(float, notify=progressChanged)
    def progressValue(self) -> float:
        """0 to 1; -1 when the length is not known."""
        _, done, total = self._progress
        return min(done / total, 1.0) if total > 0 else -1.0

    # -- reactions to the controller ------------------------------------------------------

    def _selection_changed(self) -> None:
        # « Photos cochées » keeps what was unchecked until it is opened again:
        # nothing disappears under the user's hand, and a click puts it back.
        self.grid.marks_changed()
        self._rebuild_column()
        self.stateChanged.emit()

    def _content_changed(self) -> None:
        self.refresh()
        self._rebuild_column()

    def _marks_changed(self) -> None:
        self.grid.marks_changed()
        self.stateChanged.emit()

    def _collections_changed(self) -> None:
        self._suggester = None
        query = self._current_collection_tags()
        if query is not None:
            self.query = query
            self.searchChanged.emit()
            self.refresh()
        elif any(isinstance(c, (CollectionCriterion, NotCriterion)) for c in self.query.criteria):
            self.refresh()  # An album in the search gained or lost photos.
        if isinstance(self.view.source, CollectionSource):
            collection = self._collection_of(self.view)
            if collection is None:  # Deleted.
                self.set_view(View(AllSource()))
                return
            self.view = View(CollectionSource(collection.id, collection.name), self.view.query)
            self.searchChanged.emit()
            self.refresh()
        self._rebuild_column()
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

    # -- collections -------------------------------------------------------------------------

    def _chosen_collection(self):
        entry = self._chosen_entry()
        if entry is not None and "rename" in entry.verbs and isinstance(entry.source, CollectionSource):
            return self.library.collections.get(entry.source.collection_id)
        return None

    @Slot()
    def renameChosen(self) -> None:
        collection = self._chosen_collection()
        if collection is None:
            return
        kind = "l'album" if collection.is_album else "la règle"
        self._ask_name("Renommer", f"Nouveau nom de {kind} :", collection.name, "Renommer",
                       lambda name: self.controller.rename_collection(collection.id, name)
                       if name != collection.name else None)

    @Slot()
    def deleteChosen(self) -> None:
        collection = self._chosen_collection()
        if collection is None:
            return
        kind = "l'album" if collection.is_album else "la règle"
        self._ask("confirm", "Supprimer", f"Supprimer {kind} « {collection.name} » ?",
                  "Ses photos restent en place, intactes. « Annuler » en haut le remet si besoin.",
                  "Supprimer", "Garder", "",
                  lambda yes, _: self.controller.delete_collection(collection.id) if yes else None)

    @Slot()
    def benchDone(self) -> None:
        self.benchFinished.emit()

    # -- closing -------------------------------------------------------------------------------

    def stop(self) -> None:
        self.controller.stop()
