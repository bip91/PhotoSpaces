"""Objects and scenes: the tree of categories (core/categories), the
recogniser's proposals (core/objects), the person's confirmations
(core/things), the views and the column of the tab « Étiquettes »."""

from photospaces.core.subjects import NAMED
from photospaces.core import AllSource, Library, Query, View
from photospaces.core.categories import Categories, Category
from photospaces.presentation.kinds import ThingsShown
from photospaces.core.objects import PROPOSE, ObjectCache, ObjectRecogniser
from photospaces.core.search import ThingCriterion
from photospaces.core.things import ThingsSource
from photospaces.core.shown import PICTURING


def keys(found):
    """The keys proposed, by element (core/proposals.Proposal)."""
    return {made[0].element: [p.subject for p in made] for made in found.values()}


def library_with(photos):
    library = Library()
    library.open_folder(photos)
    library.things.recogniser = ObjectRecogniser(ObjectCache())
    return library, sorted(library.elements(), key=lambda e: e.name)


def of(recogniser, key, score):
    """Classes of a category that make it this likely, shared between two."""
    classes = recogniser.thing(key).classes
    return [(classes[0], round(score / 2, 4)), (classes[1], round(score / 2, 4))]


def test_the_tree_shipped_reads_both_ways():
    categories = Categories.load()
    assert {c.name for c in categories.roots()} >= {"Animaux", "Transports", "Paysages", "Nourriture"}
    assert [c.name for c in categories.lineage("passerine.n.01")] == ["Animaux", "Oiseaux", "Passereaux"]
    dog = categories.get("dog.n.01")
    assert dog.name == "Chiens" and len(dog.parents) == 2  # Mammifères and Animaux domestiques.
    assert {"animal.n.01", "mammal.n.01", "domestic_animal.n.01"} <= categories.ancestors("dog.n.01")
    assert "passerine.n.01" in categories.below("animal.n.01")
    assert categories.finest(["animal.n.01", "passerine.n.01", "car.n.01"]) == ["passerine.n.01", "car.n.01"]
    assert not categories.get("artifact.n.01").proposed  # The catch-all.


def test_a_category_is_as_likely_as_everything_under_it(photos):
    library, elements = library_with(photos)
    recogniser = library.things.recogniser
    unsure = [(recogniser.thing("passerine.n.01").classes[0], 0.2),
              (recogniser.thing("aquatic_bird.n.01").classes[0], 0.25)]
    scores = recogniser.scores(unsure)
    assert scores["passerine.n.01"] == 0.2 and scores["bird.n.01"] == 0.45 and scores["animal.n.01"] == 0.45
    recogniser.cache.put([(elements[0], unsure), (elements[1], of(recogniser, "vessel.n.02", PROPOSE / 2)),
                          (elements[2], None)])
    # Neither kind of bird is likely enough, a bird is: proposed as the finest that is.
    assert keys(library.things.sighted(library)) == {elements[0]: ["bird.n.01"]}
    assert recogniser.cache.pending(elements[:3]) == []  # Unreadable: not looked at again.


def test_confirmed_categories_leave_the_proposals_and_are_found_by_the_filter(photos):
    library, elements = library_with(photos)
    recogniser = library.things.recogniser
    recogniser.cache.put([(e, of(recogniser, "vessel.n.02", 0.7)) for e in elements[:3]])
    to_confirm = ThingsSource()
    shown = to_confirm.elements(library)
    assert len(shown) == 3 and to_confirm.groups(shown)[0].title == "Peut-être : Bateaux"
    PICTURING.show(library, [shown[0].id], "vessel.n.02")
    PICTURING.deny(library, [shown[1].id], {shown[1].id: "vessel.n.02"})
    # Not a boat: maybe still a means of transport; the other one, a boat to confirm.
    assert keys(library.things.sighted(library)) == {shown[1]: ["conveyance.n.03"], shown[2]: ["vessel.n.02"]}
    # Its parent made with it in the universe: « Bateaux » under « Transports ».
    transports = library.things.of("conveyance.n.03")
    assert library.things.engine.subjects[library.things.of("vessel.n.02").id].parent == transports.id
    source = ThingsSource("conveyance.n.03", "Transports")
    members = source.elements(library)
    assert members == [shown[0], shown[2], shown[1]]
    assert [g.title for g in source.groups(members)] == ["Bateaux", "Peut-être : Bateaux",
                                                           "Peut-être : Transports"]
    found = View(AllSource(), Query().add(ThingCriterion(transports.id, transports.name))).elements(library)
    assert [e.path for e in found] == [shown[0].path]  # « Objet : Transports » finds the boats.


