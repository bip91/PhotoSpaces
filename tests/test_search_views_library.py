import os
import time
from datetime import date, datetime

from photospaces.core import (
    AllSource, CheckedSource, DateCriterion, FolderCriterion, FolderSource, Kind,
    KindCriterion, Library, NameCriterion, Not, Query, RecentSource, TrashSource, View,
    parse_term,
)
from photospaces.core.attributes import by_day, grouping

from conftest import make_photo


def names(elements):
    return sorted(e.name for e in elements)


def test_parse_term():
    assert parse_term("") is None
    assert parse_term("2024") == DateCriterion.year(2024)
    assert parse_term("2024-07") == DateCriterion.month(2024, 7)
    assert parse_term("07/2024") == DateCriterion.month(2024, 7)
    assert parse_term("Juillet 2024") == DateCriterion.month(2024, 7)
    assert parse_term("aout 2024") == DateCriterion.month(2024, 8)
    assert parse_term("14/07/2024") == DateCriterion.day(date(2024, 7, 14))
    assert parse_term("2024-07-14") == DateCriterion.day(date(2024, 7, 14))
    assert parse_term("Vidéos") == KindCriterion(Kind.VIDEO)
    assert parse_term("sapin") == NameCriterion("sapin")
    assert parse_term("2024-13") == NameCriterion("2024-13")  # Not a date.


def test_parse_exclusions():
    assert parse_term("-lzn") == Not(NameCriterion("lzn"))
    assert parse_term(" -2019") == Not(DateCriterion.year(2019))
    assert parse_term("-vidéos") == Not(KindCriterion(Kind.VIDEO))
    assert parse_term("-") is None
    assert parse_term("--x") is None
    assert Not(NameCriterion("lzn")).label == "Sauf nom : lzn"


def test_exclusions_leave_out_whatever_they_match(photos):
    lib = Library()
    lib.open_folder(photos)
    elements = lib.elements()
    match = lambda q: names(e for e in elements if q.expression.matches(e))

    q = Query().add(DateCriterion.year(2024)).add(Not(NameCriterion("0002")))
    assert match(q) == ["IMG_0001.jpg", "IMG_0003.jpg"]
    q = q.add(Not(NameCriterion("0003")))  # Each exclusion leaves out more.
    assert match(q) == ["IMG_0001.jpg"]
    only_out = Query().add(Not(KindCriterion(Kind.PHOTO)))
    assert match(only_out) == ["clip.mp4", "menu.pdf"]


def test_labels_are_french():
    assert DateCriterion.month(2024, 7).label == "Mois : juillet 2024"
    assert DateCriterion.year(2024).label == "Année : 2024"
    assert Not(DateCriterion.year(2019)).label == "Sauf année : 2019"
    assert KindCriterion(Kind.VIDEO).label == "Type : Vidéos"


def test_query_and_between_families_or_within(photos):
    lib = Library()
    lib.open_folder(photos)
    elements = lib.elements()
    match = lambda q: names(e for e in elements if q.expression.matches(e))

    assert match(Query()) == names(elements)
    q = Query().add(DateCriterion.year(2024))
    assert match(q) == ["IMG_0001.jpg", "IMG_0002.jpg", "IMG_0003.jpg"]
    q = q.add(NameCriterion("img_0001"))  # Case-insensitive.
    assert match(q) == ["IMG_0001.jpg"]
    q = Query().add(KindCriterion(Kind.VIDEO)).add(KindCriterion(Kind.OTHER))
    assert match(q) == ["clip.mp4", "menu.pdf"]
    q = Query().add(FolderCriterion(photos.resolve() / "Noël")).add(NameCriterion("noel"))
    assert match(q) == []
    assert match(Query().add(NameCriterion("SAPIN"))) == ["Sapin.jpg"]


def test_query_add_remove():
    c = NameCriterion("x")
    q = Query().add(c).add(c)
    assert len(q.criteria) == 1
    assert not q.remove(c)


def test_open_folder_and_nesting(photos):
    lib = Library()
    assert lib.open_folder(photos) == 7
    assert lib.open_folder(photos / "Noël") == 0  # Already covered.
    lib2 = Library()
    lib2.open_folder(photos / "Noël")
    lib2.open_folder(photos)  # Contains the first: replaces it.
    assert lib2.roots == [photos.resolve()]
    assert len(lib2) == 7


def test_views(photos):
    lib = Library()
    lib.open_folder(photos)
    root = photos.resolve()

    bretagne = View(FolderSource(root / "2024 Bretagne"))
    shown = bretagne.elements(lib)
    assert [e.name for e in shown] == ["IMG_0003.jpg", "IMG_0002.jpg", "IMG_0001.jpg"]
    groups = by_day().groups(shown)
    assert [(g.title, len(g.elements)) for g in groups] == [("Lundi 15 juillet 2024", 1),
                                                           ("Dimanche 14 juillet 2024", 2)]

    assert names(View(FolderSource(root, recursive=False)).elements(lib)) == []
    assert len(View(AllSource()).elements(lib)) == 7

    lib.selection.check_all(e.path for e in shown[:2])
    checked = View(CheckedSource())
    assert names(checked.elements(lib)) == ["IMG_0002.jpg", "IMG_0003.jpg"]
    # Checks survive a change of view.
    noel = View(FolderSource(root / "Noël"))
    assert lib.selection.count_outside(e.path for e in noel.elements(lib)) == 2

    filtered = noel.with_query(Query().add(KindCriterion(Kind.PHOTO)))
    assert names(filtered.elements(lib)) == ["Sapin.jpg", "sans-date.jpg"]


