from datetime import datetime
from pathlib import Path

from photospaces.core import Kind, kind_for
from photospaces.core.exif import parse_exif_datetime, read_capture_date
from photospaces.core.scan import TRASH_DIR_NAME, scan

from conftest import make_photo


def test_kind_for():
    assert kind_for(Path("a.JPG")) is Kind.PHOTO
    assert kind_for(Path("a.heic")) is Kind.PHOTO
    assert kind_for(Path("a.CR3")) is Kind.PHOTO
    assert kind_for(Path("a.mov")) is Kind.VIDEO
    assert kind_for(Path("a.pdf")) is Kind.OTHER
    assert kind_for(Path("README")) is Kind.OTHER


def test_parse_exif_datetime():
    assert parse_exif_datetime("2024:07:14 10:30:00") == datetime(2024, 7, 14, 10, 30)
    assert parse_exif_datetime(b"2024:07:14 10:30:00\x00") == datetime(2024, 7, 14, 10, 30)
    assert parse_exif_datetime("0000:00:00 00:00:00") is None
    assert parse_exif_datetime("    :  :     :  :  ") is None
    assert parse_exif_datetime(None) is None


def test_read_capture_date(tmp_path):
    dated = make_photo(tmp_path / "a.jpg", datetime(2020, 1, 2, 3, 4, 5))
    undated = make_photo(tmp_path / "b.jpg")
    broken = tmp_path / "c.jpg"
    broken.write_bytes(b"not a jpeg")
    assert read_capture_date(dated) == datetime(2020, 1, 2, 3, 4, 5)
    assert read_capture_date(undated) is None
    assert read_capture_date(broken) is None


def test_scan_shows_everything_but_hidden_files(photos):
    names = sorted(e.name for e in scan(photos))
    assert names == [
        "IMG_0001.jpg", "IMG_0002.jpg", "IMG_0003.jpg",
        "Sapin.jpg", "clip.mp4", "menu.pdf", "sans-date.jpg",
    ]


def test_scan_skips_the_trash(photos):
    (photos / TRASH_DIR_NAME).mkdir()
    make_photo(photos / TRASH_DIR_NAME / "x.jpg")
    assert "x.jpg" not in {e.name for e in scan(photos)}


def test_scan_dates_and_kinds(photos):
    by_name = {e.name: e for e in scan(photos)}
    assert by_name["IMG_0001.jpg"].taken_at == datetime(2024, 7, 14, 10, 30)
    assert by_name["IMG_0001.jpg"].date == datetime(2024, 7, 14, 10, 30)
    undated = by_name["sans-date.jpg"]
    assert undated.taken_at is None
    assert undated.date == datetime.fromtimestamp(undated.mtime)  # Fallback.
    assert by_name["clip.mp4"].kind is Kind.VIDEO
    assert by_name["menu.pdf"].kind is Kind.OTHER
    assert all(e.root == photos.resolve() for e in by_name.values())


def test_scan_without_dates(photos):
    assert all(e.taken_at is None for e in scan(photos, read_dates=False))
