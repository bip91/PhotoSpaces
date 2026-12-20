"""Types, traits and roles: the declarations the engine works from.

A trait is a unit of cross-cutting behaviour: fields, verbs (and later
filters, views, reactions). A type composes traits and has one parent. A
role is carried by a node of the subject tree (« Personnes »): the node and
everything below it get the role's trait (prototype inheritance), and an
object linked to one of them gets the role's grafted trait — an aspect: a
trait grafted by a pointcut.

Spike: declarations live in code. In the target model they are objects too.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Field kinds and the Python values they accept. Dates are ISO strings,
# possibly partial (« 1975 », « 1982-07 »).
KINDS = {"text": str, "date": str, "int": int, "real": (int, float), "bool": bool, "list": list, "map": dict}


class SchemaError(ValueError):
    pass


@dataclass(frozen=True)
class Field:
    """A field of a trait. ``kind`` is how it is stored; ``data``, if set,
    makes it an attribute one can search, group and be offered values of
    (core/attributes.py: the handling of its data type), named ``label``
    and asked for by ``words``. An attribute that is not ``stored`` (a
    folder, what an analysis finds) is declared but never written to the
    universe: its value comes from elsewhere (docs/05, A14)."""

    name: str
    kind: str = "text"
    indexed: bool = False  # Kept in a projection table, to sort and filter on.
    data: str = ""  # Its data type (« date », « stars »…): a searchable attribute.
    label: str = ""  # Its name in the interface (« Note »).
    words: tuple[str, ...] = ()  # What one may type to ask for it (folded).
    stored: bool = True

    def __post_init__(self) -> None:
        if self.indexed and not self.stored:
            raise SchemaError(f"{self.name}: a field that is not stored cannot be indexed")

    def check(self, value) -> None:
        if value is None:
            return
        expected = KINDS[self.kind]
        if isinstance(value, bool) and self.kind != "bool":
            raise SchemaError(f"{self.name}: {self.kind} expected, got a boolean")
        if not isinstance(value, expected):
            raise SchemaError(f"{self.name}: {self.kind} expected, got {type(value).__name__}")


@dataclass(frozen=True)
class Trait:
    name: str
    fields: tuple[Field, ...] = ()
    verbs: tuple[str, ...] = ()

    def field(self, name: str) -> Field | None:
        return next((f for f in self.fields if f.name == name), None)

    @property
    def indexed(self) -> tuple[Field, ...]:
        return tuple(f for f in self.fields if f.indexed)


@dataclass(frozen=True)
class ObjectType:
    name: str
    parent: str | None = None
    traits: tuple[str, ...] = ()


@dataclass(frozen=True)
class Role:
    """Set on a subject node: ``node_trait`` for the node and its descendants,
    ``graft_trait`` for the objects linked to them by ``nature``."""

    name: str
    node_trait: str
    graft_trait: str | None = None
    nature: str = "tagged"


@dataclass(frozen=True)
class LinkType:
    """A kind of link (docs/05, « Réification », 1): from which types to
    which (empty: any), what it carries (its fields, checked as an object's
    attributes are), and whether it ``classifies``: what is under a node
    follows it (filters, counts), but no behaviour does: inheritance and
    roles follow the tree's ``parent`` only."""

    name: str
    sources: tuple[str, ...] = ()
    targets: tuple[str, ...] = ()
    fields: tuple[Field, ...] = ()
    classifies: bool = False

    def validate(self, attributes: dict) -> None:
        fields = {f.name: f for f in self.fields}
        for key, value in attributes.items():
            if key not in fields:
                raise SchemaError(f"a link {self.name!r} carries no {key!r}")
            fields[key].check(value)


@dataclass(frozen=True)
class Provenance:
    """Where a trait of an object comes from: shown from the object, so that
    nothing acts at a distance unseen."""

    trait: str
    via: str  # « type Photo », « rôle Personne de Personnes », « tag Mamie »


@dataclass
class Schema:
    traits: dict[str, Trait] = field(default_factory=dict)
    types: dict[str, ObjectType] = field(default_factory=dict)
    roles: dict[str, Role] = field(default_factory=dict)
    links: dict[str, LinkType] = field(default_factory=dict)

    def add(self, *items) -> Schema:
        for item in items:
            table = {Trait: self.traits, ObjectType: self.types, Role: self.roles,
                     LinkType: self.links}[type(item)]
            table[item.name] = item
        return self

    def check(self) -> Schema:
        """What refers to something else names something declared."""
        for role in self.roles.values():
            if role.nature not in self.links:
                raise SchemaError(f"the role {role.name!r} grafts by an unknown kind of link {role.nature!r}")
            for trait in (role.node_trait, role.graft_trait):
                if trait is not None and trait not in self.traits:
                    raise SchemaError(f"the role {role.name!r} names an unknown trait {trait!r}")
        return self

    def link_type(self, nature: str) -> LinkType:
        found = self.links.get(nature)
        if found is None:
            raise SchemaError(f"unknown kind of link {nature!r}")
        return found

    def check_link(self, nature: str, source_type: str, target_type: str, attributes: dict) -> None:
        """A link of this kind may go from this type to that one, carrying these attributes."""
        kind = self.link_type(nature)
        for type_name, allowed, end in ((source_type, kind.sources, "from"), (target_type, kind.targets, "to")):
            if allowed and not any(self.is_a(type_name, a) for a in allowed):
                raise SchemaError(f"a link {nature!r} does not go {end} a {type_name}")
        kind.validate(attributes)

    def chain(self, type_name: str) -> list[ObjectType]:
        """The type, then its ancestors."""
        chain = []
        name: str | None = type_name
        while name is not None:
            if name not in self.types:
                raise SchemaError(f"unknown type {name!r}")
            chain.append(self.types[name])
            name = self.types[name].parent
        return chain

    def is_a(self, type_name: str, ancestor: str) -> bool:
        return any(t.name == ancestor for t in self.chain(type_name))

    def subtypes(self, ancestor: str) -> list[str]:
        return [name for name in self.types if self.is_a(name, ancestor)]

    def type_traits(self, type_name: str) -> list[str]:
        names = []
        for t in reversed(self.chain(type_name)):
            names += [n for n in t.traits if n not in names]
        return names

    def validate(self, type_name: str, attributes: dict, extra_traits=()) -> None:
        """Every attribute belongs to a trait of the object, with the right kind."""
        fields = {}
        for name in [*self.type_traits(type_name), *extra_traits]:
            for f in self.traits[name].fields:
                fields[f.name] = f
        for key, value in attributes.items():
            if key not in fields:
                raise SchemaError(f"{type_name} has no attribute {key!r}")
            if not fields[key].stored:
                raise SchemaError(f"{type_name}.{key} is not stored in the universe")
            fields[key].check(value)
