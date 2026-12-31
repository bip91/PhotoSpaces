"""How the application starts itself again, from its sources or a package."""

import json
import os
import subprocess
import sys

from photospaces import packaged


def test_from_the_sources_the_command_starts_the_server(tmp_path):
    asked = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n"
    said = subprocess.run([*packaged.command(), "--mcp", "--data", str(tmp_path)], input=asked, text=True,
                          capture_output=True, timeout=60, env={**os.environ, **packaged.surroundings()})
    assert json.loads(said.stdout.splitlines()[0])["id"] == 1, said.stderr


def test_a_package_is_started_by_its_own_file(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", "/tmp/.mount_x/photospaces")
    monkeypatch.delenv("APPIMAGE", raising=False)
    assert packaged.command() == ["/tmp/.mount_x/photospaces"] and packaged.surroundings() == {}
    monkeypatch.setenv("APPIMAGE", "/home/lucie/Photothèque.AppImage")
    assert packaged.command() == ["/home/lucie/Photothèque.AppImage"]


def test_other_programs_do_not_get_our_libraries(monkeypatch):
    monkeypatch.setenv("LD_LIBRARY_PATH", "/ours")
    packaged.give_back_environment()
    assert os.environ["LD_LIBRARY_PATH"] == "/ours"  # From the sources: the person's own.
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/hers")
    packaged.give_back_environment()
    assert os.environ["LD_LIBRARY_PATH"] == "/hers"
    packaged.give_back_environment()
    assert "LD_LIBRARY_PATH" not in os.environ


def test_what_only_the_recognition_needs_is_not_loaded_to_start():
    said = subprocess.run([sys.executable, "-c", (
        "import sys; from PySide6.QtGui import QGuiApplication; app = QGuiApplication([]);"
        "from photospaces.quick.page import MainPage; from photospaces.core import Library;"
        "from photospaces.core.recognition import Recognition; from photospaces.core.faces import FaceCache, FaceRecogniser;"
        "import pathlib, tempfile; d = pathlib.Path(tempfile.mkdtemp());"
        "r = Recognition(d, [FaceRecogniser(FaceCache(d / 'f.sqlite'))]);"
        "page = MainPage(Library(), recognition=r, outputs=d); page.actions.ensure(); r.available(); page.stop();"
        "print(sorted({'cv2', 'numpy', 'rawpy'} & set(sys.modules)))")],
        env={**os.environ, **packaged.surroundings(), "QT_QPA_PLATFORM": "offscreen", "XDG_CONFIG_HOME": os.devnull},
        capture_output=True, text=True, timeout=60)
    assert said.stdout.splitlines()[-1:] == ["[]"], said.stderr


def test_the_check_a_package_must_pass(tmp_path):
    said = subprocess.run([*packaged.command(), "--check"], capture_output=True, text=True, timeout=60,
                          env={**os.environ, **packaged.surroundings(), "XDG_CONFIG_HOME": str(tmp_path)})
    assert said.returncode == 0 and "NON" not in said.stdout, said.stdout + said.stderr


def test_the_desktop_s_modules_are_left_aside_only_while_a_package_starts(monkeypatch):
    monkeypatch.setenv("GTK3_MODULES", "hers")
    with packaged.own_modules():
        assert os.environ["GTK3_MODULES"] == "hers"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("GIO_MODULE_DIR", raising=False)
    with packaged.own_modules():
        assert "GTK3_MODULES" not in os.environ and "GIO_MODULE_DIR" in os.environ
    assert os.environ["GTK3_MODULES"] == "hers" and "GIO_MODULE_DIR" not in os.environ


def test_qt_s_own_texts_are_in_french():
    said = subprocess.run([sys.executable, "-c", (
        "from PySide6.QtCore import QCoreApplication as A\n"
        "from photospaces.quick.style import speak_french\n"
        "app = A([]); speak_french(app); print(A.translate('QPlatformTheme', 'Cancel'))")],
        capture_output=True, text=True, timeout=60, env={**os.environ, **packaged.surroundings()})
    assert said.stdout.strip() == "Annuler", said.stderr
