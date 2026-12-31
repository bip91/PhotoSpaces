"""Pages of the Web that take photos (docs/08): all one object, a ``Link``: its name, its
address, what the person brings there. The application makes ready what she brings and opens
the page in her browser, where she is already known; she puts it there herself.

Those given to begin with are data (data/links.json); the person hides, changes or adds some
(« Réglages »): ``Links`` keeps what she said, and only that. No Qt.
"""

from __future__ import annotations

import json
import urllib.parse
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, replace
from pathlib import Path

FILE, MESSAGE = "file", "message"
# What she brings, as she chooses it.
BRINGS = {FILE: "Un fichier zip", MESSAGE: "Des photos à coller"}
TITLE = "{titre}"  # In an address: what she calls these photos.
MADE = "{fichier}"  # In the steps: the file made.
STEPS = f"Glissez « {MADE} » sur la page, ou choisissez-le par « Parcourir »."


@dataclass(frozen=True)
class Link:
    key: str
    name: str
    address: str
    brings: str = FILE
    steps: str = ""  # What she does there; "": as on most pages.
    most: int = 0  # Mo it takes at a time; 0: not known.

    def url(self, title: str = "") -> str:
        """Nothing is said of the photos there, but their title where she asked for it."""
        return self.address.replace(TITLE, urllib.parse.quote(title, safe=""))

    def told(self, made: str) -> str:
        return (self.steps or STEPS).replace(MADE, made)

    def wrong(self) -> str:
        """Why it cannot be kept; "" if it can."""
        if not self.name:
            return "Donnez-lui un nom."
        try:
            parts = urllib.parse.urlsplit(self.address)
        except ValueError:
            parts = urllib.parse.urlsplit("")
        if parts.scheme != "https" or "." not in (parts.hostname or "") or any(c.isspace() for c in self.address):
            return "L'adresse doit commencer par « https:// », comme dans votre navigateur."
        return "" if self.brings in BRINGS and self.most >= 0 else "Ce lien n'est pas complet."


GIVEN = tuple(Link(**said) for said in json.loads((Path(__file__).parent / "data/links.json").read_text("utf-8")))


class Links:
    """``said``: what the person said, as ``save`` was given it."""

    def __init__(self, said: str, save: Callable[[str], None]) -> None:
        self.save = save
        self._read(said)

    def _read(self, said: str) -> None:
        try:
            kept = json.loads(said or "{}")
            self._hers = {h["key"]: Link(**h) for h in kept.get("hers", ())}
            self._hidden = set(kept.get("hidden", ()))
        except (ValueError, TypeError, KeyError, AttributeError):
            self._hers, self._hidden = {}, set()

    def dump(self) -> str:
        return json.dumps({"hers": [asdict(link) for link in self._hers.values()], "hidden": sorted(self._hidden)},
                          ensure_ascii=False)

    def load(self, said: str) -> None:
        """As it was (undone, redone)."""
        self._read(said)
        self.save(self.dump())

    def __iter__(self) -> Iterator[Link]:
        """All, hers in the place of those she changed, then those she added."""
        given = [link.key for link in GIVEN]
        yield from (self._hers.get(link.key, link) for link in GIVEN)
        yield from (link for key, link in self._hers.items() if key not in given)

    def get(self, key: str) -> Link | None:
        return next((link for link in self if link.key == key), None)

    def shown(self, brings: str) -> list[Link]:
        return [link for link in self if link.brings == brings and link.key not in self._hidden]

    def is_hidden(self, link: Link) -> bool:
        return link.key in self._hidden

    def origin(self, link: Link) -> str:
        """« given », « changed » or « added »."""
        return "added" if link.key not in {g.key for g in GIVEN} else "changed" if link.key in self._hers else "given"

    def show(self, link: Link, on: bool) -> None:
        self._hidden = self._hidden - {link.key} | (set() if on else {link.key})
        self.save(self.dump())

    def put(self, link: Link) -> None:
        """Added (no key yet), or changed."""
        if not link.key:
            taken = {known.key for known in self}
            link = replace(link, key=next(k for n in range(1, len(taken) + 2) if (k := f"link-{n}") not in taken))
        self._hers[link.key] = link
        self.save(self.dump())

    def drop(self, link: Link) -> None:
        """Hers gone: one given is again as it was."""
        self._hers.pop(link.key, None)
        self._hidden.discard(link.key)
        self.save(self.dump())


__all__ = ["BRINGS", "FILE", "GIVEN", "MESSAGE", "Link", "Links"]
