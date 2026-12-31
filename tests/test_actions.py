from pathlib import Path

from photospaces.presentation.actions import (
    ACTIONS, ActionContext, ActionSpec, ActionSuggester, Invocation, SHARE, TIDY, remember,
)
from photospaces.core.member import MEMBER
from photospaces.core.rated import RATEABLE
from photospaces.presentation.targets import Checked

ALBUMS = (("a1", "Pour Mamie"), ("a2", "Été 2019"))
# What is in play (core/traits.in_play): photos shown, or the trash shown
# (its elements can only be put back; the checks do not reach there).
PHOTOS = frozenset({"Application", "Volumes", "Collecting", "Previewable", "Trashable",
                    "Member", "Checkable", "Rateable"})
TRASH = frozenset({"Application", "Volumes", "Collecting", "Bin", "Restorable", "Previewable"})


def texts(found):
    return [s.text for s in found]


def first(text, **context):
    found = ActionSuggester(ActionContext(**context)).suggest(text)
    return found[0] if found else None


def test_typed_words_find_the_action():
    assert first("corb", checked=2).invocation == Invocation("trash", "", "Mettre à la corbeille")
    assert first("suppr", checked=2).text == "Mettre à la corbeille"
    assert first("grand", checked=1).text == "Voir en grand"
    assert first("étoile", checked=1).text == "Noter : 3 étoiles"
    assert first("plus gros").text == "Agrandir le texte"


def test_the_argument_completes_the_action():
    found = ActionSuggester(ActionContext(checked=3, albums=ALBUMS)).suggest("album mam")
    assert texts(found)[:2] == ["Ajouter à « Pour Mamie »", "Nouvel album « mam »"]
    assert found[0].invocation == Invocation("album_add", "a1", "Ajouter à « Pour Mamie »")
    assert first("ete", checked=3, albums=ALBUMS).invocation.argument == "a2"  # Its name alone.
    new = first("nouvel album Vacances d'été", checked=3)
    assert new.invocation == Invocation("album_new", "Vacances d'été", "Nouvel album « Vacances d'été »")


def test_what_cannot_be_done_now_says_why():
    found = first("corbeille", checked=0)
    assert not found.enabled and found.detail == "cochez d'abord des photos"
    assert first("vider", traits=PHOTOS) is None  # The trash's actions only in the trash.
    assert first("vider", traits=TRASH, checks=False).text == "Vider la corbeille…"
    assert first("corbeille", traits=TRASH, checks=False).text != "Mettre à la corbeille"
    assert first("retirer de l'album", checked=1) is None  # No album shown.
    assert first("retirer album", checked=1, current_album=("a1", "Pour Mamie")).text == \
        "Retirer de l'album « Pour Mamie »"


def test_empty_field_recent_first_then_everything():
    history = [Invocation("album_add", "a1", "Ajouter à « Mamie »"), Invocation("rate", "2"),
               Invocation("album_add", "gone"), Invocation("album_new", "Été", "")]
    s = ActionSuggester(ActionContext(checked=1, albums=ALBUMS, traits=PHOTOS), history)
    found = s.suggest("")
    assert texts(found)[:3] == ["Ajouter à « Pour Mamie »", "Noter : 2 étoiles",
                                "Nouvel album « Été »"]  # Renamed; the deleted album is gone.
    assert found[0].detail == "récent"
    assert texts(found).count("Ajouter à « Pour Mamie »") == 1
    assert "Tout décocher" in texts(found) and "Vider la corbeille…" not in texts(found)


def test_history_keeps_each_once_most_recent_first():
    h = remember([], Invocation("trash"))
    h = remember(h, Invocation("rate", "3"))
    h = remember(h, Invocation("trash"))
    assert [i.action for i in h] == ["trash", "rate"]
    assert Invocation.from_dict(Invocation("album_add", "a1", "x").to_dict()) == \
        Invocation("album_add", "a1", "x")


def test_a_new_action_appears_by_itself(monkeypatch):
    spec = ActionSpec("print_proof", "Tirage d'épreuve", ("epreuve",), verb=SHARE)
    monkeypatch.setattr("photospaces.presentation.actions.ACTIONS", ACTIONS + [spec])
    assert first("epreu", checked=1).text == "Tirage d'épreuve"
    one = Checked((Path("a.jpg"),))
    assert spec in ActionSuggester(ActionContext(checked=1)).of_verb(SHARE, one)[None]  # In its verb's menu too.


def test_every_action_of_a_verb_is_in_its_menu_under_its_topic():
    """Whatever has a verb and a line somewhere is reached by its menu: nothing is
    listed elsewhere (2026-12-30)."""
    some = (("x", "X"),)
    context = ActionContext(checked=1, albums=some, current_album=some[0], everyone=some,
                            current_person=some[0], things=some, things_near=some, under_things=True, edited=True, person_to_confirm=True,
                            unseen=frozenset({"faces", "objects"}), places=some, in_place=True,
                            places_proposed=frozenset({"X"}), places_said=frozenset({"X"}), events=some,
                            current_event=some[0], events_proposed=frozenset({"X"}))
    suggester, one = ActionSuggester(context), Checked((Path("a.jpg"),))
    for spec in ACTIONS:
        if spec.verb is not None and "line" in spec.menus and spec.takes(one):
            assert spec in suggester.of_verb(spec.verb, one)[spec.topic], spec.id
    names = suggester.of_verb(TIDY, one)
    assert [t.title for t in names] == ["Dans un album", "Étoiles"]