def test_a_refused_category_proposes_nothing_under_it_a_confirmed_one_finer(photos):
    library, elements = library_with(photos)
    recogniser = library.things.recogniser
    recogniser.cache.put([(elements[0], [(recogniser.thing("passerine.n.01").classes[0], 0.9)])])
    assert keys(library.things.sighted(library)) == {elements[0]: ["passerine.n.01"]}
    PICTURING.deny(library, [elements[0].id], {elements[0].id: "passerine.n.01"})
    assert keys(library.things.sighted(library)) == {elements[0]: ["bird.n.01"]}  # Still a bird, maybe.
    PICTURING.deny(library, [elements[0].id], {elements[0].id: "animal.n.01"})
    assert keys(library.things.sighted(library)) == {}  # Nothing under « Animaux ».


def test_the_column_is_the_tree_with_the_photos_of_each_branch(photos):
    library, elements = library_with(photos)
    recogniser = library.things.recogniser
    dog = recogniser.thing("dog.n.01").classes[0]
    recogniser.cache.put([(elements[0], [(dog, 0.9)]),
                          (elements[1], of(recogniser, "vessel.n.02", 0.7))])
    PICTURING.show(library, [elements[2].id], "vessel.n.02")
    (_, top), (_, roots) = ThingsShown(library).column()
    assert [(e.label, e.count) for e in top] == [("À confirmer", 2)]
    assert [(e.label, e.count) for e in roots] == [("Transports", 2), ("Animaux", 1)]
    animals = roots[1]
    assert [c.label for c in animals.children] == ["Animaux domestiques", "Mammifères"]  # Equal: by name.
    # « Chiens » under each of its parents.
    assert [c.label for c in animals.children[0].children] == ["Chiens"]
    assert [c.label for c in animals.children[1].children] == ["Chiens"]


def test_the_things_confirmed_before_the_tree_are_found_again(photos):
    library, elements = library_with(photos)
    with library.engine.operation("Avant l'arbre", "test"):
        node = library.things.new_subject("Oiseau", {"recognised": "bird"})  # The first version's key.
        library.engine.link("tagged", elements[0].id, node)
    assert library.things.of("bird.n.01") is None
    assert library.tags.tidy() is not None and library.tags.tidy() is None  # Once.
    assert library.things.of("bird.n.01").id == node
    assert library.engine.subjects[node].attributes == {"name": "Oiseau", "refs": {"categories": "bird.n.01"}}
    PICTURING.show(library, [elements[1].id], "bird.n.01")
    assert set(library.things.tagged(node)) == {elements[0].id, elements[1].id}


def test_renaming_a_category_keeps_its_key(photos):
    library, elements = library_with(photos)
    PICTURING.show(library, [elements[0].id], "vessel.n.02")
    thing = library.things.of("vessel.n.02")
    NAMED.rename(library, [thing.id], "Voiliers")
    assert library.things.of("vessel.n.02").name == "Voiliers"


def test_the_proposals_are_read_again_when_the_analysis_finds_more(photos):
    library, elements = library_with(photos)
    recogniser = library.things.recogniser
    recogniser.cache.put([(elements[0], of(recogniser, "vessel.n.02", 0.7))])
    assert len(recogniser.proposed()) == 1
    recogniser.cache.put([(elements[1], of(recogniser, "vessel.n.02", 0.7))])
    assert len(recogniser.proposed()) == 2


def test_a_vocabulary_of_ones_own():
    categories = Categories([Category("a", "A"), Category("b", "B", ("a",), (1,)), Category("c", "C", ("b", "a"))])
    assert categories.below("a") == {"a", "b", "c"} and categories.ancestors("c") == {"a", "b"}
    assert [c.key for c in categories.lineage("c")] == ["a", "b", "c"]
