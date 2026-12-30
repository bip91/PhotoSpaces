"""What a verb acts on (docs/06, « La cible »).

An action is a verb, a target, a complement. The target is chosen before the
verb runs and does not change after (its members are kept, not asked again),
and it always says itself in words: « 3 photos cochées », « Les 23 photos
affichées ». Each way of choosing is a class; an ``ActionSpec`` declares those
it takes (``targets``), so that nothing which changes the photos ever acts on
a whole view the person did not designate.

No Qt here.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import NamedTuple


class Words(NamedTuple):
    """What the members are called: photos, faces, cameras (``Source.kind_words``)."""

    one: str = "photo"
    many: str = "photos"
    feminine: bool = True

    def counted(self, n: int) -> str:
        return f"{n:,}".replace(",", " ") + " " + (self.many if n > 1 else self.one)

    def agreed(self, participle: str, n: int) -> str:
        """« cochée », « cochés »…"""
        return participle + ("e" if self.feminine else "") + ("s" if n > 1 else "")

    @property
    def this(self) -> str:
        if self.feminine:
            return f"Cette {self.one}"
        return f"{'Cet' if self.one[0] in 'aeiouhéè' else 'Ce'} {self.one}"

    @property
    def the(self) -> str:
        if self.one[0] in "aeiouhéè":
            return f"L'{self.one}"
        return f"{'La' if self.feminine else 'Le'} {self.one}"


@dataclass(frozen=True)
class Target:
    """``paths``: the photos' paths, or the keys of faces or cameras."""

    paths: tuple = ()
    words: Words = Words()

    one = False  # A single member, chosen by its own button.
    whole_view = False  # Nothing was designated: all that the view shows.
    collection_id = None  # The collection it is, if it is one: shown and put out as it was kept.

    def do(self, host, verb, args: tuple) -> str:
        """A gesture of the core, on what it holds."""
        return host.do(verb, self.paths, *args)

    def only(self, keep) -> Target:
        """The same, with only the members ``keep`` accepts."""
        return replace(self, paths=tuple(p for p in self.paths if keep(p)))

    @property
    def text(self) -> str:
        """Said at the head of a menu, on a button, by « Annuler »."""
        raise NotImplementedError

    @property
    def within(self) -> str:
        """Said after something else: « … · 3 photos cochées », « … · la photo affichée »."""
        return self.text[0].lower() + self.text[1:]

    @property
    def title(self) -> str:
        """The name of what is made from it (a slideshow, a PDF)."""
        return self.text


@dataclass(frozen=True)
class Chosen(Target):
    """Several members the person designated."""


@dataclass(frozen=True)
class Checked(Chosen):
    """The checked ones, in the view or out of it."""

    @property
    def text(self) -> str:
        n = len(self.paths)
        return f"{self.words.counted(n)} {self.words.agreed('coché', n)}"

    @property
    def title(self) -> str:
        return f"{self.words.many.capitalize()} {self.words.agreed('coché', 2)}"


@dataclass(frozen=True)
class Band(Chosen):
    """All of a band of the grid (a day, « Peut-être Lucie »), from its header."""

    name: str = ""

    @property
    def text(self) -> str:
        return f"{self.name} : {self.words.counted(len(self.paths))}"

    @property
    def title(self) -> str:
        return self.name


@dataclass(frozen=True)
class Asked(Chosen):
    """Those a request named, shown, and agreed to (presentation/requests)."""

    name: str = ""  # « Lucie · Granville ».

    @property
    def text(self) -> str:
        return f"{self.words.counted(len(self.paths))} · {self.name}"

    @property
    def title(self) -> str:
        return self.name


@dataclass(frozen=True)
class One(Target):
    """One member, by its own bar, its « … », its sheet."""

    one = True

    @property
    def text(self) -> str:
        return self.words.this


@dataclass(frozen=True)
class Current(One):
    """The current one of the grid (its frame, its bar), for the action line
    alone, where what a line acts on is written beside it (docs/06, rule 3)."""


@dataclass(frozen=True)
class OnScreen(One):
    """Seen large with nothing checked: the photo on the screen; ``among``
    several, the one with the ring."""

    among: int = 1

    @property
    def text(self) -> str:
        return f"{self.words.the} {self.words.agreed('entouré' if self.among > 1 else 'affiché', 1)}"


@dataclass(frozen=True)
class Shown(Target):
    """Nothing checked: what the view shows. Only for what changes nothing."""

    name: str = ""
    collection_id: str | None = None

    whole_view = True

    @property
    def text(self) -> str:
        n = len(self.paths)
        said = self.words.agreed("affiché", n)
        return f"{self.words.the} {said}" if n == 1 else f"Les {self.words.counted(n)} {said}"

    @property
    def title(self) -> str:
        return self.name


@dataclass(frozen=True)
class CheckedBehind(Checked):
    """The photos of what is checked (faces): « 3 photos, des visages cochés »."""

    behind: Words = Words()

    @property
    def text(self) -> str:
        return f"{self.words.counted(len(self.paths))}, des {self.behind.many} {self.behind.agreed('coché', 2)}"

    @property
    def title(self) -> str:
        return f"Photos des {self.behind.many} {self.behind.agreed('coché', 2)}"


@dataclass(frozen=True)
class ShownBehind(Shown):
    """The photos of what the view shows (faces)."""

    behind: Words = Words()

    @property
    def text(self) -> str:
        return f"{self.words.counted(len(self.paths))}, des {self.behind.many} {self.behind.agreed('affiché', 2)}"


@dataclass(frozen=True)
class Subject(Target):
    """An object itself (an album, a person, the trash), not its photos."""

    id: str = ""  # Its identity; the trash: none, there is one.
    name: str = ""

    @property
    def within(self) -> str:
        return self.text  # A name: as the person writes it.

    def do(self, host, verb, args: tuple) -> str:
        return host.do_on(verb, [self.id], *args)

    @property
    def text(self) -> str:
        return self.name
