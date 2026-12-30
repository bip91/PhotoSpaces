"""The person's own categories, and where she puts them (core/classed), on the
tree that came with the application (core/things.ThingStore.categories)."""

from datetime import date

import pytest

from photospaces.core import AllSource, Library, Query, View
from photospaces.core.classed import THING
from photospaces.core.depicted import DEPICTIVE
from photospaces.core.happened import DATABLE
from photospaces.core.located import LOCATABLE
from photospaces.core.objects import ObjectCache, ObjectRecogniser
from photospaces.core.parameters import Refused
from photospaces.core.search import ThingCriterion
from photospaces.core.shown import PICTURING
from photospaces.core.subjects import MOVABLE, NAMED, PERSON, REMOVABLE, about
from photospaces.core.things import ThingsSource
from photospaces.presentation.kinds import ThingsShown

BIRDS, PASSERINES, DOGS, ANIMALS = "bird.n.01", "passerine.n.01", "dog.n.01", "animal.n.01"


@pytest.fixture
def library(photos):
    library = Library()
    library.open_folder(photos)
    library.things.recogniser = ObjectRecogniser(ObjectCache())
    return library


def node(library, key):
    return library.things.ensured([key])[0]


def names(entries):
    return {e.label: names(e.children) for e in entries}


def test_a_category_of_ones_own_is_one_of_the_tree(library):
    things, photo = library.things, library.elements()[0]
    tit = THING.add(library, [node(library, PASSERINES)], "Mésange bleue").id
    assert things.path(tit) == "Animaux › Oiseaux › Passereaux › Mésange bleue"
    assert things.is_own(tit) and not things.is_own(PASSERINES)
    (_, _), (_, roots) = ThingsShown(library).column()
    assert names(roots) == {"Animaux": {"Oiseaux": {"Passereaux": {"Mésange bleue": {}}}}}  # Seen, though empty.
    PICTURING.show(library, [photo.id], tit)
    assert ThingsSource(ANIMALS).elements(library) == [photo]
    birds = things.of(BIRDS)
    assert View(AllSource(), Query().add(ThingCriterion(birds.id, "Oiseaux"))).elements(library) == [photo]
    # Said to be a blue tit, it is no longer maybe a passerine.
    library.things.recogniser.cache.put([(photo, [(library.things.recogniser.thing(PASSERINES).classes[0], 0.9)])])
    assert things.sighted(library) == {}
    with pytest.raises(Refused, match="Animaux › Oiseaux › Passereaux › Mésange bleue"):
        THING.add(library, [node(library, DOGS)], "mesange bleue")


def test_a_new_category_is_said_of_photos_at_once(library):
    one, two = library.elements()[:2]
    PICTURING.show_new(library, [one.id], "Mésange bleue", BIRDS)
    assert library.things.path(library.things.find("Mésange bleue").key) == "Animaux › Oiseaux › Mésange bleue"
    PICTURING.show_new(library, [two.id], "mésange bleue")  # The one already there.
    assert len(library.things.tagged(library.things.find("Mésange bleue").id)) == 2
    PICTURING.show_new(library, [two.id], "chiens")
    assert DOGS in library.things.said()[0][two.id]


def test_a_category_moved_is_there_and_nowhere_else_and_comes_back(library):
    things = library.things
    assert len(things.categories.get(DOGS).parents) == 2
    PICTURING.show_new(library, [library.elements()[0].id], "Ma maison")
    home = things.find("Ma maison").key
    MOVABLE.move(library, [node(library, DOGS)], home)
    assert things.path(DOGS) == "Ma maison › Chiens" and things.categories.get(DOGS).parents == (home,)
    assert DOGS not in things.categories.below(ANIMALS)
    with pytest.raises(Refused):
        MOVABLE.move(library, [things.of(home).id], DOGS)  # Under what is under it.
    THING.also_in(library, [things.of(DOGS).id], ANIMALS)
    assert things.categories.get(DOGS).parents == (home, ANIMALS)
    assert about(library, DOGS).also == ((ANIMALS, "Animaux"),)
    THING.not_also_in(library, [things.of(DOGS).id], ANIMALS)
    assert things.categories.get(DOGS).parents == (home,)
    MOVABLE.move(library, [things.of(DOGS).id], "")
    assert things.path(DOGS) == "Chiens" and about(library, DOGS).at_top
    # A dog is still what the recogniser says it is: not maybe an animal besides.
    photo = library.elements()[1]
    things.recogniser.cache.put([(photo, [(things.recogniser.thing(DOGS).classes[0], 0.9)])])
    assert [p.subject for p in things.sighted(library)[photo.id]] == [DOGS]
    other = Library()
    assert len(other.things.categories.get(DOGS).parents) == 2  # The tree that ships is untouched.


