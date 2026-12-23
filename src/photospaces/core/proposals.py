"""A proposal (docs/05, « Réification », 3): what a recogniser, or later
the photos around (an outing, a date, GPS), proposes about a photo: « Peut-
être Lucie », « Peut-être : Passereaux ». Computed, never in the universe;
it becomes a fact when the person confirms it, and the fact keeps where it
came from (``by``, on the link: the provenance of a fact).

No Qt.
"""

from __future__ import annotations

from typing import NamedTuple


class Proposal(NamedTuple):
    """Immutable; a named tuple, three times quicker to make than a frozen
    dataclass: one per photo not said yet (37 000 of 50 000; perf review, 2026-12-24)."""

    element: object  # The photo (core/elements.Element).
    subject: str  # What is proposed: a subject's identity (a person), or a vocabulary's key (a category).
    name: str  # As the person reads it.
    score: float  # How likely, between 0 and 1.
    by: str  # What proposes: a recogniser and the version of its analysis (« objects:1 »).
    region: tuple[float, float, float, float] | None = None  # Where, if on a part (a face).
    about: str | None = None  # Who it concerns, if anyone (a birthday: the person's identity).
