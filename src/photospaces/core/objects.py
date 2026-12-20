"""Objects and scenes (docs/05, A16): a recogniser that classifies the whole
photo, and proposes things it shows (« Bateau », « Bord de mer »).

MobileNet V2 of OpenCV Zoo (Apache 2), trained on the 1 000 categories of
ImageNet: its categories are too fine for the person (118 breeds of dog),
so each thing named here gathers some (``Thing.classes``), and its score is
the sum of their probabilities. The analysis keeps the categories found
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

from .recognition import ZOO, AnalysisCache, Model, Recogniser

VERSION = 1  # Of the analysis: a new one looks at every photo again.
INPUT = 224  # The model's picture: the photo, made 256 square, its middle 224.
KEPT = 10  # Categories kept per photo, the likeliest.
LEAST = 0.01  # A category less likely than this is not kept.
PROPOSE = 0.4  # A thing at least this likely is proposed.
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)  # ImageNet's, as the model was trained.

CLASSIFIER = Model("image_classification_mobilenetv2_2022apr.onnx",
                   ZOO + "image_classification_mobilenet/image_classification_mobilenetv2_2022apr.onnx",
                   "c0c3f76d93fa3fd6580652a45618618a220fced18babf65774ed169de0432ad5", 13_964_571)


@dataclass(frozen=True)
class Thing:
    """A thing the person may tag: its key, its name, the ImageNet
    categories it gathers (their numbers)."""

    key: str
    name: str
    classes: tuple[int, ...]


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
    label = "Objets"
    what = "Recherche des objets et des lieux sur les photos"
    verb = "Reconnaître les objets et les lieux"
    models = (CLASSIFIER,)
    batch = 8
    things = (
        Thing("sea", "Bord de mer", (437, 460, 972, 973, 976, 977, 978)),
        Thing("mountain", "Montagne", (672, 970, 972, 979, 980)),
        Thing("lake", "Lac et rivière", (449, 525, 536, 975)),
        Thing("monument", "Monument", (406, 442, 483, 497, 500, 538, 562, 649, 663, 668, 682, 698, 708, 727, 743, 832, 873, 884)),
        Thing("bridge", "Pont", (718, 821, 839, 888)),
        Thing("boat", "Bateau", (403, 472, 484, 510, 554, 576, 625, 628, 694, 724, 780, 814, 833, 871, 913, 914)),
        Thing("car", "Voiture", (407, 436, 468, 479, 511, 555, 569, 573, 575, 581, 609, 627, 654, 656, 661, 675, 717, 734, 751, 757, 779, 817, 864, 867, 874)),
        Thing("bike", "Vélo", (444, 665, 670, 671, 870, 880)),
        Thing("train", "Train", (466, 547, 565, 705, 820, 829)),
        Thing("plane", "Avion", (404, 405, 417, 701, 895, 908)),
        Thing("dog", "Chien", tuple(range(151, 269))),
        Thing("cat", "Chat", tuple(range(281, 286))),
        Thing("bird", "Oiseau", tuple(range(7, 25)) + tuple(range(80, 101)) + tuple(range(127, 147))),
        Thing("horse", "Cheval", (339,)),
        Thing("flower", "Fleurs", (580, 738, 883, 984, 985, 986)),
        Thing("meal", "Repas", (441, 470, 532, 572, 762, 907, 923, 924, 925, 926, 927, 928, 929, 930, 931, 932, 933, 934, 935, 959, 960, 961, 962, 963, 964, 965, 966, 967, 968, 969)),
        Thing("snow", "Neige", (450, 537, 792, 795, 802, 803)),
        Thing("music", "Musique", (401, 402, 420, 486, 513, 541, 546, 558, 566, 579, 593, 594, 642, 683, 687, 776, 819, 822, 875, 881, 889)),
    )

    def finder(self, folder: Path) -> ObjectFinder:
        return ObjectFinder(folder)

    def thing(self, key: str) -> Thing | None:
        return next((t for t in self.things if t.key == key), None)

    def scores(self, classes: list[tuple[int, float]]) -> dict[str, float]:
        """How likely each thing is on a photo, from its categories."""
        likely = dict(classes)
        return {t.key: round(sum(likely.get(c, 0.0) for c in t.classes), 4) for t in self.things}

    def proposed(self) -> dict[Path, list[tuple[str, float]]]:
        """The things proposed on each photo analysed, the likeliest first;
        read again when the analysis has found more."""
        read = self.__dict__.get("_proposed_read")
        if read is not None and read[0] == self.cache.changes:
            return read[1]
        found = self._proposed()
        self.__dict__["_proposed_read"] = (self.cache.changes, found)
        return found

    def _proposed(self) -> dict[Path, list[tuple[str, float]]]:
        found = {}
        for path, classes in self.cache.everything().items():
            things = sorted(((k, v) for k, v in self.scores(classes).items() if v >= PROPOSE),
                            key=lambda kv: -kv[1])
            if things:
                found[path] = things
        return found
