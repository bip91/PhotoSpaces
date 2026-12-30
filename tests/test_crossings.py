"""Where features meet (bug hunt, 2026-12-28): each feature added on its own
was tested on its own; these try them together, so that one does not change
what another does without anyone seeing it."""

from dataclasses import replace
from datetime import datetime

from PySide6.QtCore import Qt
from test_quick import app, face_page, found_faces, index, page, root  # noqa: F401  The pages and their photos.

from photospaces.core import View
from photospaces.core.views import AllSource, TrashSource


def _version(page, root):
    """n0_ps.jpg, a version of n0.jpg (as its XMP would say)."""
    from conftest import make_photo
    make_photo(root / "Noël" / "n0_ps.jpg", datetime(2019, 12, 24, 10))
    library = page.library
    library.refresh(root, read_dates=True)
    version = library.get(root / "Noël" / "n0_ps.jpg")
    library._elements[version.path] = replace(version, derived_from="n0.jpg")
    library._elements._changed()
    page.refresh(keep_position=False)
    return library.get(root / "Noël" / "n0.jpg"), library.get(root / "Noël" / "n0_ps.jpg")


def test_the_trash_shows_every_photo_in_it_an_original_too(page, root):
    """An original and its version in the trash: the trash shows both, nothing
    hidden that « Vider la corbeille » would destroy unseen."""
    original, version = _version(page, root)
    page.controller.trash([original.path, version.path])
    page.set_view(View(TrashSource()))
    names = {e.name for e in page.grid.members}
    assert {"n0.jpg", "n0_ps.jpg"} <= names


def test_the_episodes_asked_then_the_trash_or_the_tags(page):
    """The mosaic is a choice of « Photos »: the trash shows its photos, the
    tags their own groups; back to the photos, the episodes again."""
    page.display.set_summary(True)
    assert page.grid.summarised
    page.controller.trash([page.grid.members[0].path])
    page.set_view(View(TrashSource()))
    trash_mode = type(page.grid.mode).__name__
    page.setTab("tags")
    tags_mode = type(page.grid.mode).__name__
    page.setTab("photos")
    page.set_view(View(AllSource()))
    assert page.grid.summarised
    assert (trash_mode, tags_mode) == ("Photos", "OwnGroups")


def _periods(page):
    return [c for c in page.query.criteria if c.attribute == "Datable.taken_at"]


def test_an_episode_opened_then_the_tags_and_back_it_is_still_opened(page):
    """(The case met, 2026-12-28.) An episode opened, the tags, back to the
    photos: the episode still opened, its path and its period together."""
    page.display.set_summary(True)
    page.grid.drilled.emit(0)
    path, periods = page.drill.path, _periods(page)
    assert path and periods and not page.grid.summarised
    page.setTab("tags")
    page.setTab("photos")
    assert page.drill.path == path and _periods(page) == periods and not page.grid.summarised
    assert page.drill.up() and not _periods(page) and page.grid.summarised


def test_a_view_changed_in_the_tags_leaves_the_photos_episode_be(page):
    page.display.set_summary(True)
    page.grid.drilled.emit(0)
    path = page.drill.path
    page.setTab("tags")
    page.set_view(page.view)  # Another view of the tags' own.
    page.setTab("photos")
    assert page.drill.path == path and _periods(page)


def test_another_view_or_grouping_leaves_the_episode_and_its_period(page):
    """An episode opened, then another view, or another grouping: the path goes,
    and its period with it; nothing left asked that the person did not ask."""
    page.display.set_summary(True)
    page.grid.drilled.emit(0)
    page.set_view(View(AllSource()))
    assert not page.drill.path and not _periods(page) and page.grid.summarised
    page.grid.drilled.emit(0)
    page.display.set_summary(False)  # « Toutes les photos »: out of the episode too.
    assert not page.drill.path and not _periods(page) and not page.grid.summarised
    assert len(page.grid.members) == 8


def test_the_mosaic_is_greyed_in_the_trash_with_its_reason(page):
    page.display.set_summary(True)
    page.set_view(View(TrashSource()))
    assert page.display.summaryRefused and not page.grid.summarised
    page.set_view(View(AllSource()))
    assert not page.display.summaryRefused and page.grid.summarised


def test_delete_on_a_face_never_trashes_its_photo(face_page):
    page = face_page
    found_faces(page)
    assert page.grid.elements and not page.grid.elements[0].is_element
    page.grid.set_current(0)
    page.grid.key(Qt.Key.Key_Delete, 0)
    assert not page.library.trashed()  # A face is not its photo: nothing goes to the trash.


