"""The traits of a relation (core/related) on the people (core/depicted): what is said is
of a photo or of a face of it."""

import pytest

from photospaces.core import Library
from photospaces.core.depicted import DEPICTIVE, DEPICTS, UNIDENTIFIED, Tag
from photospaces.core.faces import Face, FaceCache
from photospaces.core.naming import FaceIndex

HERE, THERE = (0.1, 0.1, 0.2, 0.2), (0.6, 0.1, 0.2, 0.2)


@pytest.fixture
def library(photos):
    lib = Library()
    lib.open_folder(photos)
    return lib


@pytest.fixture
def photo(library):
    return sorted((e for e in library.elements() if e.taken_at), key=lambda e: e.name)[0].id


def on(library, photo):
    return sorted((p.name, t.region) for p, t in library.people.on(photo))


def test_a_photo_holds_several_people_a_face_one(library, photo):
    paul = DEPICTIVE.identify_new(library, [Tag(photo, HERE)], "Paul").id
    DEPICTIVE.identify_new(library, [Tag(photo, THERE)], "Lucie")
    assert on(library, photo) == [("Lucie", THERE), ("Paul", HERE)]
    named = DEPICTIVE.identify_new(library, [Tag(photo, HERE)], "Marie")  # A mistake put right.
    assert on(library, photo) == [("Lucie", THERE), ("Marie", HERE)]
    library.undo_operation(named.operation, "Annuler")
    assert on(library, photo) == [("Lucie", THERE), ("Paul", HERE)]
    assert DEPICTIVE.identify(library, [Tag(photo, HERE)], paul).operation is None  # Said already.


def test_said_on_the_photo_then_placed_on_her_face(library, photo):
    lucie = DEPICTIVE.identify_new(library, [photo], "Lucie").id
    assert on(library, photo) == [("Lucie", None)]
    DEPICTIVE.identify(library, [Tag(photo, HERE)], lucie)
    assert on(library, photo) == [("Lucie", HERE)]  # The same link, placed.


def test_not_her_goes_from_the_face_and_is_kept(library, photo):
    lucie = DEPICTIVE.identify_new(library, [Tag(photo, HERE), Tag(photo, THERE)], "Lucie").id
    DEPICTIVE.not_her(library, [Tag(photo, HERE)], lucie)
    assert on(library, photo) == [("Lucie", THERE)]
    (refused,) = library.engine.links("rejected", source=photo)
    assert refused.attributes["region"] == list(HERE)
    DEPICTIVE.identify(library, [Tag(photo, HERE)], lucie)  # Her after all.
    assert library.engine.links("rejected", source=photo) == []


def test_removed_from_a_face_or_from_the_photo(library, photo):
    lucie = DEPICTIVE.identify_new(library, [Tag(photo, HERE), Tag(photo, THERE)], "Lucie").id
    DEPICTIVE.identify_new(library, [photo], "Paul")
    DEPICTS.remove(library, [Tag(photo, HERE)])
    assert sorted(n for n, _ in on(library, photo)) == ["Lucie", "Paul"]
    DEPICTS.remove(library, [photo], lucie)
    assert on(library, photo) == [("Paul", None)]


def test_a_document_shows_nobody(library, photo):
    document = next(e.id for e in library.elements() if e.kind.value == "other")
    assert DEPICTIVE.identify_new(library, [document], "Lucie").operation is None and library.people.find("Lucie") is None


def test_a_face_named_is_no_longer_left_unidentified(library, photo):
    DEPICTIVE.leave_unidentified(library, [Tag(photo, HERE), Tag(photo, THERE)])
    DEPICTIVE.identify_new(library, [Tag(photo, HERE)], "Lucie")
    (left,) = library.engine.links(UNIDENTIFIED, source=photo)
    assert left.attributes["region"] == list(THERE)


def test_the_faces_proposed_are_confirmed_or_denied_one_by_one(library):
    """The verbs of any relation, by face: each to the person its group looks like."""
    np = pytest.importorskip("numpy")
    cache, elements = FaceCache(), [e for e in library.elements() if e.taken_at][:3]
    signature = np.random.default_rng(3).normal(size=128).astype(np.float32)
    signature /= np.linalg.norm(signature)
    cache.put([(e, [Face(HERE, 0.9, signature.tobytes())]) for e in elements])
    library.faces = FaceIndex(cache, "faces:1")
    one, two, three = (Tag(e.id, HERE) for e in elements)
    DEPICTIVE.identify_new(library, [one], "Lucie")
    state = {m.element.id: m.proposal for m in library.faces.members(library)}
    assert state[two.element].name == "Lucie"
    DEPICTIVE.confirm(library, [two])
    assert on(library, two.element) == [("Lucie", HERE)]
    (link,) = library.engine.links("tagged", source=two.element)
    assert link.attributes["by"] == "faces:1"
    DEPICTIVE.deny(library, [three])
    assert next(m for m in library.faces.members(library) if m.element.id == three.element).proposal is None
