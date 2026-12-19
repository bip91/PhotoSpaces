"""Acceptance: Ctrl-Z undoes a move to the trash and a change of selection."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from photospaces.core import Library  # noqa: E402
from photospaces.ui.controller import Controller  # noqa: E402

from conftest import make_photo, snapshot_tree  # noqa: E402


@pytest.fixture(scope="module")
def app():
    from photospaces.ui.gcguard import MainThreadGarbageCollector

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    collector = MainThreadGarbageCollector(app)
    yield app
    collector.stop()


def test_undo_trash_and_selection(app, tmp_path):
    a = make_photo(tmp_path / "a.jpg")
    b = make_photo(tmp_path / "b.jpg", color="blue")
    library = Library()
    library.open_folder(tmp_path)
    before = snapshot_tree(tmp_path)
    controller = Controller(library)

    controller.toggle(a)
    controller.toggle(b)
    controller.trash([a])
    assert library.get(a) is None and not a.exists()
    assert set(library.selection) == {b}

    controller.undo_stack.undo()  # The trash, with a's mark.
    assert library.get(a) is not None
    assert set(library.selection) == {a, b}
    controller.undo_stack.undo()  # Checking b.
    assert set(library.selection) == {a}

    controller.undo_stack.redo()
    controller.undo_stack.redo()
    assert library.get(a) is None and set(library.selection) == {b}
    controller.undo_stack.undo()
    trash_dir = [k for k in snapshot_tree(tmp_path) if k not in before]
    assert all(k.startswith(".photospaces-trash") for k in trash_dir)
    assert {k: v for k, v in snapshot_tree(tmp_path).items() if k in before} == before


def test_undo_star_through_the_engine_journal(app, tmp_path):
    a = make_photo(tmp_path / "a.jpg")
    library = Library()
    library.open_folder(tmp_path)
    controller = Controller(library)
    repaints = []
    controller.marks_changed.connect(lambda: repaints.append(1))

    controller.set_favorite([a], True)
    controller.set_favorite([a], True)  # Nothing changes: nothing to undo.
    assert controller.undo_stack.count() == 1
    controller.undo_stack.undo()
    assert not library.is_favorite(a)
    controller.undo_stack.redo()
    assert library.is_favorite(a)
    controller.undo_stack.undo()
    assert not library.is_favorite(a) and len(repaints) == 4
    # The journal only grows: import, mark, undo, redo (undo of the undo), undo.
    names = [n for n, *_ in library.engine.history(library.get(a).id)][1:]
    assert names == ["Note : 3 étoiles", "Annuler : Note : 3 étoiles", "Refaire : Note : 3 étoiles",
                     "Annuler : Note : 3 étoiles"]
