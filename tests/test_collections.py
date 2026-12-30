"""Collections in the universe (migration step 3): albums contain elements,
rules keep their criteria, both held by the space."""

import json
from pathlib import Path
from datetime import date

import pytest

from photospaces.core import (
    CollectionCriterion, CollectionSource, DateCriterion, FolderCriterion, Index, Kind, KindCriterion,
    Library, NameCriterion, Not, Query, View,
)
from photospaces.core.collections import default_data_dir
from photospaces.core.subjects import NAMED, REMOVABLE
from photospaces.core.search import ExtensionCriterion, query_from_list, query_to_list
from photospaces.core.photolibrary import open_universe
from photospaces.engine.engine import HOLDS

from conftest import snapshot_tree


def names(elements):
    return sorted(e.name for e in elements)


@pytest.fixture
def lib(photos):
    library = Library()
    library.open_folder(photos)
    return library


@pytest.fixture
def universe(tmp_path):
    def open_():
        return open_universe(tmp_path / "data", tmp_path / "cache")
    return open_


def files(photos, *relative):
    return [photos.resolve() / r for r in relative]


def test_query_round_trip(tmp_path):
    query = Query((
        NameCriterion("sapin"), DateCriterion.month(2024, 7), DateCriterion.day(date(2024, 7, 14)),
        FolderCriterion(tmp_path / "Noël"), KindCriterion(Kind.VIDEO), ExtensionCriterion(".heic"),
        Not(NameCriterion("lzn")),
    ))
    assert query_from_list(json.loads(json.dumps(query_to_list(query)))) == query


def test_album_contains_elements_in_order(lib, photos):
    sapin, clip = lib.ids_of(files(photos, "Noël/Sapin.jpg", "Noël/clip.mp4"))
    album = lib.collections.create_album("Noël 2023", [sapin]).id
    lib.collections.add(album, [clip, sapin])  # Already in: not twice.
    assert lib.collections.get(album).members == (sapin, clip)
    view = View(CollectionSource(album, "Noël 2023"))
    assert names(view.elements(lib)) == ["Sapin.jpg", "clip.mp4"]
    lib.collections.remove(album, [clip])  # Out of the album only.
    assert names(view.elements(lib)) == ["Sapin.jpg"]
    assert lib.get(photos.resolve() / "Noël" / "clip.mp4") is not None


def test_collections_are_held_by_the_space(lib):
    album = lib.collections.create_album("A").id
    rule = lib.collections.create_rule("R", Query((KindCriterion(Kind.PHOTO),))).id
    held = {link.target for link in lib.engine.links(HOLDS, source=lib.engine.space)}
    assert {album, rule} <= held
    assert lib.engine.get(rule).type == "SavedSearch"
    assert [c.name for c in lib.collections] == ["A", "R"]


def test_album_survives_a_restart(photos, universe):
    engine = universe()
    lib = Library(engine=engine)
    lib.open_folder(photos)
    album = lib.collections.create_album("Noël", lib.ids_of(files(photos, "Noël/Sapin.jpg"))).id
    engine.close()
    engine = universe()
    again = Library(engine=engine)
    again.open_folder(photos)
    assert names(View(CollectionSource(album)).elements(again)) == ["Sapin.jpg"]
    engine.close()


def test_album_follows_the_element_through_the_trash(lib, photos):
    (sapin,) = files(photos, "Noël/Sapin.jpg")
    album = lib.collections.create_album("A", lib.ids_of([sapin])).id
    view = View(CollectionSource(album))
    entries = lib.trash([sapin]).entries
    lib.refresh(photos.resolve())
    assert view.elements(lib) == []
    lib.restore(entries)
    assert names(view.elements(lib)) == ["Sapin.jpg"]


def test_an_album_keeps_an_element_whose_file_vanished(lib, photos):
    (sapin,) = files(photos, "Noël/Sapin.jpg")
    (element,) = lib.ids_of([sapin])
    album = lib.collections.create_album("A", [element]).id
    sapin.unlink()
    lib.refresh(photos.resolve())
    assert lib.engine.get(element) is not None
    assert lib.collections.get(album).members == (element,)  # Shown again if the file comes back.


def test_rule_finds_photos_by_itself(lib, photos):
    rule = lib.collections.create_rule("Été 2024", Query((DateCriterion.year(2024),))).id
    assert names(View(CollectionSource(rule)).elements(lib)) == ["IMG_0001.jpg", "IMG_0002.jpg",
                                                                  "IMG_0003.jpg"]
    checked = lib.collections.create_rule("Cochées de 2024", Query((DateCriterion.year(2024),)),
                                          base="checked").id
    lib.selection.set_checked(photos.resolve() / "2024 Bretagne" / "IMG_0002.jpg", True)
    assert names(View(CollectionSource(checked)).elements(lib)) == ["IMG_0002.jpg"]


