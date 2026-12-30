"""The templates a book's page may take: the application's (viewers) and the
person's (core/layouts), whose frames are worked out from her choices. No Qt.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import NamedTuple

from photospaces.core.layouts import LayoutStore

from .viewers import BOOK_LAYOUTS, TEMPLATES, PageLayout, Template


class Own(NamedTuple):
    """One of the person's: its identity is its key."""

    id: str
    name: str
    layout: PageLayout


class PageTemplates:
    def __init__(self, store: LayoutStore) -> None:
        self.store = store

    def __iter__(self) -> Iterator[Own]:
        return (Own(t.id, t.name, PageLayout.from_dict(t.choices)) for t in self.store)

    def get(self, key: str) -> Own | None:
        """One of the person's."""
        return next((t for t in self if t.id == key), None)

    def layout(self, key: str) -> PageLayout | None:
        """The choices of a template: one of the book's, or the person's."""
        if key in BOOK_LAYOUTS:
            return BOOK_LAYOUTS[key][1]
        own = self.get(key)
        return own.layout if own is not None else None

    def template(self, key: str) -> Template | None:
        """A template by its key: one of the application's, or the person's."""
        if key in TEMPLATES:
            return TEMPLATES[key]
        own = self.get(key)
        return own.layout.template(own.id, own.name) if own is not None else None

    def of_pages(self, kept: dict) -> dict[int, Template]:
        """A kept book's pages of their own ({"3": {template, layout}}) as templates."""
        found = {}
        for number, page in kept.items():
            own = self.get(page.get("template", ""))
            found[int(number)] = PageLayout.from_dict(page.get("layout") or {}).template(
                page.get("template") or "mine", own.name if own is not None else "Ma page")
        return found
