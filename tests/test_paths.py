from pathlib import Path

from photospaces.core.paths import is_within, within


def test_within(tmp_path):
    root = tmp_path / "photos"
    assert is_within(root, root)
    assert is_within(root / "2024" / "a.jpg", root)
    assert not is_within(tmp_path / "photos-old" / "a.jpg", root)  # Not a mere prefix.
    assert not is_within(tmp_path, root)
    inside = within(Path("/"))
    assert inside(Path("/home/a.jpg"))
