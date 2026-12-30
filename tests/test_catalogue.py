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


def test_what_one_named_is_renamed_or_deleted_its_photos_untouched(library):
    catalogue, (one, two) = Catalogue(library), [e.id for e in library.elements()[:2]]
    brittany = catalogue.do("Locatable.locate_new", [one], name="Bretagne").id
    cancale = catalogue.do("Locatable.locate_new", [two], name="Cancale").id
    with library.engine.operation("Ranger", "test"):
        library.engine.move(cancale, brittany)
    catalogue.do("Named.rename", [brittany], name="La Bretagne")
    assert library.places.get(brittany).name == "La Bretagne"
    gone = catalogue.do("Removable.delete", [brittany])
    assert library.places.get(brittany) is None and one not in library.places.located()
    assert library.places.located()[two] == cancale  # What it held goes one level up.
    library.undo_operation(gone.operation, "Annuler")
    assert library.places.located()[one] == brittany
    assert [p.name for p in library.places.chain(cancale)] == ["La Bretagne", "Cancale"]


def test_what_the_application_named_stays_as_it_is(library):
    from photospaces.core.containers import held
    from photospaces.core.happened import DATABLE
    from photospaces.core.subjects import NAMED, REMOVABLE
    catalogue, engine = Catalogue(library), library.engine
    catalogue.do("Locatable.locate_new", [library.elements()[0].id], name="Cancale")
    event = DATABLE.put_in_new(library, [library.elements()[0].id], "Kermesse", "school_fair").id
    category = engine.get(event).parent
    given = [o.id for o in held(library) if o.type in ("Everything", "Trash", "Recent")] + [
        library.places.root(), engine.space, engine.universe]
    assert NAMED.carried(engine, given) == REMOVABLE.carried(engine, given) == []
    assert REMOVABLE.carried(engine, [category, event]) == [event]


def test_a_birthday_is_said_as_one_writes_it(library):
    from datetime import date
    catalogue, element = Catalogue(library), library.elements()[0]
    catalogue.do("Depictive.identify_new", [element.id], name="Lucie")
    lucie = library.people.find("Lucie").id
    with pytest.raises(ValueError, match="pas une date"):
        catalogue.do("Person.set_born", [lucie], day="hier")
    catalogue.do("Person.set_born", [lucie], day="14 juin 2015")
    assert library.events.born(lucie) == date(2015, 6, 14)


def test_a_comment_as_a_caption_keeps_its_words_alone():
    from photospaces.core.commented import brief
    assert brief("# Chez **Mamie**\n- la *cabane*, [ici](http://x.fr)\n\nLe reste") == "Chez Mamie la cabane, ici"
    assert brief("DSC_5704_ok, 2 * 3 * 4") == "DSC_5704_ok, 2 * 3 * 4"
    assert brief(" \n") == ""


def test_a_comment_is_written_found_and_taken_back(library):
    from photospaces.core.commented import COMMENTABLE
    from photospaces.core.search import NameCriterion, Query
    from photospaces.core.views import AllSource, View
    catalogue, element = Catalogue(library), library.elements()[0]
    text = "[Été] chez **Mamie**\nla cabane"  # As she wrote it, brackets and all.
    done = catalogue.do("Commentable.comment", [element.id], text=text)
    assert COMMENTABLE.said(library, [element.id]) == [text]

    def found(words):
        query = Query((NameCriterion(words, "Commentable.comment", "Commentaire"),))
        return [e.path for e in View(AllSource(), query).elements(library)]
    assert found("ete") == found("CABANE") == [element.path] and found("plage") == []
    catalogue.do("Commentable.comment", [element.id], text=" ")
    assert COMMENTABLE.said(library, [element.id]) == [] == found("cabane")
    library.undo_operation(library.engine.last_operation(), "Annuler")
    assert found("cabane") == [element.path] and done.operation
