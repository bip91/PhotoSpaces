"""One photo, several files (core/replicas)."""

import os
import shutil
import tempfile
import time
from datetime import datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="photospaces-test-config-")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from conftest import make_photo, snapshot_tree  # noqa: E402
from photospaces.core.depicted import DEPICTIVE
from photospaces.core import Library, Recipe  # noqa: E402
from photospaces.presentation.column import column  # noqa: E402
from photospaces.core.edits import Resize  # noqa: E402
from photospaces.presentation.originals import Originals  # noqa: E402
from photospaces.core.depicted import Tag  # noqa: E402
from photospaces.core.replicas import Fingerprinter, SparesSource  # noqa: E402
from photospaces.core.photolibrary import open_universe  # noqa: E402

DAY = datetime(2019, 7, 22, 10)


@pytest.fixture
def folder(tmp_path):
    """« DSC_1 » in « a » and « b »; « DSC_2 » in « a » alone; « DSC_3 » of « b »
    looks like « a »'s by all its header says, and is not."""
    root = tmp_path / "Photos"
    make_photo(root / "a" / "DSC_1.jpg", DAY, size=(640, 480))
    make_photo(root / "a" / "DSC_2.jpg", datetime(2019, 7, 23), size=(640, 480))
    make_photo(root / "a" / "DSC_3.jpg", datetime(2019, 7, 24), size=(640, 480))
    shutil.copytree(root / "a", root / "b")
    (root / "b" / "DSC_2.jpg").unlink()
    data = bytearray((root / "b" / "DSC_3.jpg").read_bytes())
    data[-3] ^= 1
    (root / "b" / "DSC_3.jpg").write_bytes(data)
    return root.resolve()


def compared(library):
    replicas, read = library.replicas, Fingerprinter()
    replicas.apply([(p, read(p)) for p in replicas.pending()])
    return replicas


def ids(library, *names):
    return [library.get(library.roots[0] / n).id for n in names]


def test_the_same_content_is_one_photo_what_is_alike_is_not(folder):
    before = snapshot_tree(folder)
    library = Library()
    library.open_folder(folder)
    replicas = compared(library)
    assert len(replicas.fingerprints) == 4  # « DSC_2 » is not read: nothing looks like it.
    assert replicas.unite() == 1 and replicas.alike() == [] and replicas.unite() == 0
    a, b, c, d = ids(library, "a/DSC_1.jpg", "b/DSC_1.jpg", "a/DSC_3.jpg", "b/DSC_3.jpg")
    assert a == b and c != d
    assert snapshot_tree(folder) == before
    assert [e.path.name for e in library.elements_of([a])] == ["DSC_1.jpg"] and len(library.files_of([a])) == 2


def test_what_was_said_of_each_is_put_together_then_said_of_all(folder):
    library = Library()
    library.open_folder(folder)
    a, b = folder / "a" / "DSC_1.jpg", folder / "b" / "DSC_1.jpg"
    library.set_stars([a], 1)
    library.set_stars([b], 3)
    library.edits.put({b: Recipe((Resize(800),))})
    x, y = library.ids_of([a, b])
    DEPICTIVE.identify_new(library, [Tag(x, (0.1, 0.1, 0.2, 0.2))], "Marion")
    DEPICTIVE.identify_new(library, [Tag(y, (0.1, 0.1, 0.2, 0.2))], "Marion")
    DEPICTIVE.identify_new(library, [Tag(y, (0.6, 0.1, 0.2, 0.2))], "Lucie")
    album = library.collections.create_album("Été", [x, y]).id
    assert compared(library).unite() == 1
    assert library.stars(a) == library.stars(b) == 3
    assert library.edits.get(a) == library.edits.get(b) != Recipe()
    [photo] = library.ids_of([a, b])
    assert len(library.engine.links("tagged", source=photo)) == 2  # Marion once, Lucie.
    assert library.collections.get(album).members == (photo,) or list(library.collections.get(album).members) == [photo]
    library.set_stars([a], 2)
    assert library.stars(b) == 2 and {a, b} <= library.rated(2)