def test_no_menu_names_an_action():
    """The menus and the bar say what the registry says: an action named there
    would be a second list, to keep up by hand."""
    import photospaces
    for name in ("presentation/menus.py", "quick/bar.py", "quick/menus.py"):
        source = (Path(photospaces.__file__).parent / name).read_text(encoding="utf-8")
        assert [a.id for a in ACTIONS if f'"{a.id}"' in source] == [], name


def test_each_trait_of_an_action_is_one_of_the_schema():
    from photospaces.core.traits import APPLICATION
    from photospaces.core.photolibrary import photo_schema
    known = set(photo_schema().traits) | {APPLICATION}
    assert {a.id: a.trait for a in ACTIONS if a.trait not in known} == {}
    program = {a.id for a in ACTIONS if a.trait == APPLICATION and a.targets}  # On members, by no trait: named here.
    assert program == {"open_with", "show_folder", "info"}


class FakeHost:
    """Records the verbs called, as the interface would do them."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def verb(*args):
            self.calls.append((name, *args))
            return "a1" if name == "do" else None  # What the gesture made.
        return verb


def test_an_action_does_what_it_says_on_its_target():
    from pathlib import Path
    from photospaces.presentation.actions import run
    from photospaces.presentation.targets import Checked
    host, target = FakeHost(), Checked((Path("a.jpg"), Path("b.jpg")))
    assert run(Invocation("rate", "2"), host, target) == Invocation("rate", "2")
    assert run(Invocation("album_add", "a2"), host, target).argument == "a2"
    assert host.calls == [("do", RATEABLE.rate, target.paths, 2), ("do", MEMBER.add, target.paths, "a2")]
    assert run(Invocation("undo"), host, target) is None  # Not something to repeat.


def test_a_new_album_asks_its_name_then_is_repeated_as_adding_to_it():
    from pathlib import Path
    from photospaces.presentation.actions import AskName, answered, find, question, run
    from photospaces.presentation.targets import Checked
    spec, target = find("album_new"), Checked((Path("a.jpg"),))
    asked = question(spec, Invocation("album_new"))
    assert isinstance(asked, AskName) and "1 photo" in asked.label(target)
    invocation = answered(Invocation("album_new"), "Été")
    assert question(spec, invocation) is None and invocation.label == "Nouvel album « Été »"
    kept = run(invocation, FakeHost(), target)
    assert (kept.action, kept.argument) == ("album_add", "a1")


def test_emptying_the_trash_asks_first_and_says_when_there_is_nothing():
    from photospaces.presentation.actions import AskConfirm, find, question
    asked = question(find("empty_trash"), Invocation("empty_trash"))
    assert isinstance(asked, AskConfirm)
    assert "3 éléments" in asked.text(ActionContext(trash_count=3))
    empty = first("vider", traits=TRASH, checks=False)
    assert not empty.enabled and empty.detail == "la corbeille est vide"
    assert first("vider", traits=TRASH, checks=False, trash_count=2).enabled


def test_each_verb_holds_its_actions_and_only_what_changes_nothing_takes_the_view():
    from photospaces.presentation.actions import LOOK, SHARE, VERBS
    from photospaces.presentation.targets import Shown
    assert {a.verb for a in ACTIONS} - {None} == set(VERBS)
    of_the_view = {a.id for a in ACTIONS if Shown in a.targets}
    assert of_the_view == {"large", "slideshow", "book", "map", "pdf", "print", "web", "check_all", "invert",
                           "copy_to", "zip", "cloud"}
    assert {a.verb for a in ACTIONS if a.id in of_the_view} == {LOOK, SHARE, None}


def test_an_action_refuses_a_target_it_does_not_take():
    from pathlib import Path
    from photospaces.presentation.actions import run
    from photospaces.presentation.targets import One, Shown
    host, view = FakeHost(), Shown((Path("a.jpg"), Path("b.jpg")))
    assert run(Invocation("trash"), host, view) is None and host.calls == []
    run(Invocation("trash"), host, One((Path("a.jpg"),)))
    assert host.calls == [("trash", (Path("a.jpg"),))]


def test_a_target_says_itself():
    from photospaces.presentation.targets import Band, Checked, One, OnScreen, Shown, Subject, Words
    face, camera = Words("visage", "visages", False), Words("appareil", "appareils", False)
    assert Checked((1, 2, 3)).text == "3 photos cochées" and Checked((1,), face).text == "1 visage coché"
    assert Checked((1, 2), face).title == "Visages cochés"
    assert [One((1,), w).text for w in (Words(), face, camera)] == ["Cette photo", "Ce visage", "Cet appareil"]
    assert OnScreen((1,)).text == "La photo affichée" == Shown((1,)).text
    assert Shown(tuple(range(1200)), name="Noël").text == "Les 1 200 photos affichées"
    assert Band((1, 2), name="18 janvier").text == "18 janvier : 2 photos"
    assert Subject(name="Corbeille").text == "Corbeille"


def test_an_action_offers_a_gesture_of_the_core_or_does_something_of_the_screen():
    """Never both, never neither; a gesture that takes something is given it."""
    for spec in ACTIONS:
        assert (spec.does is None) != (spec.run is None), spec.id
        if spec.does is not None and spec.does.takes:
            assert spec.given or spec.choices is not None or spec.free is not None, spec.id
