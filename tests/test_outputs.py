"""Outputs (presentation/outputs.py, docs/05 A15 V5): a Composition written as a
PDF or a Web page, through the output layer; only into the folder given,
never next to the photos, never over a file."""

from dataclasses import replace

from PIL import Image

from photospaces.core import Library
from photospaces.core.attributes import by_day
from photospaces.core.edits import Recipe
from photospaces.presentation.outputs import OUTPUTS, SHARING, OutputLayer, PdfOutput, WebOutput
from photospaces.core.packaging import free_name
from photospaces.core.search import KindCriterion
from photospaces.core.elements import Kind

from conftest import snapshot_tree


def elements(photos):
    lib = Library()
    lib.open_folder(photos)
    return lib, sorted(lib.elements(), key=lambda e: e.sort_key)


def no_recipe(path):
    return Recipe()


def test_the_layer_leaves_out_what_has_no_picture_and_says_so(photos):
    _, shown = elements(photos)
    pdf = PdfOutput(shown, "book-two", grouping=by_day(), title="Tout")
    left = {e.name: why for e, why in pdf.left_out}
    assert set(left) == {"clip.mp4", "menu.pdf"} and "image" in left["menu.pdf"]
    assert len(pdf.elements) == 5
    assert "GPS" in SHARING.says() and "légendes" in SHARING.says()
    only_photos = OutputLayer("Photos seulement", KindCriterion(Kind.PHOTO))
    assert len(only_photos.admit(shown, needs_pixels=False)[0]) == 5


def test_a_pdf_page_by_page_in_the_folder_given_and_never_over_a_file(photos, tmp_path):
    lib, shown = elements(photos)
    before = snapshot_tree(photos)
    shown = [replace(e, id=f"id{k}") for k, e in enumerate(shown)]
    pdf = PdfOutput(shown, "book-one", grouping=by_day(), title="Bretagne")
    pdf.captions = {shown[0].id: "Le premier matin"}
    out = tmp_path / "Sorties"
    seen = []
    first = pdf.write(out, "Bretagne", no_recipe, lambda done, total: seen.append((done, total)))
    assert first == out / "Bretagne.pdf" and first.read_bytes().startswith(b"%PDF")
    assert seen[-1] == (len(pdf.pages()), len(pdf.pages())) and len(seen) == 5  # One page a photo.
    import re  # Its pages, as written (Pillow writes PDFs, it does not read them).
    # Pages are added one by one (incremental updates): the last count is the book's.
    assert re.findall(rb"/Count (\d+)", first.read_bytes())[-1] == b"5"
    second = pdf.write(out, "Bretagne", no_recipe)
    assert second == out / "Bretagne (2).pdf"
    assert snapshot_tree(photos) == before  # Nothing written next to the photos.
    assert not list(out.glob("*.partiel"))


def test_a_page_says_only_what_the_layer_lets_out(photos):
    _, shown = elements(photos)
    shown = [replace(e, id=f"id{k}") for k, e in enumerate(shown)]
    silent = OutputLayer("Sans mots", attributes=frozenset())
    pdf = PdfOutput(shown, "book-one", grouping=by_day(), layer=silent)
    pdf.captions = {shown[0].id: "Le premier matin"}
    page = pdf.page()
    from photospaces.presentation.viewers import TextFrame
    assert [pdf.text(f, e, page) for f, e in page.frames if isinstance(f, TextFrame)] == ["", ""]
    sheet = pdf.render_page(page, no_recipe)
    assert sheet.size == pdf.pixels() == (1240, 1754)


def test_a_web_page_with_its_photos_their_words_and_no_metadata(photos, tmp_path):
    Image.new("RGB", (64, 48)).save(photos / "Noël" / "Sapin.jpg", comment=b"chez Nina")  # Written by a program.
    _, shown = elements(photos)
    shown = [replace(e, id=f"id{k}") for k, e in enumerate(shown)]
    web = WebOutput(shown, grouping=by_day(), title="Noël & Bretagne")
    web.captions = {web.elements[1].id: "<b>Le phare</b>"}
    folder = web.write(tmp_path / "Sorties", "Noël et Bretagne", no_recipe)
    page = (folder / "index.html").read_text(encoding="utf-8")
    assert "Noël &amp; Bretagne" in page and "&lt;b&gt;Le phare&lt;/b&gt;" in page  # Escaped.
    assert page.count("<h2>") == len(web.chapters()) and page.count("<figure>") == 5
    for jpeg in (folder / "photos").glob("*.jpg"):
        with Image.open(jpeg) as image:
            assert not image.getexif()  # Pixels only: no place, no camera.
        assert b"Nina" not in jpeg.read_bytes()
    assert not list((tmp_path / "Sorties").glob("*.partiel"))


def test_names_and_registry(tmp_path):
    (tmp_path / "Été.pdf").write_bytes(b"")
    assert free_name(tmp_path, "Été", ".pdf").name == "Été (2).pdf"
    assert free_name(tmp_path, 'a/b:c?', ".pdf").name == "abc.pdf"
    assert set(OUTPUTS) == {"pdf", "print", "web"}


def test_a_photo_that_fills_its_cell_covers_it(photos):
    from photospaces.presentation.viewers import PageLayout
    _, shown = elements(photos)
    layout = PageLayout("1", captions=False, titles=False, margin="narrow", spacing="none", fill=True)
    pdf = PdfOutput(shown, layout.template("mine", "Mine"))
    sheet = pdf.render_page(pdf.page(), no_recipe)
    frame = pdf.template.frames[0]
    w, h = sheet.size
    inside = [(round((frame.x + dx * frame.w) * w), round((frame.y + dy * frame.h) * h))
              for dx in (0.02, 0.98) for dy in (0.02, 0.98)]
    assert all(sheet.getpixel(p) != (255, 255, 255) for p in inside)  # No white left in the cell.


def test_an_output_lays_out_the_pages_of_their_own(photos):
    from photospaces.presentation.viewers import PageLayout
    _, shown = elements(photos)
    pdf = PdfOutput(shown[:4], "book-two")
    pdf.page_templates = {0: PageLayout("1").template("mine", "Ma page")}
    assert [len(p.elements) for p in pdf.pages()] == [1, 2, 1]