def test_two_words_that_disagree_stay_two_photos(folder):
    library = Library()
    library.open_folder(folder)
    a, b = folder / "a" / "DSC_1.jpg", folder / "b" / "DSC_1.jpg"
    x, y = library.ids_of([a, b])
    DEPICTIVE.identify_new(library, [Tag(x, (0.1, 0.1, 0.2, 0.2))], "Marion")
    DEPICTIVE.identify_new(library, [Tag(y, (0.1, 0.1, 0.2, 0.2))], "Lucie")
    replicas = compared(library)
    assert replicas.unite() == 0 and replicas.disagreeing == {x, y} and replicas.alike() == []
    assert ids(library, "a/DSC_1.jpg", "b/DSC_1.jpg") == [x, y]


def test_with_steps_to_undo_only_the_photos_nothing_is_said_of_move(folder):
    library = Library()
    library.open_folder(folder)
    a, b = folder / "a" / "DSC_1.jpg", folder / "b" / "DSC_1.jpg"
    library.set_stars([a], 1)
    library.set_stars([b], 2)
    replicas = compared(library)
    assert replicas.unite(everything=False) == 0
    assert replicas.unite() == 1


def test_one_file_in_the_trash_the_photo_stays(folder):
    library = Library()
    library.open_folder(folder)
    a, b = folder / "a" / "DSC_1.jpg", folder / "b" / "DSC_1.jpg"
    library.set_stars([a], 3)
    compared(library).unite()
    before = snapshot_tree(folder)
    photo = library.get(a).id
    result = library.trash([b])
    assert result.entries and library.get(b) is None and library.get(a).id == photo and a.exists()
    [(entry, element)] = library.trashed()
    assert entry.original == b and element.id == photo
    library.undo_operation(result.operation, "Annuler")
    assert library.get(b).id == library.get(a).id == photo
    assert {k: v[0] for k, v in snapshot_tree(folder).items() if ".jpg" in k} == \
        {k: v[0] for k, v in before.items() if ".jpg" in k}
    entries = library.trash([b]).entries
    library.restore(entries)
    assert library.get(b).id == photo
    library.trash([b])
    assert library.empty_trash() == 1
    assert a.exists() and not b.exists() and library.stars(a) == 3 and library.trashed() == []
    library.trash([a])  # The last file: the photo goes with it.
    assert library.empty_trash() == 1 and library.engine.get(photo) is None


def test_kept_from_one_start_to_the_next_with_a_file_in_the_trash(folder, tmp_path):
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    library = Library(engine=engine)
    library.open_folder(folder)
    compared(library).unite()
    library.trash([folder / "a" / "DSC_1.jpg"])
    photo = library.get(folder / "b" / "DSC_1.jpg").id
    engine.close()
    again = Library(engine=open_universe(tmp_path / "data", tmp_path / "cache"))
    again.open_folder(folder)
    assert again.get(folder / "b" / "DSC_1.jpg").id == photo and again.get(folder / "a" / "DSC_1.jpg") is None
    assert again.replicas.pending() == [] and len(again.replicas.fingerprints) == 3
    [entry] = [e for e, _ in again.trashed()]
    again.restore([entry])
    assert again.get(folder / "a" / "DSC_1.jpg").id == photo


def test_a_file_changed_is_another_photo_with_a_copy_of_the_work(folder):
    library = Library()
    library.open_folder(folder)
    a, b = folder / "a" / "DSC_1.jpg", folder / "b" / "DSC_1.jpg"
    library.set_stars([a], 2)
    compared(library).unite()
    make_photo(b, DAY, size=(600, 400), color="green")
    library.refresh(folder, read_dates=True)
    assert library.get(a).id != library.get(b).id and library.stars(a) == library.stars(b) == 2
    assert b not in library.replicas.fingerprints and a in library.replicas.fingerprints
    library.set_stars([b], 0)
    assert library.stars(a) == 2


def test_a_file_moved_or_gone(folder):
    library = Library()
    library.open_folder(folder)
    compared(library).unite()
    a, b, c = folder / "a" / "DSC_1.jpg", folder / "b" / "DSC_1.jpg", folder / "c" / "DSC_1.jpg"
    photo = library.get(a).id
    c.parent.mkdir()
    b.rename(c)
    library.refresh(folder)
    assert library.get(c).id == library.get(a).id == photo and library.replicas.alike() == []
    c.unlink()
    library.refresh(folder)
    assert library.get(a).id == photo and library.shared() == {}


