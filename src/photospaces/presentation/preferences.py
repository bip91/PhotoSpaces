"""The settings (« Réglages », docs/maquette/Reglages.html) as objects: any presentation draws
them. A ``Preference`` says its category, the words that find it, and its ``rows`` as they are
now: what it is, its value, what one can do (``Button``: something happens or is asked;
``Options``: one among a few, changed at once, undone like any action). A new one is a class,
given to ``Preferences``: it is then in its category, in the search and in « Que faire ? ».

No Qt.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from photospaces.core.search import fold


@dataclass(frozen=True)
class Category:
    key: str
    label: str
    section: str  # Its title in the column.


APP, PHOTOS, SHARING, INSTALLER = "L'application", "Vos photos", "Partager", "Pour qui installe"
DISPLAY = Category("display", "Affichage", APP)
STARTING = Category("starting", "Démarrage", APP)
SHOWS = Category("shows", "Diaporama", APP)
FOLDERS = Category("folders", "Dossiers et disques", PHOTOS)
RECOGNITION = Category("recognition", "Reconnaissance", PHOTOS)
DESTINATIONS = Category("destinations", "Destinations", SHARING)
INTERNET = Category("internet", "Internet", SHARING)
ASSISTANT = Category("assistant", "Assistant extérieur", INSTALLER)
BACKUPS = Category("backups", "Noms, albums, retouches", INSTALLER)
CATEGORIES = (DISPLAY, STARTING, SHOWS, FOLDERS, RECOGNITION, DESTINATIONS, INTERNET, ASSISTANT, BACKUPS)


@dataclass(frozen=True)
class Button:
    label: str
    do: Callable[[], None]
    danger: bool = False
    enabled: bool = True


@dataclass(frozen=True)
class Options:
    choices: Sequence[tuple[str, str]]  # (its key, as said).
    current: str
    pick: Callable[[str], None]
    undoes: bool = False  # What it changes is undone by itself (an operation of the universe).

    @classmethod
    def yes_no(cls, yes: str, no: str, now: bool, pick: Callable[[bool], None]) -> Options:
        return cls((("yes", yes), ("no", no)), "yes" if now else "no", lambda key: pick(key == "yes"))


@dataclass(frozen=True)
class Row:
    title: str
    value: str = ""
    detail: str = ""
    controls: tuple[Button | Options, ...] = field(default=())


@dataclass(frozen=True)
class Field:
    """One thing to fill in: words, or one of ``choices``."""

    key: str
    label: str
    value: str = ""
    hint: str = ""
    choices: Sequence[tuple[str, str]] = ()


@dataclass(frozen=True)
class Form:
    """A few to fill in at once; ``done(values)`` says what is wrong, "" once kept."""

    title: str
    fields: Sequence[Field]
    yes: str
    done: Callable[[dict[str, str]], str]
    no: str = "Annuler"


class Preference:
    key = ""
    label = ""  # The title of its card; how it is found.
    category: Category
    words: tuple[str, ...] = ()  # Others that find it.

    def rows(self) -> list[Row]:
        """As it is now; none: nothing to set here."""
        raise NotImplementedError

    def found(self, typed: Sequence[str]) -> bool:
        """Every word typed begins one of its own, its category's or its rows'."""
        said = " ".join((self.label, self.category.label, *self.words, *(f"{r.title} {r.value}" for r in self.rows())))
        own = fold(said).replace("«", " ").replace("'", " ").replace("’", " ").split()
        return all(any(w.startswith(t) for w in own) for t in typed)


class Preferences:
    def __init__(self, all_: Sequence[Preference]) -> None:
        self.all = tuple(all_)

    def __iter__(self):
        return iter(self.all)

    def get(self, key: str) -> Preference | None:
        return next((p for p in self.all if p.key == key), None)

    @property
    def categories(self) -> list[Category]:
        held = {p.category for p in self.all}
        return [c for c in CATEGORIES if c in held]

    def of(self, category: Category) -> list[Preference]:
        return [p for p in self.all if p.category is category]

    def search(self, text: str) -> list[Preference]:
        typed = fold(text).replace("'", " ").split()
        return [p for c in self.categories for p in self.of(c) if p.found(typed)]


__all__ = ["ASSISTANT", "BACKUPS", "CATEGORIES", "DESTINATIONS", "DISPLAY", "FOLDERS", "INTERNET", "RECOGNITION",
           "SHOWS", "Button", "Category", "Field", "Form", "Options", "Preference", "Preferences", "Row"]
