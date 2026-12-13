"""The view chosen on the left is the first tag of the search bar."""

import os
import tempfile
from datetime import datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# QSettings must never write in the user's configuration.
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="photospaces-test-config-")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from photospaces.core import (  # noqa: E402
    AllSource, DateCriterion, FolderSource, Library, ThumbnailCache, View,
)
from photospaces.ui.window import MainWindow  # noqa: E402

from conftest import make_photo  # noqa: E402


@pytest.fixture(scope="module")
def app():
    from photospaces.ui.gcguard import MainThreadGarbageCollector

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    app.setOrganizationName("PhotoSpacesTests")
    collector = MainThreadGarbageCollector(app)
    yield app
    collector.stop()


@pytest.fixture
def window(app, tmp_path):
    root = tmp_path / "photos"
    make_photo(root / "Vacances" / "a.jpg", datetime(2019, 7, 1))
    make_photo(root / "Vacances" / "b.jpg", datetime(2020, 7, 1))
    make_photo(root / "Noël" / "c.jpg", datetime(2019, 12, 24))
    library = Library()
    library.open_folder(root)
    w = MainWindow(library, ThumbnailCache(tmp_path / "cache"))
    yield w, root.resolve()
    w.close()


def tag_texts(w):
    tags = w.search.tags
    return [tags.itemAt(i).widget().text().replace("  ×", "") for i in range(tags.count())]


def names(w):
    return sorted(e.name for e in w.model.elements())


def test_view_tag_and_its_cross(window):
    w, root = window
    w.set_view(View(FolderSource(root / "Vacances")))
    w.search.add(DateCriterion.year(2019))
    assert tag_texts(w) == ["Dossier : Vacances", "Date : 2019"]
    assert names(w) == ["a.jpg"]

    first = w.search.tags.itemAt(0).widget()
    first.click()  # The cross: everywhere, the date stays.
    assert isinstance(w.view.source, AllSource)
    assert tag_texts(w) == ["Date : 2019"]
    assert names(w) == ["a.jpg", "c.jpg"]
    assert w.panel.tree.currentItem().text(0) == "Toutes les photos"


def test_clear_all_removes_the_view_too(window):
    w, root = window
    w.set_view(View(FolderSource(root / "Noël")))
    w.search.add(DateCriterion.year(2019))
    w.search.clear_button.click()
    assert tag_texts(w) == []
    assert isinstance(w.view.source, AllSource)
    assert names(w) == ["a.jpg", "b.jpg", "c.jpg"]