def test_every_change_is_undone_through_the_journal(lib, photos):
    store, engine = lib.collections, lib.engine
    created = store.create_album("Brouillon", lib.ids_of(files(photos, "Noël/Sapin.jpg")))
    album = created.id
    renamed = NAMED.rename(lib, [album], "  Vacances ")
    assert store.get(album).name == "Vacances"
    assert NAMED.rename(lib, [album], "Vacances").operation is None  # Nothing to change.
    before = store.get(album)
    deleted = REMOVABLE.delete(lib, [album])
    assert store.get(album) is None and lib.get(photos.resolve() / "Noël" / "Sapin.jpg")
    engine.undo(deleted.operation, lib.author)
    assert store.get(album) == before  # Same identity, same photos.
    engine.undo(renamed.operation, lib.author)
    assert store.get(album).name == "Brouillon"
    ops = engine.db.execute("SELECT author_kind FROM operation WHERE id = ?", (created.operation,))
    assert ops.fetchone()[0] == "human"


def test_no_write_in_the_photo_folders(photos, universe):
    before = snapshot_tree(photos)
    engine = universe()
    lib = Library(engine=engine)
    lib.open_folder(photos)
    album = lib.collections.create_album("A", lib.ids_of(files(photos, "Noël/Sapin.jpg"))).id
    lib.collections.create_rule("R", Query((KindCriterion(Kind.PHOTO),)))
    NAMED.rename(lib, [album], "B")
    REMOVABLE.delete(lib, [album])
    engine.close()
    assert snapshot_tree(photos) == before


def test_data_dir_override(monkeypatch, tmp_path):
    monkeypatch.setenv("PHOTOSPACES_DATA_DIR", str(tmp_path))
    assert default_data_dir() == tmp_path


def test_collection_as_a_filter(lib, photos):
    from photospaces.core import AllSource, FolderSource

    root = photos.resolve()
    sapin, clip, img1 = lib.ids_of(files(photos, "Noël/Sapin.jpg", "Noël/clip.mp4",
                                         "2024 Bretagne/IMG_0001.jpg"))
    a = lib.collections.create_album("A", [sapin, clip]).id
    b = lib.collections.create_album("B", [img1]).id
    in_a, in_b = CollectionCriterion(a, "A"), CollectionCriterion(b, "B")

    def found(*criteria, source=AllSource()):
        return names(View(source, Query(criteria)).elements(lib))

    assert found(in_a) == ["Sapin.jpg", "clip.mp4"]
    assert found(in_a, in_b) == ["IMG_0001.jpg", "Sapin.jpg", "clip.mp4"]  # OR between collections.
    assert found(in_a, KindCriterion(Kind.VIDEO)) == ["clip.mp4"]  # AND with other kinds.
    assert found(in_a, source=FolderSource(root / "2024 Bretagne")) == []
    assert "Sapin.jpg" not in found(Not(in_a))
    lib.collections.add(b, [sapin])  # Follows the album as it changes.
    assert found(in_b) == ["IMG_0001.jpg", "Sapin.jpg"]
    assert query_from_list(query_to_list(Query((Not(in_a),)))) == Query((Not(in_a),))


def test_rule_using_a_collection_and_itself(lib, photos):
    album = lib.collections.create_album("A", lib.ids_of(files(photos, "Noël/Sapin.jpg",
                                                               "Noël/clip.mp4"))).id
    rule = lib.collections.create_rule("Photos de A", Query((CollectionCriterion(album, "A"),
                                                              KindCriterion(Kind.PHOTO)))).id
    assert names(View(CollectionSource(rule)).elements(lib)) == ["Sapin.jpg"]
    loop = lib.collections.create_rule("Boucle", Query()).id
    lib.collections.set_query(loop, Query((CollectionCriterion(loop, "Boucle"),)))
    assert View(CollectionSource(loop)).elements(lib) == []  # No endless loop.


# -- the POC's collections.json, taken up once -----------------------------------------


