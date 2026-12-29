"""The picture that stands for a video (core/video)."""

from datetime import datetime

import pytest

from photospaces.core import Library, ThumbnailCache, previews
from photospaces.core.exif import read_header
from photospaces.core.imaging import load_preview
from photospaces.core.scan import accompanies

from conftest import make_photo, snapshot_tree


def make_video(path, size=(320, 180), seconds=2):
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    path.parent.mkdir(parents=True, exist_ok=True)
    film = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, size)
    for _ in range(10 * seconds):
        film.write(np.full((size[1], size[0], 3), (40, 40, 200), np.uint8))  # Red (BGR).
    film.release()
    return path


def test_a_video_shows_one_of_its_moments(tmp_path):
    path = make_video(tmp_path / "p" / "IMG_1.MP4")
    before = snapshot_tree(tmp_path / "p")
    thumb = ThumbnailCache(tmp_path / "cache").get(path)
    from PIL import Image
    with Image.open(thumb) as image:
        assert image.size == (256, 144) and image.getpixel((100, 70))[0] > 150
    assert read_header(path).size == (320, 180)
    assert load_preview(path, 100) is None  # Not a photo: nothing to retouch, nor to print.
    assert snapshot_tree(tmp_path / "p") == before


def test_shorter_than_a_moment(tmp_path):
    assert read_header(make_video(tmp_path / "a.mp4", seconds=1)).size == (320, 180)


def test_the_small_picture_beside_it_says_the_day_or_stands_for_it(tmp_path):
    day = datetime(2016, 1, 17, 15)
    film = make_video(tmp_path / "MAH1.MP4")
    (tmp_path / "MAH2.MP4").write_bytes(b"not a film")
    for name in ("MAH1", "MAH2"):
        make_photo(tmp_path / f"{name}.JPG", day, size=(160, 120)).rename(tmp_path / f"{name}.THM")
    assert (read_header(film).size, read_header(film).taken_at) == ((320, 180), day)
    assert (read_header(tmp_path / "MAH2.MP4").size, read_header(tmp_path / "MAH2.MP4").taken_at) == ((160, 120), day)
    assert accompanies("MAH1.THM", {"mah1.thm", "mah1.mp4"}) and not accompanies("MAH3.THM", {"mah3.thm"})


def test_a_broken_video_has_no_picture(tmp_path):
    (tmp_path / "a.mov").write_bytes(b"not a film")
    assert read_header(tmp_path / "a.mov").size is None
    assert ThumbnailCache(tmp_path / "cache").get(tmp_path / "a.mov") is None


def test_its_proportions_are_read_in_the_background(tmp_path):
    path = make_video(tmp_path / "p" / "IMG_1.MP4").resolve()
    library = Library()
    root = library.add_folder(tmp_path / "p")
    library.refresh(root, read_dates=False)
    assert library.pending_dates() == [path]
    header = read_header(path)
    library.apply_dates([(path, header.taken_at, header.size, header.camera, None)])
    assert previews.proportions(library.get(path)) == 320 / 180
