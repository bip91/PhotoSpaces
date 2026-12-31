"""What Picasa kept, taken up (core/picasa.py, quick/takingup.py)."""

from datetime import datetime

import pytest
from conftest import make_photo, snapshot_tree
from PIL import Image
from PySide6.QtTest import QTest
from test_quick import app, page, root  # noqa: F401 (fixtures)

from photospaces.core import Library
from photospaces.core.edits import Adjust, Crop, Orient, render
from photospaces.core.marks import News
from photospaces.core.picasa import read

INI = """[Picasa]\r
name=Vacances\r
[Contacts2]\r
b8e4117cf1d6615b=Lucie Moreau;;\r
[.album:abc]\r
name=Été à Cancale\r
token=abc\r
[a.jpg]\r
star=yes\r
caption=La plage, à marée basse\r
rotate=rotate(1)\r
filters=crop64=1,40000000c000;fill=1,0.300000;\r
albums=abc\r
backuphash=1\r
[b.jpg]\r
filters=fill=1,0.500000;fill=1,0.500000;tilt=1,0.280632,0.000000;\r
faces=rect64(2000400060008000),b8e4117cf1d6615b;rect64(3f845bcb59418507),ffffffffffffffff\r
keywords=mer,vent\r
[c.jpg]\r
filters=enhance=1;\r
[gone.jpg]\r
star=yes\r
"""


@pytest.fixture
def folder(tmp_path):
    there = tmp_path / "picasa"
    make_photo(there / "a.jpg", datetime(2010, 7, 1), size=(80, 40))
    make_photo(there / "b.jpg", datetime(2010, 7, 2), size=(80, 40), orientation=6)
    make_photo(there / "c.jpg", datetime(2010, 7, 3), size=(80, 40))
    (there / ".picasa.ini").write_text(INI, "utf-8", newline="")
    return there


def test_what_picasa_says_is_read(folder):
    marks = read([folder / ".picasa.ini", folder / "missing" / ".picasa.ini"])
    a, b, c = (folder / f"{n}.jpg" for n in "abc")
    assert marks.favorites == (a,) and marks.comments == {a: "La plage, à marée basse"}
    assert marks.albums == {"Été à Cancale": (a,)} and marks.tags == {"mer": (b,), "vent": (b,)}
    assert set(marks.retouches) == {a, b, c} and marks.left == 2  # « tilt » is not guessed, a crop of nothing neither.
    # A quarter turn clockwise of 6: the pixels' left is the top once upright.
    assert marks.faces == {b: (("Lucie Moreau", (0.5, 0.125, 0.25, 0.25)),)}


def test_a_crop_is_of_the_pixels_before_they_are_turned(folder):
    recipe = read([folder / ".picasa.ini"]).retouches[folder / "a.jpg"]()
    # rect64(0000 4000 0000 c000), its first zeros not written: nothing wide, refused.
    assert recipe.get("crop") is None and recipe.get("orient") == Orient(1) and recipe.get("adjust") == Adjust(shadows=30)
    # Left 0, top 1/4, right 1/2, bottom 3/4 of the pixels; turned clockwise: x 1/4 to 3/4, y 0 to 1/2.
    (folder / ".picasa.ini").write_text("[a.jpg]\nrotate=rotate(1)\nfilters=crop64=1,40008000c000;\n")
    recipe = read([folder / ".picasa.ini"]).retouches[folder / "a.jpg"]()
    assert recipe.get("crop") == Crop(0.25, 0.0, 0.5, 0.5) and recipe.output_size((80, 40)) == (20, 40)


def test_its_turn_takes_the_place_of_the_camera_s(folder):
    (folder / ".picasa.ini").write_text("[b.jpg]\nrotate=rotate(1)\n[c.jpg]\nrotate=rotate(3)\n")
    retouches = read([folder / ".picasa.ini"]).retouches
    assert not retouches[folder / "b.jpg"]()  # Already upright by its EXIF.
    assert retouches[folder / "c.jpg"]().get("orient") == Orient(3)


def test_an_old_file_in_another_writing(folder):
    (folder / ".picasa.ini").write_bytes("[a.jpg]\ncaption=Fête\n".encode("cp1252"))
    assert read([folder / ".picasa.ini"]).comments == {folder / "a.jpg": "Fête"}


def test_the_shadows_alone_are_lit(tmp_path):
    photo = tmp_path / "ramp.png"
    ramp = Image.new("RGB", (256, 4))
    ramp.putdata([(x, x, x) for _ in range(4) for x in range(256)])
    ramp.save(photo)
    from photospaces.core.edits import Recipe
    for amount in (100, 30, -100):
        lit = [v[0] for v in render(photo, 256, Recipe((Adjust(shadows=amount),)))[0].crop((0, 0, 256, 1)).getdata()]
        assert lit == sorted(lit) and lit[0] == 0 and lit[255] == 255
        assert (lit[50] > 50) is (amount > 0) and abs(lit[230] - 230) <= 2
    assert "shadows" not in Adjust(light=10).to_dict()  # Recipes made before are the same.
    assert Adjust.from_dict(Adjust(shadows=30).to_dict()) == Adjust(shadows=30)


def test_only_what_is_not_said_here(folder):
    library = Library()
    root = library.add_folder(folder)
    library.refresh(root, files=list(library.accesses[root].files()))
    access = library.accesses[root]
    assert access.tells and access.teller == "Picasa"
    from photospaces.core.edits import Recipe
    library.edits.put({root / "a.jpg": Recipe((Orient(2),))})
    library.edits.put({root / "a.jpg": Recipe()})  # Back to the original: hers, it stays.
    news = News(library, access.marks())
    assert set(news.retouches) == {root / "b.jpg", root / "c.jpg"} and len(news.favorites) == 1


def wait(done):
    for _ in range(300):
        if done():
            return True
        QTest.qWait(20)
    return done()


def test_offered_once_taken_in_one_step_nothing_written(page, folder):  # noqa: F811
    before = snapshot_tree(folder)
    page.folders.open(folder)
    assert wait(lambda: page.asked and page.asked[-1][2] == "Ce que vous avez déjà fait")
    said = page.asked[-1][3]
    assert "Picasa garde aussi" in said and "3 retouches" in said and "1 personne" in said and "1 favori" in said
    assert "Sur 2 photos," in page.asked[-1][4]
    page.questions.answer(page.asked[-1][0], True, "")
    assert wait(lambda: page.asked[-1][2] == "Étiquette « mer »")
    page.questions.answer(page.asked[-1][0], False, "")
    library, a, b = page.library, folder / "a.jpg", folder / "b.jpg"
    assert library.stars(a) == 3 and library.edits.get(b).get("adjust") == Adjust(shadows=75)
    lucie = library.people.find("Lucie Moreau")
    assert [t.region for t in library.people.tags(lucie.id)] == [(0.5, 0.125, 0.25, 0.25)]
    page.undo()
    assert library.stars(a) == 0 and not library.edits.get(b) and library.people.find("Lucie Moreau") is None
    assert snapshot_tree(folder) == before
    asked = len(page.asked)
    page.controller.rescan(folder)
    QTest.qWait(400)
    assert len(page.asked) == asked
    menu = page.column.lineMenu(f"folder:{folder}")
    assert any(i["text"] == "Reprendre votre travail de Picasa…" for i in menu)
