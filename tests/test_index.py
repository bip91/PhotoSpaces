"""SQLite index: a disposable cache that makes the second opening fast."""

import os
from datetime import datetime

import pytest

import photospaces.core.exif as exif
from photospaces.core import Index, Library, View, AllSource

from conftest import make_photo, snapshot_tree


@pytest.fixture
def index_path(tmp_path):
    return tmp_path / "cache" / "index.sqlite"


@pytest.fixture
def exif_reads(monkeypatch):
    """Count EXIF reads."""
    calls = []
    real = exif.read_capture_date

    def counting(path):
        calls.append(path)
        return real(path)

    monkeypatch.setattr(exif, "read_capture_date", counting)
    return calls


def open_library(index_path, photos, **kwargs):
    lib = Library(Index(index_path))
    lib.open_folder(photos, **kwargs)
    return lib


def test_second_opening_reads_no_exif(photos, index_path, exif_reads):
    first = open_library(index_path, photos)
    assert len(exif_reads) == 5
    first.index.close()

    exif_reads.clear()
    second = open_library(index_path, photos)
    assert exif_reads == []
    by_name = {e.name: e for e in second.elements()}
    assert len(by_name) == 7
    assert by_name["Sapin.jpg"].taken_at == datetime(2023, 12, 25, 18, 0)
    assert by_name["sans-date.jpg"].taken_at is None
    assert second.pending_dates() == []


def test_cached_elements_show_before_any_scan(photos, index_path):
    open_library(index_path, photos).index.close()
    (photos / "Noël" / "menu.pdf").unlink()

    lib = Library(Index(index_path))
    root = lib.add_folder(photos)
    assert len(lib) == 7  # Straight from the index, disk not read yet.
    result = lib.refresh(root)
    assert (result.added, result.changed, result.removed) == (0, 0, 1)
    assert len(lib) == 6


def test_refresh_picks_up_changes(photos, index_path, exif_reads):
    open_library(index_path, photos).index.close()
    root = photos.resolve()
    make_photo(photos / "Noël" / "nouvelle.jpg", datetime(2025, 1, 1))
    modified = root / "Noël" / "Sapin.jpg"
    make_photo(modified, datetime(2022, 6, 1), color="white")
    st = modified.stat()
    os.utime(modified, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
    (photos / "Noël" / "clip.mp4").unlink()

    exif_reads.clear()
    lib = Library(Index(index_path))
    lib.add_folder(photos)
    result = lib.refresh(root, read_dates=True)
    assert (result.added, result.changed, result.removed) == (1, 1, 1)
    assert sorted(p.name for p in exif_reads) == ["Sapin.jpg", "nouvelle.jpg"]
    assert lib.get(modified).taken_at == datetime(2022, 6, 1)


def test_pending_dates_survive_restart(photos, index_path):
    lib = open_library(index_path, photos, read_dates=False)
    pending = lib.pending_dates()
    assert len(pending) == 5
    done = pending[0]
    lib.apply_dates([(done, exif.read_capture_date(done))])
    lib.index.close()

    again = Library(Index(index_path))
    again.add_folder(photos)
    assert again.pending_dates() == pending[1:]
    again.refresh(photos, read_dates=True)
    assert again.pending_dates() == []


def test_trash_and_restore_keep_the_index_in_line(photos, index_path):
    lib = open_library(index_path, photos)
    target = photos.resolve() / "Noël" / "Sapin.jpg"
    result = lib.trash([target])
    reopened = Library(Index(index_path))
    reopened.add_folder(photos)
    assert reopened.get(target) is None

    lib.restore(result.entries)
    reopened = Library(Index(index_path))
    reopened.add_folder(photos)
    assert reopened.get(target).taken_at == datetime(2023, 12, 25, 18, 0)


def test_closing_a_folder_keeps_its_cache(photos, index_path, exif_reads):
    lib = open_library(index_path, photos)
    lib.close_folder(photos)
    exif_reads.clear()
    lib.open_folder(photos)
    assert exif_reads == [] and len(lib) == 7


def test_damaged_index_is_rebuilt(photos, index_path):
    index_path.parent.mkdir(parents=True)
    index_path.write_bytes(b"this is not a database" * 100)
    lib = open_library(index_path, photos)
    assert len(View(AllSource()).elements(lib)) == 7


def test_old_schema_is_dropped(index_path):
    import sqlite3

    index_path.parent.mkdir(parents=True)
    db = sqlite3.connect(index_path)
    db.execute("CREATE TABLE elements (x)")
    db.execute("PRAGMA user_version=0")
    db.commit()
    db.close()
    Index(index_path).load(index_path.parent)  # No error: recreated.


def test_index_lives_outside_photo_folders(photos, index_path):
    before = snapshot_tree(photos)
    lib = open_library(index_path, photos)
    lib.apply_dates([(p, None) for p in lib.pending_dates()])
    assert snapshot_tree(photos) == before
    assert index_path.exists()


def test_favorites_persist_and_survive_trash(photos, index_path):
    lib = open_library(index_path, photos)
    sapin = photos.resolve() / "Noël" / "Sapin.jpg"
    lib.set_favorite([sapin], True)
    result = lib.trash([sapin])
    lib.restore(result.entries)
    assert lib.is_favorite(sapin)
    lib.index.close()

    again = Library(Index(index_path))
    again.add_folder(photos)
    assert again.is_favorite(sapin)
    again.set_favorite([sapin], False)
    again.close_folder(photos)
    again.add_folder(photos)
    assert not again.is_favorite(sapin)
