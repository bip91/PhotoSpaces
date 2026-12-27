"""The grid's thumbnails still to make (quick/providers.ThumbMaker): those on
screen first, then the last asked; never twice at once; the grid's « ~ »."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from photospaces.quick.providers import ThumbKeys, ThumbMaker  # noqa: E402


@pytest.fixture
def qapp_maker():
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    maker = ThumbMaker(ThumbKeys())
    yield maker
    maker.stop()


def test_those_on_screen_first_then_the_last_asked(qapp_maker):
    maker = qapp_maker
    maker.pool.setMaxThreadCount(1)
    maker.pool.clear()
    with maker._lock:  # As asked, before any worker takes one.
        for a in ("a", "b", "c", "d"):
            maker._waiting[a] = lambda: None
    maker.seen(["b"])
    assert [maker.take()[0] for _ in range(4)] == ["b", "d", "c", "a"]
    assert maker.take() is None


def test_never_twice_at_once(qapp_maker):
    maker = qapp_maker
    maker.pool.setMaxThreadCount(1)
    with maker._lock:
        maker._busy.add("a")
    maker.ask("a", lambda: None)
    assert "a" not in maker._waiting


def test_the_grid_s_address_is_not_waited_for_until_made():
    keys = ThumbKeys()
    path = Path("/x/a.jpg")
    plain = keys.address(path)
    assert keys.address(path, later=True) == plain + "~"
    keys.made.add(plain)
    assert keys.address(path, later=True) == plain
