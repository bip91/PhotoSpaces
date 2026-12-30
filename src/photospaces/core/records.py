"""« Autres données » (docs/05, « Réification », 10): the small objects one
otherwise reaches only through others (a camera through a photo), shown in
the tab « Étiquettes » like the kinds of tag: a column of their types, and
each object a member of a view, a card, with the verbs of its traits; the
search still filters (a camera is shown when some of its photos match).
Cameras first; templates, kept views, places' services later.

No Qt.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from .cameras import say_offset
from .topics import WHOSE
from .views import BaseSource

if TYPE_CHECKING:
    from .attributes import Group
    from .library import Library

CAMERA_TRAITS = frozenset({"Clocked", "Checkable"})


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'s' if n > 1 else ''}".replace(",", " ")


class CameraKey(NamedTuple):
    """A camera's key in the checks and the grid: its model."""

    model: str


@dataclass(frozen=True, eq=False)
class CameraMember:
    """A camera, as a view shows it: its photos (by date), what is said of it."""

    model: str
    label: str  # As the person calls it.
    photos: tuple
    offset: int = 0
    owner_said: bool = False
    owner: object = None  # The person (core/people), if said and identified.
    traits = CAMERA_TRAITS
    kind_word = ("appareil", "appareils")
    tile_proportions = 1.0
    is_element = False  # A card, its picture its latest photo.
    derived_from = None
    region = None  # Its photo whole.

    @property
    def key(self) -> CameraKey:
        return CameraKey(self.model)

    @property
    def element(self):
        """Its picture: its latest photo."""
        return self.photos[-1]

    @property
    def path(self) -> Path:
        return self.element.path

    @property
    def name(self) -> str:
        return self.label

    @property
    def extension(self) -> str:
        return self.element.extension

    @property
    def sort_key(self):
        return self.element.sort_key

    @property
    def owner_name(self) -> str:
        if not self.owner_said:
            return ""
        return self.owner.name if self.owner is not None else "Non identifié"

    @property
    def caption(self) -> str:
        """What its card says under its name."""
        said = [plural(len(self.photos), "photo")]
        if self.label != self.model:
            said.append(self.model)
        if self.offset:
            said.append(f"horloge {say_offset(self.offset)}")
        return " · ".join(said)


def cameras(library: Library) -> list[CameraMember]:
    """Every camera the photos name, with what is said of it; most photos first."""
    by_model: dict[str, list] = defaultdict(list)
    for element in library.elements():
        if element.camera:
            by_model[element.camera].append(element)
    said = {c.model: c for c in library.cameras}
    found = []
    for model, photos in by_model.items():
        camera = said.get(model)
        owner_said, owner = library.cameras.owner(model, library.people) if camera else (False, None)
        found.append(CameraMember(model, camera.name if camera else model,
                                  tuple(library.in_date_order(photos)),
                                  camera.offset if camera else 0, owner_said, owner))
    return sorted(found, key=lambda c: (-len(c.photos), c.label.casefold()))


@dataclass(frozen=True)
class CamerasSource(BaseSource):
    """The cameras, by whose they are: each person's, not identified, not said."""

    label: str = "Appareils"
    key = "data:cameras"
    container = "Everything"
    keeps_order = True
    members = True  # Its members are not photos: checked and found their own way.
    offers_people = True  # Its verbs choose among the people (« Propriétaire »).
    kind_words = ("appareil", "appareils")
    checking_hint = "Cochez un appareil pour dire à qui il est, ou corriger son heure."
    feminine = False

    def tag(self, library: Library) -> str | None:
        return "Appareils"

    def empty_text(self, library: Library) -> str:
        return "Aucune photo ne nomme son appareil."

    def as_rule(self, library: Library, query) -> None:
        return None

    def elements(self, library: Library) -> list[CameraMember]:
        found = cameras(library)
        rank = {"": 2, "Non identifié": 1}
        return sorted(found, key=lambda c: (rank.get(c.owner_name, 0), c.owner_name.casefold()))

    def found(self, members: list, matches) -> list:
        """A camera is found when some of its photos are."""
        return [m for m in members if any(map(matches, m.photos))]

    def photos_of(self, members: list) -> list:
        return [e for m in members for e in m.photos]

    def checked(self, library: Library, selection) -> list[CameraMember]:
        return [m for m in self.elements(library) if m.key in selection]

    def groups(self, members: list) -> list[Group]:
        """By whose they are: each person's, « Non identifié », then « À dire »."""
        from .attributes import Group
        found, run = [], []
        for m in members + [None]:
            if run and (m is None or m.owner_name != run[0].owner_name):
                title = f"Appareils de {run[0].owner_name}" if run[0].owner is not None else \
                    "Propriétaire non identifié" if run[0].owner_said else "Propriétaire à dire"
                found.append(Group(title, list(run), lambda v: (None, v)))
                run = []
            if m is not None:
                run.append(m)
        return found


class Records:
    """What takes care of « Autres données » in the tab « Étiquettes »: the
    same face as a kind of tag (``key``, ``label``, ``first_source``,
    ``column``), for objects that are not tags."""

    key = "data"
    topic = WHOSE
    label = "Autres données"
    opens_by_click = False

    def first_source(self, recogniser=None):
        return CamerasSource()

    def column(self, library: Library, recogniser=None) -> list:
        from .containers import Entry, Section
        entry = Entry("data:cameras", "Appareils", CamerasSource(), len(cameras(library)), icon="camera",
                      tooltip="Les appareils qui ont pris les photos : à qui, leur horloge")
        return [(Section("data", "Données"), [entry])]
