"""The action line: typed, chosen from the history, or from the menu."""

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from photospaces.core.actions import Invocation

from test_ui_collections import check, window  # noqa: F401  (fixture)
from test_ui_window import app, names  # noqa: F401


def run_typed(w, text):
    line = w.actions.action_line
    line.input.setFocus()
    # QTest cannot type « É »: set the text, as typing would.
    line.input.setText(text)
    line.input.textEdited.emit(text)
    assert line.popup().isVisible()
    first = line.popup().item(0).text()
    QTest.keyClick(line.input, Qt.Key.Key_Return)
    return first


def test_typed_action_makes_an_album_then_repeat_it(window):
    w, root, answers = window
    check(w, root / "Vacances" / "a.jpg")
    assert run_typed(w, "nouvel album Été") == "Nouvel album « Été »"
    (album,) = w.library.collections.albums()
    assert album.name == "Été" and w.library.elements_of(album.members) == [w.library.get(root / "Vacances" / "a.jpg")]
    assert w.actions.action_line.input.text() == ""
    # Remembered as « add to Été »: repeated with other photos checked.
    repeat = w.actions.action_line.repeat_button
    assert w.actions.action_line._repeat_text == "Répéter : Ajouter à « Été »"
    check(w, root / "Noël" / "c.jpg")
    repeat.click()
    assert w.library.elements_of(w.library.collections.get(album.id).members)[-1].path == root / "Noël" / "c.jpg"


def test_an_action_that_needs_photos_says_so(window):
    w, root, answers = window
    w.controller.clear_selection()
    line = w.actions.action_line
    line.input.setFocus()
    QTest.keyClicks(line.input, "corbeille")
    suggestion = line.popup().current_suggestion()
    assert not suggestion.enabled and suggestion.detail == "cochez d'abord des photos"
    QTest.keyClick(line.input, Qt.Key.Key_Return)  # Nothing happens.
    assert names(w) == ["a.jpg", "b.jpg", "c.jpg"]


def test_trash_and_undo_written(window):
    w, root, answers = window
    check(w, root / "Noël" / "c.jpg")
    assert run_typed(w, "jeter") == "Mettre à la corbeille"
    assert names(w) == ["a.jpg", "b.jpg"]
    assert run_typed(w, "annuler") == "Annuler la dernière action"
    assert names(w) == ["a.jpg", "b.jpg", "c.jpg"]
    assert w.action_history[0] == Invocation("trash", "", "Mettre à la corbeille")


def test_menu_lists_actions_by_theme(window):
    w, root, answers = window
    w.controller.create_album("Mamie")
    check(w, root / "Noël" / "c.jpg")
    line = w.actions.action_line
    line._fill_menu()
    texts = [a.text() for a in line.menu.actions() if a.text()]
    assert texts[:2] == ["Voir", "Voir en grand"]
    assert "Ranger" in texts and "Ajouter à un album…" in texts
    sub = next(a.menu() for a in line.menu.actions() if a.text() == "Ajouter à un album…")
    assert [a.text() for a in sub.actions()] == ["Ajouter à « Mamie »"]


def test_repeat_needs_photos_and_lists_the_recent_ones(window):
    w, root, answers = window
    line = w.actions.action_line
    assert not line.repeat_button.isEnabled()  # Nothing done yet.
    check(w, root / "Noël" / "c.jpg")
    run_typed(w, "étoile")
    w.controller.clear_selection()
    assert line._repeat_text == "Répéter : Marquer comme préférées ★"
    line.repeat_button.click()  # Nothing checked: nothing happens.
    line._fill_repeat_menu()
    texts = [a.text() for a in line.repeat_menu.actions()]
    assert texts == ["Répéter, avec les photos cochées :",
                     "Marquer comme préférées ★  (cochez d'abord des photos)"]
