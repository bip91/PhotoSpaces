"""What one sees on a photo: the traits « Picturing » and « Shows » (core/shown)."""

import pytest

from photospaces.core import Library
from photospaces.core.objects import ObjectCache, ObjectRecogniser
from photospaces.core.shown import PICTURING, SHOWS

BIRD, PASSERINE, BOAT = "bird.n.01", "passerine.n.01", "vessel.n.02"


@pytest.fixture
def library(photos):
    library = Library()
    library.open_folder(photos)
    library.things.recogniser = ObjectRecogniser(ObjectCache())
    return library


@pytest.fixture
def ids(library):
    return [e.id for e in sorted(library.elements(), key=lambda e: e.name) if e.kind.value == "photo"][:3]


def looked_at(library, ids):
    """The recogniser saw a passerine and a boat on these."""
    objects = library.things.recogniser
    classes = [(objects.thing(k).classes[0], v) for k, v in ((PASSERINE, 0.5), (BOAT, 0.45))]
    objects.cache.put([(e, classes) for e in library.elements_of(ids)])


def said(library, element):
    confirmed, refused = library.things.said()
    return confirmed.get(element, set()), refused.get(element, set())


def by(library, element):
    return [link.attributes.get("by") for link in library.engine.links("tagged", source=element)]


def test_a_photo_shows_several_things_and_the_last_word_is_the_right_one(library, ids):
    PICTURING.show(library, ids[:1], BIRD)
    PICTURING.show(library, ids[:1], BOAT)
    assert said(library, ids[0]) == ({BIRD, BOAT}, set())
    assert PICTURING.show(library, ids[:1], BIRD).operation is None  # Said already.
    PICTURING.deny(library, ids[:1], {ids[0]: BIRD})
    assert said(library, ids[0]) == ({BOAT}, {BIRD})
    PICTURING.show(library, ids[:1], BIRD)  # A bird after all.
    assert said(library, ids[0]) == ({BIRD, BOAT}, set())


def test_confirming_takes_the_likeliest_or_the_one_named_in_one_operation(library, ids):
    looked_at(library, ids)
    assert [p.subject for p in library.things.sighted(library)[ids[0]]] == [PASSERINE, BOAT]
    made = PICTURING.confirm(library, ids, {ids[1]: BOAT})
    assert [said(library, i)[0] for i in ids] == [{PASSERINE}, {BOAT}, {PASSERINE}]
    assert by(library, ids[0]) == by(library, ids[1]) == ["objects:1"]
    library.undo_operation(made.operation, "Annuler")
    assert [said(library, i)[0] for i in ids] == [set()] * 3 and library.things.of(BIRD) is None


def test_denying_one_leaves_the_other_proposed(library, ids):
    looked_at(library, ids[:1])
    PICTURING.deny(library, ids[:1], {ids[0]: PASSERINE})
    assert [p.subject for p in library.things.sighted(library)[ids[0]]] == [BIRD, BOAT]
    PICTURING.deny(library, ids[:1])  # The likeliest.
    assert said(library, ids[0]) == (set(), {PASSERINE, BIRD})


def test_taken_back_it_may_be_proposed_again(library, ids):
    looked_at(library, ids[:1])
    PICTURING.confirm(library, ids[:1])
    assert [p.subject for p in library.things.sighted(library)[ids[0]]] == [BOAT]
    SHOWS.remove(library, ids[:1], library.things.of(BIRD).id)  # With what is under it.
    assert [p.subject for p in library.things.sighted(library)[ids[0]]] == [PASSERINE, BOAT]


def test_without_a_recogniser_nothing_is_proposed_and_a_document_shows_nothing(library, ids, photos):
    library.things.recogniser = None
    assert library.things.sighted(library) == {} and PICTURING.confirm(library, ids).operation is None
    document = next(e.id for e in library.elements() if e.kind.value == "other")
    assert PICTURING.show(library, [document], BIRD).operation is None and library.things.of(BIRD) is None
