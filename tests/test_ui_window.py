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
    (root / "Noël" / "film.mp4").write_bytes(b"fake video")
    library = Library()
    library.open_folder(root)
    w = MainWindow(library, ThumbnailCache(tmp_path / "cache"))
    w.resize(1400, 800)
    w.show()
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
    assert tag_texts(w) == ["Dossier : Vacances", "Année : 2019"]
    assert names(w) == ["a.jpg"]

    first = w.search.tags.itemAt(0).widget()
    first.click()  # The cross: everywhere, the date stays.
    assert isinstance(w.view.source, AllSource)
    assert tag_texts(w) == ["Année : 2019"]
    assert names(w) == ["a.jpg", "c.jpg"]
    assert w.panel.tree.currentItem().text(0) == "Toutes les photos"


def test_clear_all_removes_the_view_too(window):
    w, root = window
    w.set_view(View(FolderSource(root / "Noël")))
    w.search.add(DateCriterion.year(2019))
    w.search.clear_button.click()
    assert tag_texts(w) == []
    assert isinstance(w.view.source, AllSource)
    assert names(w) == ["a.jpg", "b.jpg", "c.jpg", "film.mp4"]


def test_suggestions_while_typing(window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    w, root = window
    field = w.search.input
    field.setFocus()
    QTest.keyClicks(field, "vac")
    popup = w.search.popup()
    assert popup.isVisible()
    labels = [popup.item(i).text() for i in range(popup.count())]
    assert labels == ["Dossier : Vacances", "Nom : vac"]
    QTest.keyClick(field, Qt.Key.Key_Return)  # The first suggestion.
    assert tag_texts(w) == ["Dossier : Vacances"]
    assert names(w) == ["a.jpg", "b.jpg"] and not popup.isVisible() and field.text() == ""

    QTest.keyClicks(field, "-jp")
    assert popup.item(0).text() == "Sauf type : .jpg"
    QTest.keyClick(field, Qt.Key.Key_Escape)
    assert not popup.isVisible() and field.text() == "-jp"
    field.clear()

    QTest.keyClicks(field, "jp")  # An extension among the photos shown.
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert tag_texts(w)[-1] == "Type : .jpg"
    QTest.keyClick(field, Qt.Key.Key_Backspace)  # Empty field: the last tag goes.
    assert tag_texts(w) == ["Dossier : Vacances"]


def test_kinds_of_filters_then_their_values(window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    w, root = window
    field = w.search.input
    field.setFocus()
    QTest.keyClick(field, Qt.Key.Key_Down)  # Empty field: what can be searched.
    popup = w.search.popup()
    labels = [popup.item(i).text() for i in range(popup.count())]
    assert labels[:2] == ["Dossier : …", "Année : …"]

    QTest.keyClick(field, Qt.Key.Key_Down)  # Année
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert field.text() == "Année : " and popup.isVisible()
    years = [popup.item(i).text() for i in range(popup.count())]
    assert years[1:] == ["Année : 2020", "Année : 2019"]  # First: the video, dated by its file.
    QTest.keyClick(field, Qt.Key.Key_Down)
    QTest.keyClick(field, Qt.Key.Key_Down)
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert tag_texts(w) == ["Année : 2019"] and field.text() == ""
    assert names(w) == ["a.jpg", "c.jpg"]
