"""The classification hierarchy (docs/05, « La hiérarchie de classement »):
one tree of tags in the universe, its root « Étiquettes », under it a node
per kind of tag (« Personnes », « Objets », later « Lieux »), each carrying
a role.

The node is the object, the role its class: the role is data of the
universe, and it decides. Each role has in the code the object that takes
care of its subtree, derived from ``TagKind``: what varies from one kind to
another is redefined there, never by a test on the kind, never by a global
register. A role this code does not know is taken care of by the base:
classification only. The application composes them in a ``Tags``.

No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from photospaces.engine import Engine, current_author
from photospaces.engine.engine import HOLDS

from .collections import Change

TAGGED = "tagged"
ROOT = "Étiquettes"
HELD_AS = "tags"  # The space holds the root by a link that says so.


@dataclass(frozen=True)
class Subject:
    id: str
    name: str


class TagKind:
    """A kind of tag: the subtree under the node that carries its role, and
    the photos linked to its subjects by « tagged »; facts of the universe,
    one operation each. A kind derives from it and redefines what is its own."""

    key = ""  # Its name in the application (« people », « things »).
    label = ""  # Its name for the person (« Personnes »): the kinds of the tab « Étiquettes ».
    role = ""  # The role of its node (engine/photos.py).
    root_name = ""
    opens_by_click = False  # Its column a tree that a click opens (docs/05, A16).

    def __init__(self, engine: Engine, author: str | None = None) -> None:
        self.engine = engine
        self.author = author or current_author()
        self.tree: Tags | None = None  # The ``Tags`` it is composed in (set by it).

    # -- the subtree ------------------------------------------------------------------

    def root(self) -> str | None:
        """The node that carries the role, if there is one yet."""
        for node_id, node in self.engine.subjects.items():
            if self.role in node.attributes.get("roles", []):
                return node_id
        return None

    def _root(self) -> str:
        """The node, made at the first subject (in the operation), under « Étiquettes »."""
        root = self.root()
        if root is None:
            above = self.tree._root() if self.tree is not None else None
            root = self.engine.create("Subject", {"name": self.root_name, "roles": [self.role]}, parent=above)
            if above is None:  # Alone, not composed (a test): held by the space itself.
                self.engine.link(HOLDS, self.engine.space, root)
        return root

    def _subject(self, node_id: str, attributes: dict):
        return Subject(node_id, attributes.get("name", ""))

    def __iter__(self) -> Iterator:
        root = self.root()
        if root is None:
            return iter(())
        found = [self._subject(n, self.engine.subjects[n].attributes)
                 for n in self.engine.descendants(root) if n != root]
        return iter(sorted(found, key=lambda p: p.name.casefold()))

    def get(self, subject_id: str):
        return next((p for p in self if p.id == subject_id), None)

    def find(self, name: str):
        folded = name.strip().casefold()
        return next((p for p in self if p.name.casefold() == folded), None)

    def _new(self, name: str, attributes: dict | None = None) -> str:
        """A subject under the node (in an operation)."""
        return self.engine.create("Subject", {"name": name, **(attributes or {})}, parent=self._root())

    def tagged(self, subject_id: str) -> list[str]:
        """The elements linked to the subject."""
        return [link.source for link in self.engine.links(TAGGED, target=subject_id)]

    def untag(self, subject_id: str, elements: Iterable[str]) -> Change:
        """These photos no longer show the subject."""
        wanted = set(elements)
        links = [link.id for link in self.engine.links(TAGGED, target=subject_id) if link.source in wanted]
        if not links:
            return Change(subject_id, None)
        with self.engine.operation(f"Retirer « {self.get(subject_id).name} »", self.author) as op:
            for link in links:
                self.engine.unlink(link)
        return Change(subject_id, op)

    def rename(self, subject_id: str, name: str) -> Change:
        obj = self.engine.get(subject_id)
        name = name.strip()
        if obj.attributes.get("name") == name:
            return Change(subject_id, None)
        with self.engine.operation(f"Renommer « {name} »", self.author) as op:
            self.engine.update(subject_id, {"name": name}, expected_rev=obj.rev)
        return Change(subject_id, op)

    # -- what the tab « Étiquettes » shows of it (redefined by each kind) ---------------

    def first_source(self, recogniser):
        """What the tab shows first of this kind (None: nothing yet)."""
        return None

    def column(self, library, recogniser) -> list:
        """The column of the tab for this kind: sections of entries (core/containers)."""
        return []


class Tags:
    """The tree of tags, composed by the application from its kinds."""

    def __init__(self, engine: Engine, kinds: Iterable[TagKind], author: str | None = None) -> None:
        self.engine = engine
        self.author = author or current_author()
        self.kinds = list(kinds)
        for kind in self.kinds:
            kind.tree = self

    def __iter__(self) -> Iterator[TagKind]:
        return iter(self.kinds)

    def get(self, key: str) -> TagKind | None:
        return next((k for k in self.kinds if k.key == key), None)

    def root(self) -> str | None:
        """« Étiquettes », if made yet: held by the space as the tags' root."""
        for link in self.engine.links(HOLDS, source=self.engine.space):
            if link.attributes.get("as") == HELD_AS and link.target in self.engine.subjects:
                return link.target
        return None

    def _root(self) -> str:
        """The root, made the first time (in the operation)."""
        root = self.root()
        if root is None:
            root = self.engine.create("Subject", {"name": ROOT})
            self.engine.link(HOLDS, self.engine.space, root, {"as": HELD_AS})
        return root

    def kind_of(self, node_id: str) -> TagKind:
        """What takes care of a node: the kind of the nearest role above it;
        a role unknown here, or none, the base (classification only)."""
        for role, _ in self.engine.roles_below(node_id):
            kind = next((k for k in self.kinds if k.role == role), None)
            if kind is not None:
                return kind
        return TagKind(self.engine, self.author)

    def tidy(self) -> int | None:
        """The nodes of the kinds made before the root (2026-12-20) go under
        it, once: one operation of the system, nothing else changes. The
        operation, if there was anything to do."""
        loose = [k.root() for k in self.kinds]
        loose = [n for n in loose if n is not None and self.engine.subjects[n].parent is None]
        if not loose:
            return None
        with self.engine.operation("Ranger les étiquettes sous « Étiquettes »", self.author, "system") as op:
            root = self._root()
            for node in loose:
                self.engine.move(node, root)
                for link in self.engine.links(HOLDS, source=self.engine.space, target=node):
                    self.engine.unlink(link.id)
        return op
