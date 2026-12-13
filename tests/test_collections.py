import json
from datetime import date

from photospaces.core import (
    CollectionSource, CollectionStore, DateCriterion, FolderCriterion, Kind, KindCriterion,
    Library, NameCriterion, NotCriterion, Query, View,
)
from photospaces.core.collections import default_data_dir
from photospaces.core.search import ExtensionCriterion, query_from_list, query_to_list

from conftest import snapshot_tree


def names(elements):
    return sorted(e.name for e in elements)


def open_library(photos, folder=None):
    lib = Library(collections=CollectionStore(folder))
    lib.open_folder(photos)
    return lib


def test_query_round_trip(tmp_path):
    query = Query((
        NameCriterion("sapin"), DateCriterion.month(2024, 7), DateCriterion.day(date(2024, 7, 14)),
        FolderCriterion(tmp_path / "Noël"), KindCriterion(Kind.VIDEO), ExtensionCriterion(".heic"),
        NotCriterion(NameCriterion("lzn")),
    ))
    assert query_from_list(json.loads(json.dumps(query_to_list(query)))) == query


def test_album_lists_its_photos_and_survives_a_restart(photos, tmp_path):
    data = tmp_path / "data"
    lib = open_library(photos, data)
    root = photos.resolve()
    sapin, clip = root / "Noël" / "Sapin.jpg", root / "Noël" / "clip.mp4"
    album = lib.collections.create_album("Noël 2023", [sapin])
    lib.collections.add(album.id, [clip, sapin])  # Already in: not twice.
    view = View(CollectionSource(album.id, album.name))
    assert names(view.elements(lib)) == ["Sapin.jpg", "clip.mp4"]

    again = open_library(photos, data)  # Read back from the file.
    assert again.collections.get(album.id).paths == (sapin, clip)

    lib.collections.remove(album.id, [clip])  # Out of the album only.
    assert names(view.elements(lib)) == ["Sapin.jpg"]
    assert lib.get(clip) is not None


def test_album_follows_the_trash(photos):
    lib = open_library(photos)
    sapin = photos.resolve() / "Noël" / "Sapin.jpg"
    album = lib.collections.create_album("A", [sapin])
    view = View(CollectionSource(album.id))
    entries = lib.trash([sapin]).entries
    assert view.elements(lib) == []
    lib.restore(entries)
    assert names(view.elements(lib)) == ["Sapin.jpg"]


def test_rule_finds_photos_by_itself(photos):
    lib = open_library(photos)
    rule = lib.collections.create_rule("Été 2024", Query((DateCriterion.year(2024),)))
    view = View(CollectionSource(rule.id, rule.name))
    assert names(view.elements(lib)) == ["IMG_0001.jpg", "IMG_0002.jpg", "IMG_0003.jpg"]
    checked = lib.collections.create_rule("Cochées de 2024", Query((DateCriterion.year(2024),)),
                                          base="checked")
    lib.selection.set_checked(photos.resolve() / "2024 Bretagne" / "IMG_0002.jpg", True)
    assert names(View(CollectionSource(checked.id)).elements(lib)) == ["IMG_0002.jpg"]


def test_rename_delete_and_put_back(photos):
    lib = open_library(photos)
    store = lib.collections
    album = store.create_album("Brouillon")
    store.rename(album.id, "  Vacances ")
    assert store.get(album.id).name == "Vacances"
    before = store.get(album.id)
    store.delete(album.id)
    assert store.get(album.id) is None and lib.get(photos.resolve() / "Noël" / "Sapin.jpg")
    store.put(album.id, before)  # Undo.
    assert store.get(album.id) == before


def test_atomic_save_with_backup(photos, tmp_path):
    data = tmp_path / "data"
    store = CollectionStore(data)
    store.create_album("Un")
    store.create_album("Deux")
    assert (data / "collections.json.bak").exists()
    assert not list(data.glob("*.tmp"))
    (data / "collections.json").write_text("{ damaged", encoding="utf-8")
    assert [c.name for c in CollectionStore(data)] == ["Un"]  # From the backup.


def test_no_write_in_the_photo_folders(photos, tmp_path):
    before = snapshot_tree(photos)
    lib = open_library(photos, tmp_path / "data")
    root = photos.resolve()
    album = lib.collections.create_album("A", [root / "Noël" / "Sapin.jpg"])
    lib.collections.create_rule("R", Query((KindCriterion(Kind.PHOTO),)))
    lib.collections.rename(album.id, "B")
    lib.collections.delete(album.id)
    assert snapshot_tree(photos) == before


def test_data_dir_override(monkeypatch, tmp_path):
    monkeypatch.setenv("PHOTOSPACES_DATA_DIR", str(tmp_path))
    assert default_data_dir() == tmp_path


def test_collection_as_a_filter(photos):
    from photospaces.core import AllSource, CollectionCriterion, FolderSource

    lib = open_library(photos)
    root = photos.resolve()
    sapin, clip = root / "Noël" / "Sapin.jpg", root / "Noël" / "clip.mp4"
    img1 = root / "2024 Bretagne" / "IMG_0001.jpg"
    a = lib.collections.create_album("A", [sapin, clip])
    b = lib.collections.create_album("B", [img1])
    in_a, in_b = CollectionCriterion(a.id, "A"), CollectionCriterion(b.id, "B")

    def found(*criteria, source=AllSource()):
        return names(View(source, Query(criteria)).elements(lib))

    assert found(in_a) == ["Sapin.jpg", "clip.mp4"]
    assert found(in_a, in_b) == ["IMG_0001.jpg", "Sapin.jpg", "clip.mp4"]  # OR between collections.
    assert found(in_a, KindCriterion(Kind.VIDEO)) == ["clip.mp4"]  # AND with other kinds.
    assert found(in_a, source=FolderSource(root / "2024 Bretagne")) == []
    assert "Sapin.jpg" not in found(NotCriterion(in_a))
    lib.collections.add(b.id, [sapin])  # Follows the album as it changes.
    assert found(in_b) == ["IMG_0001.jpg", "Sapin.jpg"]
    assert query_from_list(query_to_list(Query((NotCriterion(in_a),)))) == Query((NotCriterion(in_a),))


def test_rule_using_a_collection_and_itself(photos):
    from photospaces.core import CollectionCriterion

    lib = open_library(photos)
    root = photos.resolve()
    album = lib.collections.create_album("A", [root / "Noël" / "Sapin.jpg", root / "Noël" / "clip.mp4"])
    rule = lib.collections.create_rule("Photos de A", Query((CollectionCriterion(album.id, "A"),
                                                              KindCriterion(Kind.PHOTO))))
    assert names(View(CollectionSource(rule.id)).elements(lib)) == ["Sapin.jpg"]
    loop = lib.collections.create_rule("Boucle", Query())
    lib.collections.put(loop.id, Collection_with_query(loop, CollectionCriterion(loop.id, "Boucle")))
    assert View(CollectionSource(loop.id)).elements(lib) == []  # No endless loop.


def Collection_with_query(collection, criterion):
    from dataclasses import replace
    return replace(collection, query=Query((criterion,)))
