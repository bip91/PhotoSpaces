"""Migration step 8: what makes a search over 50 000 elements fit in 100 ms
(tools/bench_search.py measures it) must not change what it finds."""

from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

from photospaces.core import (
    AllSource, DateCriterion, Element, ExtensionCriterion, FolderCriterion, Kind, KindCriterion,
    Library, NameCriterion, NotCriterion, Query, View,
)
from photospaces.core.folding import fold


def element(name="IMG_0001.JPG", taken_at=None, mtime=1_700_000_000.0, folder="/p/Noël"):
    return Element(Path(folder) / name, Path("/p"), name, Kind.PHOTO, 10, mtime, mtime, taken_at)


def test_fold():
    assert fold("IMG_0001.JPG") == "img_0001.jpg"
    assert fold("Noël à l'Été") == "noel a l'ete"
    assert fold("STRASSE ß") == "strasse ss"


def test_worked_out_fields_follow_the_element():
    e = element("Sapin de Noël.HEIC", datetime(2023, 12, 25, 18, 0))
    assert e.date == datetime(2023, 12, 25, 18, 0)
    assert e.day == date(2023, 12, 25).toordinal()
    assert e.folded_name == "sapin de noel.heic" and e.extension == ".heic"
    assert e.folder_text == str(Path("/p/Noël"))
    later = replace(e, taken_at=datetime(2024, 1, 2, 8, 0))  # A date read in the background.
    assert later.day == date(2024, 1, 2).toordinal() and later.sort_key > e.sort_key
    undated = element(mtime=datetime(2020, 5, 1, 12, 0).timestamp())
    assert undated.date == datetime(2020, 5, 1, 12, 0)  # The file's date, local time.
    assert replace(e, id="x") == replace(e, id="x")  # Worked-out fields take no part.


def test_sort_key_orders_by_date_then_name():
    a = element("b.jpg", datetime(1975, 6, 1, 10, 0))  # Before 1970: no timestamp involved.
    b = element("a.jpg", datetime(1975, 6, 1, 10, 0))
    c = element("c.jpg", datetime(1975, 6, 1, 10, 0, 1))
    assert sorted([c, a, b], key=lambda e: e.sort_key) == [b, a, c]


def test_compiled_query_agrees_with_the_criteria(photos):
    """The predicate (grouped once) finds what the families rule says:
    AND between families, OR within one, an exclusion removes."""
    lib = Library()
    lib.open_folder(photos)
    root = photos.resolve()
    queries = [
        Query(),
        Query((NameCriterion("img"),)),
        Query((KindCriterion(Kind.PHOTO), KindCriterion(Kind.VIDEO))),
        Query((DateCriterion.year(2024), NameCriterion("0002"))),
        Query((FolderCriterion(root / "Noël"), NotCriterion(ExtensionCriterion(".pdf")))),
        Query((NotCriterion(NameCriterion("sapin")),)),
        Query((ExtensionCriterion(".mp4"), KindCriterion(Kind.OTHER), NameCriterion("e"))),
    ]
    for query in queries:
        def by_rule(e, query=query):
            families = {}
            for c in query.criteria:
                if isinstance(c, NotCriterion):
                    if c.inner.matches(e):
                        return False
                else:
                    families[c.family] = families.get(c.family, False) or c.matches(e)
            return all(families.values())
        expected = sorted(e.name for e in lib.elements() if by_rule(e))
        assert sorted(e.name for e in View(AllSource(), query).elements(lib)) == expected, query
