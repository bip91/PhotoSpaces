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


# The light of sRGB values (0..255), and back (4096 steps of linear light):
# colours are balanced in linear light, as a lamp or the shade tinted them.
_LINEAR = tuple(v / 255 / 12.92 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in range(256))
_SRGB = tuple(x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
              for x in (i / 4095 for i in range(4096)))
_LUMA = (0.2126, 0.7152, 0.0722)


def _srgb(x: float) -> float:
    return _SRGB[4095 if x >= 1 else 0 if x <= 0 else int(x * 4095)]


@dataclass(frozen=True)
class Balance:
    """« Corriger automatiquement » (as Picasa's « J'ai de la chance »): a gain
    per colour, in linear light (a cast taken away), then the tones stretched
    from ``black`` to ``white``. Measured once, at the click (``measured``),
    kept as these values: the photo does not change if the measure does."""

    red: float = 1.0
    green: float = 1.0
    blue: float = 1.0
    black: float = 0.0
    white: float = 1.0
    kind: ClassVar[str] = "balance"
    trait: ClassVar[str] = "Editable"

    # The measure (tried on a real library, 2026-12-28): the near-gray
    # midtones and the near whites (a paper, a wall: weighed more) made gray,
    # never the skin; at most ±20 % a colour, less when little is neutral
    # (nothing below 1 % of the photo); the tones stretched, gently.
    MOST: ClassVar[float] = 0.2
    SIDE: ClassVar[int] = 128  # The measure's image: enough for proportions.

    def __post_init__(self) -> None:
        for name in ("red", "green", "blue"):
            object.__setattr__(self, name, round(max(0.5, min(2.0, float(getattr(self, name)))), 3))
        black = round(max(0.0, min(0.3, float(self.black))), 3)
        white = round(max(0.7, min(1.0, float(self.white))), 3)
        object.__setattr__(self, "black", black)
        object.__setattr__(self, "white", white)

    def __bool__(self) -> bool:
        return (self.red, self.green, self.blue, self.black, self.white) != (1.0, 1.0, 1.0, 0.0, 1.0)

    def only(self, colours: bool, tones: bool) -> Balance:
        """Its colours, its tones, or both."""
        return Balance(*((self.red, self.green, self.blue) if colours else (1.0, 1.0, 1.0)),
                       *((self.black, self.white) if tones else (0.0, 1.0)))

    def output_size(self, size: Size) -> Size:
        return size

    def apply(self, image, size: Size):
        span = self.white - self.black
        lut = []
        for gain in (self.red, self.green, self.blue):
            lut += [max(0, min(255, round(255 * (_srgb(_LINEAR[v] * gain) - self.black) / span)))
                    for v in range(256)]
        return image.convert("RGB").point(lut), size

    def to_dict(self) -> dict:
        return {"op": self.kind, "red": self.red, "green": self.green, "blue": self.blue,
                "black": self.black, "white": self.white}

    @classmethod
    def from_dict(cls, data: dict) -> Balance:
        return cls(*(float(data.get(k, d)) for k, d in
                     (("red", 1), ("green", 1), ("blue", 1), ("black", 0), ("white", 1))))

    @classmethod
    def measured(cls, image) -> Balance:
        """What « Corriger automatiquement » finds for this image (the photo
        as it is before the balance: turned, straightened, cropped)."""
        small = image.convert("RGB")
        small.thumbnail((cls.SIDE, cls.SIDE))
        lin = _LINEAR
        pixels = [(lin[r], lin[g], lin[b]) for r, g, b in small.getdata()]
        if not pixels:
            return cls()
        gains = [1.0, 1.0, 1.0]
        share = 0.0
        for _ in range(5):
            gr, gg, gb = gains
            sums, weight, found = [0.0, 0.0, 0.0], 0.0, 0
            for lr, lg, lb in pixels:
                r, g, b = _srgb(lr * gr), _srgb(lg * gg), _srgb(lb * gb)
                high, low = max(r, g, b), min(r, g, b)
                lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
                sat = (high - low) / high if high > 0 else 0.0
                if lum >= 0.9:
                    if high >= 0.985 or sat >= 0.25:
                        continue  # Blown, or a colour.
                    w = 3.0  # A near white: the surest cue.
                elif lum > 0.15 and sat < 0.18:
                    if sat > 0.12 and lum > 0.25 and 8 < _hue(r, g, b, high, low) < 45:
                        continue  # Skin is not gray.
                    w = 1.0
                else:
                    continue
                found += 1
                weight += w
                sums[0] += lr * gr * w
                sums[1] += lg * gg * w
                sums[2] += lb * gb * w
            share = found / len(pixels)
            if share < 0.01:
                break
            means = [x / weight for x in sums]
            middle = sum(means) / 3
            gains = [max(1 - cls.MOST, min(1 + cls.MOST, gain * middle / max(m, 1e-6)))
                     for gain, m in zip(gains, means)]
        strength = max(0.0, min(1.0, (share - 0.01) / 0.09))
        gains = [1 + (gain - 1) * strength for gain in gains]
        mean = [sum(p[i] for p in pixels) / len(pixels) for i in range(3)]
        light = sum(_LUMA[i] * mean[i] for i in range(3))
        if light > 0:  # The same light as before: only the colours move.
            k = sum(_LUMA[i] * mean[i] * gains[i] for i in range(3)) / light
            gains = [gain / k for gain in gains]
        lums = sorted(sum(_LUMA[i] * _srgb(p[i] * gains[i]) for i in range(3)) for p in pixels)
        n = len(lums)
        black = min(lums[int(n * 0.003)], 0.10)
        white = max(lums[min(n - 1, int(n * 0.997))], 0.80)
        # Under 1 %, nothing the eye sees: nothing changed (« Rien à corriger »).
        gains = [1.0 if abs(gain - 1) < 0.01 else gain for gain in gains]
        return cls(*gains, black=black if black >= 0.01 else 0.0, white=white if white <= 0.99 else 1.0)


