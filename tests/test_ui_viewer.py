"""« Voir en grand »: the Infos and Retoucher panels."""

import os
import tempfile
from datetime import datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# QSettings must never write in the user's configuration.
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="photospaces-test-config-")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from photospaces.core import Library, Recipe, Resize  # noqa: E402
from photospaces.ui.controller import Controller  # noqa: E402
from photospaces.ui.viewer import BigView  # noqa: E402

from conftest import make_photo, snapshot_tree  # noqa: E402


@pytest.fixture(scope="module")
def app():
    from photospaces.ui.gcguard import MainThreadGarbageCollector

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    app.setOrganizationName("PhotoSpacesTests")
    collector = MainThreadGarbageCollector(app)
    yield app
    collector.stop()


@pytest.fixture
def viewer(app, tmp_path):
    root = tmp_path / "photos"
    make_photo(root / "a.jpg", datetime(2024, 7, 14, 10, 30), size=(2000, 1500))
    make_photo(root / "b.jpg", datetime(2024, 7, 14, 11, 0), size=(1600, 1200))
    make_photo(root / "petite.jpg", datetime(2024, 7, 14, 12, 0), size=(800, 600))
    library = Library()
    library.open_folder(root)
    controller = Controller(library)
    paths = sorted(e.path for e in library.elements())
    big = BigView(controller, paths, paths[0], "Essai", per_page=1)
    big.show_panel("")
    big.resize(1366, 800)
    big.show()
    before = snapshot_tree(root)
    yield big, controller, paths
    big.done(0)
    assert snapshot_tree(root) == before  # Nothing written next to the photos.


def wait_images(app, big):
    big.loader.pool.waitForDone()
    app.processEvents()


def test_infos_is_a_toggle(viewer):
    big, _, paths = viewer
    button = big.panel_buttons["info"]
    button.click()
    assert big.info_panel.isVisible() and not big.edit_panel.isVisible()
    assert "Nom : a.jpg" in big.info_panel.labels
    assert "Dimensions : 2 000 × 1 500 pixels (3 mégapixels)" in big.info_panel.labels
    big.move_page(1)
    assert "Nom : b.jpg" in big.info_panel.labels  # Follows the photo.
    button.click()
    assert not big.info_panel.isVisible()


def test_one_panel_at_a_time(viewer):
    big, _, _ = viewer
    big.panel_buttons["info"].click()
    big.panel_buttons["edit"].click()
    assert big.edit_panel.isVisible() and not big.info_panel.isVisible()
    assert not big.panel_buttons["info"].isChecked()


def test_resize_this_photo_is_a_recipe_and_undoes(app, viewer):
    big, controller, paths = viewer
    big.show_panel("edit")
    panel = big.edit_panel
    assert panel.size_buttons[1024].text() == "Pour courriel — 1 024 × 768"
    panel.size_buttons[1024].click()
    assert controller.library.edits.get(paths[0]) == Recipe((Resize(1024),))
    assert panel.size_buttons[1024].isChecked()
    wait_images(app, big)
    slot = big.slots[0]
    assert slot.photo.image.width() == 1024 and slot.photo.edited
    assert "retouchée : 1 024 × 768 pixels" in slot.caption.text()

    controller.undo_stack.undo()
    assert paths[0] not in controller.library.edits
    assert panel.size_buttons[0].isChecked()


def test_a_photo_is_never_enlarged(viewer):
    big, _, paths = viewer
    big.first = paths[2]  # 800 × 600.
    big.update_page()
    big.show_panel("edit")
    assert not big.edit_panel.size_buttons[1024].isEnabled()
    assert big.edit_panel.size_buttons[640].isEnabled()


def test_resize_the_checked_photos(viewer):
    big, controller, paths = viewer
    controller.check_all(paths[:2])
    big.show_panel("edit")
    panel = big.edit_panel
    assert panel.checked_button.text() == "Les 2 photos cochées"
    panel.checked_button.click()
    panel.size_buttons[640].click()
    edits = controller.library.edits
    assert edits.get(paths[0]) == edits.get(paths[1]) == Recipe((Resize(640),))
    assert paths[2] not in edits
    panel.reset.click()
    assert len(edits) == 0
    controller.undo_stack.undo()
    assert len(edits) == 2


def test_infos_tell_the_edit(viewer):
    big, controller, paths = viewer
    controller.edit([paths[0]], lambda r: r.with_operation(Resize(1024)), "essai")
    big.show_panel("info")
    assert "Taille : réduite à 1 024 × 768 pixels" in big.info_panel.labels


def test_infos_lists_the_traits_of_the_photo(viewer):
    big, _, _ = viewer
    big.panel_buttons["info"].click()
    labels = big.info_panel.labels
    assert "Note (étoiles) : c'est une photo ou une vidéo" in labels
    assert "Retouches : c'est une photo" in labels
    assert "Fichier sur le disque : son fichier" in labels
