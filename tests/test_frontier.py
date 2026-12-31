"""What goes out passes a frontier (core/frontier.py, core/production.py, docs/08)."""

import io

import pytest
from PIL import Image, ImageCms

from photospaces.core.edits import Orient, Recipe
from photospaces.core.frontier import PHOTO_ONLY, Filter, Frontier, NotAllowed
from photospaces.core.production import PICTURE, FlatPicture, Leak, Piece, Unreadable, file_names


def said_all_over(path):
    """A photo that says a lot of itself, everywhere a JPEG can."""
    exif = Image.Exif()
    exif[0x010F] = "SECRET-appareil"
    exif.get_ifd(0x8825)[2] = (48.0, 38.0, 0.0)
    Image.new("RGB", (400, 300), "red").save(path, "JPEG", exif=exif, comment=b"SECRET-mots",
                                             xmp=b"<x>SECRET-xmp</x>")
    assert path.read_bytes().count(b"SECRET") == 3
    return path


def test_a_filter_lets_nothing_pass_it_does_not_name():
    assert not Filter().passes(PICTURE)
    assert Filter().stopped({PICTURE, "place"}) == {PICTURE, "place"}


def test_a_photo_goes_out_as_shown_and_says_nothing_of_itself(tmp_path):
    path = said_all_over(tmp_path / "a.jpg")
    before = path.read_bytes()
    made = PHOTO_ONLY.pass_out(FlatPicture(200), Piece(path, Recipe((Orient(1),))))
    assert b"SECRET" not in made and path.read_bytes() == before
    with Image.open(io.BytesIO(made)) as image:
        assert image.size == (150, 200) and not image.getexif()  # Turned, at most 200.


def test_a_production_that_gives_more_is_refused_before_it_makes_anything(tmp_path):
    class WholeFile(FlatPicture):
        gives = frozenset({PICTURE, "file"})

        def make(self, piece):
            raise AssertionError("made")
    with pytest.raises(NotAllowed):
        PHOTO_ONLY.pass_out(WholeFile(200), Piece(tmp_path / "a.jpg", Recipe()))


def test_what_was_made_is_read_again_and_does_not_go_out_if_it_says_more(tmp_path):
    class Careless(FlatPicture):
        def make(self, piece):
            return piece.path.read_bytes()
    with pytest.raises(Leak):
        PHOTO_ONLY.pass_out(Careless(200), Piece(said_all_over(tmp_path / "a.jpg"), Recipe()))


def test_colours_wider_than_a_screen_s_are_brought_back_and_an_unreadable_photo_is_said(tmp_path):
    lab = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    path = tmp_path / "a.jpg"
    Image.new("RGB", (40, 30), (200, 80, 40)).save(path, icc_profile=lab, quality=100)
    with Image.open(io.BytesIO(PHOTO_ONLY.pass_out(FlatPicture(40), Piece(path, Recipe())))) as image:
        assert "icc_profile" not in image.info
        assert all(abs(a - b) < 6 for a, b in zip(image.getpixel((20, 15)), (200, 80, 40)))
    (tmp_path / "b.jpg").write_bytes(b"not a photo")
    with pytest.raises(Unreadable):
        Frontier("x", Filter(frozenset({PICTURE}))).pass_out(FlatPicture(40), Piece(tmp_path / "b.jpg", Recipe()))


def test_files_are_called_as_they_were_or_by_a_number_never_two_alike(tmp_path):
    pieces = [Piece(tmp_path / name, Recipe()) for name in ("a/IMG_1.HEIC", "b/img_1.jpg", "b/Nina.png")]
    assert file_names(pieces, ".jpg", True) == ["IMG_1.jpg", "img_1 (2).jpg", "Nina.jpg"]
    assert file_names(pieces, ".jpg", False) == ["Photo 01.jpg", "Photo 02.jpg", "Photo 03.jpg"]
    assert file_names(pieces[:1], ".jpg", False) == ["Photo.jpg"]
