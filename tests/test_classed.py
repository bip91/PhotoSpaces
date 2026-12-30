"""The person's own categories, and where she puts them (core/classed), on the
tree that came with the application (core/things.ThingStore.categories)."""

import pytest

from photospaces.core import AllSource, Library, Query, View
from photospaces.core.classed import THING
from photospaces.core.objects import ObjectCache, ObjectRecogniser
from photospaces.core.parameters import Refused
from photospaces.core.search import ThingCriterion
from photospaces.core.shown import PICTURING
from photospaces.core.subjects import NAMED, REMOVABLE, about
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
    THING.move(library, [node(library, DOGS)], home)
    assert things.path(DOGS) == "Ma maison › Chiens" and things.categories.get(DOGS).parents == (home,)
    assert DOGS not in things.categories.below(ANIMALS)
    with pytest.raises(Refused):
        THING.move(library, [things.of(home).id], DOGS)  # Under what is under it.
    THING.also_in(library, [things.of(DOGS).id], ANIMALS)
    assert things.categories.get(DOGS).parents == (home, ANIMALS)
    assert about(library, DOGS).also == ((ANIMALS, "Animaux"),)
    THING.not_also_in(library, [things.of(DOGS).id], ANIMALS)
    assert things.categories.get(DOGS).parents == (home,)
    THING.move(library, [things.of(DOGS).id], "")
    assert things.path(DOGS) == "Chiens" and about(library, DOGS).at_top
    # A dog is still what the recogniser says it is: not maybe an animal besides.
    photo = library.elements()[1]
    things.recogniser.cache.put([(photo, [(things.recogniser.thing(DOGS).classes[0], 0.9)])])
    assert [p.subject for p in things.sighted(library)[photo.id]] == [DOGS]
    other = Library()
    assert len(other.things.categories.get(DOGS).parents) == 2  # The tree that ships is untouched.


def test_moving_is_undone(library):
    before = library.things.categories.get(DOGS)
    done = THING.move(library, [node(library, DOGS)], BIRDS)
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
    assert (found.id, found.name, found.photos) == (DOGS, "Chiens", 0) and found.traits == {"Named", "Thing"}
    assert BIRDS in dict(found.places) and DOGS not in dict(found.places)
    before = library.things.categories
    made = library.things.ensured([DOGS, "something else"])
    assert made == [library.things.of(DOGS).id, "something else"] == library.things.ensured([DOGS, "something else"])
    assert library.things.categories.get(DOGS) == before.get(DOGS)  # Nothing one sees changed.
