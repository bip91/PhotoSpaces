"""Objects and scenes: the recogniser's proposals (core/objects), the
person's confirmations (core/things), the views of the tab « Étiquettes »."""

from photospaces.core import AllSource, Library, Query, View
from photospaces.core.objects import PROPOSE, ObjectCache, ObjectRecogniser
from photospaces.core.search import ThingCriterion
from photospaces.core.things import ThingsSource


def library_with(photos):
    library = Library()
    library.open_folder(photos)
    return library, sorted(library.elements(), key=lambda e: e.name)


def boat(recogniser, score):
    """Categories that make a boat this likely (catamaran, speedboat)."""
    classes = recogniser.thing("boat").classes
    return [(classes[0], round(score / 2, 4)), (classes[1], round(score / 2, 4))]


def test_a_thing_is_proposed_from_its_categories_summed(photos):
    library, elements = library_with(photos)
    recogniser = ObjectRecogniser(ObjectCache())
    recogniser.cache.put([(elements[0], boat(recogniser, 0.6)), (elements[1], boat(recogniser, PROPOSE / 2)),
                          (elements[2], None)])
    assert recogniser.scores(boat(recogniser, 0.6))["boat"] == 0.6
    assert list(recogniser.proposed()) == [elements[0].path]  # Under the threshold: not proposed.
    assert recogniser.cache.pending(elements[:3]) == []  # Unreadable: not looked at again.


def test_confirmed_things_leave_the_proposals_and_are_found_by_the_filter(photos):
    library, elements = library_with(photos)
    recogniser = ObjectRecogniser(ObjectCache())
    recogniser.cache.put([(e, boat(recogniser, 0.7)) for e in elements[:3]])
    to_confirm = ThingsSource(recogniser)
    shown = to_confirm.elements(library)
    assert len(shown) == 3 and to_confirm.groups(shown)[0].title == "Peut-être : Bateau"
    library.things.confirm("boat", "Bateau", [shown[0].id])
    library.things.refuse("boat", "Bateau", [shown[1].id])
    assert to_confirm.elements(library) == [shown[2]]  # Neither confirmed nor refused.
    boats = ThingsSource(recogniser, "boat", "Bateau")
    members = boats.elements(library)
    assert members == [shown[0], shown[2]]
    assert [g.title for g in boats.groups(members)] == ["Bateau", "Peut-être : Bateau"]
    thing = library.things.of("boat")
    found = View(AllSource(), Query().add(ThingCriterion(thing.id, thing.name))).elements(library)
    assert [e.path for e in found] == [shown[0].path]


def test_renaming_a_thing_keeps_what_the_recogniser_calls_it(photos):
    library, elements = library_with(photos)
    library.things.confirm("boat", "Bateau", [elements[0].id])
    thing = library.things.of("boat")
    library.things.rename(thing.id, "Voilier")
    assert library.things.of("boat").name == "Voilier"


def test_the_proposals_are_read_again_when_the_analysis_finds_more(photos):
    library, elements = library_with(photos)
    recogniser = ObjectRecogniser(ObjectCache())
    recogniser.cache.put([(elements[0], boat(recogniser, 0.7))])
    assert len(recogniser.proposed()) == 1
    recogniser.cache.put([(elements[1], boat(recogniser, 0.7))])
    assert len(recogniser.proposed()) == 2
