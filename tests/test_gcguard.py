"""Python's cycle collector must not run in worker threads (it crashed the app)."""

import gc
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from photospaces.quick.gcguard import MainThreadGarbageCollector  # noqa: E402


def test_collects_on_the_main_thread_only():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    collector = MainThreadGarbageCollector(app)
    try:
        assert not gc.isenabled()  # No automatic collection, in any thread.
        for _ in range(collector.thresholds[0] + 10):
            cycle = []
            cycle.append(cycle)
        before = gc.get_count()[0]
        collector.check()
        assert gc.get_count()[0] < before
    finally:
        collector.stop()
    assert gc.isenabled()
