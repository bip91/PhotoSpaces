"""Migration step 7: verbs, filters and edit operations are declared by traits."""

from photospaces.core import Library, traits
from photospaces.presentation.actions import ACTIONS, ActionContext, ActionSpec, ActionSuggester
from photospaces.core.edits import OPERATIONS, operations_of
from photospaces.core.attributes import DATA_TYPES, DataType, attributes
from photospaces.core.suggest import Suggester, Suggestion
from photospaces.engine.model import Field
from photospaces.core.search import NameCriterion
from photospaces.core.views import AllSource, TrashSource
from photospaces.core.photolibrary import memory_universe, photo_schema
from photospaces.engine import ObjectType, Trait


def library(photos, schema=None):
    lib = Library(engine=memory_universe(schema) if schema else None)
    lib.open_folder(photos)
    return lib


def named(lib, photos, *names):
    root = photos.resolve()
    return [e for e in lib.elements() if e.path.relative_to(root).as_posix() in names]


def offered(lib, elements, checked=1):
    context = ActionContext(checked=checked, traits=traits.in_play(lib, elements))
    return {s.spec_id for s in ActionSuggester(context).all()}


def facets(lib, elements):
    found = Suggester(elements, traits=traits.element_traits(lib, elements),
                      schema=lib.engine.schema).suggest("")
    return [s.text for s in found]


def test_every_declaration_names_a_trait_of_the_schema():
    schema = photo_schema()
    for trait in [a.trait for a in ACTIONS] + [a.trait for a in attributes(schema)] + \
            [op.trait for op in OPERATIONS.values()]:
        assert trait == traits.APPLICATION or trait in schema.traits


def test_objects_in_play_bring_their_traits(photos):
    lib = library(photos)
    sapin = named(lib, photos, "Noël/Sapin.jpg")
    in_play = traits.in_play(lib, sapin, AllSource())
    # The photo, its file, the container shown, the space, the application.
    assert {"Datable", "Rateable", "Editable", "Stored", "Checkable", "Volumes",
            "Collecting", traits.APPLICATION} <= in_play
    assert "Bin" not in in_play and "Bin" in traits.in_play(lib, (), TrashSource())


def test_an_element_in_the_trash_can_only_be_put_back(photos):
    lib = library(photos)
    sapin = named(lib, photos, "Noël/Sapin.jpg")
    lib.trash([sapin[0].path])
    trashed = [e for _, e in lib.trashed()]
    in_play = traits.in_play(lib, trashed, TrashSource())
    assert {"Restorable", "Bin"} <= in_play
    assert not {"Rateable", "Checkable", "Trashable", "Member"} & in_play


def test_a_document_is_not_rated_but_goes_to_the_trash(photos):
    lib = library(photos)
    document = named(lib, photos, "Noël/menu.pdf")
    assert "rate" not in offered(lib, document)
    assert {"trash", "album_new", "large", "check_all", "bigger"} <= offered(lib, document)
    photo = named(lib, photos, "Noël/Sapin.jpg")
    assert "rate" in offered(lib, photo)
    assert "rate" in offered(lib, document + photo)  # One of them has it.


def test_filters_follow_the_traits_of_the_elements_shown(photos):
    lib = library(photos)
    assert facets(lib, named(lib, photos, "Noël/menu.pdf")) == ["Dossier : …", "Type : …", "Nom : …"]
    assert "Année : …" in facets(lib, named(lib, photos, "Noël/Sapin.jpg"))


def test_edit_operations_belong_to_editable():
    assert "resize" in operations_of(frozenset({"Editable"}))
    assert operations_of(frozenset({"Datable"})) == {}


def test_adding_a_trait_is_enough_for_its_verbs_and_filters(photos, monkeypatch):
    """A new trait on photos, with a verb and a filter that name it: they
    appear for photos, and not for a document."""
    schema = photo_schema().add(
        Trait("Printable", (Field("size", data="print", label="Tirage", words=("tirage",),
                                  stored=False),)),
        ObjectType("Photo", "Media", ("Editable", "Printable")),
    )
    verb = ActionSpec("print_proof", "Tirage d'épreuve", "Sortir", ("tirage",), trait="Printable")

    class PrintType(DataType):
        name = "print"

        def values(self, s, attribute, level):
            return [Suggestion(NameCriterion("x"), 1, label="Tirage : 10×15")]
    monkeypatch.setattr("photospaces.presentation.actions.ACTIONS", ACTIONS + [verb])
    monkeypatch.setitem(DATA_TYPES, "print", PrintType())
    lib = library(photos, schema)
    photo = named(lib, photos, "Noël/Sapin.jpg")
    document = named(lib, photos, "Noël/menu.pdf")
    assert "print_proof" in offered(lib, photo) and "print_proof" not in offered(lib, document)
    assert "Tirage : …" in facets(lib, photo) and "Tirage : …" not in facets(lib, document)


def test_a_photo_shows_its_traits_and_where_they_come_from(photos):
    lib = library(photos)
    (photo,) = named(lib, photos, "Noël/Sapin.jpg")
    found = dict(traits.provenance(lib, photo))
    assert found["Editable"] == "c'est une photo"
    assert found["Datable"] == "c'est une photo ou une vidéo"
    assert found["Trashable"] == "c'est un élément"
    assert found["Stored"] == "son fichier"
    (document,) = named(lib, photos, "Noël/menu.pdf")
    assert "Datable" not in dict(traits.provenance(lib, document))


def test_a_recipe_only_goes_to_editable_elements(photos):
    """Resizing the checked photos with a video among them: the video is left
    alone (its type has no ``Editable``), the photo is edited."""
    from photospaces.core import Recipe, Resize

    lib = library(photos)
    (photo,) = (e.path for e in named(lib, photos, "Noël/Sapin.jpg"))
    (video,) = (e.path for e in named(lib, photos, "Noël/clip.mp4"))
    recipe = Recipe().with_operation(Resize(640))
    assert lib.edits.put({photo: recipe, video: recipe}) is not None
    assert lib.edits.get(photo) == recipe and not lib.edits.get(video)
    assert lib.edits.put({video: recipe}) is None
