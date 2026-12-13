import json
import os

import pytest

from photospaces.core import Trash, TrashError
from photospaces.core.scan import TRASH_DIR_NAME

from conftest import make_photo, snapshot_tree


def test_round_trip_restores_identical_file(photos):
    before = snapshot_tree(photos)
    target = photos / "2024 Bretagne" / "IMG_0002.jpg"

    trash = Trash(photos)
    entry = trash.put(target)
    assert not target.exists()
    assert entry.stored.exists()
    assert entry.original == target.resolve()

    restored = Trash(photos).restore(entry.id)  # A fresh instance: manifest on disk.
    assert restored == target.resolve()
    after = {k: v for k, v in snapshot_tree(photos).items() if not k.startswith(TRASH_DIR_NAME)}
    assert after == before  # Same bytes, same mtime, same mode, same place.
    assert len(Trash(photos)) == 0


def test_manifest_records_relative_original(photos):
    entry = Trash(photos).put(photos / "Noël" / "Sapin.jpg")
    data = json.loads((photos / TRASH_DIR_NAME / "manifest.json").read_text(encoding="utf-8"))
    assert data["entries"][entry.id]["original"] == "Noël/Sapin.jpg"


def test_restore_recreates_missing_folder(tmp_path):
    root = tmp_path / "root"
    photo = make_photo(root / "a" / "b" / "p.jpg")
    trash = Trash(root)
    entry = trash.put(photo)
    os.rmdir(root / "a" / "b")
    assert trash.restore(entry.id) == photo.resolve()
    assert photo.exists()


def test_restore_never_overwrites(photos):
    target = photos / "Noël" / "Sapin.jpg"
    trash = Trash(photos)
    entry = trash.put(target)
    make_photo(target, color="white")  # Someone put another file there.
    with pytest.raises(TrashError):
        trash.restore(entry.id)
    assert entry.stored.exists()
    assert len(trash) == 1


def test_same_name_twice(photos):
    target = photos / "Noël" / "Sapin.jpg"
    trash = Trash(photos)
    first = trash.put(target)
    make_photo(target, color="white")
    second = trash.put(target)
    assert first.stored != second.stored
    assert len(trash) == 2


def test_refuses_outside_root_and_folders(photos, tmp_path):
    trash = Trash(photos)
    outside = make_photo(tmp_path / "elsewhere.jpg")
    with pytest.raises(TrashError):
        trash.put(outside)
    with pytest.raises(TrashError):
        trash.put(photos / "Noël")
    with pytest.raises(TrashError):
        trash.put(photos / "missing.jpg")
    assert outside.exists()


def test_refuses_files_already_in_trash(photos):
    trash = Trash(photos)
    entry = trash.put(photos / "Noël" / "Sapin.jpg")
    with pytest.raises(TrashError):
        trash.put(entry.stored)


def test_empty_is_the_only_destruction(photos):
    before = snapshot_tree(photos)
    trash = Trash(photos)
    entry = trash.put(photos / "Noël" / "Sapin.jpg")
    trash.put(photos / "Noël" / "menu.pdf")
    assert trash.empty() == 2
    assert not entry.stored.exists()
    assert not (photos / TRASH_DIR_NAME).exists()
    after = snapshot_tree(photos)
    assert set(before) - set(after) == {"Noël/Sapin.jpg", "Noël/menu.pdf"}
    assert all(after[k] == before[k] for k in after)


def test_unknown_entry(photos):
    with pytest.raises(TrashError):
        Trash(photos).restore("nope")


def test_read_only_folder_fails_cleanly(photos, read_only):
    read_only(photos)
    before = snapshot_tree(photos)
    with pytest.raises(TrashError):
        Trash(photos).put(photos / "Noël" / "Sapin.jpg")
    assert snapshot_tree(photos) == before
