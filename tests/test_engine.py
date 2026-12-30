"""Engine spike: one write path, journal and undo, traits with provenance,
roles inherited down the subject tree, projections."""

import sqlite3

import pytest

from photospaces.core.photolibrary import photo_schema
from photospaces.engine import ALSO_IN, ConflictError, Engine, EngineError, SchemaError


@pytest.fixture
def engine(tmp_path):
    e = Engine(tmp_path / "universe.db", tmp_path / "cache.db", photo_schema())
    yield e
    e.close()


@pytest.fixture
def family(engine):
    """Personnes (role Personne) > Famille > Mamie; two photos, one tagged."""
    with engine.operation("Préparer", "test"):
        people = engine.create("Tag", {"name": "Personnes", "roles": ["Personne"]})
        family = engine.create("Tag", {"name": "Famille"}, parent=people)
        mamie = engine.create("Tag", {"name": "Mamie", "born": "1921-03-04"}, parent=family)
        beach = engine.create("Tag", {"name": "Plage"})
        p1 = engine.create("Photo", {"taken_at": "1975-08-15", "rating": 5})
        p2 = engine.create("Photo", {"taken_at": "2024-07-14"})
        engine.link("tagged", p1, mamie, {"region": [0.3, 0.1, 0.2, 0.2], "certainty": "sûre"})
        engine.link("tagged", p2, beach)
    return dict(people=people, family=family, mamie=mamie, beach=beach, p1=p1, p2=p2)


def test_writes_happen_inside_an_operation(engine):
    with pytest.raises(EngineError):
        engine.create("Photo", {"taken_at": "2024"})


def test_attributes_are_validated_by_the_traits(engine):
    with engine.operation("Essai", "test"):
        with pytest.raises(SchemaError):
            engine.create("Photo", {"born": "1921"})  # Not a person.
        with pytest.raises(SchemaError):
            engine.create("Photo", {"rating": "five"})


def test_a_role_applies_below_the_node_that_carries_it(engine, family):
    with engine.operation("Essai", "test"):
        with pytest.raises(SchemaError):
            engine.update(family["people"], {"born": "1900"}, expected_rev=1)  # Personnes is no person.
        rev = engine.update(family["family"], {"born": "1900"}, expected_rev=1)
    assert rev == 2


def test_attributes_are_delegated_along_the_prototype_chain(engine, family):
    assert engine.lookup(family["mamie"], "born") == "1921-03-04"
    assert engine.lookup(family["mamie"], "roles") == ["Personne"]  # From Personnes.


def test_traits_tell_where_they_come_from(engine, family):
    photo = {(p.trait, p.via) for p in engine.traits_of(family["p1"])}
    assert ("Datable", "type Media") in photo
    assert ("Depicts", "tagged Mamie") in photo  # Grafted by the link: an aspect.
    other = {p.trait for p in engine.traits_of(family["p2"])}
    assert "Depicts" not in other  # « Plage » has no role.
    mamie = {(p.trait, p.via) for p in engine.traits_of(family["mamie"])}
    assert ("Person", "rôle Personne de Personnes") in mamie


def test_optimistic_write(engine, family):
    with engine.operation("Note", "test"):
        engine.update(family["p2"], {"rating": 3}, expected_rev=1)
        with pytest.raises(ConflictError):
            engine.update(family["p2"], {"rating": 4}, expected_rev=1)


def test_a_failed_operation_leaves_nothing(engine, family):
    with pytest.raises(SchemaError):
        with engine.operation("Raté", "test"):
            engine.update(family["p2"], {"rating": 2}, expected_rev=1)
            engine.create("Tag", {"name": "Tonton", "born": "x"}, parent=family["family"])
            engine.create("Photo", {"rating": "bad"})
    assert engine.get(family["p2"]).attributes.get("rating") is None
    assert all(o.attributes.get("name") != "Tonton" for o in engine.subjects.values())


def test_undo_replays_an_operation_backwards(engine, family):
    photos = engine.find("Photo")
    with engine.operation("Taguer Mamie", "lucie") as op:
        for photo in photos:
            if not engine.links("tagged", photo, family["mamie"]):
                engine.link("tagged", photo, family["mamie"])
        engine.update(family["mamie"], {"died": "2010-01-01"}, expected_rev=1)
    assert len(engine.find("Photo", tagged=[family["mamie"]])) == 2
    undo = engine.undo(op, "lucie")
    assert len(engine.find("Photo", tagged=[family["mamie"]])) == 1
    assert "died" not in engine.get(family["mamie"]).attributes
    engine.undo(undo, "lucie")  # Redo is the undo of the undo.
    assert len(engine.find("Photo", tagged=[family["mamie"]])) == 2
    with pytest.raises(EngineError):
        engine.undo(op, "lucie")


