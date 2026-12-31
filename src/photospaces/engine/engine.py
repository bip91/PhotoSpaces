"""The object engine, on SQLite: the only write path.

Two databases:

- the universe (data folder): the universe itself, its spaces, objects,
  links, operations and their events. The user's work: never lost, backed up.
- the cache (cache folder): projections of indexed trait fields, to sort and
  search. Disposable: ``rebuild_projections`` makes it again.

Two identities per object: a UUID, global (sharing, sync, XMP), stored once;
and an integer key ``n``, local to this universe, never reused, used by every
reference (links, tree, journal, projections). The API speaks UUIDs only.

Two kinds of structure between objects, kept apart:

- ``parent`` is prototype delegation, for the subject tree only (Mamie
  inherits the role Personne from « Personnes »);
- the link ``holds`` is composition: the universe holds its spaces, a space
  its containers.

Every write happens inside an ``operation`` (a name, an author, the kind of
author), which records one event per change. Undo replays an operation's
events backwards, as a new operation: the journal only grows. The current
state is in ``object.attributes``; a past version is the journal read back:
creations and links record only their key, deletions the whole state,
updates what changed.
"""

from __future__ import annotations

import getpass
import json
import sqlite3
import uuid
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol
from datetime import UTC, datetime
from pathlib import Path

from .model import Provenance, Schema, SchemaError

SCHEMA_VERSION = 2  # 2: external effects.

