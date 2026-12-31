"""New versions (core/releases, core/download, quick/updates), and one window only (quick/single)."""

import hashlib
import io
import json
from pathlib import Path

import pytest
from PySide6.QtTest import QTest
from test_quick import app, page, root  # noqa: F401 (fixtures)

from photospaces import SITE
from photospaces.core import releases
from photospaces.core.releases import THIS, AppImage, Installation, newer, read, version_of, written
from photospaces.quick.single import Single, Unanswered, name_of, shown_already

NEXT = (THIS[0], THIS[1], THIS[2] + 1)


def starts(version, code=0) -> bytes:
    """A program that says its version, as a package does."""
    return f'#!/bin/sh\n[ "$1" = "--version" ] && echo {written(version)}\nexit {code}\n'.encode()


def published(tag, program=b"", name=AppImage.name, draft=False, site=SITE, body="**Du neuf**"):
    return {"tag_name": tag, "draft": draft, "body": body, "assets": [{
        "name": name, "size": len(program), "digest": "sha256:" + hashlib.sha256(program).hexdigest(),
        "browser_download_url": f"{site}/releases/download/{tag}/{name}"}]}


@pytest.fixture
def installed(tmp_path):
    path = tmp_path / "Mes programmes" / "Photos.AppImage"  # Whatever she called it.
    path.parent.mkdir()
    path.write_bytes(starts(THIS))
    path.chmod(0o755)
    return AppImage(path, tmp_path / "data" / "version précédente")


def release(program, tag=None):
    return read(json.dumps([published(tag or "v" + written(NEXT), program)]).encode())[0]


def test_only_what_is_published_and_later_is_a_new_version():
    assert version_of("v0.9.1") == (0, 9, 1) and version_of("1.0") == (1, 0, 0)
    assert version_of("essai") is None and version_of("v1.0-beta") is None
    said = [published("v0.9.10"), published("v0.9.9"), published("v2.0.0", draft=True), published("nightly")]
    asked = []
    found = newer(lambda url, headers: asked.append(url) or json.dumps(said).encode(), than=(0, 9, 0))
    assert found.number == "0.9.10" and asked == [releases.ASKED]  # 10 is after 9.
    assert newer(lambda url, headers: json.dumps(said).encode(), than=(0, 9, 10)) is None
    assert newer(lambda url, headers: b"[]") is None
    assert not read(json.dumps([published("v9.0.0", site="https://ailleurs.example")]).encode())[0].files


def test_it_replaces_itself_and_can_go_back(installed):
    old, new = starts(THIS), starts(NEXT)
    installed.opener = lambda url: io.BytesIO(new)
    pieces = []
    installed.take(release(new), pieces.append)
    assert installed.path.read_bytes() == new and installed.path.stat().st_mode & 0o100 and sum(pieces) == len(new)
    assert installed.previous == THIS and [f.name for f in installed.path.parent.iterdir()] == ["Photos.AppImage"]
    installed.go_back()
    assert installed.path.read_bytes() == old and installed.path.stat().st_mode & 0o100 and installed.previous is None


@pytest.mark.parametrize("given, asked", [
    (starts(NEXT, code=1), None),  # It does not start here.
    (starts(THIS), None),  # Not what it says it is.
    (b"cut", starts(NEXT)),  # Not the file expected.
])
def test_what_is_not_right_replaces_nothing(installed, given, asked):
    installed.opener = lambda url: io.BytesIO(given)
    with pytest.raises(OSError):
        installed.take(release(asked or given))
    assert installed.path.read_bytes() == starts(THIS) and len(list(installed.path.parent.iterdir())) == 1
    assert installed.previous is None


def wait(done):
    for _ in range(300):
        if done():
            return True
        QTest.qWait(10)
    return done()


def test_said_once_taken_after_yes(page, installed, monkeypatch):  # noqa: F811
    updates, new = page.updates, starts(NEXT)
    updates.newer = lambda: release(new)
    installed.opener = lambda url: io.BytesIO(new)
    updates.start(installed)
    assert wait(lambda: page.asked) and written(NEXT) in page.asked[-1][3] and "Du neuf" in page.asked[-1][4]
    page.questions.answer(page.asked[-1][0], False, "")
    page.settings.setValue("updates/looked", "2000-01-01")
    updates._look_daily()
    assert wait(lambda: not updates._looking.running) and len(page.asked) == 1  # Declined: not twice.
    updates.look(asked=True)
    assert wait(lambda: len(page.asked) == 2)
    page.questions.answer(page.asked[-1][0], True, "")
    assert wait(lambda: len(page.asked) == 3) and "est prête" in page.asked[-1][3]
    assert installed.path.read_bytes() == new and not updates.restarting
    page.preferences.open("updates")
    assert any(r["title"] == "Version d'avant" for c in page.preferences.content for r in c["rows"])
    left = []
    monkeypatch.setattr("photospaces.quick.updates.QGuiApplication.quit", lambda: left.append(1))
    page.questions.answer(page.asked[-1][0], True, "")
    assert left and updates.restarting


def test_nothing_is_looked_for_when_she_said_never_or_today(page):  # noqa: F811
    looked, updates = [], page.updates
    updates.newer = lambda: looked.append(1)
    updates.set_daily(False)
    updates.start(Installation())
    updates.set_daily(True)
    updates._look_daily()
    assert wait(lambda: looked and not updates._looking.running)
    updates._look_daily()
    QTest.qWait(50)
    assert looked == [1] and not page.asked


def test_from_its_sources_it_only_shows_the_page(page):  # noqa: F811
    updates, went = page.updates, []
    updates.newer, updates.opener = lambda: release(starts(NEXT)), went.append
    updates.look(asked=True)
    assert wait(lambda: page.asked) and page.asked[-1][5] == "Voir la page"
    page.questions.answer(page.asked[-1][0], True, "")
    assert went[0].toString() == f"{SITE}/releases/tag/v{written(NEXT)}"


def test_a_page_that_does_not_answer_is_said_only_if_asked(page):  # noqa: F811
    def broken():
        raise OSError("no network")
    page.updates.newer = broken
    page.updates.look()
    assert wait(lambda: not page.updates._looking.running) and not page.asked
    page.updates.look(asked=True)
    assert wait(lambda: page.asked) and page.asked[-1][1] == "message"


SECOND = """
import sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from photospaces.quick.single import shown_already
app = QCoreApplication([])
print(shown_already(sys.argv[1], [Path(sys.argv[2])]))
"""


def test_a_second_start_shows_the_first(app, tmp_path):  # noqa: F811
    import subprocess
    import sys
    name = name_of(tmp_path)
    assert name != name_of(tmp_path / "other") and not shown_already(name, [])
    single, got = Single(name), []
    single.asked.connect(lambda folders, token: got.append(folders))
    second = subprocess.Popen([sys.executable, "-c", SECOND, name, "Images"], cwd=tmp_path, stdout=subprocess.PIPE, text=True)
    assert wait(lambda: second.poll() is not None) and second.stdout.read().strip() == "True"
    assert got == [[Path(tmp_path / "Images")]]
    with pytest.raises(Unanswered):
        shown_already(name, [], wait_ms=50)  # From here, the first cannot answer.
    single.close()
    assert not shown_already(name, [])
