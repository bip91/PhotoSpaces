"""Presentations (presentation/viewers.py, docs/05 A15): a sequence, a template, and
the way one moves through the pages; the big view derives from the
generic one and redefines only what changes."""

from datetime import datetime
from pathlib import Path

from photospaces.core.attributes import by_day
from photospaces.core.elements import Element, Kind
from photospaces.presentation.viewers import (
    TEMPLATES, VIEWERS, BigView, Presentation, PreviewFrame, Template, offered,
)


def photo(n: int, day: int = 1) -> Element:
    name = f"p{n:02}.jpg"
    return Element(Path("/p") / name, Path("/p"), name, Kind.PHOTO, 1, 0.0, 0.0,
                   datetime(2024, 7, day, 12, 0, 59 - n))


def names(page) -> list[str]:
    return [e.name for e in page.elements]


SEQUENCE = [photo(n, 1) for n in range(5)] + [photo(n, 2) for n in range(5, 8)]  # Two days.


def test_the_templates_of_the_big_view_are_pages_of_frames():
    assert [TEMPLATES[k].per_page for k in BigView.templates] == [1, 2, 4]
    two = TEMPLATES["two"]
    assert [(f.x, f.w) for f in two.frames] == [(0, 0.5), (0.5, 0.5)]  # Side by side.
    # The last page: the frames left are empty, not dropped.
    assert [e for _, e in TEMPLATES["four"].fill(SEQUENCE[:3])][3] is None


def test_the_generic_presentation_cuts_pages_from_the_start():
    shown = Presentation(SEQUENCE, Template("three", "3", TEMPLATES["four"].frames[:3]))
    assert [names(p) for p in shown.pages()] == [
        ["p00.jpg", "p01.jpg", "p02.jpg"], ["p03.jpg", "p04.jpg", "p05.jpg"], ["p06.jpg", "p07.jpg"]]
    shown.go_to(Path("/p/p04.jpg"))  # The page that holds it.
    assert names(shown.page()) == ["p03.jpg", "p04.jpg", "p05.jpg"] and shown.where() == (4, 6, 8)
    assert names(Presentation(SEQUENCE).page()) == ["p00.jpg"]  # Its first template.


def test_a_presentation_may_start_a_page_at_each_chapter():
    class Book(Presentation):  # What Composition will do (V4): not registered.
        breaks_at_chapters = True

    book = Book(SEQUENCE, "four", grouping=by_day())
    assert [names(p) for p in book.pages()] == [
        ["p00.jpg", "p01.jpg", "p02.jpg", "p03.jpg"], ["p04.jpg"], ["p05.jpg", "p06.jpg", "p07.jpg"]]
    assert [p.chapter.title for p in book.pages()] == [
        "Lundi 1 juillet 2024", "Lundi 1 juillet 2024", "Mardi 2 juillet 2024"]
    book.next_chapter()
    assert book.where() == (6, 8, 8)
    book.previous_chapter()
    assert book.where() == (1, 4, 8)
    assert Book not in VIEWERS.values()  # No key: a step, not a viewer offered.


def test_the_big_view_starts_its_page_at_the_photo_chosen():
    big = BigView(SEQUENCE, "two", start=Path("/p/p03.jpg"))
    assert names(big.page()) == ["p03.jpg", "p04.jpg"]  # Not cut from the start.
    big.set_template("four")  # The same photo stays first.
    assert names(big.page()) == ["p03.jpg", "p04.jpg", "p05.jpg", "p06.jpg"]
    assert big.ahead() == [SEQUENCE[7]]  # The next page, read ahead.
    big.next()
    assert names(big.page()) == ["p07.jpg"] and not big.can_go_on()
    big.previous()
    assert names(big.page()) == ["p03.jpg", "p04.jpg", "p05.jpg", "p06.jpg"]
    assert big.current_element().name == "p06.jpg"  # Coming back: the last one is current.
    big.choose(Path("/p/p04.jpg"))
    assert big.current_element().name == "p04.jpg"


def test_a_photo_that_leaves_gives_its_place_to_the_next_one():
    big = BigView(SEQUENCE, "two", start=Path("/p/p03.jpg"))
    big.update([e for e in SEQUENCE if e.name != "p03.jpg"])  # To the trash.
    assert names(big.page()) == ["p04.jpg", "p05.jpg"]
    big.update(SEQUENCE)  # Undone: it comes back, the page stays.
    assert names(big.page()) == ["p04.jpg", "p05.jpg"]
    big.go_to(Path("/p/p07.jpg"))
    big.update(SEQUENCE[:-1])  # The last one leaves: the one before.
    assert names(big.page()) == ["p06.jpg"]
    big.update([])
    assert big.page() is None and big.where() == (0, 0, 0) and not big.can_go_on()


