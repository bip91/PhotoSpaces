"""The traits of a relation (core/related), on the places (core/located): no window here."""

import subprocess
import sys
from datetime import datetime

import pytest
from conftest import make_photo

from photospaces.core import Library
from photospaces.core.located import LOCATABLE, LOCATED
from photospaces.core.online import Candidate
from photospaces.core.photolibrary import memory_universe, photo_schema
from photospaces.engine import ObjectType


@pytest.fixture
def library(photos):
    lib = Library(engine=memory_universe(photo_schema().add(ObjectType("Letter", traits=("Named", "Locatable")))))
    lib.open_folder(photos)
    return lib


def shots(library):
    return [e.id for e in library.elements() if e.taken_at is not None]


def test_a_trait_holds_its_verbs_and_its_fields(library):
    assert [v.name for v in LOCATABLE.verbs] == ["confirm", "deny", "locate", "locate_new", "locate_found"]
    assert [v.name for v in LOCATED.verbs] == ["remove"]
    assert library.engine.schema.traits["Locatable"] is LOCATABLE  # The schema's own, not a copy.
    assert LOCATED.field("places") is not None


def test_a_set_is_located_in_one_operation_and_in_one_place(library):
    one, two, *_ = shots(library)
    cancale = LOCATABLE.locate_new(library, [one, two, one], "Cancale").id
    brest = LOCATABLE.locate_new(library, [two], "Brest")
    assert library.places.located() == {one: cancale, two: brest.id}  # Moved, not in both.
    assert LOCATABLE.locate(library, [two], brest.id).operation is None  # There already: nothing to undo.
    library.undo_operation(brest.operation, "Annuler")
    assert library.places.located() == {one: cancale, two: cancale} and library.places.find("Brest") is None


def test_only_what_carries_the_trait_is_located(library):
    photo, document = shots(library)[0], next(e.id for e in library.elements() if e.kind.value == "other")
    cancale = LOCATABLE.locate_new(library, [document, photo], "Cancale").id
    assert library.places.located() == {photo: cancale}
    assert LOCATABLE.locate_new(library, [document], "Brest").operation is None and library.places.find("Brest") is None


def test_a_letter_is_located_as_a_photo_is(library):
    """What may be related is what its type says: no photo supposed."""
    with library.engine.operation("Lettre", "test"):
        letter = library.engine.create("Letter", {"name": "Lettre de Marie"})
    cancale = LOCATABLE.locate_new(library, [letter, shots(library)[0]], "Cancale").id
    assert library.places.located()[letter] == cancale
    assert "Located" in [p.trait for p in library.engine.traits_of(letter)]  # Grafted by the link.
    LOCATED.remove(library, [letter])
    assert "Located" not in [p.trait for p in library.engine.traits_of(letter)]


def test_what_is_proposed_is_confirmed_or_denied_what_is_said_taken_back(tmp_path):
    for n in range(3):
        make_photo(tmp_path / f"{n}.jpg", datetime(2024, 7, 14, 10, 10 * n))  # One outing.
    library = Library()
    library.open_folder(tmp_path)
    one, two, three = sorted(shots(library), key=library.engine.key)
    cancale = LOCATABLE.locate_new(library, [one], "Cancale").id
    assert library.places.proposals(library)[two].subject == cancale
    LOCATABLE.confirm(library, [two])
    (link,) = library.engine.links("tagged", source=two)
    assert link.attributes == {"by": "outings:1"}
    denied = LOCATABLE.deny(library, [two, three])  # One said, one proposed: one operation.
    assert two not in library.places.located() and three not in library.places.proposals(library)
    assert library.places.proposals(library)[two].subject == cancale  # Only taken back.
    library.undo_operation(denied.operation, "Annuler")
    assert two in library.places.located() and three in library.places.proposals(library)


def test_a_place_by_hand_found_known_gives_it_its_photos(library):
    one, two, *_ = shots(library)
    found = Candidate("Cancale", "Cancale", 48.7, -1.8, (("France", "country"), ("Cancale", "town")), {"osm": "1"})
    known = LOCATABLE.locate_found(library, [one], found).id
    by_hand = LOCATABLE.locate_new(library, [two], "Le port").id
    assert library.places.rank(by_hand, found).id == known
    assert library.places.located() == {one: known, two: known} and library.places.get(by_hand) is None


def test_the_engine_knows_no_theme():
    code = "import sys, photospaces.engine; assert not any(m.startswith('photospaces.core') for m in sys.modules)"
    subprocess.run([sys.executable, "-c", code], check=True)
