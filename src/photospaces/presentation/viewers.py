"""Presentations: a sequence shown a few elements at a time, laid out in
pages by a template (docs/05, « Visualiseurs et gabarits », A15).

Three objects, each knowing one thing:

- the sequence: what is shown, in which order, cut into chapters by a
  grouping (core/attributes.Grouping); the elements still there;
- the template: how a page is made, a page of frames, each taking an
  element (core/previews gives the content, the frame its place);
- the presentation: how one moves through the pages. A generic one holds
  what all do (pages, position, chapters, what to read ahead); the others
  derive from it and redefine only what changes: Browse (interactive, the
  big view, later the editing page), later Scroll (the slideshow) and
  Composition (print, book, PDF, Web).

Each kind of presentation declares the trait it asks of the elements and
registers itself (``VIEWERS``): it is offered where that trait is in play,
like the actions and the filters. No Qt here.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence as Seq
from dataclasses import dataclass
from pathlib import Path

from photospaces.core.elements import Element

# -- templates --------------------------------------------------------------------


@dataclass(frozen=True)
class Frame:
    """A place on a page, in parts of the page (0 to 1): what it takes is
    said by its kind."""

    x: float
    y: float
    w: float
    h: float
    takes_element = False


@dataclass(frozen=True)
class PreviewFrame(Frame):
    """Takes the next element and shows its preview: whole, or cropped to
    the frame (« crop »)."""

    role: str = "main"
    fit: str = "whole"
    takes_element = True


@dataclass(frozen=True)
class TextFrame(Frame):
    """Says something on the page, over or beside the previews: ``says``
    « caption », the caption of the page's element number ``of`` (its words
    in the album shown); « chapter », the chapter's title. It takes no
    element: with nothing to say, it is not drawn."""

    says: str = "caption"
    of: int = 0


@dataclass(frozen=True)
class Template:
    """A page of frames; it fills itself with the elements that come."""

    key: str
    label: str  # Its name in the interface (« 1 », « 2 », « 4 » for now).
    frames: tuple[Frame, ...]

    @property
    def per_page(self) -> int:
        """How many elements a page takes."""
        return sum(1 for f in self.frames if f.takes_element)

    def fill(self, elements: Seq[Element]) -> list[tuple[Frame, Element | None]]:
        """Its frames with what they show (None: an empty frame, the last page)."""
        found, coming = [], iter(elements)
        for frame in self.frames:
            found.append((frame, next(coming, None) if frame.takes_element else None))
        # A caption is about an element of the page: it is filled with it.
        return [(f, elements[f.of] if isinstance(f, TextFrame) and f.says == "caption"
                 and f.of < len(elements) else e) for f, e in found]


def _grid(columns: int, rows: int) -> tuple[Frame, ...]:
    return tuple(PreviewFrame(c / columns, r / rows, 1 / columns, 1 / rows)
                 for r in range(rows) for c in range(columns))


# The patterns of a page, as in a photo collage: cells on a grid of
# columns × rows, some spanning several (column, row, columns, rows).
PATTERNS: dict[str, tuple[int, int, tuple[tuple[int, int, int, int], ...]]] = {
    "1": (1, 1, ((0, 0, 1, 1),)),
    "2-rows": (1, 2, ((0, 0, 1, 1), (0, 1, 1, 1))),
    "2-cols": (2, 1, ((0, 0, 1, 1), (1, 0, 1, 1))),
    "1+2": (2, 2, ((0, 0, 2, 1), (0, 1, 1, 1), (1, 1, 1, 1))),  # One wide, two under it.
    "2+1": (2, 2, ((0, 0, 1, 1), (1, 0, 1, 1), (0, 1, 2, 1))),
    "1|2": (2, 2, ((0, 0, 1, 2), (1, 0, 1, 1), (1, 1, 1, 1))),  # One tall, two beside it.
    "3-rows": (1, 3, ((0, 0, 1, 1), (0, 1, 1, 1), (0, 2, 1, 1))),
    "4-grid": (2, 2, ((0, 0, 1, 1), (1, 0, 1, 1), (0, 1, 1, 1), (1, 1, 1, 1))),
    "1+3": (3, 3, ((0, 0, 3, 2), (0, 2, 1, 1), (1, 2, 1, 1), (2, 2, 1, 1))),
    "6-grid": (2, 3, tuple((c, r, 1, 1) for r in range(3) for c in range(2))),
}
_BY_COUNT = {1: "1", 2: "2-rows", 3: "3-rows", 4: "4-grid", 6: "6-grid"}  # Older choices: a count.


@dataclass(frozen=True)
class PageLayout:
    """A page of a book made from a few choices, as in a photo collage, not
    drawn frame by frame: a pattern of cells (``PATTERNS``), the photos
    whole or filling their cell, the space between them, their captions
    under them or not, the chapter's title at the top or not, margins. The
    book's templates are made by it, and so are the person's
    (core/layouts: their choices are kept, the frames worked out again)."""

    pattern: str = "2-rows"
    captions: bool = True
    titles: bool = True
    margin: str = "normal"
    spacing: str = "fine"
    fill: bool = False  # True: each photo fills its cell, cropped around its centre.

    MARGINS = {"narrow": 0.05, "normal": 0.08, "wide": 0.12}
    SPACINGS = {"none": 0.0, "fine": 0.02, "wide": 0.045}

    @property
    def per_page(self) -> int:
        return len(PATTERNS[self.pattern][2])

    def frames(self) -> tuple[Frame, ...]:
        columns, rows, cells = PATTERNS[self.pattern]
        m, gap = self.MARGINS[self.margin], self.SPACINGS[self.spacing]
        found: list[Frame] = []
        top = m
        if self.titles:  # The chapter's title, on its first page only (Presentation.text).
            found.append(TextFrame(m, m / 2, 1 - 2 * m, 0.07, says="chapter"))
            top = m / 2 + 0.09
        unit_w = (1 - 2 * m - gap * (columns - 1)) / columns
        unit_h = (1 - m - top - gap * (rows - 1)) / rows
        words = (0.05 if columns == 1 else 0.045) if self.captions else 0.0
        fit = "crop" if self.fill else "whole"
        for k, (c, r, cs, rs) in enumerate(cells):
            x, y = m + c * (unit_w + gap), top + r * (unit_h + gap)
            w, h = cs * unit_w + (cs - 1) * gap, rs * unit_h + (rs - 1) * gap
            found.append(PreviewFrame(x, y, w, h - words, fit=fit))
            if self.captions:
                found.append(TextFrame(x, y + h - words + 0.004, w, words - 0.004, of=k))
        return tuple(found)

    def template(self, key: str, label: str) -> Template:
        return Template(key, label, self.frames())

    def to_dict(self) -> dict:
        return {"pattern": self.pattern, "captions": self.captions, "titles": self.titles,
                "margin": self.margin, "spacing": self.spacing, "fill": self.fill}

    @classmethod
    def from_dict(cls, data: dict) -> PageLayout:
        pattern = data.get("pattern") or _BY_COUNT.get(data.get("per_page", 2), "2-rows")
        layout = cls(str(pattern), bool(data.get("captions", True)), bool(data.get("titles", True)),
                     str(data.get("margin", "normal")), str(data.get("spacing", "fine")),
                     bool(data.get("fill", False)))
        if (layout.pattern not in PATTERNS or layout.margin not in cls.MARGINS
                or layout.spacing not in cls.SPACINGS):
            return cls()  # Something unknown (a later version): the usual page.
        return layout


# The book's own templates: what the person starts from.
BOOK_LAYOUTS: dict[str, tuple[str, PageLayout]] = {
    "book-one": ("1", PageLayout("1")),
    "book-two": ("2", PageLayout("2-rows")),
    "book-four": ("4", PageLayout("4-grid")),
}

TEMPLATES: dict[str, Template] = {t.key: t for t in (
    Template("one", "1", _grid(1, 1)),
    Template("two", "2", _grid(2, 1)),  # Side by side: to compare.
    Template("four", "4", _grid(2, 2)),
    # One photo, its caption over its foot (the slideshow).
    Template("captioned", "1", (PreviewFrame(0, 0, 1, 1), TextFrame(0.1, 0.86, 0.8, 0.1))),
    # A book's pages, by the same choices a person makes (PageLayout).
    *(layout.template(key, label) for key, (label, layout) in BOOK_LAYOUTS.items()),
)}


# -- pages ------------------------------------------------------------------------


@dataclass(frozen=True)
class Page:
    """A page composed: where it starts in the sequence, its elements, its
    frames filled, its chapter (a group of the sequence, or None)."""

    start: int
    elements: tuple[Element, ...]
    frames: tuple[tuple[Frame, Element | None], ...]
    chapter: object | None = None  # core/attributes.Group
    card: bool = False  # The title card of its chapter, before its first photos.

    @property
    def end(self) -> int:
        return self.start + len(self.elements)


# -- presentations ---------------------------------------------------------------

VIEWERS: dict[str, type[Presentation]] = {}


class Presentation:
    """The generic presentation: a sequence and a template, the pages they
    make, the position (the first element of the page shown), chapters.
    Pages are cut from the start, a new page at each chapter if
    ``breaks_at_chapters``."""

    key = ""  # Registered in VIEWERS if it has one.
    label = ""
    trait = "Previewable"  # What it asks of the elements: offered where it is in play.
    templates: tuple[str, ...] = ("one",)  # Those it offers, the first by default.
    breaks_at_chapters = False
    action = ""  # The verb that opens it (presentation/actions): pointless on its own pages.

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        if cls.key:
            VIEWERS[cls.key] = cls

    def __init__(self, elements: Iterable[Element], template: str | Template | None = None,
                 start: Path | None = None, grouping=None) -> None:
        """``elements``: the sequence, in its order; ``start``: the element
        to show first; ``grouping``: what cuts it into chapters."""
        self.captions: dict[str, str] = {}  # Element id → its words, in the album shown.
        self.order = list(elements)  # As given: where to go when one leaves.
        self.elements = list(self.order)  # Those still there.
        self.grouping = grouping
        self.template = self._template(template)
        self.position = 0
        self._chapters = None
        if start is not None:
            self.go_to(start)

    def text(self, frame: TextFrame, element: Element | None, page: Page) -> str:
        """What a text frame says on ``page`` ("" : nothing, not drawn)."""
        if frame.says == "caption":
            return self.captions.get(element.id, "") if element is not None else ""
        if frame.says == "chapter":  # On the chapter's first page only.
            opens = page.chapter is not None and page.start in self._chapter_starts()
            return page.chapter.title if opens else ""
        return ""

    def _template(self, template) -> Template:
        if isinstance(template, Template):
            return template
        return TEMPLATES.get(template or "", TEMPLATES[self.templates[0]])

    # -- the sequence ---------------------------------------------------------

    def chapters(self) -> list:
        """The groups of the sequence (core/attributes.Group), none without a grouping."""
        if self._chapters is None:
            self._chapters = self.grouping.groups(self.elements) if self.grouping else []
        return self._chapters

    def _chapter_starts(self) -> list[int]:
        starts, i = [], 0
        for group in self.chapters():
            starts.append(i)
            i += len(group.elements)
        return starts

    def chapter_at(self, i: int):
        found = None
        for start, group in zip(self._chapter_starts(), self.chapters()):
            if start > i:
                break
            found = group
        return found

    def _chapter_end(self, i: int) -> int:
        """Where the chapter of element ``i`` ends (the sequence's end without chapters)."""
        return next((s for s in self._chapter_starts() if s > i), len(self.elements))

    def move(self, element: Element, to: int) -> None:
        """The person's order: ``element`` now at ``to`` in the sequence (the
        page shown stays where it was)."""
        for sequence in (self.elements, self.order):
            if element in sequence:
                sequence.remove(element)
                sequence.insert(max(0, min(to, len(sequence))), element)
        self._chapters = None
        self.go(self.position)

    def update(self, elements: Iterable[Element]) -> None:
        """The elements still there (one went to the trash, one came back):
        the page keeps its first element, or the next one still there."""
        first = self.first()
        self.elements = list(elements)
        self._chapters = None
        if first is None:
            self.position = 0
            return
        index = {e.path: i for i, e in enumerate(self.elements)}
        if first.path in index:
            self.go(index[first.path])
            return
        order = [e.path for e in self.order]
        later = order[order.index(first.path):] if first.path in order else []
        self.go(next((index[p] for p in later if p in index), len(self.elements) - 1))

    def first(self) -> Element | None:
        return self.elements[self.position] if 0 <= self.position < len(self.elements) else None

    # -- pages ----------------------------------------------------------------

    def _cut(self, start: int, template: Template) -> Page:
        """The page that starts at element ``start``, laid out by ``template``."""
        end = start + template.per_page
        if self.breaks_at_chapters:
            end = min(end, self._chapter_end(start))
        shown = tuple(self.elements[start:end])
        return Page(start, shown, tuple(template.fill(shown)), self.chapter_at(start))

    def template_of(self, number: int) -> Template:
        """The template of page ``number`` (from 0): the presentation's."""
        return self.template

    def page_at(self, start: int) -> Page:
        """The page that starts at element ``start``."""
        return self._cut(start, self.template)

    def pages(self) -> list[Page]:
        """Every page, from the start."""
        found, start = [], 0
        while start < len(self.elements):
            found.append(self._cut(start, self.template_of(len(found))))
            start = found[-1].end
        return found

    def page(self) -> Page | None:
        """The page shown."""
        return self.page_at(self.position) if self.elements else None

    def _page_start(self, i: int) -> int:
        """Where the page holding element ``i`` starts."""
        return next((p.start for p in reversed(self.pages()) if p.start <= i), 0)

    def go(self, i: int) -> None:
        """To the page holding element ``i``."""
        if self.elements:
            self.position = self._page_start(max(0, min(i, len(self.elements) - 1)))

    def go_to(self, path: Path) -> None:
        i = next((k for k, e in enumerate(self.elements) if e.path == path), None)
        if i is not None:
            self.go(i)

    def can_go_on(self) -> bool:
        page = self.page()
        return page is not None and page.end < len(self.elements)

    def can_go_back(self) -> bool:
        return self.position > 0

    def next(self) -> None:
        if self.can_go_on():
            self.position = self.page().end

    def previous(self) -> None:
        if self.can_go_back():
            self.go(self.position - 1)

    def next_chapter(self) -> None:
        start = next((s for s in self._chapter_starts() if s > self.position), None)
        if start is not None:
            self.go(start)

    def previous_chapter(self) -> None:
        """To the start of this chapter, or of the one before if already there."""
        start = max((s for s in self._chapter_starts() if s < self.position), default=None)
        if start is not None:
            self.go(start)

    def set_template(self, template: str | Template) -> None:
        """Another template: the page holding the first element shown."""
        first = self.position
        self.template = self._template(template)
        self.go(first)

    def ahead(self) -> list[Element]:
        """The elements of the next page, to read before they are asked for."""
        return list(self.page_at(self.page().end).elements) if self.can_go_on() else []

    def where(self) -> tuple[int, int, int]:
        """(first, last, total), counted from 1: « Photos 3 et 4 sur 19 »."""
        page = self.page()
        if page is None:
            return 0, 0, 0
        return page.start + 1, page.end, len(self.elements)


class Browse(Presentation):
    """Interactive: one moves with the arrows, each frame carries its
    element's verbs, one element is the current one (the panels follow it).
    A page starts at any element: the one chosen stays first, whatever
    the template (1, 2, then 4 keep the same photo at the top left)."""

    def __init__(self, *args, **kwargs) -> None:
        self.current = 0  # Within the page.
        super().__init__(*args, **kwargs)

    def _page_start(self, i: int) -> int:
        return i

    def previous(self) -> None:
        if self.can_go_back():
            self.position = max(0, self.position - self.template.per_page)
            self.current = len(self.page().elements) - 1

    def next(self) -> None:
        if self.can_go_on():
            super().next()
            self.current = 0

    def current_element(self) -> Element | None:
        page = self.page()
        if page is None or not page.elements:
            return None
        return page.elements[min(self.current, len(page.elements) - 1)]

    def set_template(self, template: str | Template) -> None:
        """Another template, the current element kept: still on the page if it fits
        (1 → 4: the same page, from the same photo), else first on its page (4 → 1:
        the photo chosen, not the first of the four)."""
        page = self.page()
        i = self.position + min(self.current, len(page.elements) - 1) if page is not None and page.elements \
            else self.position
        self.template = self._template(template)
        if self.position <= i < self.position + self.template.per_page:
            self.current = i - self.position
        else:
            self.position, self.current = i, 0

    def show(self, i: int) -> None:
        """Element ``i`` the current one: chosen on the page if it is there,
        else the first of its page (a click in the strip)."""
        if not 0 <= i < len(self.elements):
            return
        page = self.page()
        if page is not None and self.position <= i < self.position + len(page.elements):
            self.current = i - self.position
        else:
            self.position, self.current = i, 0

    def current_index(self) -> int:
        """The current element in the whole sequence; -1 without any."""
        page = self.page()
        if page is None or not page.elements:
            return -1
        return self.position + min(self.current, len(page.elements) - 1)

    def choose(self, path: Path) -> None:
        """Make an element of the page the current one."""
        page = self.page()
        if page is not None:
            self.current = next((k for k, e in enumerate(page.elements) if e.path == path),
                                self.current)


class BigView(Browse):
    """« Voir en grand »: 1, 2 or 4 elements at a time."""

    key = "large"
    label = "Voir en grand"
    templates = ("one", "two", "four")
    action = "large"


class Scroll(Presentation):
    """Passive: one moves with time (``seconds`` a page), without commands;
    each chapter opens with its title card (« Juillet 2024 »), pages never
    mix two chapters."""

    breaks_at_chapters = True
    title_cards = True
    durations: tuple[int, ...] = (3, 5, 8, 12)  # Seconds a page, to choose from.

    def __init__(self, *args, seconds: int = 5, **kwargs) -> None:
        self.card = False
        self.seconds = seconds
        super().__init__(*args, **kwargs)
        self.card = self._opens_chapter(self.position)

    def _opens_chapter(self, i: int) -> bool:
        return self.title_cards and i in self._chapter_starts()

    def page(self) -> Page | None:
        if not self.elements:
            return None
        if self.card:
            return Page(self.position, (), (), self.chapter_at(self.position), card=True)
        return super().page()

    def go(self, i: int) -> None:
        """From a photo chosen: that photo, not its chapter's card."""
        super().go(i)
        self.card = False

    def restart(self) -> None:
        """From the start again, its first chapter's card first."""
        super().go(0)
        self.card = self._opens_chapter(0)

    def can_go_on(self) -> bool:
        return bool(self.elements) and (self.card or super().can_go_on())

    def next(self) -> None:
        if self.card:
            self.card = False
        elif self.can_go_on():
            self.position = super().page().end
            self.card = self._opens_chapter(self.position)

    def previous(self) -> None:
        """Back one page: a chapter's first page goes back to its card, a
        card to the last page of the chapter before."""
        if self.card:
            if self.position > 0:
                Presentation.go(self, self.position - 1)
                self.card = False
        elif self._opens_chapter(self.position):
            self.card = True
        elif self.can_go_back():
            Presentation.go(self, self.position - 1)

    def ahead(self) -> list[Element]:
        """The photos of the next page (after a card: the page it opens)."""
        if self.card:
            return list(super().page().elements)
        return super().ahead()


class Composition(Presentation):
    """Pages laid out to be kept and turned: print, a book, a PDF, a Web
    page (V5 derives the outputs). A new page at each chapter, whose title
    heads its first page; pages go by two, side by side (a spread), the
    first one on the left."""

    breaks_at_chapters = True
    per_spread = 2

    def __init__(self, *args, **kwargs) -> None:
        # A page of its own: page number (from 0) → its template, as in a
        # photo collage; the others take the presentation's.
        self.page_templates: dict[int, Template] = {}
        super().__init__(*args, **kwargs)

    def template_of(self, number: int) -> Template:
        return self.page_templates.get(number, self.template)

    def page_at(self, start: int) -> Page:
        """The page that starts at ``start``, by its own template if it has one."""
        if self.page_templates:
            found = next((p for p in self.pages() if p.start == start), None)
            if found is not None:
                return found
        return super().page_at(start)

    def number_of(self, page: Page) -> int:
        """Its number, from 0."""
        return next((k for k, p in enumerate(self.pages()) if p.start == page.start), 0)

    def set_page_template(self, number: int, template: Template | None) -> None:
        """Page ``number`` by ``template`` (None: as the rest of the book);
        the spread shown stays."""
        first = self.position
        if template is None:
            self.page_templates.pop(number, None)
        else:
            self.page_templates[number] = template
        self.go(first)

    def spread(self) -> list[Page]:
        """The pages shown together, from the position."""
        if not self.elements:
            return []
        found = [self.page_at(self.position)]
        while len(found) < self.per_spread and found[-1].end < len(self.elements):
            found.append(self.page_at(found[-1].end))
        return found

    def _page_start(self, i: int) -> int:
        """The spread holding element ``i`` starts on its left page."""
        pages = self.pages()
        k = next((k for k in range(len(pages) - 1, -1, -1) if pages[k].start <= i), 0)
        return pages[k - k % self.per_spread].start if pages else 0

    def can_go_on(self) -> bool:
        shown = self.spread()
        return bool(shown) and shown[-1].end < len(self.elements)

    def next(self) -> None:
        if self.can_go_on():
            self.position = self.spread()[-1].end

    def ahead(self) -> list[Element]:
        if not self.can_go_on():
            return []
        return [e for p in self.spread_at(self.spread()[-1].end) for e in p.elements]

    def spread_at(self, start: int) -> list[Page]:
        kept, self.position = self.position, start
        try:
            return self.spread()
        finally:
            self.position = kept

    def page_numbers(self) -> tuple[int, int, int]:
        """(first, last, total) pages shown, counted from 1: « Pages 3 et 4 sur 12 »."""
        pages = self.pages()
        first = next((k for k, p in enumerate(pages) if p.start == self.position), 0)
        return first + 1, first + len(self.spread()), len(pages)


class Book(Composition):
    """« Livre »: an album laid out in pages, turned two by two."""

    key = "book"
    label = "Livre"
    action = "book"
    templates = ("book-two", "book-one", "book-four")


class Slideshow(Scroll):
    """« Diaporama »: one photo at a time, full screen."""

    key = "slideshow"
    label = "Diaporama"
    action = "slideshow"
    templates = ("captioned",)  # Its caption, if the album gives it one.


def offered(traits: frozenset[str] | None) -> list[type[Presentation]]:
    """The presentations whose trait is in play (None: all)."""
    return [v for v in VIEWERS.values() if traits is None or v.trait in traits]


__all__ = ["BigView", "Book", "Browse", "Composition", "BOOK_LAYOUTS", "PATTERNS", "PageLayout", "Frame", "Page", "Presentation", "PreviewFrame", "Scroll",
           "Slideshow", "TEMPLATES", "Template", "TextFrame", "VIEWERS", "offered"]
