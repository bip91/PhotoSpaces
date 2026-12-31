"""Her work kept on a second disk, and taken back (core/safekeeping.py, quick/safekeeping.py)."""

from datetime import datetime, timedelta

import pytest
from PySide6.QtCore import QSettings, QUrl
from PySide6.QtTest import QTest
from test_quick import answer_last, app  # noqa: F401 (fixture)

from photospaces.core import Library
from photospaces.core import safekeeping, volumes
from photospaces.core.photolibrary import open_universe
from photospaces.core.safekeeping import SecondDisk, copy, found
from photospaces.core.volumes import Mount, same_disk
from photospaces.engine import CACHE_FILE, UNIVERSE_FILE, BackupError, backup_now, backups, send, stage, take_staged


@pytest.fixture
def disks(tmp_path):
    """This computer's disk, and another, plugged or not, wherever it is mounted."""
    here = [Mount(tmp_path, "uuid:home", "home")]
    usb = tmp_path / "media" / "USB"
    (usb / "Sauvegardes").mkdir(parents=True)
    plugged = Mount(usb, "uuid:usb", "TOSHIBA")
    here.append(plugged)
    return here


def opened(tmp_path):
    return open_universe(tmp_path / "data", tmp_path / "cache")


def test_the_last_backup_goes_to_the_disk_wherever_it_is_plugged(tmp_path, disks):
    engine, local = opened(tmp_path), tmp_path / "data" / "backups"
    second = SecondDisk(engine, lambda: disks)
    assert second.folder() is None and second.to_copy(local) is None
    second.choose(tmp_path / "media" / "USB" / "Sauvegardes")
    assert second.chosen.name == "TOSHIBA" and second.to_copy(local) is None
    backup = backup_now(engine, local)
    usb = disks.pop()  # Unplugged.
    assert second.to_copy(local) is None
    elsewhere = tmp_path / "media" / "USB1"
    usb.path.rename(elsewhere)
    disks.append(Mount(elsewhere, usb.identity, usb.name))
    todo, folder = second.to_copy(local)
    assert todo == backup and folder.is_relative_to(elsewhere / "Sauvegardes" / "PhotoSpaces")
    there = copy(todo, folder)
    second.copied(there)
    assert there.read_bytes() == backup.read_bytes() and second.to_copy(local) is None
    assert (folder.parent / "A-LIRE.txt").exists() and second.last is not None
    assert found(elsewhere / "Sauvegardes") == found(folder) == [there]
    engine.close()


def test_only_our_own_oldest_go_from_there(tmp_path):
    engine, there = opened(tmp_path), tmp_path / "usb"
    there.mkdir()
    (there / "photo.jpg").write_bytes(b"hers")
    for day in range(5):
        send(backup_now(engine, tmp_path / "b", datetime(2026, 1, 1) + timedelta(days=day)), there, 3)
    assert [p.name[9:17] for p in backups(there)] == ["20260103", "20260104", "20260105"]
    assert (there / "photo.jpg").read_bytes() == b"hers"
    engine.close()


def test_a_copy_that_is_not_the_same_is_not_kept(tmp_path, monkeypatch):
    engine = opened(tmp_path)
    backup = backup_now(engine, tmp_path / "b")
    monkeypatch.setattr("photospaces.engine.backup.shutil.copyfileobj", lambda read, written, size: written.write(b"half"))
    with pytest.raises(BackupError):
        send(backup, tmp_path / "usb", 3)
    assert list((tmp_path / "usb").iterdir()) == []
    engine.close()


def test_the_same_disk_is_known(tmp_path, disks):
    assert same_disk(tmp_path / "a", tmp_path / "b", disks)
    assert not same_disk(tmp_path / "a", disks[1].path, [Mount(tmp_path, "uuid:1", ""), Mount(disks[1].path, "uuid:2", "")]) \
        or volumes._device(tmp_path)  # Two file systems: apart, unless the system says one disk.


