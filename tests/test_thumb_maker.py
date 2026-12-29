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


def test_a_face_still_to_cut_is_cut_aside_and_said(tmp_path):
    """Faces cut one at a time in Qt's loading thread: those scrolled past held up those on screen."""
    import time
    from PySide6.QtCore import QSize
    from conftest import make_photo
    from photospaces.core import ThumbnailCache
    from photospaces.quick.providers import FaceImages
    app = QGuiApplication.instance() or QGuiApplication([])
    photo = tmp_path / "a.jpg"
    make_photo(photo, None)
    keys = ThumbKeys()
    maker = ThumbMaker(keys)
    images = FaceImages(keys, ThumbnailCache(tmp_path / "cache" / "thumbnails"), maker)
    address = f"{keys(photo)}/0.1000,0.1000,0.5000,0.5000"
    said = []
    maker.made.connect(said.extend)
    assert images.requestImage(address + "~", None, QSize()).width() == 1  # Nothing for now.
    maker.pool.waitForDone()
    deadline = time.monotonic() + 5
    while not said and time.monotonic() < deadline:
        app.processEvents()
    assert said == [f"image://face/{address}"] and said[0] in keys.made
    assert images.requestImage(address + "~", None, QSize()).width() > 1  # Kept.
    maker.stop()


def test_what_comes_next_is_made_after_what_is_asked_a_few_at_once(qapp_maker):
    maker = qapp_maker
    maker.pool.setMaxThreadCount(1)
    with maker._lock:
        maker._waiting["asked"] = lambda: None
        maker._ahead = {a: (lambda: None) for a in ("n1", "n2", "n3")}
    assert [maker.take()[0] for _ in range(2)] == ["asked", "n1"]
    assert maker.take() is None  # One at a time.
    with maker._lock:
        maker._ahead_busy.discard("n1")
    assert maker.take()[0] == "n2"


def test_the_faces_an_analysis_finds_are_cut_at_once(tmp_path):
    from conftest import make_photo
    from photospaces.core import ThumbnailCache
    from photospaces.core.faces import Face
    from photospaces.quick.providers import FACE_SIDE, FaceImages
    from photospaces.quick.workers import LazyFinder
    photo = make_photo(tmp_path / "a.jpg")
    cache = ThumbnailCache(tmp_path / "cache" / "thumbnails")
    images = FaceImages(ThumbKeys(), cache)
    face = Face((0.1234, 0.1, 0.5, 0.5), 0.9, b"")

    class Recogniser:
        def finder(self, models):
            return self

        def find(self, path):
            return [face]
    looked = []
    find = LazyFinder(Recogniser(), tmp_path, lambda: looked.append(1), images.keep)
    assert find(photo) == [face] and looked == [1]
    assert cache.face(photo, face.region, FACE_SIDE, None) is not None  # Nothing left to read again.
    broken = LazyFinder(Recogniser(), tmp_path, None, lambda *a: 1 / 0)
    assert broken(photo) == [face]  # What was found is not lost.
