"""Opening a folder from the window: scan in the background, then new files
get their identity by batches, without blocking the window."""

import os
import tempfile
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="photospaces-test-config-")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from photospaces.core import Library  # noqa: E402
from photospaces.quick.controller import Controller  # noqa: E402


@pytest.fixture(scope="module")
def app():
    from photospaces.quick.gcguard import MainThreadGarbageCollector

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    collector = MainThreadGarbageCollector(app)
    yield app
    collector.stop()


def wait_until_idle(app, controller, timeout=10.0):
    deadline = time.monotonic() + timeout
    while controller.busy():
        assert time.monotonic() < deadline, "still busy"
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()


def test_opening_registers_by_batches(app, photos, monkeypatch):
    monkeypatch.setattr(Controller, "IDENTITY_BATCH", 2)
    library = Library()
    controller = Controller(library)
    messages = []
    controller.progress.connect(lambda text, done, total: messages.append((text, done, total)))
    root = controller.open_folder(photos)
    wait_until_idle(app, controller)
    assert all(e.id for e in library.elements())
    assert library.pending_identities(root) == []
    steps = [m for m in messages if m[0].startswith("Enregistrement")]
    assert len(steps) >= 3 and steps[-1][1] == steps[-1][2] == len(library)
    assert messages[-1] == ("", 0, 0)
    controller.stop()


def test_stopping_leaves_the_rest_for_next_time(app, photos, monkeypatch):
    monkeypatch.setattr(Controller, "IDENTITY_BATCH", 1)
    library = Library()
    controller = Controller(library)
    root = controller.open_folder(photos)
    while not controller._identity_roots:  # Wait for the scan, not for the batches.
        app.processEvents()
    controller.stop()
    app.processEvents()
    assert library.pending_identities(root)  # Not all done, and nothing failed.
