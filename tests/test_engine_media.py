"""Elements, files and volumes in the engine (migration step 1)."""

import pytest

from photospaces.core.photolibrary import memory_universe, open_universe
from photospaces.engine import EngineError, forget, known_files, mount_of, register, volume_for


@pytest.fixture
def engine():
    e = memory_universe()
    yield e
    e.close()


def test_a_volume_is_found_again_by_its_mount(engine, tmp_path):
    volume = volume_for(engine, tmp_path / "Photos")
    assert volume_for(engine, tmp_path / "Photos") == volume
    assert volume_for(engine, tmp_path / "Autres") != volume
    assert engine.get(volume).attributes == {"name": "Photos"}
    assert mount_of(engine, volume) == tmp_path / "Photos"


def test_the_mount_is_local_not_an_object(engine, tmp_path):
    volume = volume_for(engine, tmp_path / "Photos")
    # Nowhere in the volume's attributes: another device mounts it elsewhere.
    assert str(tmp_path) not in str(engine.get(volume).attributes)


def test_register_gives_each_file_an_element(engine, tmp_path):
    volume = volume_for(engine, tmp_path / "Photos")
    created = register(engine, volume, [("2024/a.jpg", "photo"), ("clip.mp4", "video"),
                                        ("menu.pdf", "other")])
    assert [engine.get(created[p]).type for p in ("2024/a.jpg", "clip.mp4", "menu.pdf")] == \
        ["Photo", "Video", "Document"]
    known = known_files(engine, volume)
    assert {p: k.element for p, k in known.items()} == created
    file = known["2024/a.jpg"].file
    assert engine.get(file).attributes == {"path": "2024/a.jpg"}
    assert [link.target for link in engine.links("stored_on", source=file)] == [volume]
    kinds = engine.db.execute("SELECT author_kind, name FROM operation ORDER BY id DESC LIMIT 1").fetchone()
    assert kinds == ("system", "Import : Photos")


def test_a_file_is_registered_once(engine, tmp_path):
    volume = volume_for(engine, tmp_path / "Photos")
    register(engine, volume, [("a.jpg", "photo")])
    with pytest.raises(EngineError):
        register(engine, volume, [("b.jpg", "photo"), ("a.jpg", "photo")])
    other = volume_for(engine, tmp_path / "Autre")
    assert set(register(engine, other, [("a.jpg", "photo")])) == {"a.jpg"}  # The same path, another disk.


def test_forget_drops_a_bare_element_with_its_file(engine, tmp_path):
    volume = volume_for(engine, tmp_path / "Photos")
    element = register(engine, volume, [("a.jpg", "photo")])["a.jpg"]
    assert forget(engine, volume, ["a.jpg"]) == []
    assert engine.get(element) is None and known_files(engine, volume) == {}


def test_forget_keeps_an_element_the_user_worked_on(engine, tmp_path):
    volume = volume_for(engine, tmp_path / "Photos")
    created = register(engine, volume, [("a.jpg", "photo"), ("b.jpg", "photo")])
    with engine.operation("Note", "bruno"):
        engine.update(created["a.jpg"], {"rating": 5}, expected_rev=1)
        album = engine.create("Album", {"name": "Bretagne"})
        engine.link("contains", album, created["b.jpg"])
    kept = forget(engine, volume, ["a.jpg", "b.jpg"])
    assert set(kept) == {created["a.jpg"], created["b.jpg"]}
    assert engine.get(created["a.jpg"]).attributes == {"rating": 5}
    assert known_files(engine, volume) == {}  # Their files are gone.


def test_import_is_undone_like_any_operation(engine, tmp_path):
    volume = volume_for(engine, tmp_path / "Photos")
    register(engine, volume, [("a.jpg", "photo")])
    last = engine.last_operation()
    engine.undo(last, "bruno")
    assert known_files(engine, volume) == {}


def test_identities_survive_reopening(tmp_path):
    data, cache = tmp_path / "data", tmp_path / "cache"
    e = open_universe(data, cache)
    volume = volume_for(e, tmp_path / "Photos")
    element = register(e, volume, [("a.jpg", "photo")])["a.jpg"]
    e.close()
    again = open_universe(data, cache)
    try:
        assert volume_for(again, tmp_path / "Photos") == volume
        assert known_files(again, volume)["a.jpg"].element == element
    finally:
        again.close()
