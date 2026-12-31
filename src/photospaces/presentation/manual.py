"""The person's manual (docs/manuel, the same as on the project's page), as objects: chapters,
their sections, the blocks each holds. Any presentation draws them. No Qt."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from photospaces.core.folding import fold

HERE = Path(__file__).parent
# In a package, among our data (packaging/photospaces.spec); from the sources, with the documents.
FOLDER = next((f for f in (HERE / "data" / "manuel", HERE.parents[2] / "docs" / "manuel") if f.is_dir()), None)

IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)$")
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
SUMMARY = "README.md"
WELCOME = "Bienvenue"


@dataclass(frozen=True)
class Block:
    """« text » (Markdown: paragraphs, lists), « note » (what must be read), « image »
    (``text``: what it shows), « table » (its first row: the headings), « title » (within a section)."""

    kind: str
    text: str = ""
    image: Path | None = None
    rows: tuple[tuple[str, ...], ...] = ()

    @property
    def words(self) -> str:
        return " ".join((self.text, *(cell for row in self.rows for cell in row)))


@dataclass(frozen=True)
class Section:
    chapter: str
    title: str  # « »: what comes before the first.
    blocks: tuple[Block, ...]

    @cached_property
    def _words(self) -> tuple[list[str], list[str]]:
        return _split(f"{self.chapter} {self.title}"), _split(" ".join(b.words for b in self.blocks))

    def found(self, typed: Sequence[str]) -> int:
        """Every word typed begins one of its own; in its title first, then how often. 0: no."""
        title, text = self._words
        if not all(any(w.startswith(t) for w in (*title, *text)) for t in typed):
            return 0
        return 100 * sum(any(w.startswith(t) for w in title) for t in typed) + \
            sum(w.startswith(t) for w in text for t in typed)


def _split(text: str) -> list[str]:
    return re.findall(r"\w+", fold(LINK.sub(r"\1", text)))


@dataclass(frozen=True)
class Chapter:
    key: str
    title: str
    file: Path | None = None
    given: tuple[Section, ...] = field(default=())  # Not from a file (presentation/about).

    @cached_property
    def sections(self) -> tuple[Section, ...]:
        return self.given or tuple(_sections(self.title, self.file))


def _sections(chapter: str, file: Path) -> Iterator[Section]:
    title, lines = "", []
    for line in file.read_text("utf-8").splitlines()[1:]:
        if f"[Sommaire]({SUMMARY})" in line:  # From page to page: the column does it.
            continue
        if line.startswith("## "):
            if blocks := tuple(blocks_of(lines, file.parent)):
                yield Section(chapter, title, blocks)
            title, lines = line[3:].strip(), []
        else:
            lines.append(line)
    if blocks := tuple(blocks_of(lines, file.parent)):
        yield Section(chapter, title, blocks)


def blocks_of(lines: Sequence[str], folder: Path) -> Iterator[Block]:
    """What our manual uses of Markdown; the rest stays text."""
    kind, held = "", []

    def ended() -> Iterator[Block]:
        nonlocal held
        said, held = held, []
        if kind == "table":
            rows = [tuple(cell.strip() for cell in line.strip().strip("|").split("|")) for line in said]
            yield Block("table", rows=tuple(r for r in rows if not all(set(c) <= set("-: ") and c for c in r)))
        elif text := "\n".join(line.removeprefix(">").removeprefix(" ") if kind == "note" else line for line in said).strip():
            yield Block(kind, text)

    for line in lines:
        line = line.replace("« ", "«\u00a0").replace(" »", "\u00a0»")  # Never cut from its word.
        image = IMAGE.match(line.strip())
        now = ("image" if image else "title" if line.startswith("### ") else "table" if line.startswith("|")
               else "note" if line.startswith(">") else "text")
        if now != kind or now in ("image", "title") or not line.strip():  # A block for each paragraph.
            yield from ended()
        kind = now
        if image:
            yield Block("image", image[1], folder / image[2])
        elif now == "title":
            yield Block("title", line[4:].strip())
        else:
            held.append(line)
    yield from ended()


class Manual:
    """The chapters, in the order of the files, the summary first; ``more``: others after them."""

    def __init__(self, folder: Path | None = FOLDER, more: Sequence[Chapter] = ()) -> None:
        files = [folder / SUMMARY, *sorted(folder.glob("[0-9]*.md"))] if folder is not None else []
        self.pages = tuple(Chapter(f.name, WELCOME if f.name == SUMMARY else _title(f), f) for f in files if f.exists())
        self.more = tuple(more)

    @property
    def chapters(self) -> tuple[Chapter, ...]:
        return self.pages + self.more

    def get(self, key: str) -> Chapter | None:
        return next((c for c in self.chapters if c.key == key), None)

    def search(self, text: str, most: int = 12) -> list[Section]:
        """The sections that say it, those by their title first."""
        typed = _split(text)
        found = [(s.found(typed), s) for c in self.chapters for s in c.sections] if typed else []
        return [s for n, s in sorted(found, key=lambda f: -f[0]) if n][:most]


def _title(file: Path) -> str:
    with open(file, encoding="utf-8") as opened:
        return opened.readline().lstrip("# ").strip()


__all__ = ["Block", "Chapter", "Manual", "Section"]
