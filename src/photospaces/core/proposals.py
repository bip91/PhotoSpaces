"""A proposal (docs/05, « Réification », 3): what a recogniser, or later
the photos around (an outing, a date, GPS), proposes about a photo: « Peut-
être Lucie », « Peut-être : Passereaux ». Computed, never in the universe;
it becomes a fact when the person confirms it, and the fact keeps where it
came from (``by``, on the link: the provenance of a fact).

No Qt.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Proposal:
    element: object  # The photo (core/elements.Element).
    subject: str  # What is proposed: a subject's identity (a person), or a vocabulary's key (a category).
    name: str  # As the person reads it.
    score: float  # How likely, between 0 and 1.
    by: str  # What proposes: a recogniser and the version of its analysis (« objects:1 »).
    region: tuple[float, float, float, float] | None = None  # Where, if on a part (a face).
    about: str | None = None  # Who it concerns, if anyone (a birthday: the person's identity).
