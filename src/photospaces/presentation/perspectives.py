"""What one works in (docs/05, « Réification », 6): a perspective is a
view, its search and its checks, kept together. The page has one per tab
and per kind of tag (« photos », « tags:people », « tags:things »); going
back to one finds it as it was left. The photos' checks are the library's
(they last from one view to another); those of a kind of tag are its own.

No Qt.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from photospaces.core.search import Query
from photospaces.core.selection import Selection
from photospaces.core.views import View


@dataclass(eq=False)
class Perspective:
    key: str
    view: View
    query: Query = field(default_factory=Query)
    selection: Selection = field(default_factory=Selection)


def key_of(tab: str, kind: str | None = None) -> str:
    return "photos" if tab == "photos" else f"tags:{kind}"
