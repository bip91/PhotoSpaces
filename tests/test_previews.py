"""Previews (docs/05, A13): the element gives its proportions and its whole
picture; the display asks, and knows nothing of the type."""

from datetime import datetime
from pathlib import Path

from photospaces.core import Library, previews
from photospaces.core.elements import Element, Kind
from photospaces.core.exif import Header, read_header

from conftest import make_photo, snapshot_tree


def test_header_gives_date_and_size_as_shown(tmp_path):
    landscape = make_photo(tmp_path / "a.jpg", datetime(2020, 1, 2, 3, 4, 5), size=(400, 300))
    turned = make_photo(tmp_path / "b.jpg", size=(400, 300), orientation=6)  # A quarter turn.
    broken = tmp_path / "c.jpg"
    broken.write_bytes(b"not a photo")
    assert read_header(landscape) == Header(datetime(2020, 1, 2, 3, 4, 5), (400, 300))
    assert read_header(turned) == Header(None, (300, 400))
    assert read_header(broken) == Header()


def test_proportions_come_with_the_dates(tmp_path):
    root = tmp_path / "Photos"
    make_photo(root / "paysage.jpg", size=(400, 300))
    make_photo(root / "portrait.jpg", size=(400, 300), orientation=6)
    (root / "menu.pdf").write_bytes(b"%PDF-1.4 fake")
    before = snapshot_tree(root)

    lib = Library()
    lib.add_folder(root)
    lib.refresh(root)  # Opened at once: headers not read yet.
    by_name = {e.name: e for e in lib.elements()}
    assert previews.proportions(by_name["paysage.jpg"]) is None  # The display assumes 4:3.
    lib.apply_dates((p, *_header(p)) for p in lib.pending_dates())
    by_name = {e.name: e for e in lib.elements()}
    assert previews.proportions(by_name["paysage.jpg"]) == 4 / 3
    assert previews.proportions(by_name["portrait.jpg"]) == 3 / 4
    assert previews.proportions(by_name["menu.pdf"]) is None
    assert snapshot_tree(root) == before  # Read only.


def _header(path):
    header = read_header(path)
    return header.taken_at, header.size


def test_the_universe_keeps_the_proportions(tmp_path):
    from photospaces.engine import open_universe
    root = tmp_path / "Photos"
    make_photo(root / "portrait.jpg", size=(400, 300), orientation=6)
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    Library(engine=engine).open_folder(root)
    engine.close()
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    again = Library(engine=engine)
    again.add_folder(root)  # What the universe knows, without reading the disk.
    (element,) = again.elements()
    assert (element.width, element.height) == (300, 400)
    engine.close()


def test_preview_is_the_whole_picture_upright(tmp_path):
    lib = Library()
    make_photo(tmp_path / "P" / "portrait.jpg", size=(1200, 600), orientation=6)
    (tmp_path / "P" / "menu.pdf").write_bytes(b"%PDF-1.4 fake")
    lib.open_folder(tmp_path / "P")
    by_name = {e.name: e for e in lib.elements()}
    image = previews.preview(by_name["portrait.jpg"], 256)
    assert image.size == (128, 256)  # Whole, upright, never cropped.
    assert previews.preview(by_name["portrait.jpg"], 256, part="page 2") is None  # No parts.
    pdf = by_name["menu.pdf"]
    assert not previews.has_preview(pdf) and previews.preview(pdf, 256) is None
    assert previews.icon(pdf) == "document"


def test_a_raw_photo_has_no_preview_yet():
    raw = Element(Path("/p/IMG.CR2"), Path("/p"), "IMG.CR2", Kind.PHOTO, 1, 0.0, 0.0)
    assert not previews.has_preview(raw) and previews.icon(raw) == "photo"


def test_a_raw_and_a_jpeg_are_photos_not_read_alike():
    """The decoder goes by the file's format, not by the element's kind."""
    jpeg = Element(Path("/p/IMG.JPG"), Path("/p"), "IMG.JPG", Kind.PHOTO, 1, 0.0, 0.0)
    raw = Element(Path("/p/IMG.CR2"), Path("/p"), "IMG.CR2", Kind.PHOTO, 1, 0.0, 0.0)
    assert isinstance(previews.decoder_of(jpeg), previews.PillowDecoder)
    assert previews.decoder_of(raw) is None
    assert "Previewable" in previews.decoder_of(jpeg).traits


def test_a_new_decoder_appears_in_every_display(monkeypatch):
    """A video decoder (a plugin, later) registers its formats."""
    class Poster:
        extensions = frozenset({".mp4"})
        traits = ("Previewable",)

        def proportions(self, element):
            return 16 / 9

        def image(self, element, max_side, part):
            return f"image at {part or 'start'}"

    monkeypatch.setattr(previews, "DECODERS", dict(previews.DECODERS))
    previews.register(Poster())
    clip = Element(Path("/p/clip.mp4"), Path("/p"), "clip.mp4", Kind.VIDEO, 1, 0.0, 0.0)
    assert previews.has_preview(clip) and previews.proportions(clip) == 16 / 9
    assert previews.preview(clip, 256, part="10 s") == "image at 10 s"
