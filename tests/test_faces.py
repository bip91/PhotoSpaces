"""Faces (core/faces.py: a computation, in a cache) and people
(core/people.py: facts of the universe, when the person names them)."""

import hashlib
import io

import pytest

np = pytest.importorskip("numpy")

from photospaces.core import Library  # noqa: E402
from photospaces.core import faces as F  # noqa: E402
from photospaces.core.faces import Face, FaceCache, groups  # noqa: E402
from photospaces.core.people import Tag, overlap  # noqa: E402


def face(vector, region=(0.1, 0.1, 0.2, 0.2)):
    v = np.asarray(vector, np.float32)
    return Face(region, 0.9, (v / np.linalg.norm(v)).astype(np.float32).tobytes())


def person(seed, n, spread=0.15):
    """``n`` faces of one person: a direction and some noise."""
    rng = np.random.default_rng(seed)
    centre = rng.normal(size=128)
    centre /= np.linalg.norm(centre)
    return [face(centre + rng.normal(size=128) * spread / np.sqrt(128)) for _ in range(n)]


def test_faces_of_one_person_are_grouped_and_others_stay_apart():
    a, b = person(1, 6), person(2, 4)
    found = groups(a + b + person(3, 1))
    assert found[:2] == [list(range(6)), list(range(6, 10))] and found[2] == [10]


def test_two_faces_of_one_photo_are_two_people():
    twins = person(4, 2, spread=0.01)
    assert groups(twins) == [[0, 1]]
    assert groups(twins, photos=["p.jpg", "p.jpg"]) == [[0], [1]]


def test_the_cache_keeps_what_was_found_until_the_file_changes(photos):
    library = Library()
    library.open_folder(photos)
    elements = sorted(library.elements(), key=lambda e: e.name)
    cache = FaceCache()
    pending = cache.pending(elements)
    assert len(pending) == len([e for e in elements if e.kind.value == "photo"])
    found = person(5, 2)
    cache.put([(pending[0], found), (pending[1], [])])
    assert cache.faces(pending[0].path) == found and cache.count() == (2, 2)
    assert pending[0] not in cache.pending(elements)
    from dataclasses import replace
    changed = replace(pending[0], mtime=pending[0].mtime + 1)
    assert cache.pending([changed]) == [changed]


def test_the_models_are_put_in_place_only_when_they_are_the_expected_files(tmp_path, monkeypatch):
    good = b"modele"
    model = F.Model("m.onnx", "https://example.invalid/m.onnx", hashlib.sha256(good).hexdigest(), len(good))
    monkeypatch.setattr(F, "MODELS", (model,))
    with pytest.raises(OSError):
        F.fetch_models(tmp_path, opener=lambda url: io.BytesIO(b"autre chose"))
    assert list(tmp_path.iterdir()) == []  # Nothing left behind.
    F.fetch_models(tmp_path, opener=lambda url: io.BytesIO(good))
    assert (tmp_path / "m.onnx").read_bytes() == good and F.missing_models(tmp_path) == []


def test_the_real_models_find_no_face_on_a_plain_photo(photos):
    folder = F.models_dir()
    if F.missing_models(folder):
        pytest.skip("models not downloaded (tools: fetch_models)")
    pytest.importorskip("cv2")
    path = sorted(photos.rglob("*.jpg"))[0]
    assert F.FaceFinder(folder).find(path) == []


def test_naming_faces_makes_a_person_and_links_the_photos(photos):
    library = Library()
    library.open_folder(photos)
    elements = sorted(library.elements(), key=lambda e: e.name)
    people = library.people
    assert list(people) == [] and people.root() is None
    region = (0.3, 0.1, 0.2, 0.25)
    made = people.name(" Mamie ", [Tag(elements[0].id, region), Tag(elements[1].id)])
    mamie = people.get(made.id)
    assert mamie.name == "Mamie" and people.root() is not None
    assert {t.element for t in people.tags(mamie.id)} == {elements[0].id, elements[1].id}
    assert people.on(elements[0].id) == [(mamie, Tag(elements[0].id, region))]
    traits = [p.trait for p in library.engine.traits_of(elements[0].id)]
    assert "Depicts" in traits  # Grafted by the link (docs/05).
    again = people.name("mamie", [Tag(elements[1].id), Tag(elements[2].id)])  # The same person.
    assert again.id == mamie.id and len(people.tags(mamie.id)) == 3
    gone = people.untag(mamie.id, [elements[2].id])
    assert len(people.tags(mamie.id)) == 2
    library.engine.undo(gone.operation, "test")
    library.engine.undo(again.operation, "test")
    library.engine.undo(made.operation, "test")
    assert list(people) == []


def test_overlap():
    assert overlap((0, 0, 1, 1), (0, 0, 1, 1)) == 1
    assert overlap((0, 0, 0.5, 0.5), (0.5, 0.5, 0.5, 0.5)) == 0


def test_faces_to_name_leave_out_those_named_and_propose_who_they_look_like(photos):
    from photospaces.core.naming import tags, to_name
    library = Library()
    library.open_folder(photos)
    elements = sorted(library.elements(), key=lambda e: e.name)[:6]
    mamie = person(7, 6, spread=0.1)
    found = [(e.path, 0, f) for e, f in zip(elements, mamie)]
    first = to_name(found, library)
    assert len(first) == 1 and len(first[0].faces) == 6 and first[0].suggestion is None
    named = library.people.name("Mamie", tags(first[0].faces[:3], library))
    left = to_name(found, library)  # Three named, three to name: they look like Mamie.
    assert [len(g.faces) for g in left] == [3]
    assert left[0].suggestion == library.people.get(named.id)
    aside = to_name(found, library, put_aside=frozenset({left[0].faces[0].key}))
    assert sum(len(g.faces) for g in aside) == 2
    assert to_name([(photos / "absent.jpg", 0, mamie[0])], library) == []  # Not in the library.


def test_faces_seen_once_come_last_together_and_unidentified_ones_never_again(photos):
    from photospaces.core.naming import tags, to_name
    library = Library()
    library.open_folder(photos)
    elements = sorted(library.elements(), key=lambda e: e.name)[:6]
    mamie = person(8, 3, spread=0.1)
    strangers = [person(20 + i, 1)[0] for i in range(3)]
    found = [(e.path, 0, f) for e, f in zip(elements, mamie)]
    found += [(e.path, 1, replace_region(f)) for e, f in zip(elements[3:], strangers)]
    first = to_name(found, library)
    assert [(len(g.faces), g.alone) for g in first] == [(3, False), (3, True)]
    left = library.people.leave_unidentified(tags(first[1].faces, library))
    assert list(library.people) == []  # Nobody named by it.
    assert [(len(g.faces), g.alone) for g in to_name(found, library)] == [(3, False)]
    assert not any(t.trait == "Depicts" for t in library.engine.traits_of(elements[3].id))
    library.engine.undo(left.operation, "test")
    assert len(to_name(found, library)) == 2


def replace_region(face):
    return Face((0.6, 0.5, 0.15, 0.2), face.score, face.signature)
