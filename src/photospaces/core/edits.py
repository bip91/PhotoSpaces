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

import math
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


@dataclass(frozen=True)
class Orient:
    """Quarter turns clockwise (0 to 3), then a mirror (left ↔ right)."""

    turns: int = 0
    mirror: bool = False
    kind: ClassVar[str] = "orient"
    trait: ClassVar[str] = "Editable"

    def __post_init__(self) -> None:
        object.__setattr__(self, "turns", self.turns % 4)

    def __bool__(self) -> bool:
        return bool(self.turns or self.mirror)

    def output_size(self, size: Size) -> Size:
        return (size[1], size[0]) if self.turns % 2 else size

    def apply(self, image, size: Size):
        from PIL import Image

        turned = {1: Image.Transpose.ROTATE_270, 2: Image.Transpose.ROTATE_180,
                  3: Image.Transpose.ROTATE_90}.get(self.turns)
        if turned is not None:
            image = image.transpose(turned)
        if self.mirror:
            image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        return image, self.output_size(size)

    def to_dict(self) -> dict:
        return {"op": self.kind, "turns": self.turns, "mirror": self.mirror}

    @classmethod
    def from_dict(cls, data: dict) -> Orient:
        return cls(int(data.get("turns", 0)), bool(data.get("mirror", False)))


MAX_STRAIGHTEN = 45.0


def inner_scale(width: float, height: float, degrees: float) -> float:
    """The part of the photo that stays, on each side, once turned by
    ``degrees``: the largest rectangle of its proportions with no empty corner."""
    a = math.radians(abs(degrees))
    c, s = math.cos(a), math.sin(a)
    return min(width / (width * c + height * s), height / (width * s + height * c))


@dataclass(frozen=True)
class Straighten:
    """A turn of a few degrees (clockwise when positive), the corners left
    empty cut away: the photo keeps its proportions."""

    degrees: float
    kind: ClassVar[str] = "straighten"
    trait: ClassVar[str] = "Editable"

    def __post_init__(self) -> None:
        object.__setattr__(self, "degrees",
                           round(max(-MAX_STRAIGHTEN, min(MAX_STRAIGHTEN, float(self.degrees))), 1))

    def __bool__(self) -> bool:
        return self.degrees != 0

    def output_size(self, size: Size) -> Size:
        scale = inner_scale(*size, self.degrees)
        return max(1, round(size[0] * scale)), max(1, round(size[1] * scale))

    def apply(self, image, size: Size):
        from PIL import Image

        if not self.degrees:
            return image, size
        width, height = image.size
        turned = image.rotate(-self.degrees, resample=Image.Resampling.BICUBIC, expand=False)
        scale = inner_scale(width, height, self.degrees)
        w, h = width * scale, height * scale
        box = (round((width - w) / 2), round((height - h) / 2),
               round((width + w) / 2), round((height + h) / 2))
        return turned.crop(box), self.output_size(size)

    def to_dict(self) -> dict:
        return {"op": self.kind, "degrees": self.degrees}

    @classmethod
    def from_dict(cls, data: dict) -> Straighten:
        return cls(float(data["degrees"]))


@dataclass(frozen=True)
class Crop:
    """The part kept, in parts of the photo as it is then (turned, straightened):
    left, top, width, height, each between 0 and 1."""

    x: float
    y: float
    w: float
    h: float
    kind: ClassVar[str] = "crop"
    trait: ClassVar[str] = "Editable"

    def __post_init__(self) -> None:
        x, y = (min(max(float(v), 0.0), 0.99) for v in (self.x, self.y))
        w = min(max(float(self.w), 0.01), 1.0 - x)
        h = min(max(float(self.h), 0.01), 1.0 - y)
        for name, value in (("x", x), ("y", y), ("w", w), ("h", h)):
            object.__setattr__(self, name, round(value, 4))

    def __bool__(self) -> bool:
        return (self.x, self.y, self.w, self.h) != (0.0, 0.0, 1.0, 1.0)

    def output_size(self, size: Size) -> Size:
        return max(1, round(size[0] * self.w)), max(1, round(size[1] * self.h))

    def apply(self, image, size: Size):
        width, height = image.size
        box = (round(self.x * width), round(self.y * height),
               max(round((self.x + self.w) * width), round(self.x * width) + 1),
               max(round((self.y + self.h) * height), round(self.y * height) + 1))
        return image.crop(box), self.output_size(size)

    def to_dict(self) -> dict:
        return {"op": self.kind, "x": self.x, "y": self.y, "w": self.w, "h": self.h}

    @classmethod
    def from_dict(cls, data: dict) -> Crop:
        return cls(data["x"], data["y"], data["w"], data["h"])


