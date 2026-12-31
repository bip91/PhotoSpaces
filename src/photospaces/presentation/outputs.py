"""Outputs (docs/05 A15, step V5): what a Composition becomes outside the
application, a PDF, a printed book, a Web page. Each is a presentation
derived from Composition that redefines only what changes: pages one at a
time (no spread), and how they are written.

Everything that goes out passes the output layer (docs/05 A12, A14): an
expression says which elements go out (None: all those shown), a
projection which of their attributes (the captions, the chapters' titles;
never the place, never the rating). The pixels are drawn again from the
photo, so nothing of the file's own metadata (GPS, camera) leaves with
them. What the layer leaves out is said before anything is written.

Writes only into the folder it is given (the application's « Sorties »),
never next to the photos, never over a file already there. No Qt here.
"""

from __future__ import annotations

import html
import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from photospaces.core.elements import Element, is_decodable
from photospaces.core.frontier import PHOTO_ONLY
from photospaces.core.production import FlatPicture, Piece, Unreadable
from .viewers import Book, Composition, Page, PreviewFrame, TextFrame

FONTS = Path(__file__).parent / "data" / "fonts"  # Inter (OFL): the same letters as on screen.

# A page of paper: A4 standing, in millimetres; drawn at this many dots an inch.
PAPER_MM = (210, 297)
DPI = 150
WEB_SIDE = 1600  # A photo on the Web page: at most this many pixels.


@dataclass(frozen=True)
class OutputLayer:
    """What goes out: which elements (``expression``, a core/search
    Expression of projections; None: all those shown), which attributes
    (``attributes``: « caption », « chapter », « name »). The place (GPS)
    and the rating are never in it: they do not leave by an output."""

    name: str
    expression: object | None = None
    attributes: frozenset[str] = field(default_factory=lambda: frozenset({"caption", "chapter"}))

    def passes(self, attribute: str) -> bool:
        return attribute in self.attributes

    def admit(self, elements: Iterable[Element], needs_pixels: bool = True,
              away: Callable[[Element], str] | None = None
              ) -> tuple[list[Element], list[tuple[Element, str]]]:
        """(Those that go out, in order; those left out with why). ``away``: the
        medium a photo is on, if it is not here (« » if it is: core/library)."""
        test = self.expression.test() if self.expression is not None else None
        kept, left = [], []
        for element in elements:
            disk = away(element) if away is not None and needs_pixels else ""
            if disk:
                left.append((element, f"est sur « {disk} », qui n'est pas branché"))
            elif needs_pixels and not is_decodable(element.path):
                left.append((element, "n'a pas d'image à mettre sur une page"))
            elif test is not None and not test(element):
                left.append((element, f"n'est pas dans « {self.name} »"))
            else:
                kept.append(element)
        return kept, left

    def says(self) -> str:
        """What leaves with the photos, in words, for the question before writing."""
        words = {"caption": "les légendes (à défaut, les commentaires)", "chapter": "les titres des chapitres", "name": "les noms des fichiers"}
        going = [words[a] for a in ("caption", "chapter", "name") if a in self.attributes]
        text = " et ".join(going) if going else "rien d'autre que les photos"
        return f"Sortent : {text}. Ne sortent jamais : le lieu (GPS), la note, l'appareil."


SHARING = OutputLayer("Partage")  # The layer of the first outputs: the photos, their words.