def test_large_is_greyed_in_the_trash_and_on_an_empty_view_with_its_reason(page):
    first = next(iter(page.library.elements()))
    page.library.trash([first.path])
    page.set_view(View(TrashSource()))
    assert page.display_refused("large")
    page.show_as("large")
    assert page.display_kind == "grid"  # No dead click: greyed, its reason said.
    page.set_view(View(AllSource()))
    assert not page.display_refused("large")
    page.show_as("large")
    assert page.display_kind == "large"


def test_an_output_with_photos_on_a_disk_away_asks_to_plug_it_then_goes_out_whole(app, page, root, tmp_path):
    import shutil

    from PySide6.QtCore import QCoreApplication
    page.actions.item("check_all").trigger()
    count = len(page.library.selection)
    shutil.move(root, tmp_path / "away")
    page.controller.look_for_disks()
    page.actions.item("pdf").trigger()
    token, kind, _, text, _, _, _, choices = page.asked[-1]
    assert kind == "choose" and "« photos », qui n'est pas branché" in text
    assert choices.split("\n") == ["J'ai branché « photos » : tout sortir"]  # Nothing could go out without it.
    shutil.move(tmp_path / "away", root)
    page.questions.answer(token, True, "0")
    page.controller.pool.waitForDone()
    QCoreApplication.processEvents()  # Read again, then asked again: all of them go out.
    _, kind, _, text, *_ = page.asked[-1]
    assert kind == "confirm" and f"{count} photos" in text


def test_an_output_leaves_out_the_photos_whose_disk_is_away_each_with_its_disk(tmp_path):
    from datetime import datetime

    from conftest import make_photo
    from photospaces.core.elements import make_element
    from photospaces.presentation.outputs import PdfOutput
    here = make_element(make_photo(tmp_path / "a.jpg", datetime(2026, 1, 1)) or tmp_path / "a.jpg", tmp_path)
    there = make_element(make_photo(tmp_path / "b.jpg", datetime(2026, 1, 2)) or tmp_path / "b.jpg", tmp_path)
    output = PdfOutput([here, there], away=lambda e: "Disque USB" if e is there else "")
    assert output.elements == [here] and output.absent == [(there, "Disque USB")]
    assert output.left_out == [(there, "est sur « Disque USB », qui n'est pas branché")]


def test_the_next_launch_keeps_a_folder_whose_disk_is_away_in_the_list_and_the_settings(app, tmp_path):
    """A medium leaves the list only when the person takes it off: it was not
    opened again if its disk was away, then forgotten at the next « Ouvrir »."""
    import shutil
    from datetime import datetime

    from conftest import make_photo
    from PySide6.QtCore import QCoreApplication, QSettings

    from photospaces.core import Library
    from photospaces.core.volumes import Mount
    from photospaces.core.photolibrary import open_universe
    from photospaces.quick.page import MainPage
    disk, home, other = tmp_path / "usb", tmp_path / "home", tmp_path / "other"
    make_photo(disk / "Pyrenees" / "a.jpg", datetime(2019, 7, 1))
    make_photo(home / "b.jpg", datetime(2020, 7, 1))
    make_photo(other / "c.jpg", datetime(2021, 7, 1))
    here = [Mount(tmp_path, "uuid:HOME", "Home")]
    usb = Mount(disk, "uuid:USB", "Seagate")
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)

    def launch(mounts):
        library = Library(engine=open_universe(tmp_path / "data", tmp_path / "cache"), mounts=lambda: mounts)
        return MainPage(library, settings=settings, outputs=tmp_path / "Sorties")

    def scanned(page):
        for _ in range(200):
            page.controller.pool.waitForDone(50)
            QCoreApplication.processEvents()
            if not page.controller.busy():
                break

    first = launch([*here, usb])
    first.folders.open(home)
    first.folders.open(disk / "Pyrenees")
    scanned(first)
    first.stop()
    first.library.engine.close()

    shutil.move(disk, tmp_path / "away")
    again = launch(here)
    again.folders.restore()
    scanned(again)
    root = disk / "Pyrenees"
    assert root in again.library.roots and root in again.library.unplugged
    assert again.library.get(root / "a.jpg") is not None
    (line,) = [l for l in again.column.lines if l["key"] == f"folder:{root}"]
    assert line["note"] == "débranché"
    again.folders.open(other)  # Written to the settings again: the disk away is still in them.
    assert str(root) in settings.value("folders")
    scanned(again)

    shutil.move(tmp_path / "away", disk)
    here.append(usb)
    again.controller.look_for_disks()
    scanned(again)
    assert root not in again.library.unplugged and again.library.get(root / "a.jpg") is not None
    again.stop()
    again.library.engine.close()
