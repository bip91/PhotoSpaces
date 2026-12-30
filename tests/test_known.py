"""What the files say, kept in the universe (decided 2026-12-28): a second
opening reads nothing again, and a disk away, its cache emptied, still shows
its photos with their dates; only forgetting the medium forgets them."""

import os
import shutil
from datetime import datetime

import pytest

import photospaces.core.exif as exif
from photospaces.core import AllSource, Index, Library, View
from photospaces.core.photolibrary import open_universe

from conftest import make_photo, snapshot_tree


@pytest.fixture
def opened(tmp_path):
    """A library on a universe kept on disk, its cache apart: each call is a new start."""
    engines = []

    def open_(folder=None, *, cache="cache", **kwargs):
        engine = open_universe(tmp_path / "data", tmp_path / cache)
        engines.append(engine)
        lib = Library(engine=engine)
        if folder is not None:
            lib.open_folder(folder, **kwargs)
        return lib

    yield open_
    for engine in engines:
        engine.close()


@pytest.fixture
def exif_reads(monkeypatch):
    """Count header reads (date and size: one opening of the file)."""
    calls = []
    real = exif.read_header

    def counting(path):
        calls.append(path)
        return real(path)

    monkeypatch.setattr(exif, "read_header", counting)
    return calls


def test_second_opening_reads_no_exif(photos, opened, exif_reads):
    opened(photos)
    assert len(exif_reads) == 6
    exif_reads.clear()
    second = opened(photos)
    assert exif_reads == []
    by_name = {e.name: e for e in second.elements()}
    assert len(by_name) == 7
    assert by_name["Sapin.jpg"].taken_at == datetime(2023, 12, 25, 18, 0)
    assert by_name["sans-date.jpg"].taken_at is None
    assert second.pending_dates() == []


def test_known_elements_show_before_any_scan(photos, opened):
    opened(photos)
    (photos / "Noël" / "menu.pdf").unlink()
    lib = opened()
    root = lib.add_folder(photos)
    assert len(lib) == 7  # Straight from the universe, disk not read yet.
    result = lib.refresh(root)
    assert (result.added, result.changed, result.removed) == (0, 0, 1)
    assert len(lib) == 6


def test_refresh_picks_up_changes(photos, opened, exif_reads):
    opened(photos)
    root = photos.resolve()
    make_photo(photos / "Noël" / "nouvelle.jpg", datetime(2025, 1, 1))
    modified = root / "Noël" / "Sapin.jpg"
    make_photo(modified, datetime(2022, 6, 1), color="white")
    st = modified.stat()
    os.utime(modified, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
    (photos / "Noël" / "clip.mp4").unlink()
    exif_reads.clear()
    lib = opened()
    lib.add_folder(photos)
    result = lib.refresh(root, read_dates=True)
    assert (result.added, result.changed, result.removed) == (1, 1, 1)
    assert sorted(p.name for p in exif_reads) == ["Sapin.jpg", "nouvelle.jpg"]
    assert lib.get(modified).taken_at == datetime(2022, 6, 1)
    lib.register_identities(root)
    assert opened(photos).get(modified).taken_at == datetime(2022, 6, 1)  # Kept as read now.


def test_pending_dates_survive_restart(photos, opened):
    lib = opened(photos, read_dates=False)
    pending = lib.pending_dates()
    assert len(pending) == 6
    done = pending[0]
    lib.apply_dates([(done, exif.read_capture_date(done))])
    again = opened()
    again.add_folder(photos)
    assert again.pending_dates() == pending[1:]
    again.refresh(photos, read_dates=True)
    assert again.pending_dates() == []


def test_trash_and_restore_keep_what_is_known_in_line(photos, opened):
    lib = opened(photos)
    target = photos.resolve() / "Noël" / "Sapin.jpg"
    result = lib.trash([target])
    reopened = opened()
    reopened.add_folder(photos)
    assert reopened.get(target) is None  # The trash's, not the folder's.
    lib.restore(result.entries)
    reopened = opened()
    reopened.add_folder(photos)
    assert reopened.get(target).taken_at == datetime(2023, 12, 25, 18, 0)


def test_closing_a_folder_keeps_what_was_read(photos, opened, exif_reads):
    lib = opened(photos)
    lib.close_folder(photos)
    exif_reads.clear()
    lib.open_folder(photos)
    assert exif_reads == [] and len(lib) == 7


def test_a_disk_away_its_cache_emptied_still_shows_its_photos(tmp_path, photos, opened):
    """The person's case: nothing forgotten without « forget this medium »."""
    lib = opened(photos)
    sapin = photos.resolve() / "Noël" / "Sapin.jpg"
    lib.set_stars([sapin], 3)
    before = {e.path: (e.id, e.taken_at, e.width, e.size) for e in lib.elements()}
    away = tmp_path / "ailleurs"
    photos.rename(away)  # The disk unplugged…
    shutil.rmtree(tmp_path / "cache")  # …and the cache emptied.
    again = opened()
    root = again.add_folder(photos)
    assert root in again.unplugged
    assert {e.path: (e.id, e.taken_at, e.width, e.size) for e in again.elements()} == before
    assert again.stars(sapin) == 3 and again.pending_dates() == []
    away.rename(photos)
    back = opened(photos)
    assert {e.path: (e.id, e.taken_at, e.width, e.size) for e in back.elements()} == before


def test_what_the_index_held_is_taken_up_once(tmp_path, photos, opened):
    """Before 2026-12-28 the index (a cache) held what was read: a universe of
    then, its disk away, shows its photos dated as the index knew them."""
    lib = opened(photos)
    root = photos.resolve()
    files = {e.path: lib.file_of(e.path) for e in lib.elements()}
    with lib.engine.operation("then", "test", "system"):  # As the universe was then.
        for file in files.values():
            obj = lib.engine.get(file)
            lib.engine.update(file, {k: None for k in obj.attributes if k not in ("path", "size")},
                              expected_rev=obj.rev)
    index = Index(tmp_path / "old-index.sqlite")
    index._db.executemany("INSERT INTO elements VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        (str(e.path), str(root), e.size, e.mtime, e.added, e.taken_at.isoformat() if e.taken_at else None,
         1, e.width, e.height, e.camera, e.derived_from) for e in lib.elements()])
    index._db.commit()
    photos.rename(tmp_path / "ailleurs")
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    again = Library(index=index, engine=engine)
    again.add_folder(photos)
    sapin = again.get(root / "Noël" / "Sapin.jpg")
    assert sapin.taken_at == datetime(2023, 12, 25, 18, 0) and again.pending_dates() == []
    assert engine.meta(f"index_taken:{root}")
    engine.close()
    index.close()


def test_damaged_index_is_rebuilt(photos, tmp_path):
    path = tmp_path / "cache" / "index.sqlite"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"this is not a database" * 100)
    lib = Library(Index(path))
    lib.open_folder(photos)
    assert len(View(AllSource()).elements(lib)) == 7


def test_nothing_is_written_in_the_photo_folders(photos, opened):
    before = snapshot_tree(photos)
    lib = opened(photos, read_dates=False)
    lib.apply_dates([(p, None) for p in lib.pending_dates()])
    assert snapshot_tree(photos) == before