def test_each_presentation_is_offered_where_its_trait_is_in_play():
    assert VIEWERS["large"] is BigView and BigView.label == "Voir en grand"
    assert BigView in offered(frozenset({"Previewable"}))
    assert offered(frozenset({"Checkable"})) == []

    class Reading(BigView):  # A new one: one more entry, nothing else.
        key = "reading"
        trait = "Paged"
    try:
        assert offered(frozenset({"Paged"})) == [Reading]
    finally:
        del VIEWERS["reading"]
    assert isinstance(TEMPLATES["one"].frames[0], PreviewFrame)


def test_the_slideshow_moves_on_and_opens_each_chapter_with_its_title():
    from photospaces.presentation.viewers import Slideshow
    show = Slideshow(SEQUENCE, grouping=by_day(), seconds=8)
    assert show.seconds == 8 and VIEWERS["slideshow"] is Slideshow

    def step():
        page = show.page()
        return page.chapter.title if page.card else names(page)[0]
    seen = [step()]
    while show.can_go_on():
        show.next()
        seen.append(step())
    assert seen == ["Lundi 1 juillet 2024", "p00.jpg", "p01.jpg", "p02.jpg", "p03.jpg", "p04.jpg",
                    "Mardi 2 juillet 2024", "p05.jpg", "p06.jpg", "p07.jpg"]
    show.go_to(Path("/p/p05.jpg"))  # A photo chosen: the photo, not its card.
    assert step() == "p05.jpg"
    show.previous()
    assert step() == "Mardi 2 juillet 2024"  # Back: the chapter's card...
    show.previous()
    assert step() == "p04.jpg"  # ...then the chapter before.
    show.next()
    assert show.ahead() == [SEQUENCE[5]]  # On a card: the photo it opens, read ahead.
    assert step() == "Mardi 2 juillet 2024"
    assert names(Slideshow(SEQUENCE).page()) == ["p00.jpg"]  # No grouping: no card.
    assert Slideshow in offered(frozenset({"Previewable"}))


def test_a_text_frame_says_the_caption_of_its_element():
    from dataclasses import replace
    from photospaces.presentation.viewers import Slideshow, TextFrame
    elements = [replace(e, id=f"id{i}") for i, e in enumerate(SEQUENCE[:3])]
    show = Slideshow(elements, grouping=None)
    show.captions = {"id1": "À la plage"}
    page = show.page()
    texts = [show.text(f, e, page) for f, e in page.frames if isinstance(f, TextFrame)]
    assert texts == [""]  # The first one says nothing.
    show.next()
    page = show.page()
    assert [show.text(f, e, page) for f, e in page.frames if isinstance(f, TextFrame)] == ["À la plage"]
    assert show.template.per_page == 1  # A text frame takes no element.


def test_a_book_turns_its_pages_two_by_two_a_chapter_on_a_new_page():
    from photospaces.presentation.viewers import Book, TextFrame
    book = Book(SEQUENCE, grouping=by_day())  # Two photos a page: 5 photos, then 3.
    assert [names(p) for p in book.pages()] == [
        ["p00.jpg", "p01.jpg"], ["p02.jpg", "p03.jpg"], ["p04.jpg"], ["p05.jpg", "p06.jpg"], ["p07.jpg"]]
    assert [names(p) for p in book.spread()] == [["p00.jpg", "p01.jpg"], ["p02.jpg", "p03.jpg"]]
    assert book.page_numbers() == (1, 2, 5)
    assert [e.name for e in book.ahead()] == ["p04.jpg", "p05.jpg", "p06.jpg"]

    def heads(page):
        return [book.text(f, e, page) for f, e in page.frames if isinstance(f, TextFrame) and f.says == "chapter"]
    left, right = book.spread()
    assert heads(left) == [left.chapter.title] and heads(right) == [""]  # Its first page only.
    book.next()
    assert book.page_numbers() == (3, 4, 5) and book.spread()[1].start == 5
    book.next()
    assert book.page_numbers() == (5, 5, 5) and not book.can_go_on()
    book.previous()
    assert book.page_numbers() == (3, 4, 5)
    book.go_to(Path("/p/p03.jpg"))  # The spread that holds it.
    assert book.page_numbers() == (1, 2, 5)
    assert "book" in VIEWERS and Book in offered({"Previewable"})


def test_changing_the_template_keeps_the_photo_chosen(photos):
    """From 4 to 1, the photo chosen on the page stays, not the first of the four (reported 2026-12-20)."""
    from photospaces.core import Library
    from photospaces.presentation.viewers import BigView
    library = Library()
    library.open_folder(photos)
    elements = sorted(library.elements(), key=lambda e: e.name)
    view = BigView(elements, "four", elements[0].path)
    view.choose(elements[2].path)
    view.set_template("one")
    assert view.current_element() == elements[2]
    view.set_template("four")  # Back to four: the same photo still the current one.
    assert view.current_element() == elements[2]