def test_recent_source(photos):
    lib = Library()
    old = make_photo(photos / "old.jpg")
    long_ago = time.time() - 90 * 86400
    os.utime(old, (long_ago, long_ago))
    lib.open_folder(photos)
    recent = names(View(RecentSource(days=30)).elements(lib))
    # ctime is "now" on Linux after utime; on Windows it is the creation time.
    assert "IMG_0001.jpg" in recent


def test_trash_and_restore_through_library(photos):
    lib = Library()
    lib.open_folder(photos)
    target = photos.resolve() / "Noël" / "Sapin.jpg"
    other = photos.resolve() / "Noël" / "menu.pdf"
    lib.selection.check_all([target, other])

    result = lib.trash([target])
    assert not result.failed
    assert lib.get(target) is None
    assert target not in lib.selection  # Gone from every view but the trash.
    assert other in lib.selection
    assert lib.trash_count() == 1

    trashed = View(TrashSource()).elements(lib)
    assert [e.name for e in trashed] == ["Sapin.jpg"]  # Original name shown.
    assert trashed[0].taken_at == datetime(2023, 12, 25, 18, 0)

    assert lib.restore(result.entries) == [target]
    assert lib.get(target) is not None
    assert lib.trash_count() == 0


def test_trash_reports_failures(photos, tmp_path):
    lib = Library()
    lib.open_folder(photos)
    outside = make_photo(tmp_path / "x.jpg")
    result = lib.trash([outside, photos.resolve() / "missing.jpg"])
    assert len(result.failed) == 2 and not result.entries
    assert outside.exists()


def test_empty_trash(photos):
    lib = Library()
    lib.open_folder(photos)
    lib.trash([photos.resolve() / "Noël" / "Sapin.jpg"])
    assert lib.empty_trash() == 1
    assert lib.trash_count() == 0
    assert View(TrashSource()).elements(lib) == []


def test_close_folder(photos):
    lib = Library()
    lib.open_folder(photos)
    lib.selection.check_all(e.path for e in lib.elements())
    lib.close_folder(photos)
    assert len(lib) == 0 and len(lib.selection) == 0


def test_dates_read_in_background(photos):
    from photospaces.core.exif import read_capture_date

    lib = Library()
    lib.open_folder(photos, read_dates=False)
    pending = lib.pending_dates()
    assert len(pending) == 6  # Photos, and the video: its size.
    assert all(lib.get(p).taken_at is None for p in pending)
    updated = lib.apply_dates((p, read_capture_date(p)) for p in pending)
    assert len(updated) == 6
    assert lib.pending_dates() == []
    sapin = lib.get(photos.resolve() / "Noël" / "Sapin.jpg")
    assert sapin.taken_at == datetime(2023, 12, 25, 18, 0)
    assert lib.apply_dates([(photos.resolve() / "gone.jpg", None)]) == []


def test_the_bar_is_the_canonical_form_of_an_expression():
    from photospaces.core import All, Any
    photos_, videos = KindCriterion(Kind.PHOTO), KindCriterion(Kind.VIDEO)
    year, out = DateCriterion.year(2024), Not(NameCriterion("x"))
    # AND between attributes, OR within one, each exclusion apart, in the tags' order.
    assert Query((photos_, year, videos, out)).expression == All((Any((photos_, videos)), year, out))
    assert Query((year,)).expression == year  # One tag: itself.
    assert Query().expression == All(())  # No tag: everything.


def test_an_expression_nests_as_parentheses_would(photos):
    from photospaces.core import All, Any
    lib = Library()
    lib.open_folder(photos)
    elements = lib.elements()
    # (2024 et 0001) ou vidéos, sauf ce qui s'appelle « clip »
    expression = All((Any((All((DateCriterion.year(2024), NameCriterion("0001"))),
                           KindCriterion(Kind.VIDEO))),
                      Not(NameCriterion("clip"))))
    assert names(e for e in elements if expression.matches(e)) == ["IMG_0001.jpg"]
    assert names(e for e in elements if Any(()).matches(e)) == []
    assert expression.label == "(((Année : 2024 et Nom : 0001) ou Type : Vidéos) et Sauf nom : clip)"


def test_a_group_is_a_condition_on_an_attribute_at_a_level(photos):
    """The grid's days are the date at the level of the day: each group
    stands for a condition, which finds exactly its elements."""
    lib = Library()
    lib.open_folder(photos)
    shown = View(AllSource()).elements(lib)
    for g in by_day().groups(shown):
        assert g.condition.label.startswith("Jour : ")
        assert [e for e in shown if g.condition.matches(e)] == g.elements
    months = grouping("Datable.taken_at", "month").groups(shown)
    import re
    assert all(re.fullmatch(r"[A-ZÉ][a-zéû]+ \d{4}", g.title) for g in months)  # « Juillet 2024 »
    assert all(g.condition.label.startswith("Mois : ") for g in months)
    years = grouping("Datable.taken_at", "year").groups(shown)
    assert sum(len(g.elements) for g in years) == len(shown)
    assert all([e for e in shown if g.condition.matches(e)] == g.elements for g in years)