class Output(Composition):
    """A Composition written outside: one page at a time, on paper."""

    per_spread = 1
    templates = Book.templates
    extension = ""

    def __init__(self, elements: Iterable[Element], template=None, start=None, grouping=None,
                 layer: OutputLayer = SHARING, title: str = "",
                 away: Callable[[Element], str] | None = None) -> None:
        """``away``: the medium a photo is on when it is not here; such photos
        stay out (``absent``: each with its medium), to be plugged in first."""
        elements = list(elements)
        self.absent = [(e, away(e)) for e in elements if away is not None and away(e)]
        kept, self.left_out = layer.admit(elements, away=away)
        self.layer = layer
        self.title = title
        super().__init__(kept, template, start, grouping)

    def text(self, frame: TextFrame, element, page: Page) -> str:
        """Only what the layer lets out."""
        return super().text(frame, element, page) if self.layer.passes(frame.says) else ""

    def pixels(self) -> tuple[int, int]:
        """A page in dots."""
        return tuple(round(mm / 25.4 * DPI) for mm in PAPER_MM)

    def render_page(self, page: Page, recipe_of: Callable[[Path], object]):
        """The page drawn, a Pillow image: photos whole in their frames, on
        the frame's foot (their caption just under them), the words."""
        from PIL import Image, ImageOps

        from photospaces.core.edits import render

        width, height = self.pixels()
        sheet = Image.new("RGB", (width, height), "white")
        for frame, element in page.frames:
            box = (round(frame.x * width), round(frame.y * height),
                   round(frame.w * width), round(frame.h * height))
            if isinstance(frame, PreviewFrame) and element is not None:
                crop = frame.fit == "crop"
                drawn = render(element.path, _side(element, box, crop), recipe_of(element.path))
                if drawn is None:
                    continue
                photo = drawn[0]
                if crop:  # It fills its cell, cut around its centre.
                    photo = ImageOps.fit(photo, (box[2], box[3]))
                    sheet.paste(photo, (box[0], box[1]))
                    continue
                photo.thumbnail((box[2], box[3]))
                sheet.paste(photo, (box[0] + (box[2] - photo.width) // 2, box[1] + box[3] - photo.height))
            elif isinstance(frame, TextFrame):
                text = self.text(frame, element, page)
                if text:
                    _write(sheet, box, text, bold=frame.says == "chapter",
                           size=round(height * (0.034 if frame.says == "chapter" else 0.022)),
                           bottom=frame.says == "chapter")
        return sheet

    def write(self, folder: Path, name: str, recipe_of: Callable[[Path], object],
              progress: Callable[[int, int], bool] | None = None) -> Path:
        """Write it into ``folder`` under a name not yet taken; ``progress``
        (pages done, pages) returns False to stop (nothing is left behind)."""
        raise NotImplementedError


class PdfOutput(Output):
    """« PDF »: the book in a file, to keep, send or have printed."""

    key = "pdf"
    label = "PDF"
    action = "pdf"
    extension = ".pdf"

    def write(self, folder, name, recipe_of, progress=None) -> Path:
        target = free_name(folder, name, self.extension)
        partial = target.with_name(target.name + ".partiel")
        pages = self.pages()
        try:
            for k, page in enumerate(pages):
                # One page in memory at a time: each is added to the file.
                self.render_page(page, recipe_of).save(
                    partial, "PDF", resolution=DPI, append=k > 0, title=self.title)
                if progress is not None and progress(k + 1, len(pages)) is False:
                    raise Stopped
            os.replace(partial, target)
        finally:
            partial.unlink(missing_ok=True)
        return target


class PrintOutput(Output):
    """« Imprimer »: the same pages, on the printer the person chooses (the
    interface asks for it and lays each page on the paper)."""

    key = "print"
    label = "Imprimer"
    action = "print"


class WebOutput(Output):
    """« Page Web »: a folder with a page, its photos and their words, in
    the order of the book, by chapter; it opens in any browser."""

    key = "web"
    label = "Page Web"
    action = "web"

    def write(self, folder, name, recipe_of, progress=None) -> Path:
        production = FlatPicture(WEB_SIDE)
        target = free_name(folder, name, "")
        partial = target.with_name(target.name + ".partiel")
        (partial / "photos").mkdir(parents=True)
        try:
            parts, chapter = [], None
            total = len(self.elements)
            for k, element in enumerate(self.elements):
                group = self.chapter_at(k)
                if group is not chapter:
                    chapter = group
                    if group is not None and self.layer.passes("chapter"):
                        parts.append(f"<h2>{html.escape(group.title)}</h2>")
                try:
                    picture = PHOTO_ONLY.pass_out(production, Piece(element.path, recipe_of(element.path)))
                except Unreadable:
                    picture = None
                if picture is not None:
                    image = f"photos/{k + 1:04}.jpg"
                    (partial / image).write_bytes(picture)
                    words = self.captions.get(element.id, "") if self.layer.passes("caption") else ""
                    if self.layer.passes("name"):
                        words = words or element.name
                    caption = f"<figcaption>{html.escape(words)}</figcaption>" if words else ""
                    parts.append(f'<figure><img src="{image}" alt="{html.escape(words)}" loading="lazy">'
                                 f"{caption}</figure>")
                if progress is not None and progress(k + 1, total) is False:
                    raise Stopped
            (partial / "index.html").write_text(_PAGE.format(title=html.escape(self.title),
                                                            body="\n".join(parts)), encoding="utf-8")
            os.replace(partial, target)
        finally:
            if partial.exists():
                for f in sorted(partial.rglob("*"), reverse=True):
                    f.rmdir() if f.is_dir() else f.unlink()
                partial.rmdir()
        return target


class Stopped(Exception):
    """The person stopped the writing: nothing is left."""


OUTPUTS = {cls.key: cls for cls in (PdfOutput, PrintOutput, WebOutput)}


def free_name(folder: Path, name: str, extension: str) -> Path:
    """``folder/name.ext``, or « name (2).ext »…: never over a file already there."""
    folder.mkdir(parents=True, exist_ok=True)
    clean = "".join(c for c in name if c not in '/\\:*?"<>|').strip() or "Photos"
    candidate, n = folder / f"{clean}{extension}", 1
    while candidate.exists() or candidate.with_name(candidate.name + ".partiel").exists():
        n += 1
        candidate = folder / f"{clean} ({n}){extension}"
    return candidate


def _side(element: Element, box, crop: bool) -> int:
    """The longest side to read the photo at: to fit in the box, or, to fill
    it, to cover it (its proportions known, else twice the box)."""
    if not crop:
        return max(box[2], box[3])
    if not element.width or not element.height:
        return 2 * max(box[2], box[3])
    ratio = element.width / element.height
    return round(max(box[2], box[3] * ratio) if ratio >= 1 else max(box[2] / ratio, box[3]))


def _write(sheet, box, text: str, bold: bool, size: int, bottom: bool) -> None:
    """``text`` in ``box`` (x, y, w, h), centred, cut into lines that fit."""
    from PIL import ImageDraw, ImageFont

    font = ImageFont.truetype(str(FONTS / ("Inter-Bold.ttf" if bold else "Inter-Regular.ttf")), size)
    draw = ImageDraw.Draw(sheet)
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and draw.textlength(trial, font=font) > box[2]:
            lines.append(line)
            line = word
        else:
            line = trial
    lines.append(line)
    step = round(size * 1.3)
    fits = max(1, box[3] // step)
    if len(lines) > fits:  # A comment may be long: cut, and it shows.
        lines = lines[:fits]
        while lines[-1] and draw.textlength(lines[-1] + "…", font=font) > box[2]:
            lines[-1] = lines[-1][:-1].rstrip()
        lines[-1] += "…"
    y = box[1] + (box[3] - step * len(lines) if bottom else round(size * 0.3))
    for line in lines:
        x = box[0] + (box[2] - draw.textlength(line, font=font)) / 2
        draw.text((x, y), line, fill=(31, 30, 28), font=font)
        y += step


_PAGE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  body {{ margin: 0 auto; max-width: 1100px; padding: 32px 20px 64px;
         font: 18px/1.5 system-ui, sans-serif; color: #1F1E1C; background: #FBFAF7; }}
  h1 {{ font-size: 34px; margin: 0 0 24px; }}
  h2 {{ font-size: 24px; margin: 48px 0 16px; }}
  figure {{ margin: 0 0 32px; text-align: center; }}
  img {{ max-width: 100%; max-height: 85vh; }}
  figcaption {{ font-style: italic; margin-top: 8px; }}
</style>
</head>
<body>
<h1>{title}</h1>
{body}
</body>
</html>
"""

__all__ = ["DPI", "OUTPUTS", "OutputLayer", "Output", "PdfOutput", "PrintOutput", "SHARING",
           "Stopped", "WebOutput", "free_name"]
