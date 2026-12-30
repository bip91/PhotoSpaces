"""Migration step 5: the trash as external effects of the engine's operations."""

import pytest

from photospaces.core import Library, Recipe, Resize, Trash, TrashError
from photospaces.core.library import IN_TRASH
from photospaces.core.scan import TRASH_DIR_NAME
from photospaces.core.photolibrary import open_universe
from photospaces.engine import EffectError, IrreversibleError, known_files

from conftest import make_photo, snapshot_tree


@pytest.fixture
def universe(tmp_path):
    def open_():
        return open_universe(tmp_path / "data", tmp_path / "cache")
    return open_


@pytest.fixture
def lib(photos):
    library = Library()
    library.open_folder(photos)
    return library


def sapin(photos):
    return photos.resolve() / "Noël" / "Sapin.jpg"


def outside_trash(photos):
    return {k: v for k, v in snapshot_tree(photos).items() if not k.startswith(TRASH_DIR_NAME)}


def test_trash_is_an_operation_with_an_effect(lib, photos):
    element = lib.get(sapin(photos)).id
    lib.set_favorite([sapin(photos)], True)
    album = lib.collections.create_album("A", [element]).id
    result = lib.trash([sapin(photos)])
    assert not sapin(photos).exists() and result.entries[0].stored.exists()
    assert lib.engine.effects(result.operation) == [("trash_move", "apply", "done", None)]
    (link,) = lib.engine.links(IN_TRASH, source=element)
    assert lib.at(link.attributes["volume"], link.attributes["path"]) == sapin(photos)
    # The file record says where the file is now; the element keeps its work.
    assert lib.files_known(photos.resolve())[f"{TRASH_DIR_NAME}/{link.attributes['stored']}"].element == element
    assert lib.engine.get(element).attributes == {"rating": 3}
    assert lib.collections.get(album).members == (element,)
    (entry, shown), = lib.trashed()
    assert shown.id == element and shown.name == "Sapin.jpg" and lib.trash_count() == 1


def test_restore_puts_everything_back(lib, photos):
    element = lib.get(sapin(photos)).id
    entries = lib.trash([sapin(photos)]).entries
    restored = lib.restore_entries(entries)
    assert restored.paths == [sapin(photos)] and sapin(photos).exists()
    assert lib.get(sapin(photos)).id == element
    assert lib.engine.links(IN_TRASH) == [] and lib.trash_count() == 0
    assert "Noël/Sapin.jpg" in lib.files_known(photos.resolve())


def test_undo_and_redo_move_the_file(lib, photos):
    before = outside_trash(photos)
    element = lib.get(sapin(photos)).id
    op = lib.trash([sapin(photos)]).operation
    undo = lib.undo_operation(op, "Annuler")
    assert sapin(photos).exists() and lib.get(sapin(photos)).id == element
    assert outside_trash(photos) == before
    redo = lib.undo_operation(undo, "Refaire")
    assert not sapin(photos).exists() and lib.get(sapin(photos)) is None
    assert lib.trash_count() == 1
    # The redone move reproduced the first one: universe and disk agree.
    (entry, shown), = lib.trashed()
    assert shown.id == element and entry.stored.exists()
    lib.undo_operation(redo, "Annuler")
    assert lib.get(sapin(photos)).id == element


def test_emptying_after_undo_and_redo(lib, photos):
    op = lib.trash([sapin(photos)]).operation
    lib.undo_operation(lib.undo_operation(op, "Annuler"), "Refaire")
    assert lib.empty_trash() == 1 and lib.trash_count() == 0


def test_a_new_file_where_a_trashed_one_was_is_another_photo(lib, photos):
    element = lib.get(sapin(photos)).id
    lib.trash([sapin(photos)])
    make_photo(sapin(photos), color="blue")
    lib.refresh(photos.resolve())
    lib.register_identities(photos.resolve())
    assert lib.get(sapin(photos)).id not in (None, element)
    with pytest.raises(TrashError):  # Never over an existing file.
        lib.restore(lib.trashed()[0][0:1])
    assert lib.trash_count() == 1 and lib.engine.get(element) is not None