def test_moving_is_undone(library):
    before = library.things.categories.get(DOGS)
    done = MOVABLE.move(library, [node(library, DOGS)], BIRDS)
    library.undo_operation(done.operation, "Annuler")
    assert library.things.categories.get(DOGS) == before


def test_a_category_is_renamed_everywhere_and_only_ones_own_is_deleted(library):
    things, photo = library.things, library.elements()[0]
    dogs = node(library, DOGS)
    NAMED.rename(library, [dogs], "Toutous")
    assert things.name_of(DOGS) == "Toutous" and ("dog.n.01", "Toutous") in things.known(library)
    assert "Removable" not in about(library, DOGS).traits
    mine = THING.add(library, [dogs], "Rex").id
    under = THING.add(library, [mine], "Rex dort").id
    PICTURING.show(library, [photo.id], mine)
    assert {"Removable", "Thing", "Named"} <= about(library, mine).traits and about(library, mine).photos == 1
    REMOVABLE.delete(library, [mine])
    assert things.path(under).endswith("Toutous › Rex dort") and things.said()[0] == {}


def test_a_category_not_used_yet_can_be_acted_on(library):
    found = about(library, DOGS)  # No node: known by its key.
    assert (found.id, found.name, found.photos) == (DOGS, "Chiens", 0) and found.traits == {"Named", "Movable", "Thing"}
    assert BIRDS in dict(found.places) and DOGS not in dict(found.places)
    before = library.things.categories
    made = library.things.ensured([DOGS, "something else"])
    assert made == [library.things.of(DOGS).id, "something else"] == library.things.ensured([DOGS, "something else"])
    assert library.things.categories.get(DOGS) == before.get(DOGS)  # Nothing one sees changed.


def test_a_place_goes_in_another_with_what_it_holds(library):
    places, (one, two) = library.places, library.elements()[:2]
    brittany = LOCATABLE.locate_new(library, [one.id], "Bretagne").id
    mount = LOCATABLE.locate_new(library, [two.id], "Mont-Saint-Michel").id
    abbey = LOCATABLE.locate_new(library, [two.id], "Abbaye", mount).id
    assert about(library, mount).places == ((brittany, "Bretagne"),) and about(library, mount).at_top
    done = MOVABLE.move(library, [mount], brittany)
    assert [p.name for p in places.chain(abbey)] == ["Bretagne", "Mont-Saint-Michel", "Abbaye"]
    assert set(places.tagged_below(brittany)) == {one.id, two.id}
    with pytest.raises(Refused):
        MOVABLE.move(library, [brittany], abbey)  # In what it holds.
    MOVABLE.move(library, [abbey], "")
    other = LOCATABLE.locate_new(library, [one.id], "Abbaye", mount).id
    with pytest.raises(Refused, match="Il y a déjà un lieu « Abbaye » dans « Mont-Saint-Michel »"):
        MOVABLE.move(library, [abbey], mount)
    assert places.get(abbey).parent is None and places.get(other).parent == mount  # Nothing done.
    assert MOVABLE.move(library, [mount], brittany).operation is None
    assert done.operation is not None


def test_an_event_goes_in_another_or_under_a_category_not_a_birth(library):
    events, photo = library.events, library.elements()[0]
    summer = DATABLE.put_in_new(library, [photo.id], "Été 2024").id
    party = DATABLE.put_in_new(library, [photo.id], "Chez Paul").id
    MOVABLE.move(library, [party], summer)
    assert events.get(party).parent == summer
    key, name = next(p for p in about(library, party).places if p[0] in events.vocabulary)
    done = MOVABLE.move(library, [party], key)
    assert events.category_of(party).key == key and events.title(party) == f"Chez Paul ({name})"
    assert key not in dict(about(library, party).places)
    category = events.get(party).parent
    assert "Movable" not in about(library, category).traits  # It came with the application.
    library.undo_operation(done.operation, "Annuler")
    assert events.get(party).parent == summer
    lucie = DEPICTIVE.identify_new(library, [photo.id], "Lucie").id
    assert "Movable" not in about(library, lucie).traits  # People are not in a tree.
    PERSON.set_born(library, [lucie], date(1975, 6, 14))
    birth = events.birth(lucie).id
    assert "Movable" not in about(library, birth).traits
    with pytest.raises(Refused):
        MOVABLE.move(library, [birth], summer)
    assert events.born(lucie) == date(1975, 6, 14)
