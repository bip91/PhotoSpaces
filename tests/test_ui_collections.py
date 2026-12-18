"""Albums and rules in the window: create, add, remove, save a search, undo."""

from datetime import datetime

import pytest

from test_ui_window import QtWidgets, app, names, tag_texts  # noqa: F401  (fixtures)

from photospaces.core import (
    AllSource, CollectionSource, DateCriterion, FolderSource, Library, ThumbnailCache, View,
)
from photospaces.ui.window import MainWindow

from conftest import make_photo, snapshot_tree


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    root = tmp_path / "photos"
    make_photo(root / "Vacances" / "a.jpg", datetime(2019, 7, 1))
    make_photo(root / "Vacances" / "b.jpg", datetime(2020, 7, 1))
    make_photo(root / "Noël" / "c.jpg", datetime(2019, 12, 24))
    library = Library()
    library.open_folder(root)
    from PySide6.QtCore import QSettings
    QSettings().remove("actions/history")  # Each test starts with no history.
    w = MainWindow(library, ThumbnailCache(tmp_path / "cache"))
    answers = []
    monkeypatch.setattr(w, "_ask_name", lambda *args: answers.pop(0) if answers else None)
    w.resize(1400, 800)
    w.show()
    yield w, root.resolve(), answers
    w.close()


def check(w, *paths):
    w.controller.set_selection(frozenset(paths), "Cocher", None)


def tree_texts(w):
    tree = w.panel.tree
    for i in range(tree.topLevelItemCount()):
        item = tree.topLevelItem(i)
        if item.text(0) == "Collections":
            return [item.child(j).text(0) for j in range(item.childCount())]
    return None


def test_new_album_from_checked_photos_then_undo(window):
    w, root, answers = window
    before = snapshot_tree(root)
    check(w, root / "Vacances" / "a.jpg", root / "Noël" / "c.jpg")
    answers.append("Été")
    w.add_to_album(None)
    assert tree_texts(w) == ["Été"]
    (album,) = w.library.collections.albums()

    w.set_view(View(CollectionSource(album.id, album.name)))
    assert tag_texts(w) == ["Album : Été"]
    assert names(w) == ["a.jpg", "c.jpg"]
    assert w.actions.remove_album_button.isVisible()

    check(w, root / "Noël" / "c.jpg")
    w.remove_checked_from_album()
    assert names(w) == ["a.jpg"]
    w.controller.undo_stack.undo()
    assert names(w) == ["a.jpg", "c.jpg"]

    w.controller.undo_stack.undo()  # The selection change.
    w.controller.undo_stack.undo()  # The album itself.
    assert w.library.collections.albums() == []
    assert isinstance(w.view.source, AllSource)  # Back to all photos.
    assert snapshot_tree(root) == before


def test_add_to_existing_album(window):
    w, root, answers = window
    album = w.controller.create_album("Noël", [root / "Noël" / "c.jpg"])
    check(w, root / "Vacances" / "b.jpg", root / "Noël" / "c.jpg")
    w.add_to_album(album.id)
    members = w.library.collections.get(album.id).members
    assert [e.path for e in w.library.elements_of(members)] == [root / "Noël" / "c.jpg",
                                                                 root / "Vacances" / "b.jpg"]
    menu = [a.text() for a in w.actions.album_menu.actions() if a.text()]
    assert menu[0] == "Nouvel album avec ces photos…" and "Ajouter à « Noël »" in menu


def test_save_search_as_rule(window):
    w, root, answers = window
    w.set_view(View(FolderSource(root / "Vacances")))
    w.search.add(DateCriterion.year(2019))
    assert w.search.save_button.isVisible()
    answers.append("Vacances 2019")
    w.save_search()
    rule = next(iter(w.library.collections))
    assert not rule.is_album and rule.name == "Vacances 2019"
    assert tag_texts(w) == ["Règle : Vacances 2019"]
    assert names(w) == ["a.jpg"]
    # It fills itself: a new photo of the folder in 2019 appears.
    make_photo(root / "Vacances" / "d.jpg", datetime(2019, 8, 1))
    w.library.refresh(root, read_dates=True)
    w.refresh()
    assert names(w) == ["a.jpg", "d.jpg"]


def test_rename_and_delete(window, monkeypatch):
    w, root, answers = window
    album = w.controller.create_album("Brouillon", [root / "Noël" / "c.jpg"])
    w.set_view(View(CollectionSource(album.id, album.name)))
    answers.append("Noël 2019")
    w.rename_collection(album.id)
    assert tree_texts(w) == ["Noël 2019"] and tag_texts(w) == ["Album : Noël 2019"]
    w.controller.delete_collection(album.id)
    assert tree_texts(w) == ["Cochez des photos, puis « Album »"]
    assert names(w) == ["a.jpg", "b.jpg", "c.jpg"]  # The photos are all there.
    w.controller.undo_stack.undo()
    assert tree_texts(w) == ["Noël 2019"]


def test_collection_tag_follows_rename_and_delete(window):
    from photospaces.core import CollectionCriterion

    w, root, answers = window
    album = w.controller.create_album("Brouillon", [root / "Noël" / "c.jpg"])
    w.search.add(CollectionCriterion(album.id, album.name))
    assert tag_texts(w) == ["Album : Brouillon"] and names(w) == ["c.jpg"]
    check(w, root / "Vacances" / "a.jpg")
    w.add_to_album(album.id)
    assert names(w) == ["a.jpg", "c.jpg"]
    answers.append("Noël")
    w.rename_collection(album.id)
    assert tag_texts(w) == ["Album : Noël"]
    w.controller.delete_collection(album.id)
    assert tag_texts(w) == [] and names(w) == ["a.jpg", "b.jpg", "c.jpg"]
