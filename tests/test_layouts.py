"""The person's page templates (core/layouts.py, core/viewers.PageLayout,
docs/05 A15 V4c): a few choices make a page; kept in the universe."""

import itertools

from photospaces.core import Library
from photospaces.core.viewers import PATTERNS, TEMPLATES, PageLayout, PreviewFrame, TextFrame


def test_every_choice_makes_a_page_that_holds_its_photos_inside_it():
    for pattern, captions, titles, margin, spacing, fill in itertools.product(
            PATTERNS, (True, False), (True, False), ("narrow", "normal", "wide"),
            ("none", "fine", "wide"), (True, False)):
        layout = PageLayout(pattern, captions, titles, margin, spacing, fill)
        frames = layout.frames()
        photos = [f for f in frames if isinstance(f, PreviewFrame)]
        texts = [f for f in frames if isinstance(f, TextFrame)]
        n = layout.per_page
        assert len(photos) == n and all(f.fit == ("crop" if fill else "whole") for f in photos)
        assert sum(t.says == "caption" for t in texts) == (n if captions else 0)
        assert sum(t.says == "chapter" for t in texts) == (1 if titles else 0)
        for f in frames:  # Inside the page.
            assert 0 <= f.x and f.x + f.w <= 1 + 1e-9 and 0 <= f.y and f.y + f.h <= 1 + 1e-9
        for a, b in itertools.combinations(frames, 2):  # Nothing on top of anything.
            assert (a.x + a.w <= b.x + 1e-9 or b.x + b.w <= a.x + 1e-9
                    or a.y + a.h <= b.y + 1e-9 or b.y + b.h <= a.y + 1e-9)


def test_the_books_templates_are_made_the_same_way():
    assert TEMPLATES["book-two"].frames == PageLayout("2-rows").frames()
    assert PageLayout.from_dict({"pattern": "7-stars"}) == PageLayout()  # Unknown: the usual page.
    assert PageLayout.from_dict({"per_page": 4}).pattern == "4-grid"  # A count: its grid.
    big = PageLayout("1+3", False, True, "wide", "none", True)
    assert PageLayout.from_dict(big.to_dict()) == big


def test_a_template_of_the_person_is_kept_renamed_deleted_and_undone():
    library = Library()
    store = library.layouts
    made = store.create(" Mes vacances ", PageLayout("1|2", captions=False, margin="wide", fill=True))
    own = store.get(made.id)
    assert own.name == "Mes vacances" and own.layout == PageLayout("1|2", False, True, "wide", "fine", True)
    template = store.template(made.id)
    assert template.label == "Mes vacances" and template.per_page == 3
    assert store.template("book-two") is TEMPLATES["book-two"] and store.template("nothing") is None
    store.rename(made.id, "Vacances")
    assert [t.name for t in store] == ["Vacances"]
    gone = store.delete(made.id)
    assert list(store) == []
    library.engine.undo(gone.operation, "test")
    assert [t.name for t in store] == ["Vacances"]
