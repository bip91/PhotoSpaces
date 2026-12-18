"""Elements, the files that represent them, and the volumes the files are on.

The logical and the physical are kept apart (docs/05):

- an element (``Photo``, ``Video``, ``Document``) is what the user sees and
  annotates; its identity is in the universe;
- a ``File`` represents an element (link ``represents``) and is on a
  ``Volume`` (link ``stored_on``), at a path *relative* to the volume's root;
- where a volume is mounted is local to this device: the ``local_mount``
  table, outside the objects, never part of the universe's content.

For the POC every opened folder is a volume; detecting real volumes (file
system identifiers, removable disks) comes with lot 1.

Registering files is done by the application, on behalf of the user who
opened the folder: operations of kind ``system``.
"""

from __future__ import annotations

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


def volume_for(engine: Engine, mount: Path) -> str:
    """The volume mounted at ``mount`` on this device, created the first time.
    The space holds it: its folders are in the space's « Dossiers »."""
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


def register(engine: Engine, volume: str, items: Iterable[tuple[str, str]]) -> dict[str, str]:
    """Give an identity to new files: ``items`` are (relative path, kind).
    One operation; returns the new element of each path."""
    items = list(items)
    if not items:
        return {}
    known = known_files(engine, volume)
    already = [path for path, _ in items if path in known]
    if already:
        raise EngineError(f"already registered: {already[:3]}")
    created = {}
    with engine.operation(f"Import : {_volume_name(engine, volume)}", SYSTEM, "system"):
        for path, kind in items:
            if kind not in TYPE_FOR_KIND:
                raise EngineError(f"unknown kind {kind!r}")
            element = engine.create(TYPE_FOR_KIND[kind])
            file = engine.create("File", {"path": path})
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