ADJUSTMENTS = (("light", "Lumière"), ("contrast", "Contraste"), ("colours", "Couleurs"), ("warmth", "Chaleur"))


@dataclass(frozen=True)
class Adjust:
    """Light, contrast, colours, warmth: each from -100 to +100, 0 unchanged."""

    light: int = 0
    contrast: int = 0
    colours: int = 0
    warmth: int = 0
    kind: ClassVar[str] = "adjust"
    trait: ClassVar[str] = "Editable"

    def __post_init__(self) -> None:
        for name, _ in ADJUSTMENTS:
            object.__setattr__(self, name, max(-100, min(100, int(round(getattr(self, name))))))

    def __bool__(self) -> bool:
        return any(getattr(self, name) for name, _ in ADJUSTMENTS)

    def output_size(self, size: Size) -> Size:
        return size

    def apply(self, image, size: Size):
        from PIL import Image, ImageEnhance

        if self.light:
            image = ImageEnhance.Brightness(image).enhance(1 + self.light / 100 * 0.6)
        if self.contrast:
            image = ImageEnhance.Contrast(image).enhance(1 + self.contrast / 100 * 0.6)
        if self.colours:
            image = ImageEnhance.Color(image).enhance(1 + self.colours / 100)
        if self.warmth:
            k = self.warmth / 100 * 0.15
            r, g, b = image.split()
            r = r.point(lambda v: min(255, round(v * (1 + k))))
            b = b.point(lambda v: min(255, round(v * (1 - k))))
            image = Image.merge("RGB", (r, g, b))
        return image, size

    def to_dict(self) -> dict:
        return {"op": self.kind, **{name: getattr(self, name) for name, _ in ADJUSTMENTS}}

    @classmethod
    def from_dict(cls, data: dict) -> Adjust:
        return cls(**{name: int(data.get(name, 0)) for name, _ in ADJUSTMENTS})


def _bw(image):
    from PIL import ImageOps
    return ImageOps.grayscale(image).convert("RGB")


def _sepia(image):
    from PIL import ImageOps
    return ImageOps.colorize(ImageOps.grayscale(image), "#2B1D0E", "#F3E3C3")


def _vivid(image):
    from PIL import ImageEnhance
    return ImageEnhance.Contrast(ImageEnhance.Color(image).enhance(1.6)).enhance(1.15)