def test_undo_brings_back_a_deleted_object_and_its_link(engine, family):
    link = engine.links("tagged", family["p2"])[0]
    with engine.operation("Supprimer", "lucie") as op:
        engine.unlink(link.id)
        engine.delete(family["p2"])
    assert engine.get(family["p2"]) is None
    engine.undo(op, "lucie")
    assert engine.get(family["p2"]).attributes["taken_at"] == "2024-07-14"
    assert engine.links("tagged", family["p2"])[0].id == link.id


def test_history_is_attributed(engine, family):
    with engine.operation("Note", "lucie"):
        engine.update(family["p2"], {"rating": 4}, expected_rev=1)
    names = [(h[0], h[1], h[3]) for h in engine.history(family["p2"])]
    assert names == [("Préparer", "test", "create"), ("Note", "lucie", "update")]


def test_search_by_trait_fields_and_subtree(engine, family):
    assert engine.find("Photo", tagged=[family["people"]]) == [family["p1"]]  # Mamie is below.
    assert engine.find("Media", where=[("Rateable.rating", ">=", 4)]) == [family["p1"]]
    assert engine.find("Photo", order="Datable.taken_at", descending=True) == [family["p2"], family["p1"]]
    assert engine.find("Tag", where=[("Person.born", "<", "1950")]) == [family["mamie"]]
    with pytest.raises(SchemaError):
        engine.find("Photo", where=[("Datable.precision", "=", "x")])  # Not indexed.


def test_projections_are_disposable(engine, family, tmp_path):
    before = engine.find("Media", where=[("Rateable.rating", ">=", 1)], order="Datable.taken_at")
    engine.rebuild_projections()
    assert engine.find("Media", where=[("Rateable.rating", ">=", 1)], order="Datable.taken_at") == before
    assert engine.find("Tag", where=[("Person.born", "<", "1950")]) == [family["mamie"]]


