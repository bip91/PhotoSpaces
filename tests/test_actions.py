from photospaces.core.actions import (
    ACTIONS, ActionContext, ActionSpec, ActionSuggester, Invocation, remember,
)

ALBUMS = (("a1", "Pour Mamie"), ("a2", "Été 2019"))


def texts(found):
    return [s.text for s in found]


def first(text, **context):
    found = ActionSuggester(ActionContext(**context)).suggest(text)
    return found[0] if found else None


def test_typed_words_find_the_action():
    assert first("corb", checked=2).invocation == Invocation("trash", "", "Mettre à la corbeille")
    assert first("suppr", checked=2).text == "Mettre à la corbeille"
    assert first("grand", checked=1).text == "Voir en grand"
    assert first("étoile", checked=1).text == "Marquer comme préférées ★"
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
    assert first("vider") is None  # The trash's actions only in the trash.
    assert first("vider", trash_mode=True).text == "Vider la corbeille…"
    assert first("retirer de l'album", checked=1) is None  # No album shown.
    assert first("retirer album", checked=1, current_album=("a1", "Pour Mamie")).text == \
        "Retirer de l'album « Pour Mamie »"


def test_empty_field_recent_first_then_everything():
    history = [Invocation("album_add", "a1", "Ajouter à « Mamie »"), Invocation("favorite"),
               Invocation("album_add", "gone"), Invocation("album_new", "Été", "")]
    s = ActionSuggester(ActionContext(checked=1, albums=ALBUMS), history)
    found = s.suggest("")
    assert texts(found)[:3] == ["Ajouter à « Pour Mamie »", "Marquer comme préférées ★",
                                "Nouvel album « Été »"]  # Renamed; the deleted album is gone.
    assert found[0].detail == "récent"
    assert texts(found).count("Ajouter à « Pour Mamie »") == 1
    assert "Tout décocher" in texts(found) and "Vider la corbeille…" not in texts(found)


def test_history_keeps_each_once_most_recent_first():
    h = remember([], Invocation("trash"))
    h = remember(h, Invocation("favorite"))
    h = remember(h, Invocation("trash"))
    assert [i.action for i in h] == ["trash", "favorite"]
    assert Invocation.from_dict(Invocation("album_add", "a1", "x").to_dict()) == \
        Invocation("album_add", "a1", "x")


def test_a_new_action_appears_by_itself(monkeypatch):
    spec = ActionSpec("print", "Imprimer", "Sortir", ("tirage",))
    monkeypatch.setattr("photospaces.core.actions.ACTIONS", ACTIONS + [spec])
    assert first("tira", checked=1).text == "Imprimer"
