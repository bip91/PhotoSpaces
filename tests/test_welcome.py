"""The first launch (quick/welcome) and the applications' menu (core/menuentry)."""

import shutil
import subprocess
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from test_quick import app, page, root  # noqa: F401 (fixtures)

from photospaces import quick
from photospaces.core import Library
from photospaces.core.menuentry import DesktopEntry, MenuEntry
from photospaces.quick.page import MainPage

HERE = Path(quick.__file__).parent


def entry_of(program, share, *more):
    program.parent.mkdir(parents=True, exist_ok=True)
    program.write_text('#!/bin/sh\nprintf "%s" "$0"\n')
    program.chmod(0o755)
    return DesktopEntry([str(program), *more], HERE / "photospaces.desktop", HERE / "icons" / "photospaces.svg", share)


@pytest.fixture
def entry(tmp_path):
    return entry_of(tmp_path / "Mes $programmes 100%" / "Photothèque (1).AppImage", tmp_path / "share")


@pytest.fixture
def new(app, tmp_path):  # noqa: F811
    page = MainPage(Library(), settings=QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat),
                    outputs=tmp_path / "o")
    yield page
    page.stop()


def test_it_is_put_in_the_menu_and_taken_off(entry):
    assert entry.program is None and not entry.is_ours
    entry.add()
    assert entry.is_ours and entry.icon_file.exists()
    if shutil.which("desktop-file-validate"):
        said = subprocess.run(["desktop-file-validate", str(entry.file)], capture_output=True, text=True)
        assert said.returncode == 0, said.stdout
    entry.remove()
    assert not entry.file.exists() and not entry.icon_file.exists()


def test_the_desktop_opens_it_whatever_its_name(entry):
    if not shutil.which("gio"):
        pytest.skip("no desktop here")
    entry.add()
    said = subprocess.run(["gio", "launch", str(entry.file)], capture_output=True, text=True, timeout=20)
    assert said.stdout.strip() == entry.command[0], said.stderr


def test_moved_the_menu_follows_but_never_leaves_another_copy(entry, tmp_path):
    entry.add()
    other = entry_of(tmp_path / "ailleurs" / "P.AppImage", tmp_path / "share")
    other.follow()
    assert entry.is_ours and not other.is_ours  # Both are there: hers to choose.
    Path(entry.command[0]).unlink()
    other.follow()
    assert other.is_ours
    other.remove()
    other.follow()
    assert other.program is None  # Taken off: not put back.


def test_the_first_launch_asks_both_once(new, entry):
    new.welcome.start(entry)
    form = new.preferences.form
    assert [f["key"] for f in form["fields"]] == ["menu", "tutorial"] and form["no"] == "Fermer"
    assert not entry.file.exists() and not new.tutorial.shown  # Nothing before « Continuer ».
    assert new.preferences.submit({"menu": "yes", "tutorial": "yes"}) == ""
    assert entry.is_ours and new.tutorial.shown
    new.preferences.fill(None)
    new.welcome.start(entry)
    assert not new.preferences.form


def test_both_refused_stay_in_the_settings(new, entry):
    new.welcome.start(entry)
    new.preferences.submit({"menu": "no", "tutorial": "no"})
    assert not entry.file.exists() and not new.tutorial.shown
    settings = {p.key: p for p in new.preferences.preferences.all}
    add, = settings["in-menu"].rows()[0].controls
    add.do()
    assert entry.is_ours
    take_off, = settings["in-menu"].rows()[0].controls
    take_off.do()
    assert not entry.file.exists()
    settings["first-steps"].rows()[0].controls[0].do()
    assert new.tutorial.shown


def test_who_has_her_photos_already_is_asked_the_menu_only(page, entry):  # noqa: F811
    page.welcome.start(entry)
    assert [f["key"] for f in page.preferences.form["fields"]] == ["menu"]


def test_where_an_installer_does_it_only_the_gestures_are_asked(new):
    new.welcome.start(MenuEntry())
    assert [f["key"] for f in new.preferences.form["fields"]] == ["tutorial"]
    assert not next(p for p in new.preferences.preferences.all if p.key == "in-menu").rows()