def test_reopen_reads_the_tree_back(tmp_path, family, engine):
    engine.close()
    again = Engine(tmp_path / "universe.db", tmp_path / "cache.db", photo_schema())
    try:
        assert again.lookup(family["mamie"], "roles") == ["Personne"]
        assert again.find("Photo", tagged=[family["people"]]) == [family["p1"]]
    finally:
        again.close()
    # The cache holds no user data: the universe alone is enough.
    names = {r[0] for r in sqlite3.connect(tmp_path / "cache.db").execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert names and all(n.startswith("p_") for n in names)


# -- the classification hierarchy (docs/05, « La hiérarchie de classement ») -------------

def traits(engine, node):
    return {p.trait for p in engine.traits_of(node)}


def test_a_moved_node_takes_the_roles_of_its_new_place_and_undo_puts_it_back(tmp_path, engine, family):
    with engine.operation("Racine", "test"):
        tags = engine.create("Tag", {"name": "Étiquettes"})
    with engine.operation("Ranger", "test") as op:
        engine.move(family["people"], tags)  # Under the root: still people.
        engine.move(family["beach"], family["people"])  # « Plage » becomes a person.
    assert engine.subjects[family["people"]].parent == tags
    assert "Person" in traits(engine, family["mamie"]) and "Person" in traits(engine, family["beach"])
    assert set(engine.find("Photo", tagged=[tags])) == {family["p1"], family["p2"]}  # The whole subtree.
    engine.close()
    again = Engine(tmp_path / "universe.db", tmp_path / "cache.db", photo_schema())
    try:  # Read back moved.
        assert again.subjects[family["people"]].parent == tags
        again.undo(op, "test")
        assert again.subjects[family["people"]].parent is None
        assert "Person" not in traits(again, family["beach"])
        assert [kind for _, _, _, kind, _, _ in again.history(family["beach"])][-2:] == ["move", "move"]
    finally:
        again.close()


def test_a_node_never_goes_under_itself_nor_where_its_values_do_not_hold(engine, family):
    with engine.operation("Essai", "test"):
        with pytest.raises(SchemaError):
            engine.move(family["people"], family["mamie"])
        with pytest.raises(SchemaError):
            engine.move(family["p1"], family["people"])  # Not a subject.
    with pytest.raises(SchemaError):
        with engine.operation("Sortir Mamie", "test"):
            engine.move(family["mamie"], None)  # « born » holds only for a person.
    assert engine.subjects[family["mamie"]].parent == family["family"]  # Nothing done.


def test_also_in_classes_without_bringing_behaviour(engine, family):
    with engine.operation("Classer", "test"):
        pets = engine.create("Tag", {"name": "Animaux domestiques"})
        engine.link(ALSO_IN, family["mamie"], pets)  # Classed there too (a test of the rule).
        engine.link(ALSO_IN, family["beach"], family["people"])
    assert engine.descendants(pets) == {pets}
    assert engine.descendants(pets, classified=True) == {pets, family["mamie"]}
    assert family["beach"] in engine.descendants(family["people"], classified=True)
    assert "Person" not in traits(engine, family["beach"])  # Classed, not a person.


def test_a_link_is_of_a_kind_the_schema_declares(engine, family):
    with engine.operation("Essai", "test"):
        with pytest.raises(SchemaError):
            engine.link("likes", family["p1"], family["mamie"])  # No such kind of link.
        with pytest.raises(SchemaError):
            engine.link("tagged", family["mamie"], family["p1"])  # From a subject to a photo.
        with pytest.raises(SchemaError):
            engine.link("tagged", family["p2"], family["mamie"], {"region": "haut"})  # Not a list.
        with pytest.raises(SchemaError):
            engine.link("tagged", family["p2"], family["mamie"], {"colour": "red"})  # Not carried.
        link = engine.link("tagged", family["p2"], family["mamie"], {"by": "faces:1"})
        with pytest.raises(SchemaError):
            engine.update_link(link, {"position": 3})
    assert engine.schema.links["also_in"].classifies and not engine.schema.links["tagged"].classifies


def test_link_changes_move_on_only_when_links_or_the_tree_change(engine, family):
    """What is read from the links is kept across other changes (a star, a recipe)."""
    def moved_on(do):
        before = engine.link_changes
        with engine.operation("Essai", "test") as op:
            do()
        return engine.link_changes > before, op

    assert moved_on(lambda: engine.update(family["p2"], {"rating": 2}, None))[0] is False
    assert moved_on(lambda: engine.create("Tag", {"name": "Chats"}))[0] is False
    linked, op = moved_on(lambda: engine.link("tagged", family["p2"], family["mamie"]))
    assert linked
    before = engine.link_changes
    engine.undo(op, "test")  # Undoing unlinks.
    assert engine.link_changes > before
    assert moved_on(lambda: engine.move(family["beach"], family["people"]))[0]  # What a subtree holds.


def test_touched_since_one_attribute(engine):
    """What follows one attribute (the recipes written beside the photos) is
    told only of what names it: set, changed, undone, created with it, deleted."""
    with engine.operation("Préparer", "test"):
        plain = engine.create("Photo", {"taken_at": "2024"})
        edited = engine.create("Photo", {"taken_at": "2024", "recipe": [["resize", {"side": 800}]]})
    start = engine.event_seq()
    assert engine.touched_since(0, "recipe")[1] == {edited}
    with engine.operation("Noter", "test"):
        engine.update(plain, {"rating": 2}, None)
    assert engine.touched_since(start, "recipe")[1] == set()
    assert engine.touched_since(start)[1] == {plain}
    with engine.operation("Retoucher", "test") as op:
        engine.update(plain, {"recipe": [["resize", {"side": 400}]]}, None)
    seq, touched = engine.touched_since(start, "recipe")
    assert touched == {plain}
    engine.undo(op, "test")
    assert engine.touched_since(seq, "recipe")[1] == {plain}
    seq = engine.event_seq()
    with engine.operation("Oublier", "test"):
        engine.delete(edited)
        engine.delete(plain)  # Its recipe undone: nothing to write for it any more.
    assert engine.touched_since(seq, "recipe")[1] == {edited}


def test_what_was_linked_since_and_the_links_of_many(engine):
    with engine.operation("setup", "test"):
        subject = engine.create("Tag", {"name": "Lucie", "roles": ["Personne"]})
        a, b, c = (engine.create("Photo", {}) for _ in range(3))
    start = engine.event_seq()
    with engine.operation("name", "test") as op:
        engine.link("tagged", a, subject)
        engine.link("tagged", b, subject)
    assert engine.linked_since(start) == {a, b}
    assert [l.source for l in engine.links_from(("tagged", "rejected"), [a, b, c])] == [a, b]
    assert engine.links_from(("rejected",), [a]) == [] == engine.links_from(("tagged",), [])
    middle = engine.event_seq()
    assert engine.linked_since(middle) == set()
    engine.undo(op, "test")
    assert engine.linked_since(middle) == {a, b}  # Unlinked by the undo.
