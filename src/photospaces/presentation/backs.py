"""What is written on the back of a photo: in a few lines, what has been said of it (when, on what
occasion, where, who, a few words, its albums); never what is only supposed. No Qt."""

from __future__ import annotations

from photospaces.core.attributes import day_title
from photospaces.core.commented import COMMENTABLE, brief
from photospaces.core.elements import Element


def moment(element: Element) -> str:
    """« Mercredi 25 décembre 2024, 10 h 05 »; "" without a date."""
    taken = element.date
    return f"{day_title(taken.date())}, {taken.hour} h {taken.minute:02}" if taken else ""


class Backs:
    """The backs of a library's photos."""

    def __init__(self, library) -> None:
        self.library = library
        self._commented: tuple = (None, frozenset())

    def is_written(self, element: Element) -> bool:
        """Whether there is more than its date: then it is worth turning."""
        engine = self.library.engine
        if self._commented[0] != engine.changes:
            self._commented = (engine.changes, frozenset(i for i, text in engine.having("Element", "comment") if text))
        return element.id in self._commented[1] or bool(self.library.best.tags(element))

    def lines(self, element: Element) -> list[str]:
        library, i = self.library, element.id
        place = library.places.located().get(i)
        things, known = library.things.categories, library.things.said()[0].get(i, ())
        people = dict.fromkeys(person.name for person, _ in library.people.on(i))
        found = [moment(element),
                 ", ".join(sorted(library.events.title(e) for e in library.events.said().get(i, ()))),
                 library.places.title(place) if place else "",
                 ", ".join(people),
                 *(f"« {brief(text)} »" for text in COMMENTABLE.said(library, [i])),
                 ", ".join(a.name for a in library.collections.albums() if i in a.members),
                 ", ".join(sorted(things.get(k).name for k in known if things.get(k) is not None))]
        return [line for line in found if line]


__all__ = ["Backs", "moment"]
