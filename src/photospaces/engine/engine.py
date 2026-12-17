"""The object engine, on SQLite: the only write path.

Two databases:

- the universe (data folder): objects, links, operations and their events.
  The user's work: never lost.
- the cache (cache folder): projections of indexed trait fields, to sort and
  search. Disposable: ``rebuild_projections`` makes it again.

Two identities per object: a UUID, global (sharing, sync, XMP), stored once;
and an integer key ``n``, local to this universe, never reused, used by every
reference (links, tree, journal, projections). The API speaks UUIDs only.

Every write happens inside an ``operation`` (one name, one author), which
records one event per change. Undo replays an operation's events backwards,
as a new operation: the journal only grows. The current state is in
``object.attributes``; a past version is the journal read back (no full copy
per version): creations and links record only their key, deletions record
the whole state, updates what changed.

Spike: the API and the schema are what is being tested, not a final design.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .model import Provenance, Schema, SchemaError

UNIVERSE_SCHEMA = """
CREATE TABLE IF NOT EXISTS object (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    id BLOB NOT NULL UNIQUE,
    type TEXT NOT NULL,
    parent INTEGER,
    attributes TEXT NOT NULL,
    rev INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS object_type ON object(type);
CREATE INDEX IF NOT EXISTS object_parent ON object(parent);
CREATE TABLE IF NOT EXISTS link (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    nature TEXT NOT NULL,
    source INTEGER NOT NULL,
    target INTEGER NOT NULL,
    attributes TEXT
);
CREATE INDEX IF NOT EXISTS link_source ON link(source, nature);
CREATE INDEX IF NOT EXISTS link_target ON link(target, nature);
CREATE TABLE IF NOT EXISTS operation (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    author TEXT NOT NULL,
    name TEXT NOT NULL,
    undoes INTEGER,
    undone_by INTEGER
);
CREATE TABLE IF NOT EXISTS event (
    seq INTEGER PRIMARY KEY,
    op INTEGER NOT NULL,
    kind TEXT NOT NULL,
    target INTEGER NOT NULL,
    before TEXT,
    after TEXT
);
CREATE INDEX IF NOT EXISTS event_op ON event(op);
CREATE INDEX IF NOT EXISTS event_target ON event(target);
"""

OPERATORS = {"=", "<", "<=", ">", ">=", "!=", "like"}
LINK_KINDS = ("link", "unlink")


class ConflictError(RuntimeError):
    """The object changed since it was read: read it again, redo the change."""


class EngineError(RuntimeError):
    pass


@dataclass(frozen=True)
class Obj:
    id: str
    type: str
    parent: str | None
    attributes: dict
    rev: int


@dataclass(frozen=True)
class Link:
    id: int
    nature: str
    source: str
    target: str
    attributes: dict


def _dump(value) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _load(text):
    return None if text is None else json.loads(text)


def new_id() -> str:
    return uuid.uuid4().hex


class Engine:
    def __init__(self, universe: Path, cache: Path, schema: Schema) -> None:
        self.schema = schema
        self.db = sqlite3.connect(universe, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.execute("ATTACH DATABASE ? AS cache", (str(cache),))
        self.db.execute("PRAGMA cache.journal_mode=WAL")
        self.db.execute("PRAGMA cache.synchronous=OFF")  # Disposable.
        self.db.executescript(UNIVERSE_SCHEMA)
        self._create_projections()
        self._op: int | None = None
        self._subject_types = set(schema.subtypes("Subject"))
        self._keys: dict[str, int] = {}  # UUID → n, filled as objects are met.
        # The subject tree is small: kept in memory for prototype lookups.
        self.subjects: dict[str, Obj] = {}
        self.children: dict[str | None, set[str]] = {}
        marks = ",".join("?" * len(self._subject_types))
        for row in self.db.execute(
                f"SELECT o.n, lower(hex(o.id)), o.type, nullif(lower(hex(p.id)), ''), o.attributes, o.rev "
                f"FROM object o LEFT JOIN object p ON p.n = o.parent WHERE o.type IN ({marks})",
                sorted(self._subject_types)):
            self._keys[row[1]] = row[0]
            self._remember(Obj(row[1], row[2], row[3], json.loads(row[4]), row[5]))

    def close(self) -> None:
        self.db.close()

    # -- identities ---------------------------------------------------------------

    def key(self, object_id: str) -> int | None:
        """The local key of an object, from its UUID."""
        n = self._keys.get(object_id)
        if n is None:
            row = self.db.execute("SELECT n FROM object WHERE id = ?", (bytes.fromhex(object_id),)).fetchone()
            if row is None:
                return None
            n = self._keys[object_id] = row[0]
        return n

    def _key(self, object_id: str) -> int:
        n = self.key(object_id)
        if n is None:
            raise EngineError(f"no object {object_id}")
        return n

    def _uuid(self, n: int | None) -> str | None:
        if n is None:
            return None
        row = self.db.execute("SELECT lower(hex(id)) FROM object WHERE n = ?", (n,)).fetchone()
        return row[0] if row else None

    # -- projections --------------------------------------------------------------

    def _projected_traits(self):
        return [t for t in self.schema.traits.values() if t.indexed]

    @staticmethod
    def _table(trait_name: str) -> str:
        return f"cache.p_{trait_name.lower()}"

    def _create_projections(self) -> None:
        for trait in self._projected_traits():
            columns = ", ".join(f.name for f in trait.indexed)
            self.db.execute(f"CREATE TABLE IF NOT EXISTS {self._table(trait.name)} "
                            f"(n INTEGER PRIMARY KEY, {columns})")
            for f in trait.indexed:
                self.db.execute(f"CREATE INDEX IF NOT EXISTS cache.p_{trait.name.lower()}_{f.name} "
                                f"ON p_{trait.name.lower()}({f.name})")

    def _project(self, attributes: dict | None, n: int, traits: Iterable[str]) -> None:
        for name in traits:
            trait = self.schema.traits[name]
            if not trait.indexed:
                continue
            table = self._table(name)
            values = [attributes.get(f.name) for f in trait.indexed] if attributes is not None else []
            if attributes is None or all(v is None for v in values):
                self.db.execute(f"DELETE FROM {table} WHERE n = ?", (n,))
            else:
                columns = ", ".join(f.name for f in trait.indexed)
                marks = ", ".join("?" * (len(values) + 1))
                self.db.execute(f"INSERT OR REPLACE INTO {table} (n, {columns}) VALUES ({marks})",
                                (n, *values))

    def rebuild_projections(self) -> None:
        """Make the disposable cache again from the universe."""
        self.db.execute("BEGIN")
        for trait in self._projected_traits():
            self.db.execute(f"DROP TABLE IF EXISTS {self._table(trait.name)}")
        self._create_projections()
        for trait in self._projected_traits():
            columns = [f.name for f in trait.indexed]
            types = [t for t in self.schema.types if trait.name in self.schema.type_traits(t)]
            if types:  # Fields of a type's trait: one statement in SQLite.
                extract = ", ".join(f"json_extract(attributes, '$.{c}')" for c in columns)
                present = " OR ".join(f"json_extract(attributes, '$.{c}') IS NOT NULL" for c in columns)
                self.db.execute(
                    f"INSERT INTO {self._table(trait.name)} (n, {', '.join(columns)}) "
                    f"SELECT n, {extract} FROM object WHERE type IN ({','.join('?' * len(types))}) "
                    f"AND ({present})", types)
        for obj in self.subjects.values():  # Role traits: from the tree.
            self._project(obj.attributes, self._keys[obj.id], self.role_traits(obj.id))
        self.db.execute("COMMIT")

    # -- operations ---------------------------------------------------------------

    @contextmanager
    def operation(self, name: str, author: str, undoes: int | None = None) -> Iterator[int]:
        """Every write happens in one: a transaction, a name, an author."""
        if self._op is not None:
            raise EngineError("operations do not nest")
        self.db.execute("BEGIN")
        snapshot = (dict(self.subjects), {k: set(v) for k, v in self.children.items()}, dict(self._keys))
        try:
            cursor = self.db.execute(
                "INSERT INTO operation (at, author, name, undoes) VALUES (?, ?, ?, ?)",
                (datetime.now(UTC).isoformat(timespec="seconds"), author, name, undoes))
            self._op = cursor.lastrowid
            yield self._op
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            self.subjects, self.children, self._keys = snapshot
            raise
        finally:
            self._op = None

    def _event(self, kind: str, target: int, before=None, after=None) -> None:
        if self._op is None:
            raise EngineError("a write must happen inside an operation")
        self.db.execute("INSERT INTO event (op, kind, target, before, after) VALUES (?, ?, ?, ?, ?)",
                        (self._op, kind, target, _dump(before), _dump(after)))

    # -- reading ------------------------------------------------------------------

    def get(self, object_id: str) -> Obj | None:
        if object_id in self.subjects:
            return self.subjects[object_id]
        try:
            raw = bytes.fromhex(object_id)
        except ValueError:
            return None
        row = self.db.execute(
            "SELECT o.n, o.type, nullif(lower(hex(p.id)), ''), o.attributes, o.rev FROM object o "
            "LEFT JOIN object p ON p.n = o.parent WHERE o.id = ?", (raw,)).fetchone()
        if row is None:
            return None
        self._keys[object_id] = row[0]
        return Obj(object_id, row[1], row[2], json.loads(row[3]), row[4])

    def links(self, nature: str, source: str | None = None, target: str | None = None) -> list[Link]:
        sql = ("SELECT l.n, l.nature, lower(hex(s.id)), lower(hex(t.id)), l.attributes FROM link l "
               "JOIN object s ON s.n = l.source JOIN object t ON t.n = l.target WHERE l.nature = ?")
        args: list = [nature]
        for column, value in (("source", source), ("target", target)):
            if value is not None:
                n = self.key(value)
                if n is None:
                    return []
                sql, args = sql + f" AND l.{column} = ?", args + [n]
        return [Link(r[0], r[1], r[2], r[3], _load(r[4]) or {}) for r in self.db.execute(sql, args)]

    # -- the subject tree (prototypes) ----------------------------------------------

    def _remember(self, obj: Obj) -> None:
        old = self.subjects.get(obj.id)
        if old is not None:
            self.children.get(old.parent, set()).discard(obj.id)
        self.subjects[obj.id] = obj
        self.children.setdefault(obj.parent, set()).add(obj.id)

    def _forget(self, object_id: str) -> None:
        old = self.subjects.pop(object_id, None)
        if old is not None:
            self.children.get(old.parent, set()).discard(object_id)

    def ancestors(self, node_id: str) -> list[Obj]:
        chain, parent = [], self.subjects[node_id].parent
        while parent is not None:
            chain.append(self.subjects[parent])
            parent = self.subjects[parent].parent
        return chain

    def descendants(self, node_id: str) -> set[str]:
        found, stack = {node_id}, [node_id]
        while stack:
            for child in self.children.get(stack.pop(), ()):
                found.add(child)
                stack.append(child)
        return found

    def roles(self, node_id: str) -> list[tuple[str, Obj]]:
        """Roles a node gets from its ancestors (a role applies below the node
        that carries it), nearest first, with the node that carries it."""
        found = []
        for ancestor in self.ancestors(node_id):
            for role in ancestor.attributes.get("roles", []):
                if role not in [r for r, _ in found]:
                    found.append((role, ancestor))
        return found

    def role_traits(self, node_id: str) -> list[str]:
        return [self.schema.roles[r].node_trait for r, _ in self.roles(node_id)]

    def lookup(self, node_id: str, name: str):
        """An attribute, delegated along the prototype chain (Self)."""
        for node in [self.subjects[node_id], *self.ancestors(node_id)]:
            if name in node.attributes:
                return node.attributes[name]
        return None

    def traits_of(self, object_id: str) -> list[Provenance]:
        """Every trait of an object and where it comes from: the type, a role
        of the tree, or a graft by a link (an aspect)."""
        obj = self.get(object_id)
        if obj is None:
            raise EngineError(f"no object {object_id}")
        found = []
        for t in reversed(self.schema.chain(obj.type)):
            found += [Provenance(n, f"type {t.name}") for n in t.traits]
        if obj.id in self.subjects:
            for role, carrier in self.roles(obj.id):
                found.append(Provenance(self.schema.roles[role].node_trait,
                                        f"rôle {role} de {carrier.attributes.get('name')}"))
        for role in self.schema.roles.values():
            if role.graft_trait is None:
                continue
            for link in self.links(role.nature, source=obj.id):
                node = self.subjects.get(link.target)
                if node is not None and role.name in [r for r, _ in self.roles(node.id)]:
                    found.append(Provenance(role.graft_trait, f"{role.nature} {node.attributes.get('name')}"))
        return found

    # -- writing ------------------------------------------------------------------

    def _traits_for(self, type_name: str, parent: str | None) -> list[str]:
        traits = self.schema.type_traits(type_name)
        if type_name in self._subject_types and parent is not None:
            if parent not in self.subjects:
                raise SchemaError(f"unknown parent {parent}")
            probe = Obj("", type_name, parent, {}, 0)
            self.subjects[""] = probe  # Its roles are those of a child of ``parent``.
            try:
                traits += [t for t in self.role_traits("") if t not in traits]
            finally:
                del self.subjects[""]
        return traits

    def create(self, type_name: str, attributes: dict | None = None, parent: str | None = None,
               object_id: str | None = None, _key: int | None = None) -> str:
        attributes = {k: v for k, v in (attributes or {}).items() if v is not None}
        if parent is not None and type_name not in self._subject_types:
            raise SchemaError("only subjects have a parent")
        traits = self._traits_for(type_name, parent)
        self.schema.validate(type_name, attributes, traits)
        object_id = object_id or new_id()
        cursor = self.db.execute(
            "INSERT INTO object (n, id, type, parent, attributes, rev) VALUES (?, ?, ?, ?, ?, 1)",
            (_key, bytes.fromhex(object_id), type_name,
             self._key(parent) if parent is not None else None, _dump(attributes)))
        n = cursor.lastrowid
        self._keys[object_id] = n
        self._event("create", n)
        self._project(attributes, n, traits)
        if type_name in self._subject_types:
            self._remember(Obj(object_id, type_name, parent, attributes, 1))
        return object_id

    def update(self, object_id: str, changes: dict, expected_rev: int | None) -> int:
        """Set or remove (None) attributes. ``expected_rev``: the rev read;
        None only for undo, which acts on the current state."""
        obj = self.get(object_id)
        if obj is None:
            raise EngineError(f"no object {object_id}")
        if expected_rev is not None and obj.rev != expected_rev:
            raise ConflictError(f"{object_id} is at rev {obj.rev}, not {expected_rev}")
        attributes = {**obj.attributes, **changes}
        attributes = {k: v for k, v in attributes.items() if v is not None}
        traits = self._traits_for(obj.type, obj.parent)
        self.schema.validate(obj.type, attributes, traits)
        before = {k: obj.attributes.get(k) for k in changes}
        after = {k: attributes.get(k) for k in changes}
        if before == after:
            return obj.rev
        n = self._key(object_id)
        self.db.execute("UPDATE object SET attributes = ?, rev = ? WHERE n = ?",
                        (_dump(attributes), obj.rev + 1, n))
        self._event("update", n, before, after)
        self._project(attributes, n, traits)
        if obj.id in self.subjects:
            self._remember(Obj(obj.id, obj.type, obj.parent, attributes, obj.rev + 1))
            for child in self.descendants(obj.id) - {obj.id}:  # Roles may have changed below.
                self._project(self.subjects[child].attributes, self._keys[child], self.role_traits(child))
        return obj.rev + 1

    def delete(self, object_id: str) -> None:
        obj = self.get(object_id)
        if obj is None:
            return
        if self.children.get(object_id):
            raise EngineError("a subject with children cannot be deleted")
        n = self._key(object_id)
        if self.db.execute("SELECT 1 FROM link WHERE source = ? OR target = ? LIMIT 1", (n, n)).fetchone():
            raise EngineError("unlink the object first")
        traits = self._traits_for(obj.type, obj.parent)
        self.db.execute("DELETE FROM object WHERE n = ?", (n,))
        self._event("delete", n, {"id": object_id, "type": obj.type, "parent": obj.parent,
                                  "attributes": obj.attributes})
        self._project(None, n, traits)
        self._forget(object_id)
        self._keys.pop(object_id, None)

    def link(self, nature: str, source: str, target: str, attributes: dict | None = None,
             _key: int | None = None) -> int:
        cursor = self.db.execute(
            "INSERT INTO link (n, nature, source, target, attributes) VALUES (?, ?, ?, ?, ?)",
            (_key, nature, self._key(source), self._key(target), _dump(attributes or None)))
        self._event("link", cursor.lastrowid)
        return cursor.lastrowid

    def unlink(self, link_id: int) -> None:
        row = self.db.execute("SELECT nature, source, target, attributes FROM link WHERE n = ?",
                              (link_id,)).fetchone()
        if row is None:
            return
        self.db.execute("DELETE FROM link WHERE n = ?", (link_id,))
        self._event("unlink", link_id, {"nature": row[0], "source": self._uuid(row[1]),
                                        "target": self._uuid(row[2]), "attributes": _load(row[3])})

    # -- undo ---------------------------------------------------------------------

    def undo(self, op_id: int, author: str) -> int:
        """Replay an operation backwards, as a new operation. Keys are never
        reused, so a deleted object or link comes back with the same ones."""
        row = self.db.execute("SELECT name, undone_by FROM operation WHERE id = ?", (op_id,)).fetchone()
        if row is None:
            raise EngineError(f"no operation {op_id}")
        if row[1] is not None:
            raise EngineError(f"operation {op_id} is already undone")
        events = self.db.execute("SELECT kind, target, before FROM event WHERE op = ? "
                                 "ORDER BY seq DESC", (op_id,)).fetchall()
        with self.operation(f"Annuler : {row[0]}", author, undoes=op_id) as new_op:
            for kind, target, before in events:
                before = _load(before)
                if kind == "create":
                    self.delete(self._uuid(target))
                elif kind == "delete":
                    self.create(before["type"], before["attributes"], before["parent"],
                                object_id=before["id"], _key=target)
                elif kind == "update":
                    self.update(self._uuid(target), before, expected_rev=None)
                elif kind == "link":
                    self.unlink(target)
                elif kind == "unlink":
                    self.link(before["nature"], before["source"], before["target"],
                              before["attributes"], _key=target)
            self.db.execute("UPDATE operation SET undone_by = ? WHERE id = ?", (new_op, op_id))
        return new_op

    def history(self, object_id: str) -> list[tuple]:
        """(operation name, author, at, kind, before, after), oldest first."""
        n = self.key(object_id)
        if n is None:
            return []
        return [(r[0], r[1], r[2], r[3], _load(r[4]), _load(r[5])) for r in self.db.execute(
            "SELECT o.name, o.author, o.at, e.kind, e.before, e.after FROM event e "
            "JOIN operation o ON o.id = e.op WHERE e.target = ? AND e.kind NOT IN (?, ?) "
            "ORDER BY e.seq", (n, *LINK_KINDS))]

    # -- search -------------------------------------------------------------------

    def find(self, type_name: str, where: Iterable[tuple[str, str, object]] = (),
             tagged: Iterable[str] = (), order: str | None = None, descending: bool = False,
             limit: int | None = None) -> list[str]:
        """Objects of a type (or a subtype). ``where``: ("Trait.field", op, value),
        on indexed fields; ``tagged``: subject nodes, each meaning « linked to
        this node or below it » (AND between them)."""
        joins, clauses, args = [], [], []
        aliases: dict[str, str] = {}

        def column(path: str) -> str:
            trait_name, field_name = path.split(".")
            trait = self.schema.traits.get(trait_name)
            if trait is None or trait.field(field_name) is None or not trait.field(field_name).indexed:
                raise SchemaError(f"{path} is not an indexed field")
            if trait_name not in aliases:
                aliases[trait_name] = f"p{len(aliases)}"
                joins.append(f"LEFT JOIN {self._table(trait_name)} {aliases[trait_name]} "
                             f"ON {aliases[trait_name]}.n = o.n")
            return f"{aliases[trait_name]}.{field_name}"

        types = self.schema.subtypes(type_name)
        clauses.append(f"o.type IN ({','.join('?' * len(types))})")
        args += types
        for path, op, value in where:
            if op not in OPERATORS:
                raise SchemaError(f"unknown operator {op}")
            clauses.append(f"{column(path)} {op.upper()} ?")
            args.append(value)
        for node in tagged:
            targets = sorted(self._keys[t] for t in self.descendants(node))
            clauses.append(f"o.n IN (SELECT source FROM link WHERE target IN "
                           f"({','.join('?' * len(targets))}) AND nature = 'tagged')")
            args += targets
        order_by = f" ORDER BY {column(order)} {'DESC' if descending else 'ASC'}" if order else ""
        sql = (f"SELECT lower(hex(o.id)) FROM object o {' '.join(joins)} "
               f"WHERE {' AND '.join(clauses)}{order_by}")
        if limit is not None:
            sql += f" LIMIT {int(limit)}"
        return [r[0] for r in self.db.execute(sql, args)]