UNIVERSE_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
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
-- A file by its path on its disk (engine/media: a batch of new files checked
-- without reading every one known); made at the next opening of an older universe.
CREATE INDEX IF NOT EXISTS file_path ON object(json_extract(attributes, '$.path')) WHERE type = 'File';
CREATE TABLE IF NOT EXISTS link (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    nature TEXT NOT NULL,
    source INTEGER NOT NULL,
    target INTEGER NOT NULL,
    attributes TEXT
);
CREATE INDEX IF NOT EXISTS link_source ON link(source, nature);
CREATE INDEX IF NOT EXISTS link_target ON link(target, nature);
-- Every link of one nature (« in_trash »: what the trash holds) without
-- reading them all; made at the next opening of an older universe.
CREATE INDEX IF NOT EXISTS link_nature ON link(nature);
CREATE TABLE IF NOT EXISTS operation (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    author TEXT NOT NULL,
    author_kind TEXT NOT NULL,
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
-- External effects of operations (a file moved): intention, then outcome.
CREATE TABLE IF NOT EXISTS effect (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    op INTEGER NOT NULL,
    type TEXT NOT NULL,
    action TEXT NOT NULL,
    input TEXT NOT NULL,
    result TEXT,
    state TEXT NOT NULL,
    reason TEXT
);
CREATE INDEX IF NOT EXISTS effect_op ON effect(op);
CREATE INDEX IF NOT EXISTS effect_state ON effect(state);
-- Local to this device, outside the objects: where each volume is mounted.
CREATE TABLE IF NOT EXISTS local_mount (
    path TEXT PRIMARY KEY,
    volume INTEGER NOT NULL
);
"""

OPERATORS = {"=", "<", "<=", ">", ">=", "!=", "like"}
LINK_KINDS = ("link", "unlink", "relink")  # Events whose target is a link, not an object.
# Who acts: a person, an agent (the assistant, through MCP), or the
# application itself (creating the universe, taking up older data).
AUTHOR_KINDS = ("human", "agent", "system")
SYSTEM = "PhotoSpaces"
HOLDS = "holds"
# « Aussi dans » (docs/05, « La hiérarchie de classement », rule 6): a subject
# classed under another node besides its parent. It classes (what is under a
# node, for filters and counts: ``descendants(…, classified=True)``), it brings
# no behaviour: inheritance and roles follow ``parent`` only.
ALSO_IN = "also_in"


class ConflictError(RuntimeError):
    """The object changed since it was read: read it again, redo the change."""


# The events after which what was read from the links is stale (Engine.link_changes):
# an object is deleted only once unlinked.
LINKING = frozenset(("link", "relink", "unlink", "move"))


class EngineError(RuntimeError):
    pass


class EffectError(EngineError):
    """An external effect could not be done; the message is for the user."""


class IrreversibleError(EngineError):
    """The operation had an effect that cannot be undone (files destroyed)."""


OPPOSITE = {"apply": "compensate", "compensate": "apply"}


class EffectHandler(Protocol):
    """How the application does, undoes and checks one type of effect. The
    input of an undo is the result of the doing, and the other way round."""

    reversible: bool

    def apply(self, data: dict) -> dict: ...

    def compensate(self, data: dict) -> dict: ...

    def check(self, action: str, data: dict) -> dict | None:
        """Did the action happen? Its result if so, None if not; raises
        EffectError if the outside is in an unexpected state."""

    def ready(self, data: dict) -> bool:
        """Can the effect be checked now (its disk is there)?"""


@dataclass(frozen=True)
class Outcome:
    index: int  # In the list of effects asked.
    result: dict | None
    reason: str | None

    @property
    def ok(self) -> bool:
        return self.reason is None


class NewerUniverseError(EngineError):
    """The universe was written by a newer version of the application."""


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


def current_author() -> str:
    """The person at the keyboard: their account name, until persons exist
    in the universe. Also the universe's first name, renamed later; the
    device is not part of it (docs/05, A11)."""
    try:
        return getpass.getuser() or "Mon univers"
    except (KeyError, OSError):
        return "Mon univers"


def _raw(object_id: str) -> bytes:
    try:
        raw = bytes.fromhex(object_id)
    except (TypeError, ValueError):
        raise EngineError(f"not an object id: {object_id!r}") from None
    if len(raw) != 16:
        raise EngineError(f"not an object id: {object_id!r}")
    return raw


class Engine:
    def __init__(self, universe: Path, cache: Path, schema: Schema, db: sqlite3.Connection | None = None) -> None:
        """``db``: its content already read (``snapshot``), instead of the file."""
        schema.check()
        self.schema = schema
        # Events written in this session: what reads facts can tell they changed.
        self.changes = 0
        # Moves on only when links change (or a subject moves, changing what a subtree holds):
        # what is read from the links is kept across other changes (a star, a recipe).
        self.link_changes = 0
        self.universe_path = Path(universe)
        self._acting = "human"  # Who writes, unless said (``on_behalf``).
        self.db = db if db is not None else sqlite3.connect(universe, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self._check_version()
        self.db.executescript(UNIVERSE_SCHEMA)
        # Additive upgrades (new tables): the version only moves forward.
        self.db.execute("INSERT INTO meta (key, value) VALUES ('schema_version', ?) "
                        "ON CONFLICT(key) DO UPDATE SET value = excluded.value "
                        "WHERE CAST(value AS INTEGER) < CAST(excluded.value AS INTEGER)",
                        (str(SCHEMA_VERSION),))
        self.db.execute("ATTACH DATABASE ? AS cache", (str(cache),))
        self.db.execute("PRAGMA cache.journal_mode=WAL")
        self.db.execute("PRAGMA cache.synchronous=OFF")  # Disposable.
        self._create_projections()
        self._op: int | None = None
        self._as_one = False  # Operations asked for meanwhile join the one going on (``as_one``).
        self._handlers: dict[str, EffectHandler] = {}
        self._subject_types = set(schema.subtypes("Subject"))
        self._load_subjects()
        self.universe, self.space = self._support_objects()

    def close(self) -> None:
        """Write everything back into the database file; closing twice is harmless."""
        if self.db is None:
            return
        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self.db.close()
        self.db = None

    def _check_version(self) -> None:
        has_meta = self.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'meta'").fetchone()
        if not has_meta:
            return
        row = self.db.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        if row is not None and int(row[0]) > SCHEMA_VERSION:
            self.db.close()
            raise NewerUniverseError(
                f"universe schema {row[0]}, this version reads up to {SCHEMA_VERSION}")

    # -- the universe and its space ---------------------------------------------

    def _support_objects(self) -> tuple[str, str]:
        """The universe (the person's) and its one space, the photo library,
        created the first time. Further spaces come later (docs/05, A9)."""
        universes = self.find("Universe")
        if len(universes) > 1:
            raise EngineError("a database holds exactly one universe")
        if universes:
            universe = universes[0]
        else:
            with self.operation("Création de l'univers", SYSTEM, "system"):
                universe = self.create("Universe", {"name": current_author()})
                space = self.create("PhotoLibrary", {"name": "Photothèque"})
                self.link(HOLDS, universe, space)
            return universe, space
        spaces = [link.target for link in self.links(HOLDS, source=universe)
                  if self.schema.is_a(self.get(link.target).type, "Space")]
        if len(spaces) != 1:
            raise EngineError(f"expected one space in the universe, found {len(spaces)}")
        return universe, spaces[0]

    # -- identities ---------------------------------------------------------------

    def key(self, object_id: str) -> int | None:
        """The local key of an object, from its UUID."""
        row = self.db.execute("SELECT n FROM object WHERE id = ?", (_raw(object_id),)).fetchone()
        return row[0] if row else None

    def _key(self, object_id: str) -> int:
        n = self.key(object_id)
        if n is None:
            raise EngineError(f"no object {object_id}")
        return n

    def _uuid(self, n: int) -> str:
        row = self.db.execute("SELECT lower(hex(id)) FROM object WHERE n = ?", (n,)).fetchone()
        if row is None:
            raise EngineError(f"no object with key {n}")
        return row[0]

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

    def _project(self, n: int, attributes: dict | None, traits: Iterable[str]) -> None:
        """Keep the projection rows of one object; ``attributes`` None: it is gone."""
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
        """Make the disposable cache again from the universe, through the same
        code as every write."""
        self.db.execute("BEGIN")
        try:
            for trait in self._projected_traits():
                self.db.execute(f"DROP TABLE IF EXISTS {self._table(trait.name)}")
            self._create_projections()
            rows = self.db.execute(
                "SELECT o.n, o.type, nullif(lower(hex(p.id)), ''), o.attributes FROM object o "
                "LEFT JOIN object p ON p.n = o.parent").fetchall()
            for n, type_name, parent, attributes in rows:
                self._project(n, json.loads(attributes), self._traits_for(type_name, parent))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    # -- operations ---------------------------------------------------------------

    @contextmanager
    def operation(self, name: str, author: str, author_kind: str | None = None,
                  undoes: int | None = None) -> Iterator[int]:
        """Every write happens in one: a transaction, a name, an author."""
        if self._op is not None and self._as_one:
            yield self._op
            return
        author_kind = author_kind or self._acting
        if author_kind not in AUTHOR_KINDS:
            raise EngineError(f"unknown author kind {author_kind!r}")
        with self._transaction():
            cursor = self.db.execute(
                "INSERT INTO operation (at, author, author_kind, name, undoes) VALUES (?, ?, ?, ?, ?)",
                (datetime.now(UTC).isoformat(timespec="seconds"), author, author_kind, name, undoes))
            self._op = cursor.lastrowid
            yield self._op

    @contextmanager
    def as_one(self, name: str, author: str) -> Iterator[int]:
        """Several gestures in one operation, undone together: each writes in this one, not
        in its own. One that fails takes all back (its error is not to be caught inside)."""
        with self.operation(name, author) as op:
            self._as_one = True
            try:
                yield op
            finally:
                self._as_one = False

    @contextmanager
    def on_behalf(self, author_kind: str) -> Iterator[None]:
        """What is written meanwhile is by an agent the person agreed with, not by her
        hand: the journal says it, whatever gesture writes."""
        before, self._acting = self._acting, author_kind
        try:
            yield
        finally:
            self._acting = before

    @contextmanager
    def _resume(self, op_id: int) -> Iterator[int]:
        """A second transaction of an operation with external effects."""
        with self._transaction():
            self._op = op_id
            yield op_id

    @contextmanager
    def _transaction(self) -> Iterator[None]:
        if self._op is not None:
            raise EngineError("operations do not nest")
        self.db.execute("BEGIN")
        tree = (dict(self.subjects), dict(self.subject_keys),
                {k: set(v) for k, v in self.children.items()})
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            self.subjects, self.subject_keys, self.children = tree
            raise
        finally:
            self._op = None

    def _event(self, kind: str, target: int, before=None, after=None) -> None:
        if self._op is None:
            raise EngineError("a write must happen inside an operation")
        self.db.execute("INSERT INTO event (op, kind, target, before, after) VALUES (?, ?, ?, ?, ?)",
                        (self._op, kind, target, _dump(before), _dump(after)))
        self.changes += 1
        if kind in LINKING:
            self.link_changes += 1

    # -- local bookkeeping ----------------------------------------------------------
    # Not the user's work, not objects: what this database has already done
    # (schema version, data taken up from the POC).

    def meta(self, key: str) -> str | None:
        row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))

    def last_operation(self) -> int:
        return self.db.execute("SELECT coalesce(max(id), 0) FROM operation").fetchone()[0]

    # -- reading ------------------------------------------------------------------

    def get(self, object_id: str) -> Obj | None:
        if object_id in self.subjects:
            return self.subjects[object_id]
        row = self.db.execute(
            "SELECT o.type, nullif(lower(hex(p.id)), ''), o.attributes, o.rev FROM object o "
            "LEFT JOIN object p ON p.n = o.parent WHERE o.id = ?", (_raw(object_id),)).fetchone()
        if row is None:
            return None
        return Obj(object_id, row[0], row[1], json.loads(row[2]), row[3])

    def types_of(self, objects: Iterable[str]) -> dict[str, str]:
        """The type of each of these objects, in few reads."""
        wanted, found = [_raw(o) for o in objects], {}
        for start in range(0, len(wanted), 500):
            chunk = wanted[start:start + 500]
            found.update(self.db.execute(
                f"SELECT lower(hex(id)), type FROM object WHERE id IN ({','.join('?' * len(chunk))})", chunk))
        return found

    def operation_name(self, op: int) -> str:
        """What an operation is called in the journal."""
        return self.db.execute("SELECT name FROM operation WHERE id = ?", (op,)).fetchone()[0]

    def having(self, type_name: str, name: str) -> list[tuple[str, object]]:
        """Objects of a type (or a subtype) whose attribute ``name`` is set and
        not empty, with its value: one query (a field not indexed)."""
        types = self.schema.subtypes(type_name)
        rows = self.db.execute(
            f"SELECT lower(hex(id)), json_extract(attributes, '$.' || ?), json_type(attributes, '$.' || ?) FROM object "
            f"WHERE type IN ({','.join('?' * len(types))}) "
            f"AND json_extract(attributes, '$.' || ?) IS NOT NULL", (name, name, *types, name)).fetchall()
        return [(i, json.loads(v) if kind in ("array", "object") else v) for i, v, kind in rows
                if v not in ("[]", "{}", "", None)]

    def event_seq(self) -> int:
        """Where the journal stands: ``touched_since`` from here."""
        return self.db.execute("SELECT coalesce(max(seq), 0) FROM event").fetchone()[0]

    def touched_since(self, seq: int, attribute: str | None = None) -> tuple[int, set[str]]:
        """The objects created, changed or deleted after the journal's ``seq``
        (undoing too: it is written there), and where the journal stands now;
        ``attribute``: only where the event names it, before or after (a recipe
        set, changed, undone, or an object that had one deleted)."""
        if attribute is None:
            kinds, args, gone, gone_args = "e.kind IN ('create', 'update', 'delete', 'move')", [seq], "", [seq]
        else:  # A creation logs nothing: the object as it is now says.
            path, held = f"$.{attribute}", f"$.attributes.{attribute}"
            kinds = ("((e.kind = 'update' AND (json_type(e.after, ?) IS NOT NULL OR json_type(e.before, ?) IS NOT NULL))"
                     " OR (e.kind = 'create' AND json_type(o.attributes, ?) IS NOT NULL))")
            args = [seq, path, path, path]
            gone, gone_args = " AND json_type(e.before, ?) IS NOT NULL", [seq, held]
        rows = self.db.execute(
            "SELECT lower(hex(o.id)) FROM event e LEFT JOIN object o ON o.n = e.target "
            f"WHERE e.seq > ? AND {kinds}", args).fetchall()
        touched = {i for (i,) in rows if i}
        deleted = self.db.execute(
            f"SELECT json_extract(e.before, '$.id') FROM event e WHERE e.seq > ? AND e.kind = 'delete'{gone}",
            gone_args).fetchall()
        touched |= {i for (i,) in deleted if i}
        return self.event_seq(), touched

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

    def links_from(self, natures: Iterable[str], sources: Iterable[str]) -> list[Link]:
        """The links of these natures from any of these objects, in few reads:
        what many photos say, without a query for each."""
        natures, wanted, found = tuple(natures), [_raw(s) for s in sources], []
        for start in range(0, len(wanted), 500):
            chunk = wanted[start:start + 500]
            found += self.db.execute(
                "SELECT l.n, l.nature, lower(hex(s.id)), lower(hex(t.id)), l.attributes FROM object s "
                "CROSS JOIN link l ON l.source = s.n JOIN object t ON t.n = l.target "
                f"WHERE s.id IN ({','.join('?' * len(chunk))}) AND l.nature IN ({','.join('?' * len(natures))}) "
                "ORDER BY l.n", [*chunk, *natures])
        return [Link(r[0], r[1], r[2], r[3], _load(r[4]) or {}) for r in found]

    def linked_since(self, seq: int) -> set[str]:
        """The objects a link from them was made, changed or undone after the
        journal's ``seq`` (undoing too: it is written there)."""
        return {i for (i,) in self.db.execute(
            "SELECT lower(hex(s.id)) FROM event e JOIN link l ON l.n = e.target JOIN object s ON s.n = l.source "
            "WHERE e.seq > ? AND e.kind IN ('link', 'relink') "
            "UNION SELECT json_extract(e.before, '$.source') FROM event e WHERE e.seq > ? AND e.kind = 'unlink'",
            (seq, seq))}

    def pairs(self, nature: str, targets: Iterable[str]) -> list[tuple[str, str]]:
        """(source, target) of the links of ``nature`` toward these objects,
        without what they carry: what a whole subtree is linked from, in one read."""
        keys = {}
        for target in targets:
            n = self.subject_keys.get(target) or self.key(target)
            if n is not None:
                keys[n] = target
        found, wanted = [], list(keys)
        for start in range(0, len(wanted), 500):
            chunk = wanted[start:start + 500]
            rows = self.db.execute(
                "SELECT lower(hex(s.id)), l.target FROM link l JOIN object s ON s.n = l.source "
                f"WHERE l.nature = ? AND l.target IN ({','.join('?' * len(chunk))})", [nature, *chunk])
            found += [(source, keys[target]) for source, target in rows]
        return found

    def counted(self, nature: str, side: str = "source") -> dict[str, int]:
        """How many links of ``nature`` each object has, from it (``side`` =
        "source") or toward it ("target"): one read, those with none absent."""
        column = {"source": "source", "target": "target"}[side]
        rows = self.db.execute(
            f"SELECT lower(hex(o.id)), count(*) FROM link l JOIN object o ON o.n = l.{column} "
            f"WHERE l.nature = ? GROUP BY l.{column}", (nature,))
        return dict(rows.fetchall())

    _latest: tuple = (None, {})

    def latest(self, nature: str, side: str = "target") -> dict[str, int]:
        """When each object was last linked by ``nature``, toward it (or from it): the
        higher, the later (no date); kept until links change."""
        if self._latest[0] != self.link_changes:
            self._latest = (self.link_changes, {})
        kept = self._latest[1]
        if (nature, side) not in kept:
            column = {"source": "source", "target": "target"}[side]
            kept[nature, side] = dict(self.db.execute(
                f"SELECT lower(hex(o.id)), m.n FROM (SELECT {column} AS o, max(n) AS n FROM link WHERE nature = ? "
                f"GROUP BY {column}) m JOIN object o ON o.n = m.o", (nature,)).fetchall())
        return kept[nature, side]

    # -- the subject tree (prototypes) ----------------------------------------------
    # The tree is small (hundreds, a few thousand nodes) and every role and
    # delegated attribute is resolved along it: it is kept in memory.

    def _load_subjects(self) -> None:
        self.subjects: dict[str, Obj] = {}
        self.subject_keys: dict[str, int] = {}
        self.children: dict[str | None, set[str]] = {}
        if not self._subject_types:
            return
        marks = ",".join("?" * len(self._subject_types))
        for row in self.db.execute(
                f"SELECT o.n, lower(hex(o.id)), o.type, nullif(lower(hex(p.id)), ''), o.attributes, o.rev "
                f"FROM object o LEFT JOIN object p ON p.n = o.parent WHERE o.type IN ({marks})",
                sorted(self._subject_types)):
            self._remember(Obj(row[1], row[2], row[3], json.loads(row[4]), row[5]), row[0])

    def _remember(self, obj: Obj, n: int) -> None:
        old = self.subjects.get(obj.id)
        if old is not None:
            self.children.get(old.parent, set()).discard(obj.id)
        self.subjects[obj.id] = obj
        self.subject_keys[obj.id] = n
        self.children.setdefault(obj.parent, set()).add(obj.id)

    def _forget(self, object_id: str) -> None:
        old = self.subjects.pop(object_id, None)
        self.subject_keys.pop(object_id, None)
        if old is not None:
            self.children.get(old.parent, set()).discard(object_id)

    def lineage(self, node_id: str | None) -> list[Obj]:
        """The node and its ancestors, nearest first; [] for None."""
        chain = []
        while node_id is not None:
            node = self.subjects.get(node_id)
            if node is None:
                raise EngineError(f"{node_id} is not a subject")
            chain.append(node)
            node_id = node.parent
        return chain

    def ancestors(self, node_id: str) -> list[Obj]:
        return self.lineage(node_id)[1:]

    def descendants(self, node_id: str, classified: bool = False) -> set[str]:
        """The node and every node under it; ``classified``: and those classed
        under one of them by a link that classifies (« aussi dans »), with theirs."""
        found, stack = {node_id}, [node_id]
        classifying = [k.name for k in self.schema.links.values() if k.classifies] if classified else []
        while stack:
            node = stack.pop()
            under = set(self.children.get(node, ()))
            for nature in classifying:
                under |= {link.source for link in self.links(nature, target=node)}
            for child in under - found:
                found.add(child)
                stack.append(child)
        return found

    def roles_below(self, parent: str | None) -> list[tuple[str, Obj]]:
        """Roles a child of ``parent`` gets: those carried by ``parent`` and its
        ancestors (a role applies below the node that carries it), nearest
        first, each with the node that carries it."""
        found: list[tuple[str, Obj]] = []
        for node in self.lineage(parent):
            for role in node.attributes.get("roles", []):
                if role not in [r for r, _ in found]:
                    found.append((role, node))
        return found

    def roles(self, node_id: str) -> list[tuple[str, Obj]]:
        return self.roles_below(self.subjects[node_id].parent)

    def role_traits(self, node_id: str) -> list[str]:
        return [self.schema.roles[r].node_trait for r, _ in self.roles(node_id)]

    def lookup(self, node_id: str, name: str):
        """An attribute, delegated along the prototype chain (Self)."""
        for node in self.lineage(node_id):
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
        """The traits an object has by its type and, for a subject, by the
        roles of the nodes above it."""
        traits = self.schema.type_traits(type_name)
        if type_name in self._subject_types:
            for role, _ in self.roles_below(parent):
                node_trait = self.schema.roles[role].node_trait
                if node_trait not in traits:
                    traits.append(node_trait)
        return traits

    def create(self, type_name: str, attributes: dict | None = None, parent: str | None = None,
               object_id: str | None = None, _key: int | None = None) -> str:
        attributes = {k: v for k, v in (attributes or {}).items() if v is not None}
        if parent is not None and type_name not in self._subject_types:
            raise SchemaError("only subjects have a parent")
        if parent is not None and parent not in self.subjects:
            raise SchemaError(f"unknown parent {parent}")
        traits = self._traits_for(type_name, parent)
        self.schema.validate(type_name, attributes, traits)
        object_id = object_id or new_id()
        parent_key = self.subject_keys[parent] if parent is not None else None
        cursor = self.db.execute(
            "INSERT INTO object (n, id, type, parent, attributes, rev) VALUES (?, ?, ?, ?, ?, 1)",
            (_key, _raw(object_id), type_name, parent_key, _dump(attributes)))
        n = cursor.lastrowid
        self._event("create", n)
        self._project(n, attributes, traits)
        if type_name in self._subject_types:
            self._remember(Obj(object_id, type_name, parent, attributes, 1), n)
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
        self._project(n, attributes, traits)
        if obj.id in self.subjects:
            self._remember(Obj(obj.id, obj.type, obj.parent, attributes, obj.rev + 1), n)
            # A change of roles changes the traits of every node below.
            for child in self.descendants(obj.id) - {obj.id}:
                node = self.subjects[child]
                self._project(self.subject_keys[child], node.attributes,
                              self._traits_for(node.type, node.parent))
        return obj.rev + 1

    def move(self, object_id: str, parent: str | None) -> None:
        """Put a subject under another node (None: at the top): it and every
        node under it take the roles of their new place (their traits are
        made again, as when a role is set). Never under itself."""
        obj = self.subjects.get(object_id)
        if obj is None:
            raise SchemaError("only subjects move in the tree")
        if parent is not None and parent not in self.subjects:
            raise SchemaError(f"unknown parent {parent}")
        if parent is not None and parent in self.descendants(object_id):
            raise SchemaError("a subject does not go under itself")
        if obj.parent == parent:
            return
        n = self.subject_keys[object_id]
        self.db.execute("UPDATE object SET parent = ?, rev = ? WHERE n = ?",
                        (self.subject_keys[parent] if parent is not None else None, obj.rev + 1, n))
        self._event("move", n, {"parent": obj.parent}, {"parent": parent})
        self._remember(Obj(obj.id, obj.type, parent, obj.attributes, obj.rev + 1), n)
        for node_id in self.descendants(object_id):
            node = self.subjects[node_id]
            traits = self._traits_for(node.type, node.parent)
            self.schema.validate(node.type, node.attributes, traits)
            self._project(self.subject_keys[node_id], node.attributes, traits)

    def delete(self, object_id: str) -> None:
        obj = self.get(object_id)
        if obj is None:
            return
        if object_id in (self.universe, self.space):
            raise EngineError("the universe and its space are not deleted")
        if self.children.get(object_id):
            raise EngineError("a subject with children cannot be deleted")
        n = self._key(object_id)
        if self.db.execute("SELECT 1 FROM link WHERE source = ? OR target = ? LIMIT 1", (n, n)).fetchone():
            raise EngineError("unlink the object first")
        traits = self._traits_for(obj.type, obj.parent)
        self.db.execute("DELETE FROM object WHERE n = ?", (n,))
        self._event("delete", n, {"id": object_id, "type": obj.type, "parent": obj.parent,
                                  "attributes": obj.attributes})
        self._project(n, None, traits)
        self._forget(object_id)

    def _typed_key(self, object_id: str) -> tuple[int, str]:
        node = self.subjects.get(object_id)
        if node is not None:
            return self.subject_keys[object_id], node.type
        row = self.db.execute("SELECT n, type FROM object WHERE id = ?", (_raw(object_id),)).fetchone()
        if row is None:
            raise EngineError(f"no object {object_id}")
        return row

    def link(self, nature: str, source: str, target: str, attributes: dict | None = None,
             _key: int | None = None) -> int:
        """A link of a kind the schema declares, between the types it allows,
        carrying what it declares (docs/05, « Réification », 1)."""
        (source_key, source_type), (target_key, target_type) = self._typed_key(source), self._typed_key(target)
        self.schema.check_link(nature, source_type, target_type, attributes or {})
        cursor = self.db.execute(
            "INSERT INTO link (n, nature, source, target, attributes) VALUES (?, ?, ?, ?, ?)",
            (_key, nature, source_key, target_key, _dump(attributes or None)))
        self._event("link", cursor.lastrowid)
        return cursor.lastrowid

    def update_link(self, link_id: int, changes: dict) -> None:
        """Change attributes a link carries (a caption on « contains »): a
        value None takes the attribute away."""
        row = self.db.execute("SELECT attributes, nature FROM link WHERE n = ?", (link_id,)).fetchone()
        if row is None:
            raise EngineError(f"no link {link_id}")
        before = _load(row[0]) or {}
        after = {k: v for k, v in {**before, **changes}.items() if v is not None}
        self.schema.link_type(row[1]).validate(after)
        if after == before:
            return
        self.db.execute("UPDATE link SET attributes = ? WHERE n = ?", (_dump(after or None), link_id))
        self._event("relink", link_id, before, after)

    def unlink(self, link_id: int) -> None:
        row = self.db.execute("SELECT nature, source, target, attributes FROM link WHERE n = ?",
                              (link_id,)).fetchone()
        if row is None:
            return
        self.db.execute("DELETE FROM link WHERE n = ?", (link_id,))
        self._event("unlink", link_id, {"nature": row[0], "source": self._uuid(row[1]),
                                        "target": self._uuid(row[2]), "attributes": _load(row[3])})

    # -- undo ---------------------------------------------------------------------

    def undo(self, op_id: int, author: str, author_kind: str = "human", name: str | None = None) -> int:
        """Replay an operation backwards, as a new operation (``name``, by
        default « Annuler : … »). Keys are never reused, so a deleted object
        or link comes back with the same ones. External effects are undone
        first, all or nothing: if one cannot be, nothing changes."""
        row = self.db.execute("SELECT name, undone_by FROM operation WHERE id = ?", (op_id,)).fetchone()
        if row is None:
            raise EngineError(f"no operation {op_id}")
        if row[1] is not None:
            raise EngineError(f"operation {op_id} is already undone")
        name = name or f"Annuler : {row[0]}"
        effects = self.db.execute("SELECT type, action, result FROM effect WHERE op = ? AND state = 'done' "
                                  "ORDER BY n DESC", (op_id,)).fetchall()

        def replay() -> None:
            self._replay_backwards(op_id)
            self.db.execute("UPDATE operation SET undone_by = ? WHERE id = ?", (self._op, op_id))

        if not effects:
            with self.operation(name, author, author_kind, undoes=op_id) as new_op:
                replay()
            return new_op
        inverse = []
        for type_name, action, result in effects:
            handler = self._handlers.get(type_name)
            if handler is None:
                raise EngineError(f"no handler for the effect {type_name!r}")
            if not handler.reversible:
                raise IrreversibleError(f"« {row[0]} » ne s'annule pas")
            inverse.append((type_name, OPPOSITE[action], _load(result)))
        new_op, _ = self.perform(name, author, author_kind, inverse, lambda done: replay(),
                                 undoes=op_id, all_or_nothing=True)
        return new_op

    def _replay_backwards(self, op_id: int) -> None:
        events = self.db.execute("SELECT kind, target, before FROM event WHERE op = ? "
                                 "ORDER BY seq DESC", (op_id,)).fetchall()
        for kind, target, before in events:
            before = _load(before)
            if kind == "create":
                self.delete(self._uuid(target))
            elif kind == "delete":
                self.create(before["type"], before["attributes"], before["parent"],
                            object_id=before["id"], _key=target)
            elif kind == "update":
                self.update(self._uuid(target), before, expected_rev=None)
            elif kind == "move":
                self.move(self._uuid(target), before["parent"])
            elif kind == "link":
                self.unlink(target)
            elif kind == "unlink":
                self.link(before["nature"], before["source"], before["target"],
                          before["attributes"], _key=target)
            elif kind == "relink":
                now = _load(self.db.execute("SELECT attributes FROM link WHERE n = ?",
                                            (target,)).fetchone()[0]) or {}
                self.update_link(target, {**{k: None for k in now}, **before})
            else:
                raise EngineError(f"unknown event kind {kind!r}")

    # -- external effects (docs/05, « Effets externes ») ---------------------------------
    # An operation may change something outside the universe (move a file).
    # Intention first: the effects are written as pending, then done on the
    # outside, then the operation's events and the effects' outcome are
    # written. An effect still pending at start-up is found by ``recover``.

    def register_effect(self, type_name: str, handler: EffectHandler) -> None:
        """The application tells the engine how to do, undo and check an
        effect: the engine knows nothing of files."""
        self._handlers[type_name] = handler

    def perform(self, name: str, author: str, author_kind: str,
                effects: list[tuple[str, str, dict]], record: Callable[[list[Outcome]], None], *,
                undoes: int | None = None, all_or_nothing: bool = False) -> tuple[int, list[Outcome]]:
        """One operation with external effects, each (type, action, input).
        ``record(done)`` writes the operation's events for the effects that
        were done. Partial success is kept, unless ``all_or_nothing``: then a
        failure puts back what was done and raises ``EffectError``."""
        for type_name, action, _ in effects:
            if type_name not in self._handlers:
                raise EngineError(f"no handler for the effect {type_name!r}")
            if action not in OPPOSITE:
                raise EngineError(f"unknown action {action!r}")
        # 1. The intention.
        with self.operation(name, author, author_kind, undoes=undoes) as op:
            keys = [self.db.execute(
                "INSERT INTO effect (op, type, action, input, state) VALUES (?, ?, ?, ?, 'pending')",
                (op, type_name, action, _dump(data))).lastrowid for type_name, action, data in effects]
        # 2. The outside.
        outcomes = []
        for index, (type_name, action, data) in enumerate(effects):
            handler = self._handlers[type_name]
            try:
                result = handler.apply(data) if action == "apply" else handler.compensate(data)
            except EffectError as error:
                outcomes.append(Outcome(index, None, str(error)))
                if all_or_nothing:
                    break
            else:
                outcomes.append(Outcome(index, result, None))
        failed = [o for o in outcomes if not o.ok]
        if all_or_nothing and failed:
            self._put_back(effects, keys, outcomes, failed[0].reason)
            raise EffectError(failed[0].reason)
        # 3. The outcome.
        try:
            with self._resume(op):
                record([o for o in outcomes if o.ok])
                for o in outcomes:
                    self.db.execute("UPDATE effect SET state = ?, result = ?, reason = ? WHERE n = ?",
                                    ("done" if o.ok else "failed", _dump(o.result), o.reason, keys[o.index]))
        except BaseException:
            self._put_back(effects, keys, outcomes, "la base a refusé le changement")
            raise
        return op, outcomes

    def _put_back(self, effects, keys, outcomes, reason: str) -> None:
        """Undo on the outside what was done, newest first; nothing stays."""
        for o in reversed(outcomes):
            type_name, action, _ = effects[o.index]
            state = "failed"
            if o.ok:
                state = "abandoned"
                handler = self._handlers[type_name]
                try:
                    handler.compensate(o.result) if action == "apply" else handler.apply(o.result)
                except EffectError as error:
                    state, reason = "failed", f"{reason} ; remise en état impossible : {error}"
            self.db.execute("UPDATE effect SET state = ?, result = ?, reason = ? WHERE n = ?",
                            (state, _dump(o.result), o.reason or reason, keys[o.index]))
        done = {keys[o.index] for o in outcomes}
        for key in keys:
            if key not in done:
                self.db.execute("UPDATE effect SET state = 'abandoned', reason = ? WHERE n = ?", (reason, key))

    def recover(self) -> int:
        """Effects left pending by an interruption: the operation's events
        were never written, so what happened outside is put back. An effect
        whose handler is not ready (a disk not plugged in) waits. Returns how
        many were settled."""
        settled = 0
        for key, type_name, action, data in self.db.execute(
                "SELECT n, type, action, input FROM effect WHERE state = 'pending' ORDER BY n DESC").fetchall():
            handler = self._handlers.get(type_name)
            data = _load(data)
            if handler is None or not handler.ready(data):
                continue
            state, reason = "abandoned", "interrompu ; remis en l'état"
            try:
                result = handler.check(action, data)
                if result is not None:
                    handler.compensate(result) if action == "apply" else handler.apply(result)
            except EffectError as error:
                state, reason = "failed", f"interrompu ; état inattendu : {error}"
            self.db.execute("UPDATE effect SET state = ?, reason = ? WHERE n = ?", (state, reason, key))
            settled += 1
        return settled

    def effects(self, op_id: int) -> list[tuple[str, str, str, str | None]]:
        """(type, action, state, reason) of an operation's effects, in order."""
        return self.db.execute("SELECT type, action, state, reason FROM effect WHERE op = ? ORDER BY n",
                               (op_id,)).fetchall()

    def history(self, object_id: str) -> list[tuple]:
        """(operation name, author, at, kind, before, after), oldest first."""
        n = self.key(object_id)
        if n is None:
            return []
        return [(r[0], r[1], r[2], r[3], _load(r[4]), _load(r[5])) for r in self.db.execute(
            "SELECT o.name, o.author, o.at, e.kind, e.before, e.after FROM event e "
            "JOIN operation o ON o.id = e.op WHERE e.target = ? AND e.kind NOT IN (?, ?, ?) "
            "ORDER BY e.seq", (n, *LINK_KINDS))]

    # -- search -------------------------------------------------------------------

    def find(self, type_name: str, where: Iterable[tuple[str, str, object]] = (),
             tagged: Iterable[str] = (), order: str | None = None, descending: bool = False,
             limit: int | None = None, space: str | None = None,
             reading: str | None = None) -> list:
        """Objects of a type (or a subtype). ``reading``: an indexed field also
        read, each found as (id, its value). ``where``: ("Trait.field", op, value),
        on indexed fields; ``tagged``: subject nodes, each meaning « linked to
        this node or below it » (AND between them).

        ``space``: where the search happens. With one space, every object of
        the universe is in it; this is where permeability will filter when
        there are several (docs/05, A9)."""
        if space is not None and space != self.space:
            raise EngineError(f"unknown space {space}")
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
            if node not in self.subjects:
                raise EngineError(f"{node} is not a subject")
            targets = sorted(self.subject_keys[t] for t in self.descendants(node))
            clauses.append(f"o.n IN (SELECT source FROM link WHERE target IN "
                           f"({','.join('?' * len(targets))}) AND nature = 'tagged')")
            args += targets
        order_by = f" ORDER BY {column(order)} {'DESC' if descending else 'ASC'}" if order else ""
        read = f", {column(reading)}" if reading else ""
        sql = (f"SELECT lower(hex(o.id)){read} FROM object o {' '.join(joins)} "
               f"WHERE {' AND '.join(clauses)}{order_by}")
        if limit is not None:
            sql += f" LIMIT {int(limit)}"
        rows = self.db.execute(sql, args)
        return [tuple(r) for r in rows] if reading else [r[0] for r in rows]
