from photospaces.core import Kind, Library
from photospaces.core.search import (
    DateCriterion, ExtensionCriterion, FolderCriterion, KindCriterion, NameCriterion,
    Not,
)
from photospaces.core.attributes import parse_term
from photospaces.core.attributes import DATA_TYPES, DataType
from photospaces.core.suggest import Suggester, Suggestion
from photospaces.core.photolibrary import photo_schema
from photospaces.engine import Trait
from photospaces.engine.model import Field, ObjectType


def suggester(photos):
    lib = Library()
    lib.open_folder(photos)
    return Suggester(lib.elements())


def texts(found):
    return [s.text for s in found]


def readings(found):
    return [(s.criterion, s.count) for s in found]


def test_empty_field_lists_the_kinds_of_filters(photos):
    found = suggester(photos).suggest("")
    assert texts(found) == ["Dossier : …", "Année : …", "Mois : …", "Type : …", "Nom : …"]
    assert all(s.criterion is None for s in found)
    assert found[0].fill == "Dossier : " and found[0].detail == "3 valeurs"


def test_a_kind_of_filter_is_found_by_its_first_letters(photos):
    s = suggester(photos)
    assert texts(s.suggest("dos"))[0] == "Dossier : …"
    assert texts(s.suggest("ann"))[0] == "Année : …"
    assert texts(s.suggest("-typ"))[0] == "Sauf type : …"
    assert s.suggest("-typ")[0].fill == "-Type : "


def test_values_of_one_kind_of_filter(photos):
    s = suggester(photos)
    root = photos.resolve()
    assert readings(s.suggest("Dossier : bret")) == [(FolderCriterion(root / "2024 Bretagne"), 3)]
    assert readings(s.suggest("dossier:")) == [(FolderCriterion(root), 7),
                                               (FolderCriterion(root / "Noël"), 4),
                                               (FolderCriterion(root / "2024 Bretagne"), 3)]
    assert readings(s.suggest("Année : 2024")) == [(DateCriterion.year(2024), 3)]
    assert readings(s.suggest("Mois : juil")) == [(DateCriterion.month(2024, 7), 3)]
    types = readings(s.suggest("Type : "))
    assert types[:2] == [(KindCriterion(Kind.PHOTO), 5), (KindCriterion(Kind.VIDEO), 1)]
    assert (ExtensionCriterion(".pdf"), 1) in types
    assert readings(s.suggest("Nom : sap")) == [(NameCriterion("sap"), 1)]


def test_free_text_offers_values_of_every_kind(photos):
    s = suggester(photos)
    root = photos.resolve()
    assert readings(s.suggest("vid")) == [(KindCriterion(Kind.VIDEO), 1), (NameCriterion("vid"), 0)]
    assert readings(s.suggest("bret")) == [(FolderCriterion(root / "2024 Bretagne"), 3),
                                           (NameCriterion("bret"), 0)]
    assert readings(s.suggest("noel"))[0] == (FolderCriterion(root / "Noël"), 4)  # No accent.
    assert readings(s.suggest("jp"))[0] == (ExtensionCriterion(".jpg"), 5)
    assert readings(s.suggest("juillet 2024"))[0] == (DateCriterion.month(2024, 7), 3)
    assert readings(s.suggest("-vid"))[0] == (Not(KindCriterion(Kind.VIDEO)), 1)


class Albums:
    """What the library would tell of these albums."""

    def __init__(self, members):
        self.found = {k: frozenset(v) for k, v in members.items()}

    def members(self, condition):
        return self.found.get(getattr(condition, "collection_id", None), frozenset())


class MoodType(DataType):
    name = "mood"

    def values(self, s, attribute, level):
        return [Suggestion(NameCriterion("x"), 1, label="Humeur : gaie")]


def test_a_new_kind_of_filter_appears_by_itself(photos, monkeypatch):
    """A field declared with a data type in the schema: offered by itself."""
    monkeypatch.setitem(DATA_TYPES, "mood", MoodType())
    schema = photo_schema().add(
        Trait("Moody", (Field("mood", data="mood", label="Humeur", words=("humeur",), stored=False),)),
        ObjectType("Media", "Element", ("Datable", "Rateable", "Locatable", "Moody")),
    )
    lib = Library()
    lib.open_folder(photos)
    s = Suggester(lib.elements(), schema=schema)
    assert "Humeur : …" in texts(s.suggest(""))
    assert texts(s.suggest("Humeur : "))[0] == "Humeur : gaie"
    assert "Humeur : …" not in texts(Suggester(lib.elements()).suggest(""))  # Not declared there.


def test_extension_criterion():
    assert parse_term(".HEIC") == ExtensionCriterion(".heic")
    assert ExtensionCriterion(".pdf").label == "Type : .pdf"


def test_collections_are_a_kind_of_filter(photos):
    from photospaces.core import CollectionCriterion

    lib = Library()
    lib.open_folder(photos)
    root = photos.resolve()
    album = CollectionCriterion("a1", "Pour Mamie", True)
    empty = CollectionCriterion("a2", "Vide", True)
    albums = Albums({"a1": {root / "Noël" / "Sapin.jpg", root / "Noël" / "clip.mp4"}})
    s = Suggester(lib.elements(), [album, empty], resolver=albums)
    assert "Collection : …" in texts(s.suggest(""))
    assert readings(s.suggest("album:")) == [(album, 2)]  # Empty collections are not offered.
    assert readings(s.suggest("mamie"))[0] == (album, 2)
    assert texts(s.suggest("-mamie"))[0] == "Sauf album : Pour Mamie"


def test_rules_are_offered_without_a_count(photos):
    from photospaces.core import CollectionCriterion

    lib = Library()
    lib.open_folder(photos)
    root = photos.resolve()
    album = CollectionCriterion("a1", "Pour Mamie", True)
    rule = CollectionCriterion("r1", "Vacances", False)  # Not computed: a whole search.
    s = Suggester(lib.elements(), [album, rule], resolver=Albums({"a1": {root / "Noël" / "Sapin.jpg"}}))
    assert readings(s.suggest("Collection : ")) == [(album, 1), (rule, None)]
    assert readings(s.suggest("vacan"))[0] == (rule, None)