def test_a_backup_taken_back_at_the_next_launch_what_it_replaces_kept(tmp_path):
    engine, data = opened(tmp_path), tmp_path / "data"
    engine.set_meta("said", "before")
    backup = backup_now(engine, data / "backups")
    engine.set_meta("said", "after")
    stage(backup, engine.universe_path)
    assert engine.meta("said") == "after"  # Not yet.
    engine.close()
    aside = take_staged(data / UNIVERSE_FILE, tmp_path / "cache" / CACHE_FILE)
    assert aside.exists() and take_staged(data / UNIVERSE_FILE, tmp_path / "cache" / CACHE_FILE) is None
    again = opened(tmp_path)
    assert again.meta("said") == "before"
    again.close()


@pytest.fixture
def page(app, tmp_path, disks, monkeypatch):  # noqa: F811
    from photospaces.quick.page import MainPage
    monkeypatch.setattr(safekeeping, "system_mounts", lambda: disks)
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    engine = opened(tmp_path)
    page = MainPage(Library(engine=engine), settings=settings, outputs=tmp_path / "o", sent=tmp_path / "c",
                    online_files=tmp_path / "e")
    page.safekeeping.second.mounts = lambda: disks
    page.asked = []
    page.questions.ask.connect(lambda *args: page.asked.append(args))
    yield page
    page.stop()
    engine.close()


def wait(done):
    for _ in range(200):
        if done():
            return True
        QTest.qWait(20)
    return done()


def rows(page):
    page.preferences.open("backups")
    return next(c for c in page.preferences._content if c["title"].endswith("Copie de vos noms, albums et retouches"))["rows"]


def test_the_disk_is_chosen_in_the_settings_and_copied_to_at_once(page, tmp_path, disks):
    assert "pas encore choisi" in str(rows(page)[1])
    page.safekeeping.choose()
    page.preferences.toFolder(QUrl.fromLocalFile(str(disks[1].path / "Sauvegardes")))
    assert wait(lambda: "« TOSHIBA »" in page.notice.text)
    assert len(found(disks[1].path / "Sauvegardes")) == 1 and "TOSHIBA" in str(rows(page)[1])
    away = disks.pop()
    page.safekeeping.now()
    assert wait(lambda: page.notice.text == "Vos noms, albums et retouches sont copiés.")
    assert "n'est pas branché" in str(rows(page)[1])
    disks.append(away)
    page.safekeeping.look()  # Back: copied by itself.
    assert wait(lambda: len(found(away.path / "Sauvegardes")) == 2)


def test_the_same_disk_is_said_before_it_is_kept(page, tmp_path):
    (tmp_path / "ici").mkdir()
    page.safekeeping.choose()
    page.preferences.toFolder(QUrl.fromLocalFile(str(tmp_path / "ici")))
    assert "même disque" in page.asked[-1][3] and page.safekeeping.second.chosen is None
    page.questions.answer(page.asked[-1][0], True, "")
    assert page.safekeeping.second.chosen is not None
    assert wait(lambda: page.notice.text)


def test_a_backup_of_another_folder_is_taken_back_after_a_yes(page, tmp_path):
    page.safekeeping.now()
    assert wait(lambda: page.notice.text)
    moved = tmp_path / "cle"
    moved.mkdir()
    backup, = backups(page.safekeeping.policy.folder)
    backup.rename(moved / backup.name)
    page.safekeeping.take_back()
    assert page.asked[-1][-1] == "Chercher dans un autre dossier…"
    page.questions.answer(page.asked[-1][0], True, "0")
    page.preferences.toFolder(QUrl.fromLocalFile(str(moved)))
    assert page.asked[-1][-1].startswith("Celle du ")
    page.questions.answer(page.asked[-1][0], True, "0")
    assert "une copie en est gardée" in page.asked[-1][4]
    answer_last(page)
    assert "ouvrez-la de nouveau" in page.asked[-1][3]
    assert (tmp_path / "data" / "universe-to-restore.sqlite").exists()


def test_a_disk_that_refuses_is_said_once(page, disks):
    folder = disks[1].path / "Sauvegardes"
    page.safekeeping.second.choose(folder)
    folder.chmod(0o500)
    try:
        page.safekeeping.now()
        assert wait(lambda: page.asked) and "n'a pas pu être faite" in page.asked[-1][3]
        page.safekeeping.look()
        QTest.qWait(200)
        assert len(page.asked) == 1
    finally:
        folder.chmod(0o700)
