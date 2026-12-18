"""Edits: what the user asked to change in a photo, kept as a recipe.

The original file is never modified. A recipe is a list of operations with
their parameters; it is applied each time the photo is shown (and, later,
when it is exported). Recipes are the user's work: they live in the
universe, as the trait ``Editable`` of the photo, never in the photo
folders. The POC's ``edits.json`` is read once, for the take-up.
The XMP link (recipes as XMP parameters) comes later, outside the POC.

An operation works in the original's pixels, whatever the size of the image
it is given: a preview is a reduced original, and the result must look the
same on it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from .storage import read_json
from .traits import kind_traits

POC_FILE = "edits.json"

Size = tuple[int, int]


@dataclass(frozen=True)
class Resize:
    """At most ``long_side`` pixels on the longest side; never enlarges."""

    long_side: int
    kind: ClassVar[str] = "resize"
    trait: ClassVar[str] = "Editable"  # The trait that declares it (core/traits.py).

    def __post_init__(self) -> None:
        if self.long_side < 1:
            raise ValueError("long_side must be positive")

    def output_size(self, size: Size) -> Size:
        width, height = size
        longest = max(width, height)
        if longest <= self.long_side:
            return size
        scale = self.long_side / longest
        return max(1, round(width * scale)), max(1, round(height * scale))

    def apply(self, image, size: Size):
        """``image``: the photo at ``size`` or reduced. Returns the new image and size."""
        from PIL import Image

        target = self.output_size(size)
        if image.width > target[0]:
            pixels = target  # Enough detail: the real pixels of the result.
        else:
            # A preview smaller than the result: it shrinks in proportion.
            ratio = image.width / size[0]
            pixels = (max(1, round(target[0] * ratio)), max(1, round(target[1] * ratio)))
        if pixels[0] < image.width:
            image = image.resize(pixels, Image.Resampling.LANCZOS)
        return image, target

    def to_dict(self) -> dict:
        return {"op": self.kind, "long_side": self.long_side}

    @classmethod
    def from_dict(cls, data: dict) -> Resize:
        return cls(int(data["long_side"]))


# Every kind of operation, each declared by a trait (``trait``); a new one is
# added here.
OPERATIONS = {Resize.kind: Resize}


def operations_of(traits: frozenset[str]) -> dict[str, type]:
    """The operations an object with these traits can take."""
    return {kind: op for kind, op in OPERATIONS.items() if op.trait in traits}

# The sizes offered, longest side in pixels.
RESIZE_PRESETS = (2048, 1600, 1024, 640)


@dataclass(frozen=True)
class Recipe:
    """Operations in the order they apply; at most one of each kind."""

    operations: tuple = ()

    def __bool__(self) -> bool:
        return bool(self.operations)

    def get(self, kind: str):
        return next((op for op in self.operations if op.kind == kind), None)

    def with_operation(self, operation) -> Recipe:
        """Set an operation: one of the same kind is replaced in place."""
        if self.get(operation.kind) is None:
            return Recipe(self.operations + (operation,))
        return Recipe(tuple(operation if op.kind == operation.kind else op
                            for op in self.operations))

    def without(self, kind: str) -> Recipe:
        return Recipe(tuple(op for op in self.operations if op.kind != kind))

    def output_size(self, size: Size) -> Size:
        for op in self.operations:
            size = op.output_size(size)
        return size

    def apply(self, image, size: Size):
        """The photo once edited. ``image`` may be a reduced copy of the
        original, whose full size is ``size``. Returns the image and the
        full size of the result."""
        for op in self.operations:
            image, size = op.apply(image, size)
        return image, size

    def to_list(self) -> list[dict]:
        return [op.to_dict() for op in self.operations]

    @classmethod
    def from_list(cls, data: Iterable[dict]) -> Recipe:
        # An operation this version does not know is skipped.
        return cls(tuple(OPERATIONS[d["op"]].from_dict(d) for d in data if d.get("op") in OPERATIONS))


def render(path: Path, max_side: int, recipe: Recipe):
    """The photo as shown: upright, edited, at most ``max_side`` pixels.
    Returns (RGB Pillow image, full size of the edited photo), or None if it
    can't be decoded. Reads the file, never writes it."""
    from PIL import Image, ImageOps

    from .elements import is_decodable
    from .imaging import ensure_heif_support, upright_size

    if not is_decodable(path):
        return None
    ensure_heif_support()
    try:
        with Image.open(path) as image:
            size = upright_size(image)
            image.draft("RGB", (max_side, max_side))  # Fast JPEG downscale.
            upright = ImageOps.exif_transpose(image)
            upright.thumbnail((max_side, max_side))
            upright = upright.convert("RGB")
    except Exception:
        return None
    return recipe.apply(upright, size)


class EditStore:
    """The recipes of the photos, in the universe (trait ``Editable`` of the
    element, docs/05, migration step 4). Read and set by path, as the
    interface knows the photos; kept by identity, so a recipe follows its
    photo through the trash, a restart, a change of the file's content."""

    def __init__(self, library) -> None:
        self.library = library  # Path ↔ identity, and the engine.

    def _object(self, path: Path):
        element = self.library.get(path)
        if element is None or element.id is None:
            return None
        return self.library.engine.get(element.id)

    def get(self, path: Path) -> Recipe:
        obj = self._object(path)
        if obj is None:
            return Recipe()
        return Recipe.from_list(obj.attributes.get("recipe", []))

    def __contains__(self, path: Path) -> bool:
        return bool(self.get(path))

    def __len__(self) -> int:
        """Photos with a recipe, among those here now."""
        return sum(1 for e in self.library.elements() if e.path in self)

    def can_take(self, path: Path, recipe: Recipe = Recipe()) -> bool:
        """The element is ``Editable`` and carries the trait of every operation
        of ``recipe`` (a video, a document are skipped)."""
        element = self.library.get(path)
        if element is None:
            return False
        held = kind_traits(self.library, element.kind)
        return "Editable" in held and all(op.trait in held for op in recipe.operations)

    def put(self, recipes: Mapping[Path, Recipe], text: str = "Retouche",
            author: str | None = None, author_kind: str = "human") -> int | None:
        """Set the recipes of several photos (an empty one: back to the
        original), as one operation. Returns it, or None if nothing changed."""
        lib = self.library
        changes = {p: r for p, r in recipes.items()
                   if self.can_take(p, r) and r != self.get(p)}
        if not changes:
            return None
        ids = dict(zip(changes, lib.ids_of(changes)))
        with lib.engine.operation(text, author or lib.author, author_kind) as op:
            for path, recipe in changes.items():
                obj = lib.engine.get(ids[path])
                lib.engine.update(obj.id, {"recipe": recipe.to_list() or None}, expected_rev=obj.rev)
        return op


def read_poc_edits(folder: Path) -> dict[Path, Recipe]:
    """What the POC kept in ``<data>/edits.json`` (its ``.bak`` if damaged),
    for the one-time take-up; the file is never written again."""
    data = read_json(Path(folder) / POC_FILE)
    if data is None:
        return {}
    recipes = {Path(p): Recipe.from_list(ops) for p, ops in data.get("edits", {}).items()}
    return {p: r for p, r in recipes.items() if r}
