"""Objects and scenes (docs/05, A16): a recogniser that classifies the whole
photo, and proposes things it shows (« Bateau », « Bord de mer »).

MobileNet V2 of OpenCV Zoo (Apache 2), trained on the 1 000 categories of
ImageNet: its categories are too fine for the person (118 breeds of dog),
so they are gathered in a tree of categories (core/categories.py: « Animaux ›
Oiseaux › Passereaux »); a category's score is the sum of the probabilities
of every class under it, and the finest category likely enough is proposed. The analysis keeps the categories found
(``ObjectCache``): another gathering needs no new analysis. Tried on a
sample of ~/Images (2026-12-20): sea, birds, monuments, boats, bridges
above 0.4; portraits all under 0.15 (``PROPOSE``); ~140 ms a photo.

What it finds is proposed, never a fact until the person confirms it
(core/things.py). No Qt; numpy and OpenCV only to analyse.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .categories import Categories, Category
from .recognition import ZOO, AnalysisCache, Model, Recogniser

VERSION = 1  # Of the analysis: a new one looks at every photo again.
INPUT = 224  # The model's picture: the photo, made 256 square, its middle 224.
KEPT = 10  # Categories kept per photo, the likeliest.
LEAST = 0.01  # A category less likely than this is not kept.
PROPOSE = 0.4  # A category at least this likely is proposed.
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)  # ImageNet's, as the model was trained.

CLASSIFIER = Model("image_classification_mobilenetv2_2022apr.onnx",
                   ZOO + "image_classification_mobilenet/image_classification_mobilenetv2_2022apr.onnx",
                   "c0c3f76d93fa3fd6580652a45618618a220fced18babf65774ed169de0432ad5", 13_964_571)


# The things of the first version (2026-12-20), before the tree: what the
# person confirmed then is found again under these categories.
LEGACY = {"sea": "shore.n.01", "mountain": "natural_elevation.n.01", "lake": "shore.n.01",
          "monument": "memorial.n.03", "bridge": "bridge.n.01", "boat": "vessel.n.02", "car": "car.n.01",
          "bike": "bicycle.n.01", "train": "locomotive.n.01", "plane": "aircraft.n.01", "dog": "dog.n.01",
          "cat": "domestic_cat.n.01", "bird": "bird.n.01", "horse": "equine.n.01", "flower": "flower.n.01",
          "meal": "food.n.02", "snow": "geological_formation.n.01", "music": "musical_instrument.n.01"}


class ObjectFinder:
    """The model, loaded once (one per worker thread). Reads the file, never writes it."""

    def __init__(self, folder: Path) -> None:
        import cv2
        self.net = cv2.dnn.readNet(str(folder / CLASSIFIER.file))

    def find(self, path: Path) -> list[tuple[int, float]] | None:
        """The likeliest categories of the photo (None: it cannot be read)."""
        import numpy as np
        from PIL import Image, ImageOps

        from .elements import is_decodable
        from .imaging import ensure_heif_support

        if not is_decodable(path):
            return None
        ensure_heif_support()
        try:
            with Image.open(path) as image:
                image.draft("RGB", (512, 512))
                upright = ImageOps.exif_transpose(image).convert("RGB").resize((256, 256))
        except Exception:
            return None
        margin = (256 - INPUT) // 2
        picture = np.asarray(upright, dtype=np.float32)[margin:margin + INPUT, margin:margin + INPUT] / 255.0
        blob = ((picture - MEAN) / STD).transpose(2, 0, 1)[np.newaxis].astype(np.float32)
        self.net.setInput(blob)
        out = self.net.forward()[0]
        out = np.exp(out - out.max())
        out /= out.sum()
        best = out.argsort()[::-1][:KEPT]
        return [(int(i), round(float(out[i]), 4)) for i in best if out[i] >= LEAST]


class ObjectCache(AnalysisCache):
    """The categories found, by file (core/recognition.AnalysisCache)."""

    version = VERSION
    _tables = "CREATE TABLE IF NOT EXISTS seen (path TEXT PRIMARY KEY, classes TEXT);"

    def _keep(self, path: str, found: list[tuple[int, float]] | None) -> None:
        self.db.execute("INSERT OR REPLACE INTO seen VALUES (?, ?)", (path, json.dumps(found or [])))

    def everything(self) -> dict[Path, list[tuple[int, float]]]:
        return {Path(p): [tuple(c) for c in json.loads(classes)]
                for p, classes in self.db.execute("SELECT path, classes FROM seen")}


class ObjectRecogniser(Recogniser):
    """Objects and scenes: proposes things (« Objets »), photo by photo."""

    key = "objects"
    proposes_to = "things"
    label = "Objets"
    what = "Recherche des objets et des lieux sur les photos"
    verb = "Reconnaître les objets et les lieux"
    models = (CLASSIFIER,)
    batch = 8
    def __init__(self, cache: ObjectCache, categories: Categories | None = None) -> None:
        super().__init__(cache)
        self.categories = categories if categories is not None else Categories.load()
        # Each class, the categories it counts for: its own and all above them.
        self._counts_for: dict[int, frozenset[str]] = {}
        for category in self.categories:
            for c in category.classes:
                self._counts_for[c] = self._counts_for.get(c, frozenset()) | {category.key} \
                    | self.categories.ancestors(category.key)

    @property
    def things(self) -> list[Category]:
        return list(self.categories)

    def finder(self, folder: Path) -> ObjectFinder:
        return ObjectFinder(folder)

    def thing(self, key: str) -> Category | None:
        return self.categories.get(LEGACY.get(key, key))

    def scores(self, classes: list[tuple[int, float]]) -> dict[str, float]:
        """How likely each category is on a photo: the sum over every class
        under it (those the photo may show)."""
        found: dict[str, float] = {}
        for c, p in classes:
            for key in self._counts_for.get(c, ()):
                found[key] = found.get(key, 0.0) + p
        return {k: round(v, 4) for k, v in found.items()}

    def proposed(self) -> dict[Path, list[tuple[str, float]]]:
        """The categories likely enough on each photo analysed, the finest
        first (the deepest, then the likeliest); read again when the
        analysis has found more. Which of them to propose depends on what
        the person said (core/things.proposals)."""
        read = self.__dict__.get("_proposed_read")
        if read is not None and read[0] == self.cache.changes:
            return read[1]
        found = self._proposed()
        self.__dict__["_proposed_read"] = (self.cache.changes, found)
        return found

    def _proposed(self) -> dict[Path, list[tuple[str, float]]]:
        found, categories = {}, self.categories
        for path, classes in self.cache.everything().items():
            likely = [(k, v) for k, v in self.scores(classes).items()
                      if v >= PROPOSE and categories.get(k).proposed]
            if likely:
                found[path] = sorted(likely, key=lambda kv: (-len(categories.ancestors(kv[0])), -kv[1]))
        return found
