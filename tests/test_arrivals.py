"""Photos brought in from a card, a phone, a folder (core/arrivals.py, quick/importing.py)."""

import os
import shutil
import threading
from datetime import datetime

import pytest
from conftest import make_photo, snapshot_tree
from PySide6.QtCore import QUrl
from PySide6.QtTest import QTest
from test_quick import app, page, root  # noqa: F401 (fixtures)

from photospaces.core import arrivals
from photospaces.core import Library
from photospaces.core.arrivals import Arrival, Known, Spoilt, Stopped, supports
from photospaces.core.border import A_FOLDER, FILE, HER_DEVICE, SETTINGS, Filter, Border, NotAllowed
from photospaces.core.volumes import Mount


@pytest.fixture
def card(tmp_path):
    """Two folders with the same names, a RAW beside its JPEG, a retouch, a camera's own files."""
    there = tmp_path / "EOS" / "DCIM"
    for n, (folder, name) in enumerate((("100CANON", "IMG_0001.JPG"), ("100CANON", "IMG_0002.JPG"), ("101CANON", "IMG_0001.JPG"))):
        photo = make_photo(there / folder / name, datetime(2026, 12, 24 + n), size=(64 + n, 48))
        os.utime(photo, (1_790_000_000 + n * 86400,) * 2)
    (there / "101CANON" / "IMG_0001.CR2").write_bytes(b"raw")
    (there / "101CANON" / "IMG_0001.xmp").write_bytes(b"<xmp/>")
    (there / "INDEX.CTG").write_bytes(b"camera")
    (there / ".Trashes").mkdir()
    return tmp_path / "EOS"


def bring(library, folder, into, border=HER_DEVICE):
    arrival = Arrival((folder,), Known(library))
    found = arrival.look()
    return found, [work() for work in arrival.copies(found.new, into, border).values()]


def test_all_come_whole_with_their_times_and_the_card_is_not_touched(card, tmp_path):
    before = snapshot_tree(card)
    found, made = bring(Library(), card / "DCIM", tmp_path / "in")
    assert len(found.new) == 4 and found.others == 1 and None not in made
    assert sorted(p.name for p in (tmp_path / "in").iterdir()) == [
        "IMG_0001 (2).CR2", "IMG_0001 (2).JPG", "IMG_0001 (2).xmp", "IMG_0001.JPG", "IMG_0002.JPG"]
    first = tmp_path / "in" / "IMG_0001.JPG"
    source = card / "DCIM" / "100CANON" / "IMG_0001.JPG"
    assert first.read_bytes() == source.read_bytes() and first.stat().st_mtime == source.stat().st_mtime
    assert snapshot_tree(card) == before


def test_what_is_here_in_the_trash_or_thrown_away_is_not_brought_again(card, tmp_path):
    library = Library()
    bring(library, card / "DCIM", tmp_path / "in")
    root = library.add_folder(tmp_path / "in")
    library.refresh(root)
    library.register_identities(root)
    assert bring(library, card / "DCIM", tmp_path / "again")[0].here == 4
    library.trash([root / "IMG_0001.JPG"])
    assert not Arrival((card / "DCIM",), Known(library)).look().new
    library.empty_trash()
    assert not Arrival((card / "DCIM",), Known(library)).look().new  # The journal remembers.
    assert not (tmp_path / "again").exists()


def test_the_same_photo_renamed_is_known_by_its_content_another_of_its_size_comes(card, tmp_path):
    library = Library()
    photo = card / "DCIM" / "100CANON" / "IMG_0001.JPG"
    (tmp_path / "in").mkdir()
    shutil.copy(photo, tmp_path / "in" / "Cancale.jpg")  # Its time lost too.
    root = library.add_folder(tmp_path / "in")
    library.refresh(root)
    other = photo.with_name("IMG_0009.JPG")
    other.write_bytes(bytes(reversed(photo.read_bytes())))
    found, made = bring(library, card / "DCIM", tmp_path / "new")
    by = {i.path.name + i.path.parent.name: m for i, m in zip(found.new, made)}
    assert by["IMG_0001.JPG100CANON"] is None and by["IMG_0009.JPG100CANON"] is not None


