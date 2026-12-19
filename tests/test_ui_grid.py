"""Fast checking in the grid, as in a file manager, without ever clearing other checks."""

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
    from photospaces.ui.gcguard import MainThreadGarbageCollector

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    collector = MainThreadGarbageCollector(app)
    yield app
    collector.stop()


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
    view = GridView(loader, lambda: library.selection, library.is_favorite)
    model = GridModel(view)  # The view outlives its model otherwise, and Qt crashes.
    view.setModel(model)
    model.set_elements(View(AllSource()).elements(library))
    view.toggle_one.connect(controller.toggle)
    view.apply_selection.connect(controller.set_selection)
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


def _press(view, key, modifiers=SHIFT):
    QtWidgets.QApplication.sendEvent(view, QKeyEvent(QEvent.Type.KeyPress, key, modifiers))


def _release_shift(view):
    QtWidgets.QApplication.sendEvent(
        view, QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Shift, Qt.KeyboardModifier.NoModifier))


def click(view, row, modifiers=Qt.KeyboardModifier.NoModifier):
    QTest.mouseClick(view.viewport(), LEFT, modifiers, centre(view, row))


def test_plain_click_and_arrows_never_change_checks(grid):
    view, model, controller, library = grid
    rows = photo_rows(model)
    controller.toggle(model.rows[rows[5]].element.path)
    click(view, rows[1])
    _press(view, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier)
    assert view.currentIndex().row() == rows[2]
    assert names(library) == ["p0.jpg"]


def test_shift_click_checks_from_the_clicked_photo_and_keeps_others(grid):
    view, model, controller, library = grid
    rows = photo_rows(model)
    controller.toggle(model.rows[rows[5]].element.path)  # Checked elsewhere.
    click(view, rows[0])  # Anchor, nothing checked.
    click(view, rows[2], SHIFT)
    assert names(library) == ["p0.jpg", "p3.jpg", "p4.jpg", "p5.jpg"]
    click(view, rows[1], SHIFT)  # Same anchor, shorter range: p3 is given back.
    assert names(library) == ["p0.jpg", "p4.jpg", "p5.jpg"]


def test_ctrl_shift_unchecks_a_range_from_an_unchecked_anchor(grid):
    view, model, controller, library = grid
    rows = photo_rows(model)
    controller.check_all(e.path for e in model.elements())
    click(view, rows[1], CTRL)  # Uncheck: the anchor now unchecks.
    click(view, rows[4], SHIFT)
    assert names(library) == ["p0.jpg", "p5.jpg"]


def test_shift_arrows_grow_and_shrink_in_one_undo_step(grid):
    view, model, controller, library = grid
    rows = photo_rows(model)
    click(view, rows[0])
    for _ in range(3):  # Shift held down for the whole gesture, as a hand does it.
        _press(view, Qt.Key.Key_Right)
    assert names(library) == ["p2.jpg", "p3.jpg", "p4.jpg", "p5.jpg"]
    _press(view, Qt.Key.Key_Left)  # Going back gives back the last one.
    _release_shift(view)
    assert names(library) == ["p3.jpg", "p4.jpg", "p5.jpg"]
    controller.undo_stack.undo()
    assert names(library) == []


def test_ctrl_arrows_move_without_moving_the_anchor(grid):
    view, model, controller, library = grid
    rows = photo_rows(model)
    click(view, rows[0], CTRL)  # p5 checked, anchor.
    _press(view, Qt.Key.Key_Right, CTRL)
    _press(view, Qt.Key.Key_Right, CTRL)
    _press(view, Qt.Key.Key_Space, CTRL)  # p3 checked, new anchor.
    assert names(library) == ["p3.jpg", "p5.jpg"]


def test_ctrl_a_checks_the_view(grid):
    view, model, controller, library = grid
    _press(view, Qt.Key.Key_A, CTRL)
    assert len(library.selection) == 6
    controller.undo_stack.undo()
    assert names(library) == []


def test_space_checks_the_current_photo(grid):
    view, model, _, library = grid
    view.setCurrentIndex(model.index(photo_rows(model)[0]))
    QTest.keyClick(view, Qt.Key.Key_Space)
    assert names(library) == ["p5.jpg"]


def test_trash_alone_on_the_left_and_the_middle_is_the_photo(grid):
    from PySide6.QtCore import QPoint
    from photospaces.ui.grid import Button

    view, model, *_ = grid
    index = model.index(1)
    delegate = view.itemDelegate()
    rect = view.visualRect(index)
    photo = delegate.photo_rect(rect, model.rows[1].element)
    buttons = delegate.bar_buttons(photo)
    assert [k for k, _ in buttons] == [Button.TRASH, Button.STAR, Button.LARGE, Button.MORE]
    bar = delegate.bar_rect(photo)
    trash = buttons[0][1]
    gap = QPoint((trash.right() + buttons[1][1].left()) // 2, bar.center().y())
    assert delegate.hit(index, rect, gap) is None  # Between them: the photo.
    middle = QPoint(bar.center().x(), bar.center().y())
    assert delegate.hit(index, rect, middle) is not Button.TRASH
    assert trash.left() <= bar.left() + 4
    assert delegate.hit(index, rect, trash.center()) is Button.TRASH
    assert buttons[1][1].left() - trash.right() >= 24  # A gap between the trash and the rest.


def test_justified_rows_never_wrap(app, tmp_path):
    """Tiles of mixed proportions: each row is laid on one line by Qt and ends
    at the right edge, at every width (docs/05, A13)."""
    shapes = [(640, 480), (480, 640), (1200, 400), (600, 600), (640, 360)] * 4
    for i, size in enumerate(shapes):
        make_photo(tmp_path / "photos" / f"p{i:02}.jpg", datetime(2024, 7, 1, 10, i), size=size)
    library = Library()
    library.open_folder(tmp_path / "photos")
    loader = ThumbnailLoader(ThumbnailCache(tmp_path / "cache"))
    view = GridView(loader, lambda: library.selection, library.is_favorite)
    model = GridModel(view)
    view.setModel(model)
    model.set_elements(View(AllSource()).elements(library))
    view.show()
    try:
        for width in (700, 931, 1200):
            view.resize(width, 900)
            app.processEvents()
            view.doItemsLayout()
            tops = {}
            for row in range(1, len(model.rows)):
                rect = view.visualRect(model.index(row))
                assert rect.size() == model.sizes[row]
                tops.setdefault(rect.top(), []).append(rect)
            lines = sorted(tops.items())
            for _, rects in lines[:-1]:  # Every full row ends at the right edge.
                assert max(r.right() for r in rects) == view.spacing() + view.row_width() - 1
            # Sizes in a line are all of the same height: rows were not split.
            assert all(len({r.height() for r in rects}) == 1 for _, rects in lines)
        # Down goes to the row below, Up comes back: rows of unequal counts.
        view.setFocus()
        view.setCurrentIndex(model.index(2))
        top = view.visualRect(view.currentIndex()).top()
        QTest.keyClick(view, Qt.Key.Key_Down)
        below = view.visualRect(view.currentIndex()).top()
        assert below > top
        QTest.keyClick(view, Qt.Key.Key_Up)
        assert view.visualRect(view.currentIndex()).top() == top
    finally:
        view.close()
        loader.cancel_pending()
        loader.wait(2000)
