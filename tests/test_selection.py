from pathlib import Path

from photospaces.core import Selection

A, B, C, D = (Path(x) for x in "abcd")


def test_toggle_and_count():
    s = Selection()
    assert s.toggle(A) is True
    assert A in s and len(s) == 1
    assert s.toggle(A) is False
    assert len(s) == 0


def test_check_all_invert_clear():
    s = Selection([D])
    s.check_all([A, B])
    assert set(s) == {A, B, D}
    s.invert([A, B, C])  # Only within the view: D stays checked.
    assert set(s) == {C, D}
    s.clear()
    assert len(s) == 0


def test_count_outside_view():
    s = Selection([A, B, C])
    assert s.count_outside([A]) == 2


def test_snapshot_restore():
    s = Selection([A])
    snap = s.snapshot()
    s.check_all([B, C])
    s.restore(snap)
    assert set(s) == {A}
