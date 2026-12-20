"""The cameras (docs/05, « Réification », 4): the one each photo names in
its header (make and model, ``Element.camera``), and what the person says
of it: its clock, which may be off (a camera never set to summer time, a
trip abroad). The correction is the person's work, a fact of the universe:
a ``Camera`` held by the universe, made the first time something is said
of it; a camera nothing is said of is only a name on its photos.

No Qt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .collections import Change

HOLDS = "holds"
OWNED_BY = "owned_by"


@dataclass(frozen=True)
class Camera:
    id: str
    model: str  # As its photos name it.
    name: str  # As the person calls it (its model until renamed).
    offset: int = 0  # Seconds to add to its clock.


class Cameras:
    def __init__(self, engine, author: str | None = None) -> None:
        self.engine = engine
        self.author = author or "human"

    def __iter__(self):
        for link in self.engine.links(HOLDS, source=self.engine.universe):
            obj = self.engine.get(link.target)
            if obj is not None and obj.type == "Camera":
                a = obj.attributes
                yield Camera(obj.id, a.get("model", ""), a.get("name", a.get("model", "")), a.get("offset", 0))

    def get(self, model: str | None) -> Camera | None:
        return next((c for c in self if c.model == model), None) if model else None

    def offsets(self) -> dict[str, timedelta]:
        """The corrections, by model: only cameras with one."""
        return {c.model: timedelta(seconds=c.offset) for c in self if c.offset}

    def taken_at(self, element, offsets: dict | None = None) -> datetime | None:
        """When the photo was taken, its camera's clock corrected."""
        if element.taken_at is None:
            return None
        offsets = self.offsets() if offsets is None else offsets
        return element.taken_at + offsets.get(element.camera, timedelta())

    def _made(self, model: str) -> str:
        """The camera's object, made the first time something is said of it (in the operation)."""
        found = self.get(model)
        if found is not None:
            return found.id
        camera_id = self.engine.create("Camera", {"name": model, "model": model})
        self.engine.link(HOLDS, self.engine.universe, camera_id, {"as": "cameras"})
        return camera_id

    def owner(self, model: str, people) -> tuple[bool, object]:
        """Whose camera it is: (said, person). Not said: (False, None); said
        not identified: (True, None); else (True, the person, core/people)."""
        found = self.get(model)
        links = self.engine.links(OWNED_BY, source=found.id) if found is not None else []
        if not links:
            return False, None
        return True, people.get(links[0].target)

    def set_owner(self, model: str, person_id: str | None, people) -> Change:
        """« C'est l'appareil de Lucie » (``person_id``), or of someone not
        identified (None: the node « Personnes » itself). One operation."""
        with self.engine.operation(f"Propriétaire de « {model} »", self.author) as op:
            camera_id = self._made(model)
            target = person_id or people._root()
            known = self.engine.links(OWNED_BY, source=camera_id)
            if [l.target for l in known] == [target]:
                return Change(camera_id, None)
            for link in known:
                self.engine.unlink(link.id)
            self.engine.link(OWNED_BY, camera_id, target)
        return Change(camera_id, op)

    def set_offset(self, model: str, seconds: int) -> Change:
        """« Son horloge avance d'une heure »: the camera's clock corrected
        (made in the universe the first time). One operation."""
        found = self.get(model)
        if found is not None and found.offset == seconds:
            return Change(found.id, None)
        with self.engine.operation(f"Corriger l'horloge de « {model} »", self.author) as op:
            camera_id = self._made(model)
            self.engine.update(camera_id, {"offset": seconds or None}, expected_rev=None)
        return Change(camera_id, op)
