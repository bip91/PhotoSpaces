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


def test_a_folder_test_on_the_folders_text(tmp_path):
    from photospaces.core.paths import folder_within
    inside = folder_within(tmp_path / "Photos")
    assert inside(str(tmp_path / "Photos")) and inside(str(tmp_path / "Photos" / "2024"))
    assert not inside(str(tmp_path / "Photos2")) and not inside(str(tmp_path))
