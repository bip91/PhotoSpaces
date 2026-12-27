"""Originals under their version (docs/maquette/Resume.html, screen 5,
decided 2026-12-27): most of the time one looks at the version, sometimes
at both. By default an original whose version is in the same view is not
shown; its version's badge says so (« Version ▸ ») and shows it beside it
(« Version ◂ », the original's badge « Original »), one at a time, not
kept; the person may show them all (her choice, kept by the page).

Hidden from the view itself, not only from the grid: what acts on the view
(a slideshow, a PDF, « Tout cocher ») does not take a photo twice. Nothing
is hidden that is not said: the band's title counts them.

A face, a card (not a photo) is never hidden. No Qt.
"""

from __future__ import annotations

from collections.abc import Sequence

from .elements import Element

UNDER = "under"  # A version whose original is hidden: « Version ▸ ».
BESIDE = "beside"  # A version whose original was shown by its badge: « Version ◂ ».
VERSION = "version"  # A version, its original shown with all of them, or not here: « Version ».
ORIGINAL = "original"  # An original shown beside its version: « Original ».


class Originals:
    """Which originals the views show (``all``, ``shown`` one by one)."""

    def __init__(self, library) -> None:
        self.library = library
        self.all = False  # Every original shown (the person's choice).
        self.shown: set[str] = set()  # Originals shown by their version's badge (ids; not kept).

    def pairs(self, elements: Sequence[Element]) -> dict[str, Element]:
        """The versions among these elements whose original is among them
        too: version id → its original."""
        library, found = self.library, {}
        versions = [e for e in elements if e.element is e and e.derived_from]
        if not versions:
            return found
        here = {id(e) for e in elements}
        for version in versions:
            original = library.original_of(version)
            if original is not None and id(original) in here:
                found[version.id] = original
        return found

    def apply(self, elements: Sequence[Element]) -> tuple[list[Element], dict[str, str]]:
        """These elements without the originals hidden, and the badge of each
        version or original concerned (its id → UNDER, BESIDE, VERSION, ORIGINAL)."""
        pairs = self.pairs(elements)
        marks: dict[str, str] = {}
        if not pairs:
            return list(elements), marks
        hidden = set()
        for version_id, original in pairs.items():
            if self.all:
                marks[version_id], marks[original.id] = VERSION, ORIGINAL
            elif original.id in self.shown:
                marks[version_id], marks[original.id] = BESIDE, ORIGINAL
            else:
                marks[version_id] = UNDER
                hidden.add(id(original))
        for e in elements:  # A version whose original is elsewhere: still a version.
            if e.element is e and e.derived_from and e.id not in marks:
                marks[e.id] = VERSION
        kept = [e for e in elements if id(e) not in hidden] if hidden else list(elements)
        return kept, marks

    def toggle(self, version: Element) -> bool:
        """Its badge clicked: its original shown beside it, or hidden again.
        False if it is no version with its original here."""
        original = self.library.original_of(version)
        if original is None or self.all:
            return False
        self.shown ^= {original.id}
        return True
