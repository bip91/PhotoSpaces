"""What the person tells of it: the trait ``Commentable``, some words of hers on
any element, a story as well as a name. Kept as she wrote them; Markdown if she
likes (« **important** », « - une liste »), which a presentation may show so.

Not a caption: that belongs to the photo's place in one album (its link). But where a
photo has none, its comment stands for it (``captions``): said once, shown everywhere.

No Qt.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import TYPE_CHECKING

from photospaces.engine import Field, Trait
from photospaces.engine.model import verb

from .collections import Change
from .parameters import AText

if TYPE_CHECKING:
    from .library import Library


def brief(text: str) -> str:
    """The first paragraph of some Markdown, without its marks: what fits under a photo."""
    first = re.split(r"\n\s*\n", text.strip(), maxsplit=1)[0]
    lines = [re.sub(r"^\s*(?:#{1,6}|>|[-*+]|\d+[.)])\s+", "", line).strip() for line in first.splitlines()]
    said = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", " ".join(filter(None, lines)))  # A link: its words.
    return re.sub(r"(\*\*|__|~~|`|(?<!\w)[*_](?=\S)|(?<=\S)[*_](?!\w))", "", said)


class Commentable(Trait):
    kind = "marks"

    def __init__(self) -> None:
        super().__init__("Commentable", (
            Field("comment", data="text", label="Commentaire", words=("commentaire", "commentaires", "histoire")),))

    def said(self, library: Library, objects: Iterable[str]) -> list[str]:
        """The comments of these objects, each different one once."""
        found = (library.engine.get(o) for o in objects if o)  # None: a file not registered yet.
        return list(dict.fromkeys(c for obj in found if obj is not None and (c := obj.attributes.get("comment"))))

    def captions(self, library: Library, album: str | None = None) -> dict[str, str]:
        """Element id → its words under it, in a slideshow, a book, what goes out: its
        caption in ``album``, else its comment, its first paragraph."""
        found = {i: short for i, text in library.engine.having("Element", "comment") if (short := brief(text))}
        return found | (library.collections.captions(album) if album else {})

    @verb("Commenter", AText("text", "le commentaire"))
    def comment(self, library: Library, objects: list[str], text: str) -> Change:
        """These words on each, in place of those it had; empty: none any more."""
        text, engine = text.strip(), library.engine
        changed = [o for o in objects if (engine.get(o).attributes.get("comment") or "") != text]
        if not changed:
            return Change("", None)
        with engine.operation("Commentaire" if text else "Retrait du commentaire", library.author) as op:
            for o in changed:
                engine.update(o, {"comment": text or None}, expected_rev=None)
        return Change("", op)


COMMENTABLE = Commentable()
