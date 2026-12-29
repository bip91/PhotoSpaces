"""Originals under their version (docs/maquette/Resume.html, screen 5,
decided 2026-12-27): most of the time one looks at the version, sometimes
at both. By default an original whose version is in the same view is not
shown; its version's badge says so (« Version ▸ ») and shows it beside it
(« Version ◂ », the original's badge « Original »), one at a time, not
kept; the person may show them all (her choice, kept by the page).

Hidden from the view itself, not only from the grid: what acts on the view
(a slideshow, a PDF, « Tout cocher ») does not take a photo twice. Nothing
is hidden that is not said: the band's title counts them.

The raw file of a shot whose JPEG is in the view goes the same way (decided
2026-12-29: 1 197 of 1 467 raw files have theirs beside them): « RAW ▸ ».

A face, a card (not a photo) is never hidden. No Qt.
"""

from __future__ import annotations

from collections.abc import Sequence

from .elements import RAW_EXTENSIONS, Element

UNDER = "under"  # A version whose original is hidden: « Version ▸ ».
BESIDE = "beside"  # A version whose original was shown by its badge: « Version ◂ ».
VERSION = "version"  # A version, its original shown with all of them, or not here: « Version ».
ORIGINAL = "original"  # An original shown beside its version: « Original ».
RAW_UNDER = "raw_under"  # A picture whose raw file is hidden: « RAW ▸ ».
RAW_BESIDE = "raw_beside"  # A picture whose raw file was shown by its badge: « RAW ◂ ».
RAW = "raw"  # A raw file shown beside its picture: « RAW ».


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
        versions = [e for e in elements if e.derived_from]
        if not versions:
            return found
        here = {id(e) for e in elements}
        for version in versions:
            original = library.original_of(version)
            if original is not None and id(original) in here:
                found[version.id] = original
        return found

    def raws(self, elements: Sequence[Element]) -> dict[str, Element]:
        """The pictures among these elements whose raw file is among them too:
        picture id → its raw file."""
        if not elements or not elements[0].is_element:  # Faces, cards.
            return {}
        raws = [e for e in elements if e.extension in RAW_EXTENSIONS]  # Few: the view is not asked photo by photo.
        found = [(self.library.picture_of(raw), raw) for raw in raws]
        found = [(picture, raw) for picture, raw in found if picture is not None]
        if not found:
            return {}
        here = set(map(id, elements))
        return {picture.id: raw for picture, raw in found if id(picture) in here}

    def apply(self, elements: Sequence[Element]) -> tuple[list[Element], dict[str, str]]:
        """These elements without the originals hidden, and the badge of each
        version or original concerned (its id → UNDER, BESIDE, VERSION, ORIGINAL)."""
        pairs, raws = self.pairs(elements), self.raws(elements)
        marks: dict[str, str] = {}
        if not pairs and not raws:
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
            if e.derived_from and e.id not in marks:
                marks[e.id] = VERSION
        for picture_id, raw in raws.items():  # Said rather than « Original »: the way to the raw file.
            if raw.id in self.shown:
                marks[picture_id] = RAW_BESIDE
            elif not self.all:
                marks[picture_id] = RAW_UNDER
                hidden.add(id(raw))
                continue
            marks[raw.id] = RAW
        kept = [e for e in elements if id(e) not in hidden] if hidden else list(elements)
        return kept, marks

    def toggle(self, version: Element) -> bool:
        """Its badge clicked: its original shown beside it, or hidden again.
        False if it is no version with its original here."""
        original = self.library.raw_of(version) or self.library.original_of(version)
        if original is None or self.all:
            return False
        self.shown ^= {original.id}
        return True
