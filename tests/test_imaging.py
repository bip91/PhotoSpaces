from photospaces.core.imaging import load_preview

from conftest import make_photo, snapshot_tree


def test_preview_is_upright_and_bounded(tmp_path):
    photo = make_photo(tmp_path / "p.jpg", size=(1200, 600), orientation=6)
    before = snapshot_tree(tmp_path)
    image = load_preview(photo, 400)
    assert image.mode == "RGB"
    assert max(image.size) <= 400 and image.size[0] < image.size[1]
    assert snapshot_tree(tmp_path) == before


def test_preview_of_undecodable_files(tmp_path):
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"nope")
    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes(b"%PDF")
    assert load_preview(broken, 400) is None
    assert load_preview(pdf, 400) is None