def test_restore_is_all_or_nothing(lib, photos):
    other = photos.resolve() / "2024 Bretagne" / "IMG_0001.jpg"
    entries = lib.trash([sapin(photos), other]).entries
    make_photo(other, color="blue")  # Something took the place of one of them.
    with pytest.raises(TrashError):
        lib.restore(entries)
    assert not sapin(photos).exists() and lib.trash_count() == 2


def test_emptying_destroys_and_cannot_be_undone(lib, photos):
    element = lib.get(sapin(photos)).id
    album = lib.collections.create_album("A", [element]).id
    lib.edits.put({sapin(photos): Recipe((Resize(16),))})
    lib.trash([sapin(photos)])
    assert lib.empty_trash() == 1
    op = lib.engine.last_operation()
    assert lib.engine.get(element) is None and lib.collections.get(album).members == ()
    assert lib.trash_count() == 0 and not (photos.resolve() / TRASH_DIR_NAME).exists()
    with pytest.raises(IrreversibleError):
        lib.engine.undo(op, lib.author)
    # The journal keeps the destroyed element's last state, for history.
    (before,) = lib.engine.db.execute(
        "SELECT before FROM event WHERE op = ? AND kind = 'delete' AND before LIKE ?",
        (op, f'%{element}%')).fetchone()
    assert '"rating"' not in before and '"recipe"' in before


def test_a_closed_folder_cannot_be_undone_into(lib, photos):
    op = lib.trash([sapin(photos)]).operation
    lib.close_folder(photos.resolve())
    with pytest.raises(EffectError):
        lib.engine.undo(op, lib.author)
    assert not sapin(photos).exists()  # Nothing changed.


def test_files_already_in_the_trash_are_taken_up(photos):
    """Trashed by the POC before step 5: a manifest, no link."""
    other = photos.resolve() / "2024 Bretagne" / "IMG_0001.jpg"
    Trash(photos.resolve()).put(other)
    lib = Library()
    lib.open_folder(photos)
    (entry, shown), = lib.trashed()
    assert shown.name == "IMG_0001.jpg" and shown.id is not None
    ops = lib.engine.db.execute("SELECT author_kind FROM operation WHERE name LIKE 'Reprise de la corbeille%'")
    assert ops.fetchall() == [("system",)]
    lib.restore([entry])
    assert other.exists() and lib.get(other).id == shown.id
    lib.close_folder(photos.resolve())
    lib.open_folder(photos)
    assert lib.trash_count() == 0


def test_an_interrupted_trash_is_put_back_at_the_next_start(photos, universe):
    engine = universe()
    lib = Library(engine=engine)
    lib.open_folder(photos)

    def dies(op):
        raise SystemExit  # The process stops between the disk and the outcome.

    engine._resume = dies
    engine._put_back = lambda *args: None
    with pytest.raises(SystemExit):
        lib.trash([sapin(photos)])
    engine.close()
    assert not sapin(photos).exists()  # Moved, and only the intention is written.

    engine = universe()
    again = Library(engine=engine)
    again.open_folder(photos)
    assert sapin(photos).exists() and again.trash_count() == 0
    assert again.get(sapin(photos)) is not None
    assert [s for (s,) in engine.db.execute("SELECT state FROM effect")] == ["abandoned"]
    engine.close()


def test_a_disagreement_is_reported_not_corrected(lib, photos):
    entries = lib.trash([sapin(photos)]).entries
    entries[0].stored.unlink()  # Someone removed it by hand.
    lib.close_folder(photos.resolve())
    lib.open_folder(photos)
    assert lib.trash_divergences == ["Photos : Noël/Sapin.jpg n'est plus dans la corbeille"]
    assert len(lib.engine.links(IN_TRASH)) == 1


