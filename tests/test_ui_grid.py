"""Fast checking in the grid: Ctrl-click, Shift-click, Shift + arrows."""

import os
from datetime import datetime, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from photospaces.core import Library, ThumbnailCache, View, AllSource  # noqa: E402
from photospaces.ui.controller import Controller  # noqa: E402
from photospaces.ui.grid import GridDelegate, GridModel, GridView  # noqa: E402
from photospaces.ui.workers import ThumbnailLoader  # noqa: E402

from conftest import make_photo  # noqa: E402

CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier
LEFT = Qt.MouseButton.LeftButton


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def grid(app, tmp_path):
    """Two days of 3 photos; newest first."""
    for i in range(6):
        make_photo(tmp_path / "photos" / f"p{i}.jpg",
                   datetime(2024, 7, 1 + i // 3, 10) + timedelta(minutes=i))
    library = Library()
    library.open_folder(tmp_path / "photos")
    controller = Controller(library)
    loader = ThumbnailLoader(ThumbnailCache(tmp_path / "cache"))
    view = GridView(loader, lambda: library.selection, lambda: library.favorites)
    model = GridModel(view)  # The view outlives its model otherwise, and Qt crashes.
    view.setModel(model)
    model.set_elements(View(AllSource()).elements(library))
    view.toggle_one.connect(controller.toggle)
    view.set_range.connect(controller.set_range)
    view.resize(900, 700)
    view.show()
    QTest.qWaitForWindowExposed(view)
    view.setCurrentIndex(model.index(1))
    yield view, model, controller, library
    view.close()
    loader.cancel_pending()
    loader.wait(2000)


def names(library):
    return sorted(p.name for p in library.selection)


def centre(view, row):
    return view.visualRect(view.model().index(row)).center()


def photo_rows(model):
    return [i for i, r in enumerate(model.rows) if not r.is_header]


def test_arrows_cross_day_headers(grid):
    view, model, *_ = grid
    rows = photo_rows(model)  # [1, 2, 3, 5, 6, 7]
    view.setCurrentIndex(model.index(rows[2]))
    QTest.keyClick(view, Qt.Key.Key_Right)
    assert view.currentIndex().row() == rows[3]
    QTest.keyClick(view, Qt.Key.Key_Left)
    assert view.currentIndex().row() == rows[2]
    QTest.keyClick(view, Qt.Key.Key_Home)
    assert view.currentIndex().row() == rows[0]


def test_ctrl_click_toggles_once(grid):
    view, model, _, library = grid
    rows = photo_rows(model)
    QTest.mouseClick(view.viewport(), LEFT, CTRL, centre(view, rows[1]))
    assert names(library) == ["p4.jpg"]
    mark = GridDelegate.mark_rect(view.visualRect(model.index(rows[1]))).center()
    QTest.mouseClick(view.viewport(), LEFT, CTRL, mark)  # On the mark: still one toggle.
    assert names(library) == []


def test_shift_click_checks_a_range(grid):
    view, model, _, library = grid
    rows = photo_rows(model)
    QTest.mouseClick(view.viewport(), LEFT, CTRL, centre(view, rows[1]))
    QTest.mouseClick(view.viewport(), LEFT, SHIFT, centre(view, rows[4]))
    assert names(library) == ["p1.jpg", "p2.jpg", "p3.jpg", "p4.jpg"]


def test_shift_click_unchecks_a_range_after_an_uncheck(grid):
    view, model, _, library = grid
    rows = photo_rows(model)
    QTest.mouseClick(view.viewport(), LEFT, CTRL, centre(view, rows[0]))
    QTest.mouseClick(view.viewport(), LEFT, SHIFT, centre(view, rows[5]))
    assert len(library.selection) == 6
    QTest.mouseClick(view.viewport(), LEFT, CTRL, centre(view, rows[1]))  # Uncheck one...
    QTest.mouseClick(view.viewport(), LEFT, SHIFT, centre(view, rows[4]))  # ...then the range.
    assert names(library) == ["p0.jpg", "p5.jpg"]


def _press(view, key, modifiers=SHIFT):
    QtWidgets.QApplication.sendEvent(view, QKeyEvent(QEvent.Type.KeyPress, key, modifiers))


def _release_shift(view):
    QtWidgets.QApplication.sendEvent(
        view, QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Shift, Qt.KeyboardModifier.NoModifier))


def test_shift_arrows_check_and_undo_in_one_step(grid):
    view, model, controller, library = grid
    view.setCurrentIndex(model.index(photo_rows(model)[0]))
    for _ in range(3):  # Shift held down for the whole gesture, as a hand does it.
        _press(view, Qt.Key.Key_Right)
    _release_shift(view)
    assert names(library) == ["p2.jpg", "p3.jpg", "p4.jpg", "p5.jpg"]
    _press(view, Qt.Key.Key_Right)  # Shift pressed again: a second gesture.
    _release_shift(view)
    assert names(library) == ["p1.jpg", "p2.jpg", "p3.jpg", "p4.jpg", "p5.jpg"]
    controller.undo_stack.undo()
    assert names(library) == ["p2.jpg", "p3.jpg", "p4.jpg", "p5.jpg"]
    controller.undo_stack.undo()
    assert names(library) == []


def test_shift_arrows_uncheck_inside_a_checked_run(grid):
    view, model, controller, library = grid
    rows = photo_rows(model)
    controller.check_all(e.path for e in model.elements())
    view.setCurrentIndex(model.index(rows[1]))
    for _ in range(2):
        _press(view, Qt.Key.Key_Right)
    _release_shift(view)
    assert names(library) == ["p0.jpg", "p1.jpg", "p5.jpg"]
    controller.undo_stack.undo()
    assert len(library.selection) == 6


def test_shift_arrows_extend_a_checked_run(grid):
    view, model, controller, library = grid
    rows = photo_rows(model)
    controller.check_all([model.rows[rows[0]].element.path, model.rows[rows[1]].element.path])
    view.setCurrentIndex(model.index(rows[1]))  # End of the run; the next one is unchecked.
    _press(view, Qt.Key.Key_Right)
    _press(view, Qt.Key.Key_Right)
    _release_shift(view)
    assert names(library) == ["p2.jpg", "p3.jpg", "p4.jpg", "p5.jpg"]


def test_space_checks_the_current_photo(grid):
    view, model, _, library = grid
    view.setCurrentIndex(model.index(photo_rows(model)[0]))
    QTest.keyClick(view, Qt.Key.Key_Space)
    assert names(library) == ["p5.jpg"]
