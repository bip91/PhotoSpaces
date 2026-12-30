"""What can be done, read and asked for without a screen (core/catalogue)."""

import json

import pytest

from photospaces.core import Library
from photospaces.core.catalogue import Catalogue


@pytest.fixture
def library(photos):
    library = Library()
    library.add_folder(photos)
    library.refresh(photos)
    library.ensure_identities(e.path for e in library.elements())
    return library


def test_the_catalogue_says_every_gesture_and_what_it_takes(library):
    found = {g["key"]: g for g in (gesture.described() for gesture in Catalogue(library))}
    assert {"Rateable.rate", "Member.add", "Member.add_to_new", "Member.take_out", "Locatable.locate",
            "Locatable.locate_new", "Datable.put_in", "Depictive.identify", "Picturing.show", "Editable.turn",
            "Editable.restore"} <= set(found)
    assert "Locatable.locate_found" not in found and "Editable.correct" not in found  # Not to be said in words.
    assert not any("rash" in key for key in found)  # Nothing here moves or destroys a file.
    assert all(g["label"] and g["takes"] is not None for g in found.values())
    json.dumps(found)  # Plain values.
    assert found["Member.add"]["takes"] == [{"name": "album", "label": "un album"}]


def test_a_gesture_asked_for_by_name_is_one_operation_undone(library):
    catalogue, element = Catalogue(library), library.elements()[0]
    done = catalogue.do("Rateable.rate", [element.id], stars="2")  # As a text would say it.
    assert library.stars(element.path) == 2
    library.undo_operation(done.operation, "Annuler")
    assert library.stars(element.path) == 0
    album = catalogue.do("Member.add_to_new", [element.id], name=" Été ").id
    assert library.collections.get(album).name == "Été"
    other = library.elements()[1].id
    catalogue.do("Member.add", [other], album=album)
    assert set(library.collections.get(album).members) == {element.id, other}


@pytest.mark.parametrize("key, given", [
    ("Trashable.empty", {}), ("Rateable.rate", {}), ("Rateable.rate", {"stars": "beaucoup"}),
    ("Rateable.rate", {"stars": 7}), ("Member.add", {"album": "nulle part"}), ("Member.add_to_new", {"name": " "}),
    ("Locatable.locate", {"place": "Cancale"}), ("Editable.turn", {"step": 1, "angle": 3}),
])
def test_what_is_not_right_does_nothing_and_says_why(library, key, given):
    before = library.engine.last_operation()
    with pytest.raises(ValueError) as refused:
        Catalogue(library).do(key, [library.elements()[0].id], **given)
    assert str(refused.value) and library.engine.last_operation() == before