def test_the_files_a_disk_has_twice(folder):
    library = Library()
    library.open_folder(folder)
    assert "spares" not in [e.key for _, entries in column(library) for e in entries]
    compared(library).unite()
    source = SparesSource()
    b = folder / "b" / "DSC_1.jpg"
    assert [e.path for e in source.elements(library)] == [b]  # « a », the fuller folder, keeps it.
    [group] = source.groups(source.elements(library))
    assert group.title == "b · aussi dans a"
    [entry] = [e for _, entries in column(library) for e in entries if e.key == "spares"]
    assert entry.count == 1
    (folder / "b" / "DSC_1.jpg.xmp").write_text("<x/>")
    [group] = source.groups(source.elements(library))
    assert "réglages" in group.title
    library.trash([b])
    assert source.elements(library) == [] and library.get(folder / "a" / "DSC_1.jpg") is not None


def test_a_backup_on_another_disk_is_not_a_spare(folder, tmp_path):
    from photospaces.core.volumes import Mount
    other = tmp_path / "Disque"
    shutil.copytree(folder / "a", other)
    shutil.rmtree(folder / "b")
    library = Library(mounts=lambda: [Mount(folder, "uuid:1", "PC"), Mount(other.resolve(), "uuid:2", "Disque")])
    library.open_folder(folder)
    library.open_folder(other)
    assert compared(library).unite() == 3 and library.replicas.spares() == []


def test_the_grid_stacks_one_photo_s_files(folder):
    library = Library()
    library.open_folder(folder)
    compared(library).unite()
    originals = Originals(library)
    view = library.elements()
    kept, _ = originals.apply(view)
    [shown] = [e for e in kept if e.name == "DSC_1.jpg"]
    assert originals.copies[shown.path] == "×2 ▸"
    originals.toggle_copies(shown)
    originals.apply(view)
    assert sorted(originals.copies.values())[:1] and set(originals.copies.values()) >= {"×2 ◂", "Copie"}


def test_done_in_the_background_after_a_backup(folder):
    from photospaces.quick.controller import Controller
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    library = Library()
    controller = Controller(library)
    asked = []
    controller.before_uniting = lambda: asked.append(1) or True
    controller.open_folder(folder)
    end = time.monotonic() + 10
    while (controller.busy() or controller.comparing or not library.shared()) and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    assert asked == [1] and len(library.shared()) == 1
    controller.stop()


def test_the_folder_whose_name_says_something_keeps_its_files(tmp_path):
    root = (tmp_path / "Photos").resolve()
    make_photo(root / "aisne" / "DSC_1.jpg", DAY, size=(640, 480))
    shutil.copytree(root / "aisne", root / "sd")
    make_photo(root / "sd" / "DSC_9.jpg", datetime(2020, 1, 1))  # The fuller one.
    library = Library()
    library.open_folder(root)
    compared(library).unite()
    assert [(e.path.parent.name, k.path.parent.name) for e, k in library.replicas.spares()] == [("sd", "aisne")]


def test_the_page_shows_the_spares_as_they_are(folder, monkeypatch):
    from PySide6.QtCore import QSettings
    from photospaces.core.views import View
    from test_quick import MainPage
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    library = Library()
    library.open_folder(folder)
    compared(library).unite()
    page = MainPage(library, QSettings(str(folder.parent / "s.ini"), QSettings.Format.IniFormat))
    page.set_view(View(SparesSource()))
    assert [e.path for e in page.grid.elements] == [folder / "b" / "DSC_1.jpg"] and page.grid.copies == {}
    page.controller.trash([folder / "b" / "DSC_1.jpg"])
    assert page.grid.elements == [] and len(library) == 4
    page.controller.stop()
    app.processEvents()


def test_every_source_answers_for_its_bands():
    from photospaces.core.places import PlacesSource
    from photospaces.core.things import ThingsSource
    from photospaces.presentation.bands import offers
    assert offers(SparesSource(), []) == offers(PlacesSource(), []) == offers(ThingsSource(), []) == []