def _soft(image):
    from PIL import Image, ImageFilter
    return Image.blend(image, image.filter(ImageFilter.GaussianBlur(max(1, image.width // 300))), 0.6)


def _vintage(image):
    from PIL import Image, ImageEnhance
    faded = ImageEnhance.Color(ImageEnhance.Contrast(image).enhance(0.8)).enhance(0.6)
    return Image.blend(faded, _sepia(image), 0.35)


def _vignette(image):
    from PIL import Image, ImageDraw, ImageFilter
    w, h = image.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse((-w * 0.15, -h * 0.15, w * 1.15, h * 1.15), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(w, h) / 8))
    return Image.composite(image, Image.new("RGB", (w, h), "black"), mask)


def _sharp(image):
    from PIL import ImageFilter
    return image.filter(ImageFilter.UnsharpMask(radius=max(1, image.width // 800), percent=160, threshold=2))


# The effects: one setting each, how much (docs/05, « Retoucher »).
EFFECTS = {"bw": ("Noir et blanc", _bw), "sepia": ("Sépia", _sepia), "vivid": ("Éclatant", _vivid),
           "soft": ("Doux", _soft), "vintage": ("Ancien", _vintage), "vignette": ("Vignette", _vignette),
           "sharp": ("Net", _sharp)}


@dataclass(frozen=True)
class Effect:
    """One effect (``EFFECTS``), ``amount`` from 0 to 100 %."""

    name: str
    amount: int = 100
    kind: ClassVar[str] = "effect"
    trait: ClassVar[str] = "Editable"

    def __post_init__(self) -> None:
        if self.name not in EFFECTS:
            raise ValueError(f"unknown effect {self.name!r}")
        object.__setattr__(self, "amount", max(0, min(100, int(round(self.amount)))))

    def __bool__(self) -> bool:
        return self.amount > 0

    @property
    def label(self) -> str:
        return EFFECTS[self.name][0]

    def output_size(self, size: Size) -> Size:
        return size

    def apply(self, image, size: Size):
        from PIL import Image

        done = EFFECTS[self.name][1](image)
        return (done if self.amount >= 100 else Image.blend(image, done, self.amount / 100)), size

    def to_dict(self) -> dict:
        return {"op": self.kind, "name": self.name, "amount": self.amount}

    @classmethod
    def from_dict(cls, data: dict) -> Effect:
        return cls(str(data["name"]), int(data.get("amount", 100)))


# Every kind of operation, each declared by a trait (``trait``); a new one is
# added here. They apply in this order, whatever the order they were set in.
OPERATIONS = {op.kind: op for op in (Orient, Straighten, Crop, Adjust, Effect, Resize)}
ORDER = tuple(OPERATIONS)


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
        """Set an operation: one of the same kind is replaced; one that does
        nothing (no turn, an effect at 0 %) is taken away. Kept in the order
        they apply (``ORDER``)."""
        kept = [op for op in self.operations if op.kind != operation.kind]
        if bool(operation):
            kept.append(operation)
        return Recipe(tuple(sorted(kept, key=lambda op: ORDER.index(op.kind))))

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

    @property
    def digest(self) -> str:
        """Stable from run to run (not ``hash``): a thumbnail's cache key; "" if none."""
        if not self.operations:
            return ""
        import hashlib
        import json
        text = json.dumps(self.to_list(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]

    @classmethod
    def from_list(cls, data: Iterable[dict]) -> Recipe:
        # An operation this version does not know is skipped; they apply in ``ORDER``.
        found = [OPERATIONS[d["op"]].from_dict(d) for d in data if d.get("op") in OPERATIONS]
        return cls(tuple(sorted(found, key=lambda op: ORDER.index(op.kind))))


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

    def _edited(self) -> dict[str, Recipe]:
        """Every recipe, by element identity, as the displays ask at every tile:
        read in one query the first time, then only the objects the journal
        says were touched since (an edit, its undoing, a photo forgotten)."""
        engine = self.library.engine
        state = getattr(self, "_state", None)
        if state is None:
            seq = engine.event_seq()
            recipes = {i: Recipe.from_list(v) for i, v in engine.having("Media", "recipe")}
            state = self._state = [engine.changes, seq, recipes]
        elif state[0] != engine.changes:
            state[1], touched = engine.touched_since(state[1], "recipe")
            state[0] = engine.changes
            for object_id in touched:
                obj = engine.get(object_id)
                recipe = Recipe.from_list(obj.attributes.get("recipe", [])) if obj is not None else Recipe()
                if recipe:
                    state[2][object_id] = recipe
                else:
                    state[2].pop(object_id, None)
        return state[2]

    def of(self, element) -> Recipe:
        """An element's recipe, from memory (``_edited``)."""
        return self._edited().get(element.id, Recipe()) if element.id is not None else Recipe()

    def shown(self, path: Path) -> Recipe:
        """By path, as the thumbnails' addresses ask (quick/providers.ThumbKeys)."""
        element = self.library.get(path)
        return self.of(element) if element is not None else Recipe()

    def recipes(self) -> dict[str, Recipe]:
        """Every recipe by element identity (read once for a whole view)."""
        return self._edited()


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


def edited_proportions(element, recipe: Recipe) -> float | None:
    """Width / height of the photo as edited (turned, straightened, cropped);
    None if its size is not known yet."""
    if not element.width or not element.height:
        return None
    w, h = recipe.output_size((element.width, element.height))
    return w / h