def test_a_card_whose_clock_is_hours_apart_is_known(card, tmp_path):
    library = Library()
    bring(library, card / "DCIM", tmp_path / "in")
    root = library.add_folder(tmp_path / "in")
    library.refresh(root)
    for path in (card / "DCIM").rglob("IMG*"):
        os.utime(path, (path.stat().st_mtime - 7200 + 1,) * 2)
    assert not Arrival((card / "DCIM",), Known(library)).look().new


def test_nothing_half_done_stays(card, tmp_path, monkeypatch):
    arrival = Arrival((card / "DCIM",), Known(Library()))
    works = list(arrival.copies(arrival.look().new, tmp_path / "in", HER_DEVICE).values())
    works[0]()
    arrival.stopped = True
    with pytest.raises(Stopped):
        works[1]()
    arrival.stopped = False
    monkeypatch.setattr("photospaces.core.arrivals.Fingerprinter", lambda: lambda path: ("blake2b:other", 1, 0.0))
    with pytest.raises(Spoilt):
        works[1]()
    assert [p.name for p in (tmp_path / "in").iterdir()] == ["IMG_0001.JPG"]


def test_the_border_is_the_only_way_in(card, tmp_path):
    arrival = Arrival((card / "DCIM",), Known(Library()))
    items = arrival.look().new
    assert A_FOLDER.asks(items) == {SETTINGS: 2} and HER_DEVICE.asks(items) == {}
    for work in arrival.copies(items, tmp_path / "in", A_FOLDER.answered([])).values():
        work()
    assert not list((tmp_path / "in").glob("*.xmp"))  # Not said yes: it stays there.
    for work in arrival.copies(items, tmp_path / "yes", A_FOLDER.answered([SETTINGS])).values():
        work()
    assert len(list((tmp_path / "yes").glob("*.xmp"))) == 1
    closed = Border("fermée", into=Filter(proposed=frozenset({SETTINGS})))
    with pytest.raises(NotAllowed):
        next(iter(arrival.copies(items, tmp_path / "no", closed.answered([FILE])).values()))()
    assert not (tmp_path / "no").exists()


def test_cards_and_phones_are_found_by_their_folder(card, tmp_path):
    phone = tmp_path / "gvfs" / "mtp"
    make_photo(phone / "Espace interne" / "DCIM" / "Camera" / "a.jpg")
    disk = tmp_path / "disk"
    disk.mkdir()
    found = supports([Mount(card, "uuid:eos", "EOS"), Mount(phone, "gvfs:mtp:host=x", "Pixel 7"), Mount(disk, "uuid:d", "D"),
                      Mount(card, "net:nas:/photos", "nas"), Mount(tmp_path / "gone", "uuid:g", "G")])
    assert [(s.name, s.folders) for s in found] == [
        ("EOS", (card / "DCIM",)), ("Pixel 7", (phone / "Espace interne" / "DCIM",))]


def test_a_stick_is_all_looked_at_and_offered_only_before_her(card, tmp_path):
    stick = tmp_path / "stick"
    make_photo(stick / "Noël" / "a.jpg")
    both = supports([Mount(card, "uuid:eos", "EOS"), Mount(stick, "uuid:k", "CLE")], stick=lambda path: True)
    assert [(s.name, s.folders) for s in both] == [("EOS", (card / "DCIM",)), ("CLE", (stick,))]  # A card stays one.
    assert [(s.offered(True), s.offered(False)) for s in both] == [(True, True), (True, False)]
    assert not supports([Mount(stick, "uuid:k", "CLE")], stick=lambda path: False)  # A hard disk.


# -- the page --------------------------------------------------------------------------------


@pytest.fixture
def importing(page, card, tmp_path):  # noqa: F811
    page.settings.setValue("import/folder", str(tmp_path / "Photos importées"))
    page.importing.mounts = lambda: [Mount(card, "uuid:eos", "EOS")]
    return page.importing


def wait(done):
    for _ in range(200):
        if done():
            return True
        QTest.qWait(20)
    return done()


