import os

from PIL import Image

from photospaces.core import ThumbnailCache
from photospaces.core.thumbnails import default_cache_dir

from conftest import make_photo, snapshot_tree


def test_thumbnail_is_made_once_and_cached(tmp_path):
    photo = make_photo(tmp_path / "src" / "p.jpg", size=(1200, 800))
    cache = ThumbnailCache(tmp_path / "cache", size=128)
    first = cache.get(photo)
    assert first is not None and first.is_relative_to(tmp_path / "cache")
    with Image.open(first) as thumb:
        assert max(thumb.size) == 128
    mtime = first.stat().st_mtime_ns
    assert cache.get(photo) == first
    assert first.stat().st_mtime_ns == mtime


def test_thumbnail_follows_exif_orientation(tmp_path):
    photo = make_photo(tmp_path / "p.jpg", size=(200, 100), orientation=6)  # Rotated 90°.
    with Image.open(ThumbnailCache(tmp_path / "cache").get(photo)) as thumb:
        assert thumb.size[0] < thumb.size[1]


def test_key_changes_with_modification(tmp_path):
    photo = make_photo(tmp_path / "p.jpg")
    cache = ThumbnailCache(tmp_path / "cache")
    first = cache.get(photo)
    os.utime(photo, ns=(0, photo.stat().st_mtime_ns + 10**9))
    assert cache.get(photo) != first


def test_undecodable_files(tmp_path):
    cache = ThumbnailCache(tmp_path / "cache")
    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes(b"%PDF")
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"nope")
    assert cache.get(pdf) is None
    assert cache.get(broken) is None
    assert cache.get(tmp_path / "missing.jpg") is None


def test_source_untouched(tmp_path):
    src = tmp_path / "src"
    make_photo(src / "p.jpg")
    before = snapshot_tree(src)
    ThumbnailCache(tmp_path / "cache").get(src / "p.jpg")
    assert snapshot_tree(src) == before


def test_cache_dir_override(monkeypatch, tmp_path):
    monkeypatch.setenv("PHOTOSPACES_CACHE_DIR", str(tmp_path))
    assert default_cache_dir() == tmp_path


def test_a_face_is_cut_once_and_kept_in_the_cache(tmp_path):
    from photospaces.core.thumbnails import Stamp
    src = tmp_path / "src"
    photo = make_photo(src / "p.jpg", size=(1200, 800))
    before = snapshot_tree(src)
    cache, cuts = ThumbnailCache(tmp_path / "cache"), []

    def cut(path, region, side):
        cuts.append(region)
        return Image.new("RGB", (side, side), "red")
    region = (0.4, 0.3, 0.1, 0.15)
    kept = cache.face(photo, region, 64, cut)
    assert kept is not None and kept.is_relative_to(tmp_path / "cache")
    with Image.open(kept) as face:
        assert face.size == (64, 64)
    assert cache.face(photo, region, 64, cut) == kept and len(cuts) == 1
    assert cache.face(photo, region, 96, cut) != kept and len(cuts) == 2  # Another size, another picture.
    st = photo.stat()
    stamp = Stamp(st.st_size, st.st_mtime, 1200, 800)
    photo.rename(tmp_path / "away.jpg")  # Its disk unplugged: the face kept is still there.
    assert cache.face(photo, region, 64, cut, stamp) == kept and len(cuts) == 2
    assert cache.face(photo, region, 64, cut) is None
    (tmp_path / "away.jpg").rename(photo)
    assert snapshot_tree(src) == before
    assert cache.face(photo, region, 32, lambda *a: None) is None  # Unreadable: nothing kept.


def test_kept_gives_a_thumbnail_only_once_made(tmp_path):
    photo = make_photo(tmp_path / "photos" / "a.jpg")
    cache = ThumbnailCache(tmp_path / "cache")
    assert cache.kept(photo) is None  # Nothing is made by asking.
    made = cache.get(photo)
    assert cache.kept(photo) == made
