"""Where the values of an attribute come from (core/origins.py, docs/05 A14):
a projection read from the element, a fact of the universe, or a
computation done in the background, kept in a cache."""

from photospaces.core import Library, Query, View
from photospaces.core.attributes import parse_term
from photospaces.core.folding import fold
from photospaces.core.origins import ORIGINS, Computed, Projection
from photospaces.core.search import LabelCriterion, NameCriterion
from photospaces.core.suggest import Suggester
from photospaces.core.views import AllSource, LibraryResolver
from photospaces.core.photolibrary import photo_schema
from photospaces.engine import Trait
from photospaces.engine.model import Field, ObjectType


def names(elements):
    return sorted(e.name for e in elements)


def test_a_condition_is_on_its_attribute_not_on_its_class(photos, monkeypatch):
    """A text condition on another attribute than the file's name."""
    monkeypatch.setitem(ORIGINS, "Moody.mood", Projection(
        lambda e: fold("gaie" if "0001" in e.name else "triste")))
    lib = Library()
    lib.open_folder(photos)
    mood = NameCriterion("gai", "Moody.mood", "Humeur")
    assert mood.label == "Humeur : gai" and mood != NameCriterion("gai")
    assert names(View(AllSource(), Query((mood,))).elements(lib)) == ["IMG_0001.jpg"]
    # Two attributes: AND, even with the same data type.
    both = Query((NameCriterion("img"), mood, NameCriterion("clip")))
    assert names(View(AllSource(), both).elements(lib)) == ["IMG_0001.jpg"]
    assert parse_term("gai") == NameCriterion("gai")  # Typed text is still a name.


def detected(path):
    """A fake analysis: what it « sees » in each file."""
    return ("voiture", "arbre") if path.name in ("IMG_0001.jpg", "IMG_0003.jpg") else ("arbre",)


def test_a_computed_attribute_matches_what_was_analysed(photos, monkeypatch):
    analysis = Computed("Analyse des photos", detected)
    monkeypatch.setitem(ORIGINS, "Detected.objects", analysis)
    lib = Library()
    lib.open_folder(photos)
    car = LabelCriterion("Voiture", "Detected.objects", "Contient")
    view = View(AllSource(), Query((car,)))
    assert view.elements(lib) == []  # Nothing analysed yet: nothing found, no error.
    pending = analysis.pending(lib.elements())
    assert len(pending) == len(lib.elements())
    analysis.apply([(p, detected(p)) for p in pending[:2]])  # A first batch.
    assert len(analysis.pending(lib.elements())) == len(pending) - 2
    analysis.apply([(p, detected(p)) for p in pending[2:]])
    assert names(view.elements(lib)) == ["IMG_0001.jpg", "IMG_0003.jpg"]
    assert lib.engine.get(lib.elements()[0].id).attributes.get("objects") is None  # Never stored.

    # Declared in the schema, it is offered with the values found so far.
    schema = photo_schema().add(
        Trait("Detected", (Field("objects", "list", data="labels", label="Contient",
                                 words=("contient", "objet"), stored=False),)),
        ObjectType("Media", "Element", ("Datable", "Rateable", "Locatable", "Detected")),
    )
    s = Suggester(lib.elements(), resolver=LibraryResolver(lib), schema=schema)
    assert "Contient : …" in [x.text for x in s.suggest("")]
    assert [(x.text, x.count) for x in s.suggest("Contient : ")] == [
        ("Contient : arbre", len(lib.elements())), ("Contient : voiture", 2)]
