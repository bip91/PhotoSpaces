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
from .topics import Topic

TAGGED = "tagged"
REJECTED = "rejected"  # « Pas Lucie », « Pas ici »: never proposed again.
ROOT = "Étiquettes"
HELD_AS = "tags"  # The space holds the root by a link that says so.


@dataclass(frozen=True)
class Subject:
    id: str
    name: str
    key: str = ""  # Its reference in the kind's vocabulary, if it has one (core/vocabulary).


class TagKind:
    """A kind of tag: the subtree under the node that carries its role, and
    the photos linked to its subjects by « tagged »; facts of the universe,
    one operation each. A kind derives from it and redefines what is its own."""

    key = ""  # Its name in the application (« people », « things »).
    label = ""  # Its name for the person (« Personnes »): the kinds of the tab « Étiquettes ».
    topic: Topic | None = None  # What one says with it, in the menus (« Où » for the places).
    role = ""  # The role of its node (core/photolibrary.py).
    root_name = ""
    opens_by_click = False  # Its column a tree that a click opens (docs/05, A16).
    vocabulary = None  # The reference it consults (core/vocabulary.Vocabulary), if any.
    ready_alone = False  # Offered in the tab without a recogniser proposing to it (places).

    def __init__(self, engine: Engine, author: str | None = None) -> None:
        self.engine = engine
        self.author = author or current_author()
        self.tree: Tags | None = None  # The ``Tags`` it is composed in (set by it).

    # -- the subtree ------------------------------------------------------------------

    # Kept until the universe changes (read many times a gesture, for each photo and title).
    _found_root: tuple = (None, None)
    _listed: tuple = (None, [], {})

    def root(self) -> str | None:
        """The node that carries the role, if there is one yet."""
        if self._found_root[0] == self.engine.changes:
            return self._found_root[1]
        found = next((node_id for node_id, node in self.engine.subjects.items()
                      if self.role in node.attributes.get("roles", [])), None)
        self._found_root = (self.engine.changes, found)
        return found

    _used: tuple = (None, {})

    def by_use(self) -> list:
        """Its subjects, those linked to the most photos first: as a menu offers them."""
        if self._used[0] != self.engine.link_changes:
            self._used = (self.engine.link_changes, self.engine.counted(TAGGED, side="target"))
        used = self._used[1]
        return sorted(self, key=lambda s: (-used.get(s.id, 0), s.name.casefold()))

    def title(self, subject_id: str) -> str:
        """Its name where it is offered alone, in a menu, a suggestion."""
        subject = self.get(subject_id)
        return subject.name if subject is not None else ""

    def known(self, library) -> tuple[tuple[str, str], ...]:
        """What one can say of a photo with it: (identity, title), the likeliest first."""
        return tuple((s.id, self.title(s.id)) for s in self.by_use())

    relatable = None  # The trait of what may be linked to its subjects (core/related.Relatable).
    _proposed: tuple = (None, {})
    _rejected: tuple = (None, {})

    def proposals(self, library) -> dict:
        """What the trait proposes (core/proposals), by element: kept until the
        universe, the files or their dates change."""
        if self.relatable is None:
            return {}
        state = (self.engine.changes, len(library), library.dates_read, id(library))
        if self._proposed[0] != state:
            self._proposed = (state, self.relatable.proposals(library))
        return self._proposed[1]

    def rejected(self) -> dict[str, set[str]]:
        """« Pas ici », « Pas cet événement »: element → the subjects it is not of."""
        if self._rejected[0] != self.engine.changes:
            root, found = self.root(), {}
            for source, target in self.engine.pairs(REJECTED, self.engine.descendants(root)) if root else ():
                found.setdefault(source, set()).add(target)
            self._rejected = (self.engine.changes, found)
        return self._rejected[1]

    def names_proposed(self, library, elements: set[str]) -> frozenset[str]:
        """The names proposed for these."""
        proposed = self.proposals(library)
        return frozenset(proposed[i].name for i in elements & proposed.keys())

    def made_root(self) -> str:
        """The node, made at the first subject (in the operation), under « Étiquettes »."""
        root = self.root()
        if root is None:
            above = self.tree.made_root() if self.tree is not None else None
            root = self.engine.create("Subject", {"name": self.root_name, "roles": [self.role]}, parent=above)
            if above is None:  # Alone, not composed (a test): held by the space itself.
                self.engine.link(HOLDS, self.engine.space, root)
        return root

    def _subject(self, node_id: str, attributes: dict):
        return Subject(node_id, attributes.get("name", ""), self._key(attributes))

    def _key(self, attributes: dict) -> str:
        vocabulary = self.vocabulary
        return attributes.get("refs", {}).get(vocabulary.name, "") if vocabulary is not None else ""

    # -- by the vocabulary --------------------------------------------------------------

    def of(self, key: str):
        """The node of the vocabulary's entry ``key``, if the universe holds it yet."""
        return next((t for t in self if t.key == key), None) if key else None

    def _made(self, key: str, name: str | None = None) -> str:
        """The node of an entry, made under its parent's (made too) the first time
        (in the operation): only what is used is in the universe."""
        found = self.of(key)
        if found is not None:
            return found.id
        lineage = self.vocabulary.lineage(key)
        name = name or (lineage[-1].name if lineage else key)
        refs = {"refs": {self.vocabulary.name: key}}
        if len(lineage) < 2:
            return self.new_subject(name, refs)
        parent = self._made(lineage[-2].key)
        return self.engine.create("Subject", {"name": name, **refs}, parent=parent)

    def below(self, node_id: str) -> set[str]:
        """A node and every node under it: in the universe (and what is
        classed there, « aussi dans »), and what the vocabulary puts there."""
        found = set(self.engine.descendants(node_id, classified=True))
        subject = self.get(node_id)
        if subject is not None and subject.key and self.vocabulary is not None \
                and subject.key in self.vocabulary:
            under = self.vocabulary.below(subject.key)
            found |= {t.id for t in self if t.key in under}
        return found

    def tagged_below(self, node_id: str) -> list[str]:
        """The elements linked to the node or to one under it (« Objet : Animaux »)."""
        return list(dict.fromkeys(source for source, _ in self.engine.pairs(TAGGED, self.below(node_id))))

    def legacy_refs(self, attributes: dict) -> dict | None:
        """A node made before references: the ``refs`` it should have (None: nothing to do)."""
        return None

    def _subjects(self) -> tuple[list, dict]:
        """Its subjects by name, and by identity."""
        changes = self.engine.changes
        if self._listed[0] != changes:
            root = self.root()
            found = [] if root is None else sorted(
                (self._subject(n, self.engine.subjects[n].attributes)
                 for n in self.engine.descendants(root) if n != root), key=lambda p: p.name.casefold())
            self._listed = (changes, found, {p.id: p for p in found})
        return self._listed[1], self._listed[2]

    def __iter__(self) -> Iterator:
        return iter(self._subjects()[0])

    def get(self, subject_id: str):
        return self._subjects()[1].get(subject_id)

    def find(self, name: str):
        folded = name.strip().casefold()
        return next((p for p in self if p.name.casefold() == folded), None)

    def new_subject(self, name: str, attributes: dict | None = None) -> str:
        """A subject under the node (in an operation)."""
        return self.engine.create("Subject", {"name": name, **(attributes or {})}, parent=self.made_root())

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

    def row_verbs(self, subject_id: str) -> list[tuple[str, str, bool]]:
        """The verbs of a subject's line in the column (its « … » menu): (key, text, possible now)."""
        return [("rename", "Renommer…", True)]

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

    def made_root(self) -> str:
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
        """What was made before (2026-12-20) takes its place, once: the
        kinds' nodes go under the root, and the nodes made before references
        get theirs (``TagKind.legacy_refs``). One operation of the system;
        the operation, if there was anything to do."""
        loose = [k.root() for k in self.kinds]
        loose = [n for n in loose if n is not None and self.engine.subjects[n].parent is None]
        refs = []
        for kind in self.kinds:
            root = kind.root()
            for node_id in self.engine.descendants(root) if root else ():
                attributes = self.engine.subjects[node_id].attributes
                made = kind.legacy_refs(attributes)
                if made is not None:
                    refs.append((node_id, made))
        if not loose and not refs:
            return None
        with self.engine.operation("Ranger les étiquettes", self.author, "system") as op:
            if loose:
                root = self.made_root()
                for node in loose:
                    self.engine.move(node, root)
                    for link in self.engine.links(HOLDS, source=self.engine.space, target=node):
                        self.engine.unlink(link.id)
            for node_id, made in refs:
                self.engine.update(node_id, made, expected_rev=None)
        return op
