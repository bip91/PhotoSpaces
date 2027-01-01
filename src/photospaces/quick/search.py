"""The search bar: its tags (the view first, then the criteria of the
query), what typing suggests, the Type menu, saving the search as a rule.
The query is the page's (what is shown); the bar edits it."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core import (
    AllSource, CollectionSource, Query, View,
)
from photospaces.core import traits
from photospaces.core.attributes import parse_term
from photospaces.core.suggest import Suggester, known_criteria
from photospaces.core.views import LibraryResolver
from photospaces.quick.text import number

SEARCH_HINT = "Chercher : nom, 2024, juillet 2024, vidéos… ; -nom pour exclure"


class Search(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._suggester: Suggester | None = None
        page.searchChanged.connect(self.changed)
        page.viewChanged.connect(self.changed)
        page.theme.changed.connect(self.changed)

    def forget(self) -> None:
        """The photos shown changed: suggestions are counted again, when asked."""
        self._suggester = None

    def _view_tag(self) -> str | None:
        return self.page.view.source.tag(self.page.library)

    def _tagged(self) -> bool:
        return bool(self.page.query) or self._view_tag() is not None

    @Property("QVariantList", notify=changed)
    def tags(self):
        """The view first (its cross searches everywhere), then the criteria."""
        page, tags = self.page, []
        label = self._view_tag()
        if label is not None:
            background, colour = page.theme.now.family("view")
            tags.append({"index": -1, "label": label, "background": background, "colour": colour,
                         "tooltip": "Retirer : chercher dans toutes les photos"})
        for i, criterion in enumerate(page.query.criteria):
            background, colour = page.theme.now.family(criterion.tag_style)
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
        return f"{number(len(page.grid.members))} sur {number(page.total)}"

    @Property(bool, notify=changed)
    def canSave(self) -> bool:
        page = self.page
        return self._tagged() and page.view.source.as_rule(page.library, page.query) is not None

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
            elements = self.page.grid.members
            elements = self.page.view.source.photos_of(elements)  # A face, a camera: by its photos.
            known = {a: [c for _, c in found] for a, found in known_criteria(library).items()}
            self._suggester = Suggester(elements, known.pop("Member.collections"),
                                        traits.element_traits(library, elements),
                                        LibraryResolver(library), library.engine.schema,
                                        known.pop("Depicts.people"), known.pop("Shows.things"), known)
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
        items, group = [], ""
        for value in suggester.values_of("Stored.type"):  # Kinds, then extensions.
            if value.group != group:
                group = value.group
                items.append(menus.heading(group))
            items.append(menus.item(f"{value.text.split(' : ', 1)[-1]}  ({number(value.count)})",
                                    lambda c=value.criterion: self.add(c)))
        return items

    @Slot(int, result="QVariantList")
    def moreMenu(self, fitting: int):
        """Where the bar is short of room: the tags after the ``fitting`` first ones, and
        what to do with the search."""
        menus = self.page.menus
        menus.start()
        items = []
        if self.count:
            items.append(menus.target(f"{self.count} photos"))
        hidden = self.tags[fitting:]
        if hidden:
            items.append(menus.heading("Critères aussi appliqués"))
            items += [menus.item(f"{tag['label']}  ×", lambda i=tag["index"]: self.removeTag(i)) for tag in hidden]
        if self.canSave:
            items.append(menus.item("Enregistrer cette recherche…", self.save))
        items.append(menus.item("Tout effacer", self.clear))
        return items

    @Slot()
    def save(self) -> None:
        """The tags become a rule: its base is the view, folders become criteria."""
        page = self.page
        rule = page.view.source.as_rule(page.library, page.query)
        if rule is None:
            return
        base, query = rule
        default = ", ".join(c.label.split(" : ", 1)[-1] for c in query.criteria) or "Ma recherche"

        def save(name: str) -> None:
            rule = page.controller.create_rule(name, query, base)
            page.query = Query()
            page.set_view(View(CollectionSource(rule.id, rule.name)))
        page.questions.name("Enregistrer la recherche",
                            "Nom de la règle (elle se remplira toute seule) :",
                            default, "Enregistrer", save)