def _hue(r: float, g: float, b: float, high: float, low: float) -> float:
    d = high - low
    if d <= 0:
        return 0.0
    if high == r:
        return ((g - b) / d) % 6 * 60
    if high == g:
        return ((b - r) / d + 2) * 60
    return ((r - g) / d + 4) * 60


ADJUSTMENTS = (("light", "Lumière"), ("shadows", "Ombres"), ("contrast", "Contraste"), ("colours", "Couleurs"), ("warmth", "Chaleur"))


@dataclass(frozen=True)
class Adjust:
    """Light, contrast, colours, warmth, shadows: each from -100 to +100, 0 unchanged. The
    shadows: the dark parts alone, the bright ones left (Picasa's « Fill Light »)."""

    light: int = 0
    contrast: int = 0
    colours: int = 0
    warmth: int = 0
    shadows: int = 0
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

        if self.shadows:
            image = image.point([_shadows(v, self.shadows / 100) for v in range(256)] * 3)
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
        return {"op": self.kind, **{name: getattr(self, name) for name, _ in ADJUSTMENTS
                                    if name != "shadows" or self.shadows}}  # Older recipes stay the same.

    @classmethod
    def from_dict(cls, data: dict) -> Adjust:
        return cls(**{name: int(data.get(name, 0)) for name, _ in ADJUSTMENTS})


def _shadows(value: int, strength: float) -> int:
    """More light where there is little, none lost nor burnt: always rising."""
    v = value / 255
    dark = (1 - v) ** 3
    return round(255 * v * (1 + (3 * strength if strength > 0 else 0.8 * strength) * dark))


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
RETIRED = frozenset({"sepia"})  # Still read in a recipe, no longer offered (« Ancien » does its part).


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
OPERATIONS = {op.kind: op for op in (Orient, Straighten, Crop, Balance, Adjust, Effect, Resize)}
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

    def turned(self, step: int) -> Recipe:
        """A quarter turn as seen, to the right (1) or the left (-1); the part kept turns with it."""
        now, crop = self.get("orient") or Orient(), self.get("crop")
        # The mirror comes after the turns: seen through it, they go the other way.
        found = self.with_operation(Orient(now.turns + (-step if now.mirror else step), now.mirror))
        for _ in range(step % 4 if crop else 0):
            crop = Crop(1 - crop.y - crop.h, crop.x, crop.h, crop.w)
        return found.with_operation(crop) if crop else found

    def mirrored(self) -> Recipe:
        """Left and right exchanged; the part kept too."""
        now, crop = self.get("orient") or Orient(), self.get("crop")
        found = self.with_operation(Orient(now.turns, not now.mirror))
        return found.with_operation(Crop(1 - crop.x - crop.w, crop.y, crop.w, crop.h)) if crop else found

    def before(self, kind: str) -> Recipe:
        """The operations that apply before one of this kind (``ORDER``)."""
        at = ORDER.index(kind)
        return Recipe(tuple(op for op in self.operations if ORDER.index(op.kind) < at))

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
    from PIL import ImageOps

    from .elements import is_decodable
    from .imaging import opened, upright_size

    if not is_decodable(path):
        return None
    try:
        with opened(path) as image:
            size = upright_size(image)
            image.draft("RGB", (max_side, max_side))  # Fast JPEG downscale.
            upright = ImageOps.exif_transpose(image)
            upright.thumbnail((max_side, max_side))
            upright = upright.convert("RGB")
    except Exception:
        return None
    return recipe.apply(upright, size)


def measure_balance(path: Path, recipe: Recipe) -> Balance | None:
    """« Corriger automatiquement »: the balance found for the photo as it is
    before it (turned, straightened, cropped); None if it can't be read."""
    shown = render(path, 4 * Balance.SIDE, recipe.before("balance"))
    return Balance.measured(shown[0]) if shown is not None else None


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
        lib.ensure_identities(changes)
        ids = {p: lib.get(p).id for p in changes}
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
