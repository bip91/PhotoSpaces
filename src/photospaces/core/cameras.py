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

    def set_owner(self, models, person_id: str | None, people, new_name: str = "") -> Change:
        """« C'est l'appareil de Lucie » (``person_id``), of a new person
        (``new_name``), or of someone not identified (neither: the node
        « Personnes » itself). ``models``: one or several. One operation."""
        models = [models] if isinstance(models, str) else list(models)
        target = person_id
        if not new_name.strip() and all(self.owner(m, people) == (True, people.get(target) if target else None)
                                        for m in models):
            return Change("", None)
        with self.engine.operation("Propriétaire de " + ", ".join(f"« {m} »" for m in models), self.author) as op:
            if new_name.strip():
                target = people.new_subject(new_name.strip())
            target = target or people.made_root()
            for model in models:
                camera_id = self._made(model)
                for link in self.engine.links(OWNED_BY, source=camera_id):
                    self.engine.unlink(link.id)
                self.engine.link(OWNED_BY, camera_id, target)
        return Change(target, op)

    def rename(self, model: str, name: str) -> Change:
        """« L'appareil de Papa »: as the person calls it (its photos still name its model)."""
        name = name.strip() or model
        found = self.get(model)
        if found is not None and found.name == name or found is None and name == model:
            return Change(found.id if found else "", None)
        with self.engine.operation(f"Renommer « {model} »", self.author) as op:
            camera_id = self._made(model)
            self.engine.update(camera_id, {"name": name}, expected_rev=None)
        return Change(camera_id, op)

    def set_offset(self, models, seconds: int) -> Change:
        """« Son horloge avance d'une heure »: the clocks of one or several
        cameras corrected (made in the universe the first time). One operation."""
        models = [models] if isinstance(models, str) else list(models)
        if all((self.get(m).offset if self.get(m) else 0) == seconds for m in models):
            return Change("", None)
        with self.engine.operation("Corriger l'horloge de " + ", ".join(f"« {m} »" for m in models),
                                   self.author) as op:
            for model in models:
                self.engine.update(self._made(model), {"offset": seconds or None}, expected_rev=None)
        return Change("", op)


def say_offset(seconds: int) -> str:
    """« +1 h », « −30 min », « +1 h 30 »; « à l'heure » for none."""
    if not seconds:
        return "à l'heure"
    sign, rest = ("+" if seconds > 0 else "−"), abs(seconds) // 60
    hours, minutes = divmod(rest, 60)
    if hours and minutes:
        return f"{sign}{hours} h {minutes:02}"
    return f"{sign}{hours} h" if hours else f"{sign}{minutes} min"


def read_offset(text: str) -> int | None:
    """What the person typed as a correction, in seconds: « +1 », « -1 h »,
    « −30 min », « +1 h 30 », « 1:30 »; None if it says nothing readable."""
    import re
    t = text.strip().replace("−", "-").replace(",", ".").lower()
    if not t:
        return None
    sign = -1 if t.startswith("-") else 1
    t = t.lstrip("+-").strip()
    if m := re.fullmatch(r"(\d+):(\d{1,2})", t):
        return sign * (int(m[1]) * 3600 + int(m[2]) * 60)
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)\s*(min|mn|m)", t):
        return sign * round(float(m[1]) * 60)
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:h|heures?)?(?:\s*(\d{1,2})\s*(?:min|mn)?)?", t):
        return sign * (round(float(m[1]) * 3600) + int(m[2] or 0) * 60)
    return None
