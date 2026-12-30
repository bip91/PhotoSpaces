"""Step 0 of the migration: the universe and its space, the schema version,
backups and restore. The user's work never lives in the cache, and nothing
is written outside the data and cache folders."""

import sqlite3
from datetime import datetime, timedelta

import pytest

from photospaces.core.photolibrary import open_universe
from photospaces.engine import (
    CACHE_FILE, SCHEMA_VERSION, UNIVERSE_FILE, BackupError, BackupPolicy, EngineError, NewerUniverseError,
    backup_now, backups, maybe_backup, restore,
)


@pytest.fixture
def dirs(tmp_path):
    return tmp_path / "data", tmp_path / "cache"


@pytest.fixture
def engine(dirs):
    e = open_universe(*dirs)
    yield e
    e.close()


def snapshot(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*"))


# -- the universe and its space ---------------------------------------------------


def test_first_opening_creates_the_universe_and_its_space(engine):
    universe, space = engine.get(engine.universe), engine.get(engine.space)
    assert universe.type == "Universe" and universe.attributes["name"]
    assert space.type == "PhotoLibrary" and space.attributes["name"] == "Photothèque"
    assert [link.target for link in engine.links("holds", source=engine.universe)] == [engine.space]
    history = engine.history(engine.universe)
    assert history[0][:2] == ("Création de l'univers", "PhotoSpaces")
    kind = engine.db.execute("SELECT author_kind FROM operation WHERE id = 1").fetchone()[0]
    assert kind == "system"


def test_reopening_finds_the_same_universe(dirs, engine):
    universe, space = engine.universe, engine.space
    engine.close()
    again = open_universe(*dirs)
    try:
        assert (again.universe, again.space) == (universe, space)
        assert len(again.find("Universe")) == 1 and len(again.find("Space")) == 1
    finally:
        again.close()


def test_the_universe_and_its_space_stay(engine):
    with engine.operation("Essai", "test"):
        with pytest.raises(EngineError):
            engine.delete(engine.space)
    with pytest.raises(EngineError):
        engine.undo(1, "test")  # Undoing the creation would delete them.
    assert engine.get(engine.space) is not None


def test_search_happens_in_the_space(engine):
    with engine.operation("Ajout", "test"):
        photo = engine.create("Photo", {"taken_at": "2024-07-14"})
    assert engine.find("Photo", space=engine.space) == [photo]
    with pytest.raises(EngineError):
        engine.find("Photo", space=engine.universe)


def test_author_kind_is_checked(engine):
    with pytest.raises(EngineError):
        with engine.operation("Essai", "test", author_kind="robot"):
            pass


def test_schema_version_and_newer_universe(dirs, engine):
    assert engine.db.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()[0] \
        == str(SCHEMA_VERSION)
    engine.db.execute("UPDATE meta SET value = ? WHERE key = 'schema_version'", (str(SCHEMA_VERSION + 1),))
    engine.close()
    with pytest.raises(NewerUniverseError):
        open_universe(*dirs)


def test_user_work_is_in_the_data_folder_only(dirs, engine):
    data, cache = dirs
    with engine.operation("Ajout", "test"):
        engine.create("Photo", {"taken_at": "2024-07-14", "rating": 5})
    engine.close()
    assert UNIVERSE_FILE in snapshot(data)
    tables = {r[0] for r in sqlite3.connect(cache / CACHE_FILE).execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tables and all(t.startswith("p_") for t in tables)
    (cache / CACHE_FILE).unlink()  # The cache can go: everything is still there.
    again = open_universe(*dirs)
    try:
        again.rebuild_projections()
        assert len(again.find("Photo", where=[("Rateable.rating", "=", 5)])) == 1
    finally:
        again.close()


# -- backups -------------------------------------------------------------------------


def test_a_backup_is_a_sound_copy(engine, tmp_path):
    with engine.operation("Ajout", "test"):
        photo = engine.create("Photo", {"rating": 4})
    path = backup_now(engine, tmp_path / "backups")
    assert [p.name for p in path.parent.iterdir()] == [path.name]  # One self-contained file.
    copy = sqlite3.connect(path)
    assert copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert copy.execute("SELECT count(*) FROM object WHERE id = ?", (bytes.fromhex(photo),)).fetchone()[0] == 1


def test_policy_backs_up_when_due_and_changed(engine, tmp_path):
    policy = BackupPolicy(tmp_path / "backups", keep=3, every=timedelta(hours=24))
    day = datetime(2026, 12, 18, 9, 0)
    assert maybe_backup(engine, policy, day) is not None  # None yet.
    assert maybe_backup(engine, policy, day + timedelta(hours=1)) is None  # Too soon.
    assert maybe_backup(engine, policy, day + timedelta(days=2)) is None  # Nothing changed.
    with engine.operation("Ajout", "test"):
        engine.create("Photo")
    assert maybe_backup(engine, policy, day + timedelta(days=2)) is not None
    for i in range(3, 7):
        with engine.operation("Ajout", "test"):
            engine.create("Photo")
        maybe_backup(engine, policy, day + timedelta(days=i))
    kept = backups(policy.folder)
    assert len(kept) == 3  # The oldest ones went.
    assert kept[-1].name == "universe-20261224-090000.sqlite"


def test_restore_brings_the_work_back_and_keeps_the_replaced_base(dirs, engine, tmp_path):
    data, _ = dirs
    with engine.operation("Ajout", "test"):
        kept = engine.create("Photo", {"rating": 5})
    path = backup_now(engine, tmp_path / "backups")
    with engine.operation("Ajout", "test"):
        later = engine.create("Photo", {"rating": 1})
    engine.close()
    aside = restore(path, data / UNIVERSE_FILE)
    assert aside.exists()
    again = open_universe(*dirs)
    try:
        again.rebuild_projections()
        assert again.get(kept) is not None and again.get(later) is None
    finally:
        again.close()


def test_a_damaged_backup_is_refused(tmp_path, dirs):
    bad = tmp_path / "backups" / "universe-20261218-090000.sqlite"
    bad.parent.mkdir()
    bad.write_bytes(b"not a database")
    with pytest.raises((BackupError, sqlite3.DatabaseError)):
        restore(bad, dirs[0] / UNIVERSE_FILE)
    assert not (dirs[0] / UNIVERSE_FILE).exists()


def test_writes_stay_in_the_given_folders(tmp_path):
    data, cache, backups_dir = tmp_path / "data", tmp_path / "cache", tmp_path / "saves"
    elsewhere = tmp_path / "photos"
    elsewhere.mkdir()
    (elsewhere / "a.jpg").write_bytes(b"jpeg")
    e = open_universe(data, cache)
    maybe_backup(e, BackupPolicy(backups_dir))
    e.close()
    assert {p.name for p in tmp_path.iterdir()} == {"data", "cache", "saves", "photos"}
    assert snapshot(elsewhere) == ["a.jpg"]
