"""The person's own page templates (docs/05 A15, step V4c): a name and
the choices a book's page is made of, objects of the universe held by the
space, like the collections. What the choices draw is presentation/layouts: a
later version may draw them better. Each change is one operation, undone by
``engine.undo``.
"""

from __future__ import annotations

from dataclasses import dataclass

from photospaces.engine import Engine, current_author
from photospaces.engine.engine import HOLDS

from .collections import Change

TYPE = "PageTemplate"


@dataclass(frozen=True)
class OwnTemplate:
    """A template of the person: its identity is its key."""

    id: str
    name: str
    choices: dict


class LayoutStore:
    def __init__(self, engine: Engine, author: str | None = None) -> None:
        self.engine = engine
        self.author = author or current_author()

    def __iter__(self):
        found = []
        for link in self.engine.links(HOLDS, source=self.engine.space):
            obj = self.engine.get(link.target)
            if obj is not None and obj.type == TYPE:
                choices = dict(obj.attributes)
                found.append(OwnTemplate(obj.id, choices.pop("name", ""), choices))
        return iter(sorted(found, key=lambda t: t.name.casefold()))

    def get(self, template_id: str) -> OwnTemplate | None:
        return next((t for t in self if t.id == template_id), None)

    def create(self, name: str, choices: dict) -> Change:
        name = name.strip()
        with self.engine.operation(f"Nouveau gabarit « {name} »", self.author) as op:
            made = self.engine.create(TYPE, {**choices, "name": name})
            self.engine.link(HOLDS, self.engine.space, made)
        return Change(made, op)

    def rename(self, template_id: str, name: str) -> Change:
        obj = self.engine.get(template_id)
        name = name.strip()
        if obj.attributes.get("name") == name:
            return Change(template_id, None)
        with self.engine.operation(f"Renommer « {name} »", self.author) as op:
            self.engine.update(template_id, {"name": name}, expected_rev=obj.rev)
        return Change(template_id, op)

    def delete(self, template_id: str) -> Change:
        """The template only: a book kept with it takes the usual page."""
        name = self.engine.get(template_id).attributes.get("name", "")
        with self.engine.operation(f"Supprimer le gabarit « {name} »", self.author) as op:
            for link in self.engine.links(HOLDS, target=template_id):
                self.engine.unlink(link.id)
            self.engine.delete(template_id)
        return Change(template_id, op)
