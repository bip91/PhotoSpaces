"""Migration step 6: the left column is built from the space's containers."""

import pytest

from photospaces.core.depicted import DEPICTIVE
from photospaces.core import Library, TrashSource
from photospaces.core.containers import held
from photospaces.core.photolibrary import memory_universe, open_universe, photo_schema
from photospaces.engine import ObjectType
from photospaces.engine.engine import HOLDS
from photospaces.presentation.column import COLUMN, Entry, Listed, column
from photospaces.presentation.kinds import PeopleShown


@pytest.fixture
def universe(tmp_path):
    def open_():
        return open_universe(tmp_path / "data", tmp_path / "cache")
    return open_


def held_types(library):
    return sorted(obj.type for obj in held(library))


def layout(library, listed=COLUMN):
    """Each section's key with the labels and counts of its entries."""
    def flat(entry, depth=0):
        yield ("  " * depth + entry.label, entry.count)
        for child in entry.children:
            yield from flat(child, depth + 1)
    return [(section.key, [line for e in entries for line in flat(e)])
            for section, entries in column(library, listed)]


def test_standard_containers_are_created_once(universe, photos):
    library = Library(engine=universe())
    assert held_types(library) == ["Everything", "Recent", "Selection", "Trash"]
    library.engine.close()
    library = Library(engine=universe())
    assert held_types(library) == ["Everything", "Recent", "Selection", "Trash"]


def test_an_opened_folder_is_a_volume_held_by_the_space(universe, photos):
    library = Library(engine=universe())
    library.open_folder(photos)
    assert "Volume" in held_types(library)
    library.engine.close()
    library = Library(engine=universe())
    library.open_folder(photos)
    assert held_types(library).count("Volume") == 1


def test_volume_made_before_step_6_is_attached_to_the_space(universe, photos):
    library = Library(engine=universe())
    library.open_folder(photos)
    engine = library.engine
    (link,) = [l for l in engine.links(HOLDS, source=engine.space)
               if engine.get(l.target).type == "Volume"]
    with engine.operation("Détacher", "test", "system"):
        engine.unlink(link.id)
    engine.close()
    library = Library(engine=universe())
    library.open_folder(photos)
    assert held_types(library).count("Volume") == 1


def test_column_layout(photos):
    library = Library()
    library.open_folder(photos)
    library.collections.create_album("Été", [library.get(photos.resolve() / "Noël" / "Sapin.jpg").id])
    assert layout(library) == [
        ("top", [("Toutes les photos", 7), ("Photos cochées", 0), ("Derniers ajouts", 7)]),
        ("folders", [("Photos", 7), ("  2024 Bretagne", 3), ("  Noël", 4)]),
         # Nobody named yet: the column does not show the section.
        ("collections", [("Été", 1)]),
        ("end", [("Corbeille", 0)]),
    ]


def test_people_are_not_in_the_main_column_but_in_the_tags_one(photos):
    """The main page is as before lot 4 (a person is found by the filter);
    the page « Étiquettes » lists the faces to name, those aside, the people."""
    from photospaces.core.depicted import Tag
    library = Library()
    library.open_folder(photos)
    sapin = library.get(photos.resolve() / "Noël" / "Sapin.jpg")
    DEPICTIVE.identify_new(library, [Tag(sapin.id, (0.1, 0.1, 0.2, 0.2))], "Mamie")
    assert "people" not in [section.key for section, _ in column(library)]
    sections = PeopleShown(library).column()
    assert [(s.key, [e.label for e in entries]) for s, entries in sections] == [
        ("faces", ["À nommer", "Non identifiés"]), ("people", ["Mamie"])]
    mamie = sections[1][1][0]
    assert (mamie.icon, mamie.verbs, mamie.source.key) == ("person", ("rename",), mamie.key)


def test_a_closed_folder_leaves_the_column(photos):
    library = Library()
    library.open_folder(photos)
    library.close_folder(photos)
    assert dict(layout(library))["folders"] == []


def test_a_new_type_of_container_is_a_type_and_a_class_that_lists_it(photos):
    schema = photo_schema().add(ObjectType("Favorites", "Container", (), {"name": "Coups de cœur"}))

    class FavoritesListed(Listed):
        type, order = "Favorites", 3

        def entries(self, library, obj):
            return [Entry("favorites", obj.attributes["name"], TrashSource(), 0)]

    library = Library(engine=memory_universe(schema))
    assert "Favorites" in held_types(library)  # Every space has one from the start.
    assert dict(layout(library, (*COLUMN, FavoritesListed())))["top"][-1] == ("Coups de cœur", 0)
    assert len(dict(layout(library))["top"]) == 3  # Not listed: ignored.


def test_a_rule_is_not_counted_in_the_column(photos):
    """Its count would be a whole search at each rebuild: its photos are
    looked for when it is chosen (decided 2026-12-19)."""
    from photospaces.core import NameCriterion, Query

    library = Library()
    library.open_folder(photos)
    library.collections.create_rule("Images", Query((NameCriterion("IMG"),)))
    assert dict(layout(library))["collections"] == [("Images", None)]
