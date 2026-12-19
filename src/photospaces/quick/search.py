"""The search bar: its tags (the view first, then the criteria of the
query), what typing suggests, the Type menu, saving the search as a rule.
The query is the page's (what is shown); the bar edits it."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core import (
    AllSource, CheckedSource, CollectionCriterion, CollectionSource, FolderCriterion,
    FolderSource, KindCriterion, Query, RecentSource, TrashSource, View,
)
from photospaces.core import traits
from photospaces.core.elements import Kind
from photospaces.core.search import KIND_LABELS_FR, ExtensionCriterion, parse_term
from photospaces.core.suggest import Suggester
from photospaces.core.views import collection_members
from photospaces.ui import style
from photospaces.ui.text import number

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


class Search(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._suggester: Suggester | None = None
        page.searchChanged.connect(self.changed)
        page.viewChanged.connect(self.changed)

    def forget(self) -> None:
        """The photos shown changed: suggestions are counted again, when asked."""
        self._suggester = None

    def _tagged(self) -> bool:
        return bool(self.page.query) or view_tag(self.page.view) is not None

    @Property("QVariantList", notify=changed)
    def tags(self):
        """The view first (its cross searches everywhere), then the criteria."""
        page, tags = self.page, []
        collection = page.collection_of(page.view)
        label = collection_tag(collection) if collection else view_tag(page.view)
        if label is not None:
            background, colour = style.FAMILY_COLOURS["view"]
            tags.append({"index": -1, "label": label, "background": background, "colour": colour,
                         "tooltip": "Retirer : chercher dans toutes les photos"})
        for i, criterion in enumerate(page.query.criteria):
            background, colour = style.FAMILY_COLOURS.get(criterion.family.value,
                                                          style.FAMILY_COLOURS["name"])
            tags.append({"index": i, "label": criterion.label, "background": background,
                         "colour": colour, "tooltip": "Retirer ce critère"})
        return tags

    @Property(str, notify=changed)
    def hint(self) -> str:
        return "Ajouter un critère… (-texte pour exclure)" if self._tagged() else SEARCH_HINT

    @Property(str, notify=changed)
    def count(self) -> str:
        page = self.page
        if not page.query:
            return ""
        return f"{number(len(page.grid.elements))} sur {number(page.total)}"

    @Property(bool, notify=changed)
    def canSave(self) -> bool:
        page = self.page
        if isinstance(page.view.source, TrashSource):
            return False
        collection = page.collection_of(page.view)
        if collection is not None and collection.is_album:
            return False
        return self._tagged()

    @Property(bool, notify=changed)
    def canClear(self) -> bool:
        return self._tagged()

    @Slot(int)
    def removeTag(self, index: int) -> None:
        page = self.page
        if index < 0:
            page.set_view(View(AllSource()))
        elif index < len(page.query.criteria):
            page.set_query(page.query.remove(page.query.criteria[index]))

    @Slot()
    def removeLastTag(self) -> None:
        page = self.page
        if page.query:
            page.set_query(page.query.remove(page.query.criteria[-1]))

    @Slot()
    def clear(self) -> None:
        self.page.query = Query()
        self.page.suggestions.hide()
        self.page.set_view(View(AllSource()))

    def suggester(self) -> Suggester:
        """Suggestions count among the photos shown now."""
        if self._suggester is None:
            library = self.page.library
            collections = [
                CollectionCriterion(c.id, c.name, c.is_album,
                                    collection_members(library, c.id) if c.is_album
                                    else frozenset())
                for c in library.collections
            ]
            elements = self.page.grid.elements
            self._suggester = Suggester(elements, collections,
                                        traits.element_traits(library, elements))
        return self._suggester

    def add(self, criterion) -> None:
        self.page.suggestions.hide()
        self.page.set_query(self.page.query.add(criterion))

    @Slot(str, bool)
    def typed(self, text: str, force: bool) -> None:
        """While typing; an empty field only when asked (click, ↓): then the
        kinds of filters there are."""
        if not (text.strip() or force):
            self.page.suggestions.hide()
            return
        self.page.suggestions.show("search", self.suggester().suggest(text), self._choose)

    def _choose(self, suggestion) -> str:
        if suggestion.criterion is None:  # A kind of filter: « Dossier : », then its values.
            self.typed(suggestion.fill, True)
            return suggestion.fill
        self.add(suggestion.criterion)
        return ""

    @Slot(str, result=str)
    def enter(self, text: str) -> str:
        """Enter with nothing highlighted: what was typed becomes a tag.
        Returns the text to leave in the field."""
        criterion = parse_term(text)
        if criterion is None:
            return text
        self.add(criterion)
        return ""

    @Slot(result="QVariantList")
    def typeMenu(self):
        menus, suggester = self.page.menus, self.suggester()
        menus.start()
        items = [menus.item(f"{KIND_LABELS_FR[kind]}  ({number(suggester.kinds[kind])})",
                            lambda k=kind: self.add(KindCriterion(k)))
                 for kind in Kind]
        extensions = suggester.extension_counts()
        if extensions:
            items.append(menus.heading("Par extension"))
            items += [menus.item(f"{extension}  ({number(n)})",
                                 lambda e=extension: self.add(ExtensionCriterion(e)))
                      for extension, n in extensions]
        return items

    @Slot()
    def save(self) -> None:
        """The tags become a rule: its base is the view, folders become criteria."""
        page = self.page
        source, query = page.view.source, page.query
        base = "all"
        if isinstance(source, RecentSource):
            base = "recent"
        elif isinstance(source, CheckedSource):
            base = "checked"
        elif isinstance(source, FolderSource):
            query = query.add(FolderCriterion(source.folder))
        elif isinstance(source, CollectionSource):
            rule = page.collection_of(page.view)
            base = rule.base
            for criterion in rule.query.criteria:
                query = query.add(criterion)
        default = ", ".join(c.label.split(" : ", 1)[-1] for c in query.criteria) or "Ma recherche"

        def save(name: str) -> None:
            rule = page.controller.create_rule(name, query, base)
            page.query = Query()
            page.set_view(View(CollectionSource(rule.id, rule.name)))
        page.questions.name("Enregistrer la recherche",
                            "Nom de la règle (elle se remplira toute seule) :",
                            default, "Enregistrer", save)