def test_a_card_plugged_in_is_offered_copied_and_shown(page, importing, card):  # noqa: F811
    importing.look()
    assert wait(lambda: page.asked) and "4 nouvelles photos sur « EOS »" in page.asked[-1][3]
    page.questions.answer(page.asked[-1][0], True, "")
    form = page.preferences.form
    assert form["title"] == "4 nouvelles photos sur « EOS »" and form["yes"] == "Importer"
    assert page.preferences.submit({"name": "Noël: chez Nina", "which": "all"}) == ""
    assert wait(lambda: page.asked[-1][2] == "Importer des photos" and "importées dans" in page.asked[-1][3])
    assert "4 photos importées dans « Noël chez Nina », et vérifiées." in page.asked[-1][3]
    assert "Rien n'a été effacé sur « EOS »" in page.asked[-1][4]
    assert wait(lambda: len(page.grid.elements) >= 3) and page.view.source.folder == importing.folder / "Noël chez Nina"
    page.questions.answer(page.asked[-1][0], True, "")
    importing.look_at("EOS", (card / "DCIM",), HER_DEVICE)
    assert wait(lambda: "Aucune nouvelle photo" in page.asked[-1][3])


def test_declined_it_is_not_offered_again_until_a_later_photo(page, importing, card):  # noqa: F811
    importing.look()
    assert wait(lambda: page.asked)
    page.questions.answer(page.asked[-1][0], False, "")
    importing._plugged = frozenset()  # Unplugged, plugged again.
    importing.look()
    assert wait(lambda: not importing._seeking.running and not importing.running) and len(page.asked) == 1
    make_photo(card / "DCIM" / "100CANON" / "IMG_0003.JPG", size=(80, 50))
    importing._plugged = frozenset()
    importing.look()
    assert wait(lambda: len(page.asked) == 2)


def test_from_a_folder_what_others_made_of_them_is_asked(page, importing, card):  # noqa: F811
    importing.mounts = lambda: []
    importing.ask()
    assert wait(lambda: page.asked) and "Aucune carte" in page.asked[-1][3]
    page.questions.answer(page.asked[-1][0], True, "0")
    page.preferences.toFolder(QUrl.fromLocalFile(str(card)))
    assert wait(lambda: page.preferences.form.get("yes") == "Importer")
    assert [f["key"] for f in page.preferences.form["fields"]][-1] == "settings"
    page.preferences.submit({"name": "Reçues", "settings": "no"})
    assert wait(lambda: "importées dans" in page.asked[-1][3])
    assert not list((importing.folder / "Reçues").glob("*.xmp"))


def test_stopped_what_is_copied_stays(page, importing, card):  # noqa: F811
    arrival_look = Arrival((card / "DCIM",), Known(page.library)).look()
    importing._ask("EOS", (card / "DCIM",), HER_DEVICE, arrival_look)
    page.preferences.submit({"name": "Noël"})
    page.stopWork()
    assert wait(lambda: page.asked and "Import arrêté" in page.asked[-1][3])
    assert not list(importing.folder.rglob("*.partiel"))


def test_a_stick_is_offered_to_who_is_there_else_named_when_asked(page, importing, tmp_path, monkeypatch):  # noqa: F811
    stick = tmp_path / "stick"
    make_photo(stick / "Noël" / "a.jpg")
    monkeypatch.setattr(arrivals.supports, "__defaults__", (lambda path: True,))
    here = [Mount(stick, "uuid:k", "CLE")]
    importing.mounts = lambda: here
    monkeypatch.setattr(importing, "_is_before_her", lambda: True)
    importing.look()  # There before the application: nobody plugged it in just now.
    assert wait(lambda: not importing._seeking.running and not importing.running) and not page.asked
    monkeypatch.setattr(importing, "_is_before_her", lambda: False)
    importing._plugged = frozenset()  # Plugged in while she is in another window.
    importing.look()
    assert wait(lambda: not importing._seeking.running and not importing.running) and not page.asked
    importing.ask()
    assert wait(lambda: page.asked) and "« CLE »" in str(page.asked[-1])
    page.questions.answer(page.asked[-1][0], False, "")
    monkeypatch.setattr(importing, "_is_before_her", lambda: True)
    importing._plugged = frozenset()
    importing.look()
    assert wait(lambda: len(page.asked) == 2) and "1 nouvelle photo sur « CLE »" in page.asked[-1][3]


def test_the_look_is_said_and_can_be_stopped(page, importing, card, monkeypatch):  # noqa: F811
    hold = threading.Event()
    look = Arrival.look

    def slow(self):
        hold.wait(5)
        return look(self)
    monkeypatch.setattr(Arrival, "look", slow)
    importing.look()
    assert wait(lambda: "« EOS » : recherche des nouvelles photos" in page.progress.text) and page.progress.stoppable
    page.stopWork()
    hold.set()
    assert wait(lambda: not importing.running) and not page.asked and page.progress.text == ""
