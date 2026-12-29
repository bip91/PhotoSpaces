"""Elements, the files that represent them, and the volumes the files are on.

The logical and the physical are kept apart (docs/05):

- an element (``Photo``, ``Video``, ``Document``) is what the user sees and
  annotates; its identity is in the universe; several files of the same
  content represent one element (core/replicas);
- a ``File`` represents an element (link ``represents``) and is on a
  ``Volume`` (link ``stored_on``), at a path *relative* to the volume's root;
- where a volume is mounted is local to this device: the ``local_mount``
  table, outside the objects, never part of the universe's content.

A volume is a file system (core/volumes), known by its identity (``fs``):
the same wherever it is mounted, its files' paths relative to its root. The
first volumes of the POC were opened folders, without ``fs`` (``legacy``):
``rebase`` brings their files onto the volume of their disk.

Registering files is done by the application, on behalf of the user who
opened the folder: operations of kind ``system``.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .engine import HOLDS, SYSTEM, Engine, EngineError

REPRESENTS = "represents"
STORED_ON = "stored_on"

# The kinds of file the scanner tells apart, and the type of element each
# becomes. Kept as plain strings: the engine does not depend on core.
TYPE_FOR_KIND = {"photo": "Photo", "video": "Video", "other": "Document"}


@dataclass(frozen=True)
class Known:
    element: str
    file: str


def _volume_name(engine: Engine, volume: str) -> str:
    return engine.get(volume).attributes.get("name", "")


def volume_for(engine: Engine, mount: Path, identity: str | None = None, name: str | None = None) -> str:
    """The volume mounted at ``mount`` on this device, created the first time.
    The space holds it: its folders are in the space's « Dossiers ». With its
    ``identity`` (core/volumes): found by it wherever it is mounted, and its
    mount here recorded; without, by its mount (the POC's first volumes)."""
    if identity is not None:
        return _volume_of_fs(engine, Path(mount), identity, name or Path(mount).name or str(mount))
    mount_text = str(Path(mount))
    row = engine.db.execute("SELECT volume FROM local_mount WHERE path = ?", (mount_text,)).fetchone()
    if row is not None:
        try:
            volume = engine._uuid(row[0])
        except EngineError:  # The volume was undone: its mount goes too.
            engine.db.execute("DELETE FROM local_mount WHERE path = ?", (mount_text,))
        else:
            if not engine.links(HOLDS, source=engine.space, target=volume):  # Made before step 6.
                with engine.operation(f"Rattacher le volume : {_volume_name(engine, volume)}",
                                      SYSTEM, "system"):
                    engine.link(HOLDS, engine.space, volume)
            return volume
    name = Path(mount).name or mount_text
    with engine.operation(f"Nouveau volume : {name}", SYSTEM, "system"):
        volume = engine.create("Volume", {"name": name})
        engine.link(HOLDS, engine.space, volume)
        engine.db.execute("INSERT INTO local_mount (path, volume) VALUES (?, ?)",
                          (mount_text, engine.key(volume)))
    return volume


def _volume_of_fs(engine: Engine, mount: Path, identity: str, name: str) -> str:
    row = engine.db.execute("SELECT lower(hex(id)) FROM object WHERE type = 'Volume' "
                            "AND json_extract(attributes, '$.fs') = ?", (identity,)).fetchone()
    if row is not None:
        volume = row[0]  # The API's id is the hex of the stored one.
        if not engine.links(HOLDS, source=engine.space, target=volume):  # Detached (made before step 6).
            with engine.operation(f"Rattacher le volume : {name}", SYSTEM, "system"):
                engine.link(HOLDS, engine.space, volume)
    else:
        with engine.operation(f"Nouveau volume : {name}", SYSTEM, "system"):
            volume = engine.create("Volume", {"name": name, "fs": identity})
            engine.link(HOLDS, engine.space, volume)
    mounted(engine, volume, mount)
    return volume


def mounted(engine: Engine, volume: str, mount: Path) -> None:
    """Where ``volume`` is seen on this device now (local, outside the objects)."""
    n = engine.key(volume)
    engine.db.execute("DELETE FROM local_mount WHERE volume = ? OR path = ?", (n, str(mount)))
    engine.db.execute("INSERT INTO local_mount (path, volume) VALUES (?, ?)", (str(mount), n))


def mounts(engine: Engine) -> list[tuple[Path, str, str | None]]:
    """Every mount recorded on this device: (path, volume, its ``fs`` or None for
    a first volume of the POC, an opened folder)."""
    rows = engine.db.execute(
        "SELECT m.path, m.volume, json_extract(o.attributes, '$.fs') FROM local_mount m "
        "JOIN object o ON o.n = m.volume").fetchall()
    return [(Path(path), engine._uuid(n), fs) for path, n, fs in rows]


def rebase(engine: Engine, old: str, new: str, prefix: str) -> list[str]:
    """Within an operation: the files of volume ``old`` (an opened folder of the
    POC) go onto ``new`` (its disk's), their paths under ``prefix`` (the folder,
    from the disk's root: « bruno/Images/ »). A file ``new`` already knows
    stays its; the other goes, and its element too unless worked on: those
    are returned, kept without a file. ``old`` goes, if not ``new``."""
    files_new = known_files(engine, new) if old != new else {}
    kept = []
    for path, known in known_files(engine, old).items():
        target = prefix + path
        if target in files_new:  # Opened twice, the folder then its parent: two elements, one file.
            for link in engine.links(REPRESENTS, source=known.file) + engine.links(STORED_ON, source=known.file):
                engine.unlink(link.id)
            engine.delete(known.file)
            n = engine.key(known.element)
            linked = engine.db.execute("SELECT 1 FROM link WHERE source = ? OR target = ? LIMIT 1",
                                       (n, n)).fetchone()
            if engine.get(known.element).attributes or linked:
                kept.append(known.element)
            else:
                engine.delete(known.element)
            continue
        if old != new:
            for link in engine.links(STORED_ON, source=known.file):
                engine.unlink(link.id)
            engine.link(STORED_ON, known.file, new)
        obj = engine.get(known.file)
        engine.update(known.file, {"path": target}, expected_rev=obj.rev)
    if old != new:
        for link in engine.links(HOLDS, target=old):
            engine.unlink(link.id)
        engine.db.execute("DELETE FROM local_mount WHERE volume = ?", (engine.key(old),))
        engine.delete(old)
    return kept


def mount_of(engine: Engine, volume: str) -> Path | None:
    row = engine.db.execute("SELECT path FROM local_mount WHERE volume = ?",
                            (engine.key(volume),)).fetchone()
    return Path(row[0]) if row else None


def known_files(engine: Engine, volume: str) -> dict[str, Known]:
    """Every file the universe knows on a volume, by relative path: one query."""
    n = engine.key(volume)
    if n is None:
        raise EngineError(f"no volume {volume}")
    rows = engine.db.execute(
        "SELECT json_extract(f.attributes, '$.path'), lower(hex(e.id)), lower(hex(f.id)) "
        "FROM link s JOIN object f ON f.n = s.source "
        "JOIN link r ON r.source = f.n AND r.nature = ? "
        "JOIN object e ON e.n = r.target "
        "WHERE s.nature = ? AND s.target = ?", (REPRESENTS, STORED_ON, n))
    return {path: Known(element, file) for path, element, file in rows}


def file_at(engine: Engine, volume: str, path: str) -> str | None:
    """The file the universe knows at this path of the volume (index ``file_path``)."""
    row = engine.db.execute(
        "SELECT lower(hex(f.id)) FROM object f INDEXED BY file_path JOIN link s ON s.source = f.n AND s.nature = ? "
        "AND s.target = ? WHERE f.type = 'File' AND json_extract(f.attributes, '$.path') = ?",
        (STORED_ON, engine.key(volume), path)).fetchone()
    return row[0] if row else None


def files_said(engine: Engine, volume: str) -> dict[str, tuple[Known, dict]]:
    """Every file the universe knows on a volume, by relative path, with what
    it says (traits ``Stored`` and ``Read``): one query. What a folder shows
    when it opens, its disk here or not (decided 2026-12-28)."""
    n = engine.key(volume)
    if n is None:
        raise EngineError(f"no volume {volume}")
    rows = engine.db.execute(
        "SELECT f.attributes, lower(hex(e.id)), lower(hex(f.id)) "
        "FROM link s JOIN object f ON f.n = s.source "
        "JOIN link r ON r.source = f.n AND r.nature = ? "
        "JOIN object e ON e.n = r.target "
        "WHERE s.nature = ? AND s.target = ?", (REPRESENTS, STORED_ON, n))
    found = {}
    for attributes, element, file in rows:
        said = json.loads(attributes) if attributes else {}
        found[said.get("path")] = (Known(element, file), said)
    return found


def say(engine: Engine, said: dict[str, dict], name: str) -> int | None:
    """What files say, read from them: ``said`` maps a file to its attributes
    (None: no longer said). Only what changed is written, in one system
    operation; returns it, or None if nothing changed."""
    todo = []
    for file, attributes in said.items():
        obj = engine.get(file)
        if obj is None:
            continue
        changes = {k: v for k, v in attributes.items() if obj.attributes.get(k) != v}
        if changes:
            todo.append((file, changes, obj.rev))
    if not todo:
        return None
    with engine.operation(name, SYSTEM, "system") as op:
        for file, changes, rev in todo:
            engine.update(file, changes, expected_rev=rev)
    return op


def _registered(engine: Engine, volume: str, paths: list[str]) -> list[str]:
    """Those of these paths the universe already knows on the volume (a batch
    checked in one query, without reading every file known: 10 times quicker at 50 000)."""
    n = engine.key(volume)
    found = []
    for start in range(0, len(paths), 500):
        chunk = paths[start:start + 500]
        found += [path for (path,) in engine.db.execute(
            # CROSS JOIN: from the paths asked (index file_path), not from every file on the disk.
            "SELECT json_extract(f.attributes, '$.path') FROM object f INDEXED BY file_path "
            "CROSS JOIN link s ON s.source = f.n AND s.nature = ? AND s.target = ? "
            f"WHERE f.type = 'File' AND json_extract(f.attributes, '$.path') IN ({','.join('?' * len(chunk))})",
            (STORED_ON, n, *chunk))]
    return found


def register(engine: Engine, volume: str, items: Iterable[tuple]) -> dict[str, str]:
    """Give an identity to new files: ``items`` are (relative path, kind[, what
    the file says: attributes of ``Read``, its size]). One operation; returns
    the new element of each path."""
    items = [(item[0], item[1], item[2] if len(item) > 2 else {}) for item in items]
    if not items:
        return {}
    already = _registered(engine, volume, [path for path, _, _ in items])
    if already:
        raise EngineError(f"already registered: {already[:3]}")
    created = {}
    with engine.operation(f"Import : {_volume_name(engine, volume)}", SYSTEM, "system"):
        for path, kind, said in items:
            if kind not in TYPE_FOR_KIND:
                raise EngineError(f"unknown kind {kind!r}")
            element = engine.create(TYPE_FOR_KIND[kind])
            file = engine.create("File", {**said, "path": path})
            engine.link(REPRESENTS, file, element)
            engine.link(STORED_ON, file, volume)
            created[path] = element
    return created


def forget(engine: Engine, volume: str, paths: Iterable[str]) -> list[str]:
    """Files no longer on the volume. The file goes; its element goes with it
    only if nothing else holds it (no attribute, no other link): an element
    the user worked on is kept, without a file. Returns the kept elements."""
    known = known_files(engine, volume)
    paths = [p for p in paths if p in known]
    if not paths:
        return []
    kept = []
    with engine.operation(f"Fichiers disparus : {_volume_name(engine, volume)}", SYSTEM, "system"):
        for path in paths:
            file, element = known[path].file, known[path].element
            for link in engine.links(REPRESENTS, source=file) + engine.links(STORED_ON, source=file):
                engine.unlink(link.id)
            engine.delete(file)
            n = engine.key(element)
            linked = engine.db.execute("SELECT 1 FROM link WHERE source = ? OR target = ? LIMIT 1",
                                       (n, n)).fetchone()
            if engine.get(element).attributes or linked:
                kept.append(element)
            else:
                engine.delete(element)
    return kept