def write_poc_file(data, photos, rule_query):
    root = photos.resolve()
    data.mkdir(parents=True, exist_ok=True)
    (data / "collections.json").write_text(json.dumps({"version": 1, "collections": [
        {"id": "0123456789abcdef0123456789abcdef", "name": "Noël", "kind": "album", "parent": None,
         "paths": [str(root / "Noël" / "clip.mp4"), str(root / "Noël" / "Sapin.jpg")]},
        {"id": "fedcba9876543210fedcba9876543210", "name": "Vidéos de Noël", "kind": "rule",
         "parent": None, "query": query_to_list(rule_query), "base": "all"},
    ]}), encoding="utf-8")


def test_poc_collections_are_taken_up_once(photos, universe, tmp_path):
    data = tmp_path / "data"
    album_id = "0123456789abcdef0123456789abcdef"
    rule_query = Query((CollectionCriterion(album_id, "Noël"), KindCriterion(Kind.VIDEO)))
    write_poc_file(data, photos, rule_query)
    poc_file = (data / "collections.json").read_bytes()
    engine = universe()
    lib = Library(Index(tmp_path / "index.sqlite"), engine=engine, poc_data=data)
    lib.open_folder(photos)
    album = lib.collections.get(album_id)
    assert album.name == "Noël"
    assert [e.name for e in lib.elements_of(album.members)] == ["clip.mp4", "Sapin.jpg"]
    rule = lib.collections.get("fedcba9876543210fedcba9876543210")
    assert rule.query == rule_query  # Its criterion still names the album.
    assert names(View(CollectionSource(rule.id)).elements(lib)) == ["clip.mp4"]
    taken = engine.db.execute("SELECT DISTINCT author_kind FROM operation WHERE name LIKE '%POC%' "
                              "OR name LIKE 'Nouvel%'").fetchall()
    assert taken == [("system",)]

    REMOVABLE.delete(lib, [album_id])  # The person changes their mind.
    lib.index.close()
    engine.close()
    engine = universe()
    again = Library(Index(tmp_path / "index.sqlite"), engine=engine, poc_data=data)
    again.open_folder(photos)
    assert again.collections.get(album_id) is None  # Not taken up a second time.
    assert (data / "collections.json").read_bytes() == poc_file  # Never written, never erased.
    again.index.close()
    engine.close()


def test_a_source_says_what_the_interface_asks_of_it(lib, photos):
    from photospaces.core import AllSource, CheckedSource, FolderCriterion, FolderSource, TrashSource
    year = Query((DateCriterion.year(2024),))
    assert AllSource().tag(lib) is None and AllSource().as_rule(lib, year) == ("all", year)
    assert CheckedSource().as_rule(lib, year) == ("checked", year)
    folder = FolderSource(photos.resolve() / "Noël")
    assert folder.tag(lib) == "Dossier : Noël"
    base, query = folder.as_rule(lib, year)  # The folder becomes a criterion.
    assert base == "all" and FolderCriterion(folder.folder) in query.criteria
    trash = TrashSource()
    assert trash.in_trash and trash.as_rule(lib, year) is None and "vide" in trash.empty_text(lib)
    rule = lib.collections.create_rule("Été", year, base="recent").id
    album = lib.collections.create_album("Mamie", []).id
    assert CollectionSource(rule).tag(lib) == "Règle : Été"
    assert CollectionSource(rule).as_rule(lib, Query()) == ("recent", year)  # A rule refined.
    assert CollectionSource(album).tag(lib) == "Album : Mamie"
    assert CollectionSource(album).as_rule(lib, year) is None  # An album is not a search.
    assert CollectionSource(album).collection_id == album and AllSource().collection_id is None


def test_a_query_follows_its_collections_renamed_or_deleted(lib):
    from photospaces.core import CollectionCriterion
    from photospaces.core.search import NameCriterion, Not
    store = lib.collections
    album = store.create_album("Mamie", []).id
    other = store.create_album("Noël", []).id
    query = Query((CollectionCriterion(album, "Mamie"), Not(CollectionCriterion(other, "Noël")),
                   NameCriterion("img")))
    assert query.follows_collections and not Query((NameCriterion("img"),)).follows_collections
    NAMED.rename(lib, [album], "Mamie et Papi")
    REMOVABLE.delete(lib, [other])
    followed = query.followed(store)
    assert [c.label for c in followed.criteria] == ["Album : Mamie et Papi", "Nom : img"]
    class Resolver:
        def members(self, condition):
            return frozenset({Path("/x.jpg")})
    bound = followed.expression.bound(Resolver())
    assert bound.parts[0].members == {Path("/x.jpg")}  # The album: a fact, filled in.
    assert bound.parts[1] == NameCriterion("img")  # The name: read on each element.


