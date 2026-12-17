"""Edits: what the user asked to change in a photo, kept as a recipe.

The original file is never modified. A recipe is a list of operations with
their parameters; it is applied each time the photo is shown (and, later,
when it is exported). Recipes are the user's work, so they are kept in the
application's data folder (``edits.json``), never in the photo folders.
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

from .storage import read_json, write_json

FORMAT_VERSION = 1

Size = tuple[int, int]


@dataclass(frozen=True)
class Resize:
    """At most ``long_side`` pixels on the longest side; never enlarges."""

    long_side: int
    kind: ClassVar[str] = "resize"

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


# Every kind of operation; a new one is added here.
OPERATIONS = {Resize.kind: Resize}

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
    """Recipes by photo, in memory and in ``<data>/edits.json``.
    Without a folder (tests, trial), nothing is written.

    Photos are known by their path for now; identity by content comes with
    the fingerprints of lot 1."""

    def __init__(self, folder: Path | None = None) -> None:
        self.path = Path(folder) / "edits.json" if folder is not None else None
        self._recipes: dict[Path, Recipe] = {}
        if self.path is not None:
            data = read_json(self.path)
            if data is not None:
                self._recipes = {Path(p): Recipe.from_list(ops)
                                 for p, ops in data.get("edits", {}).items()}
                self._recipes = {p: r for p, r in self._recipes.items() if r}

    def get(self, path: Path) -> Recipe:
        return self._recipes.get(path, Recipe())

    def __contains__(self, path: Path) -> bool:
        return path in self._recipes

    def __len__(self) -> int:
        return len(self._recipes)

    def put(self, recipes: Mapping[Path, Recipe]) -> dict[Path, Recipe]:
        """Set the recipes of several photos (an empty one: back to the
        original). Returns the previous ones, to put back for undo."""
        previous = {path: self.get(path) for path in recipes}
        for path, recipe in recipes.items():
            if recipe:
                self._recipes[path] = recipe
            else:
                self._recipes.pop(path, None)
        if previous != dict(recipes):
            self._save()
        return previous

    def _save(self) -> None:
        if self.path is None:
            return
        edits = {str(p): r.to_list() for p, r in sorted(self._recipes.items())}
        write_json(self.path, {"version": FORMAT_VERSION, "edits": edits})
