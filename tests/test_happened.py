"""The traits of a relation (core/related) on the events (core/happened): what a photo
is in several of; what is proposed that is still to make."""

from datetime import datetime

import pytest
from conftest import make_photo

from photospaces.core import Library
from photospaces.core.happened import BY_HOLIDAY, DATABLE, HAPPENED
from photospaces.core.photolibrary import memory_universe, photo_schema
from photospaces.engine import ObjectType


@pytest.fixture
def library(tmp_path):
    for n in range(3):
        make_photo(tmp_path / f"{n}.jpg", datetime(2024, 7, 14, 10, 10 * n))  # One outing, on a public holiday.
    lib = Library(engine=memory_universe(photo_schema().add(ObjectType("Letter", traits=("Named", "Datable")))))
    lib.open_folder(tmp_path)
    return lib


@pytest.fixture
def shots(library):
    return [e.id for e in sorted(library.elements(), key=lambda e: e.name)]


def test_the_date_and_the_event_are_held_by_the_same_trait(library):
    assert library.engine.schema.traits["Datable"] is DATABLE and DATABLE.field("taken_at") is not None
    assert [v.name for v in DATABLE.verbs] == ["confirm", "deny", "put_in", "put_in_new"]
    assert [v.name for v in HAPPENED.verbs] == ["remove"]


def test_in_several_events_and_out_of_one(library, shots):
    trip = DATABLE.put_in_new(library, shots, "Vacances").id
    party = DATABLE.put_in_new(library, shots[:1], "Fête").id
    assert library.events.said()[shots[0]] == {trip, party}  # Not moved, as a place would.
    removed = HAPPENED.remove(library, shots, party)  # Of this one only.
    assert library.events.said()[shots[0]] == {trip}
    library.undo_operation(removed.operation, "Annuler")
    assert library.events.said()[shots[0]] == {trip, party}
    HAPPENED.remove(library, shots[:1])  # Of all.
    assert shots[0] not in library.events.said()


def test_denying_what_is_proposed_leaves_what_is_said(library, shots):
    """A photo in an event may be proposed another: « Pas cet événement » is about that one."""
    trip = DATABLE.put_in_new(library, shots, "Vacances").id
    party = DATABLE.put_in_new(library, shots[:2], "Fête").id
    assert library.events.proposals(library)[shots[2]].subject == party
    DATABLE.deny(library, shots)
    assert all(trip in library.events.said()[s] for s in shots)
    assert library.events.rejected() == {shots[2]: {party}}


def test_a_holiday_confirmed_is_made_once_under_its_category(library, shots):
    assert library.events.proposals(library)[shots[0]].by == BY_HOLIDAY
    first = DATABLE.confirm(library, shots[:2])
    assert library.events.title(first.id) == "Fête nationale 2024"
    library.undo_operation(first.operation, "Annuler")
    assert not library.events.events()  # The event made goes with it.


def test_a_letter_is_in_an_event_as_a_photo_is(library, shots):
    with library.engine.operation("Lettre", "test"):
        letter = library.engine.create("Letter", {"name": "Lettre de Marie"})
    trip = DATABLE.put_in_new(library, [letter, shots[0]], "Vacances").id
    assert library.events.said()[letter] == {trip}
    assert "Happened" in [p.trait for p in library.engine.traits_of(letter)]
