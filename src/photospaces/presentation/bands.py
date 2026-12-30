"""What the header of a band offers to say of all of it, beside « Tout
cocher » (decided 2026-12-29). No Qt."""

from __future__ import annotations

from .actions import Invocation


def offers(source, members: list) -> list[Invocation]:
    """On faces alike not named yet: « C'est Lucie » if she is proposed for all of
    them, or they look like her, « Non identifiés » (« Pas Lucie » beside it said it
    twice: decided 2026-12-29)."""
    if not source.to_name(members):
        return []
    found, person = [Invocation("unidentify", "", "Non identifiés")], source.likely_person(members)
    if person is not None:
        found.insert(0, Invocation("confirm_person", person[0], f"C'est {person[1]}"))
    return found