def test_nothing_is_written_outside_the_trash(photos, universe):
    before = outside_trash(photos)
    engine = universe()
    lib = Library(engine=engine)
    lib.open_folder(photos)
    op = lib.trash([sapin(photos)]).operation
    lib.undo_operation(op, "Annuler")
    lib.trash([sapin(photos)])
    lib.empty_trash()
    engine.close()
    expected = {k: v for k, v in before.items() if k != "Noël/Sapin.jpg"}
    assert outside_trash(photos) == expected


# -- the sidecars go with their photo (XMP, ART, RawTherapee…), 2026-12-20 ------------------

def test_the_sidecars_go_to_the_trash_with_their_photo_and_back(lib, photos):
    """In the trash with it, back with it, undone with it; no sidecar left alone
    (it would show as a file of its own); the bytes kept."""
    noel = photos.resolve() / "Noël"
    xmp, arp = noel / "Sapin.jpg.xmp", noel / "Sapin.jpg.arp"
    xmp.write_bytes(b"<x:xmpmeta/>")
    arp.write_bytes(b"[ART]")
    before = outside_trash(photos)
    result = lib.trash([sapin(photos)])
    assert not xmp.exists() and not arp.exists()
    (entry,) = lib.trash_of(photos.resolve()).entries()  # The manifest keeps them (a physical matter).
    assert sorted(o.name for o, _ in entry.companions) == ["Sapin.jpg.arp", "Sapin.jpg.xmp"]
    assert all(s.exists() for _, s in entry.companions)
    lib.restore_entries(result.entries)
    assert outside_trash(photos) == before
    op = lib.trash([sapin(photos)]).operation
    lib.undo_operation(op, "Annuler")
    assert outside_trash(photos) == before


def test_emptying_destroys_the_sidecars_with_their_photo(lib, photos):
    noel = photos.resolve() / "Noël"
    (noel / "Sapin.jpg.xmp").write_bytes(b"<x:xmpmeta/>")
    lib.trash([sapin(photos)])
    lib.empty_trash()
    assert sorted(p.name for p in noel.iterdir()) == [".picasa.ini", "clip.mp4", "menu.pdf", "sans-date.jpg"]
    assert not (photos.resolve() / TRASH_DIR_NAME).exists()


def test_a_sidecar_shared_with_another_photo_stays(tmp_path):
    """Lightroom's « IMG_1.xmp » serves the JPEG and the RAW: the JPEG to the
    trash, the sidecar stays with the RAW."""
    root = tmp_path / "p"
    make_photo(root / "IMG_1.jpg")
    (root / "IMG_1.cr2").write_bytes(b"raw")
    (root / "IMG_1.xmp").write_bytes(b"<x:xmpmeta/>")
    trash = Trash(root)
    entry = trash.put(root / "IMG_1.jpg")
    assert entry.companions == () and (root / "IMG_1.xmp").exists()
    (root / "IMG_1.cr2").unlink()
    make_photo(root / "IMG_2.jpg")
    (root / "IMG_2.xmp").write_bytes(b"<x:xmpmeta/>")
    entry = trash.put(root / "IMG_2.jpg")
    assert [o.name for o, _ in entry.companions] == ["IMG_2.xmp"]
    assert entry.companions[0][1].name == f"{entry.id}.1.xmp"


def test_restoring_never_overwrites_a_sidecar_made_since(tmp_path):
    root = tmp_path / "p"
    make_photo(root / "A.jpg")
    (root / "A.jpg.xmp").write_bytes(b"old")
    trash = Trash(root)
    entry = trash.put(root / "A.jpg")
    (root / "A.jpg.xmp").write_bytes(b"new")  # Another program made one meanwhile.
    with pytest.raises(TrashError):
        trash.restore(entry.id)
    assert (root / "A.jpg.xmp").read_bytes() == b"new" and not (root / "A.jpg").exists()
    assert entry.stored.exists() and entry.companions[0][1].read_bytes() == b"old"
