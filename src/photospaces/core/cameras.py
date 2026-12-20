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

    def set_offset(self, model: str, seconds: int) -> Change:
        """« Son horloge avance d'une heure »: the camera's clock corrected
        (made in the universe the first time). One operation."""
        found = self.get(model)
        if found is not None and found.offset == seconds:
            return Change(found.id, None)
        with self.engine.operation(f"Corriger l'horloge de « {model} »", self.author) as op:
            if found is None:
                camera_id = self.engine.create("Camera", {"name": model, "model": model, "offset": seconds})
                self.engine.link(HOLDS, self.engine.universe, camera_id, {"as": "cameras"})
            else:
                camera_id = found.id
                self.engine.update(camera_id, {"offset": seconds or None}, expected_rev=None)
        return Change(camera_id, op)