def test_every_kind_of_criterion_is_saved_and_read_back():
    from datetime import date
    from photospaces.core.search import (
        SAVED, All, Any, ChoiceCriterion, CollectionCriterion, TagCriterion, Expression, DateCriterion, ExtensionCriterion, FolderCriterion,
        Kind, KindCriterion, LabelCriterion, NameCriterion, Not, PersonCriterion, RatingCriterion, ThingCriterion,
        criterion_from_dict, criterion_to_dict,
    )
    examples = [NameCriterion("img"), DateCriterion(date(2024, 1, 1), date(2024, 12, 31), "2024", "Année"),
                FolderCriterion(Path("/p/Noël")), KindCriterion(Kind.VIDEO), ExtensionCriterion(".heic"),
                CollectionCriterion("c1", "Mamie", False), RatingCriterion(2), PersonCriterion("p1", "Mamie"), ThingCriterion("t1", "Bateau"),
                Not(RatingCriterion(1)), LabelCriterion("voiture", "Detected.objects", "Contient"),
                NameCriterion("gaie", "Moody.mood", "Humeur"), ChoiceCriterion("NIKON Z 5", "Captured.camera", "Appareil"),
                TagCriterion("l1", "Cancale"),
                All((Any((KindCriterion(Kind.PHOTO), ExtensionCriterion(".mp4"))), Not(NameCriterion("x")))),
                Any((All((RatingCriterion(3), NameCriterion("a"))), NameCriterion("b")))]
    assert {type(c).saved_as for c in examples} == set(SAVED)  # Each kind has its example here.
    for criterion in examples:
        back = criterion_from_dict(criterion_to_dict(criterion))
        assert back == criterion and back.label == criterion.label
    # A new kind of expression must say how it is saved (the abstract ones apart).
    def kinds(cls):
        for sub in cls.__subclasses__():
            yield sub
            yield from kinds(sub)
    unsaved = {k.__name__ for k in kinds(Expression) if not k.saved_as}
    assert unsaved == {"Condition", "_Combination", "Bound"}
    assert criterion_to_dict(NameCriterion("x")) == {"name": "x"}  # The format of saved rules is kept.


def test_a_caption_is_on_the_link_and_is_undone(lib, photos):
    sapin, clip = lib.ids_of(files(photos, "Noël/Sapin.jpg", "Noël/clip.mp4"))
    store = lib.collections
    noel = store.create_album("Noël", [sapin, clip]).id
    other = store.create_album("Sapins", [sapin]).id
    op = store.set_caption(noel, sapin, "  Le sapin de mamie ").operation
    assert store.captions(noel) == {sapin: "Le sapin de mamie"}
    assert store.captions(other) == {}  # The same photo says nothing elsewhere.
    assert store.set_caption(noel, sapin, "Le sapin de mamie").operation is None
    assert store.set_caption(other, clip, "pas dans l'album").operation is None
    store.set_caption(noel, sapin, "Le sapin")
    assert store.captions(noel) == {sapin: "Le sapin"}
    store.set_caption(noel, sapin, "")  # Taken away.
    assert store.captions(noel) == {}
    assert store.get(noel).members == (sapin, clip)  # The order is untouched.
    lib.engine.undo(lib.engine.last_operation(), "test")
    assert store.captions(noel) == {sapin: "Le sapin"}
    assert op is not None


def test_an_album_keeps_several_views(lib, photos):
    store = lib.collections
    sapin, = lib.ids_of(files(photos, "Noël/Sapin.jpg"))
    noel = store.create_album("Noël", [sapin], shown={"presentation": "slideshow", "seconds": 8,
                                                       "grouping": ""}).id
    store.present(noel, "book", template="book-two", grouping="Datable.taken_at/month")
    store.present(noel, "slideshow", seconds=12, grouping="")
    assert store.get(noel).views == {"slideshow": {"seconds": 12, "grouping": ""},
                                     "book": {"template": "book-two", "grouping": "Datable.taken_at/month"}}


def test_the_single_view_of_the_first_days_is_still_read(lib):
    store = lib.collections
    with lib.engine.operation("old", "test") as _:
        old = lib.engine.create("Album", {"name": "Vieux", "presentation": "slideshow", "seconds": 8,
                                          "grouping": "Datable.taken_at/day"})
        lib.engine.link(HOLDS, lib.engine.space, old)
    assert store.get(old).views == {"slideshow": {"seconds": 8, "grouping": "Datable.taken_at/day"}}
    store.present(old, "book", template="book-one", grouping="")
    obj = lib.engine.get(old)
    assert "presentation" not in obj.attributes and set(store.get(old).views) == {"slideshow", "book"}
