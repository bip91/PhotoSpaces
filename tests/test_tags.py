"""The tree of tags (docs/05, « La hiérarchie de classement »): its root,
the kinds composed, what takes care of a node (core/tags)."""

from photospaces.core.depicted import DEPICTIVE
from photospaces.core.happened import DATABLE
from photospaces.core.located import LOCATABLE
from photospaces.core import Library
from photospaces.core.depicted import Tag
from photospaces.core.people import PeopleStore
from photospaces.core.shown import PICTURING
from photospaces.core.tags import ROOT, Tags, TagKind
from photospaces.core.things import ThingStore
from photospaces.engine.engine import HOLDS
from photospaces.presentation.kinds import KindShown


def library_with(photos):
    library = Library()
    library.open_folder(photos)
    return library, sorted(library.elements(), key=lambda e: e.name)


def test_a_new_kind_node_goes_under_the_root(photos):
    library, elements = library_with(photos)
    engine = library.engine
    assert library.tags.root() is None  # Nothing made before it is needed.
    DEPICTIVE.identify_new(library, [Tag(elements[0].id)], "Mamie")
    PICTURING.show(library, [elements[1].id], "vessel.n.02")
    LOCATABLE.locate_new(library, [elements[2].id], "Cancale")
    DATABLE.put_in_new(library, [elements[2].id], "Anniversaire de Lucie", "birthday")
    root = library.tags.root()
    assert engine.subjects[root].attributes["name"] == ROOT
    for kind in library.tags:
        assert engine.subjects[kind.root()].parent == root
    assert library.tags.tidy() is None  # Nothing to tidy.
    assert [k.label for k in library.tags] == ["Personnes", "Objets", "Lieux", "Événements"]


def test_the_kinds_made_before_the_root_are_tidied_once(photos):
    library, elements = library_with(photos)
    engine = library.engine
    alone = PeopleStore(engine)  # As before (2026-12-20): at the top, held by the space.
    with engine.operation("Nommer", "test"):
        engine.link("tagged", elements[0].id, alone.made("Mamie"))
    things = ThingStore(engine)
    with engine.operation("C'est", "test"):
        engine.link("tagged", elements[1].id, things.made("vessel.n.02"))
    people_node, things_node = alone.root(), things.root()
    assert engine.subjects[people_node].parent is None
    tags = Tags(engine, [alone, things])
    op = tags.tidy()
    assert op is not None and tags.tidy() is None
    root = tags.root()
    assert engine.subjects[people_node].parent == root and engine.subjects[things_node].parent == root
    held = {l.target for l in engine.links(HOLDS, source=engine.space)}
    assert root in held and people_node not in held  # Only the root is held by the space.
    assert "Person" in {p.trait for p in engine.traits_of(alone.find("Mamie").id)}  # Still a person.
    assert [p.name for p in alone] == ["Mamie"]


def test_each_node_is_taken_care_of_by_the_kind_of_its_role(photos):
    library, elements = library_with(photos)
    engine = library.engine
    DEPICTIVE.identify_new(library, [Tag(elements[0].id)], "Mamie")
    PICTURING.show(library, [elements[1].id], "passerine.n.01")
    tags = library.tags
    assert tags.kind_of(library.people.find("Mamie").id) is library.people
    assert tags.kind_of(library.things.of("passerine.n.01").id) is library.things
    with engine.operation("Une étiquette libre", "test"):
        beach = engine.create("Subject", {"name": "Plage"}, parent=tags.root())
    plain = tags.kind_of(beach)
    assert type(plain) is TagKind  # No role: the base, classification only.
    assert KindShown(library).column() == [] and KindShown(library).first_source() is None


def test_what_is_classed_also_in_a_node_is_found_under_it(photos):
    library, elements = library_with(photos)
    engine, things = library.engine, library.things
    PICTURING.show(library, [elements[0].id], "bird.n.01")
    DEPICTIVE.identify_new(library, [Tag(elements[1].id)], "Coco")  # The family's parrot, named as a person.
    coco = library.people.find("Coco").id
    birds = things.of("bird.n.01").id
    with engine.operation("Aussi dans", "test"):
        engine.link("also_in", coco, birds)
    assert set(things.tagged_below(birds)) == {elements[0].id, elements[1].id}
    assert "Thing" not in {p.trait for p in engine.traits_of(coco)}  # Classed there, still a person.
    assert things.of("bird.n.01").key == "bird.n.01"  # Its reference in the vocabulary.
