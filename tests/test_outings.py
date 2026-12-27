"""Cameras and outings (docs/05, « Réification », 4)."""

from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image

from photospaces.core.elements import Element, Kind
from photospaces.core.exif import read_header
from photospaces.core.library import Library
from photospaces.core.outings import GAP, among, outing_of, outings


def shot(name, when, camera="NIKON Z 5"):
    return Element(Path(f"/p/{name}.jpg"), Path("/p"), f"{name}.jpg", Kind.PHOTO, 1, 0.0, 0.0,
                   taken_at=when, camera=camera)


def test_the_header_names_the_camera(tmp_path):
    path = tmp_path / "a.jpg"
    exif = Image.Exif()
    exif[0x010F], exif[0x0110] = "Canon", "Canon EOS 80D"
    Image.new("RGB", (40, 30)).save(path, exif=exif)
    assert read_header(path).camera == "Canon EOS 80D"


def test_outings_are_cut_camera_by_camera_where_it_rested():
    t = datetime(2024, 7, 14, 14, 0)
    a = [shot(f"a{i}", t + timedelta(minutes=10 * i)) for i in range(4)]  # 14:00–14:30.
    b = [shot("b0", t + timedelta(hours=3))]  # Rested more than an hour: another outing.
    phone = [shot("c0", t + timedelta(minutes=15), "Apple iPhone 12")]  # Someone else, meanwhile.
    loose = shot("d", None)  # No capture date: in none.
    found = outings(a + b + phone + [loose])
    assert [len(o.elements) for o in found] == [4, 1, 1]
    assert [o.camera for o in found] == ["NIKON Z 5", "Apple iPhone 12", "NIKON Z 5"]
    assert found[0].start == t and found[0].end == t + timedelta(minutes=30)
    assert loose.path not in outing_of(found) and outing_of(found)[a[2].path] is found[0]
    assert GAP == timedelta(hours=1)


def test_a_camera_clock_corrected_is_a_fact_of_the_universe():
    library = Library()
    cameras = library.cameras
    assert list(cameras) == []  # Nothing said yet: only names on photos.
    change = cameras.set_offset("NIKON Z 5", -3600)  # Never set to winter time.
    assert cameras.get("NIKON Z 5").offset == -3600 and cameras.set_offset("NIKON Z 5", -3600).operation is None
    t = datetime(2024, 7, 14, 15, 0)
    assert cameras.taken_at(shot("a", t)) == t - timedelta(hours=1)
    assert cameras.taken_at(shot("b", t, "Apple iPhone 12")) == t
    # Corrected, the Nikon's photos join the phone's hour (both outings are kept apart: two cameras).
    found = outings([shot("a", t), shot("p", t - timedelta(hours=1), "Apple iPhone 12")], cameras.offsets())
    assert [o.start for o in found] == [t - timedelta(hours=1)] * 2
    library.undo_operation(change.operation, "Annuler")
    assert cameras.get("NIKON Z 5") is None


def test_a_camera_is_someone_s_maybe_not_identified():
    library = Library()
    cameras, people = library.cameras, library.people
    assert cameras.owner("NIKON D3200", people) == (False, None)  # Nothing said.
    cameras.set_owner("NIKON D3200", None, people)  # Someone's, not identified.
    assert cameras.owner("NIKON D3200", people) == (True, None)
    with library.engine.operation("Lucie", "test"):
        lucie = people.new_subject("Lucie")
    change = cameras.set_owner("NIKON D3200", lucie, people)
    said, person = cameras.owner("NIKON D3200", people)
    assert said and person.name == "Lucie"
    assert cameras.set_owner("NIKON D3200", lucie, people).operation is None
    library.undo_operation(change.operation, "Annuler")
    assert cameras.owner("NIKON D3200", people) == (True, None)


def test_some_photos_are_cut_as_all_of_them():
    """« À localiser » shows the photos not located by the outings of all of
    them: two runs bridged by a located photo stay one outing, from its first
    shown to its last; a photo the library does not know is cut by itself."""
    t = datetime(2024, 7, 14, 9, 0)
    day = [shot(f"a{i}", t + timedelta(minutes=50 * i)) for i in range(3)]  # 9:00, 9:50, 10:40.
    later = shot("b", t + timedelta(hours=6))
    whole = outings(day + [later])
    stranger = shot("s", t + timedelta(days=1))
    found = among(whole, [day[0], day[2], later, stranger, shot("x", None)])
    assert [o.elements for o in found] == [(day[0], day[2]), (later,), (stranger,)]
    assert (found[0].start, found[0].end) == (t, t + timedelta(minutes=100))
    assert found[1] is whole[1]  # Whole: taken as it is.
