"""Faces (docs/01 lot 4; docs/05 A14, a computation): where the faces of a
photo are, and a signature of each that is close for the same person.

Two models of OpenCV Zoo, chosen in docs/01 for their licences (MIT,
Apache 2): YuNet finds the faces, SFace describes each one by 128 numbers.
They are downloaded once into the user's cache (``fetch_models``, 38 MB),
never shipped next to the photos.

Finding faces is a computation, not the person's work: it runs in worker
threads (``FaceFinder``, one per thread), and what it finds is kept in a
cache that can be thrown away (``FaceCache``, ``faces.sqlite`` in the
user's cache). It becomes a fact of the universe only when the person
names a face (core/people.py). No Qt here; numpy and OpenCV are needed only
to analyse (the optional dependency « faces »).
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from .elements import Element

VERSION = 1  # Of the analysis: a new one looks at every photo again.
SIDE = 1280  # The photo is analysed at most this size (measured: more faces than 960, same time to read).
MIN_FACE = 24  # Pixels of the analysed picture: a smaller face cannot be recognised.
SCORE = 0.8  # YuNet's confidence, at least.
SAME = 0.363  # SFace's cosine similarity for one person, face to face (OpenCV Zoo's threshold).
# To group faces, stricter: at 0.363 a group mixed people (sisters,
# toddlers), at 0.45 the largest groups of ~/Images were one person each
# (looked at, 1 811 faces, 2026-12-19).
GROUP = 0.45


@dataclass(frozen=True)
class Model:
    file: str
    url: str
    sha256: str
    size: int  # Bytes, to say what will be downloaded.


ZOO = "https://github.com/opencv/opencv_zoo/raw/main/models/"
DETECTOR = Model("face_detection_yunet_2023mar.onnx",
                 ZOO + "face_detection_yunet/face_detection_yunet_2023mar.onnx",
                 "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4", 232_589)
RECOGNISER = Model("face_recognition_sface_2021dec.onnx",
                   ZOO + "face_recognition_sface/face_recognition_sface_2021dec.onnx",
                   "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79", 38_696_353)
MODELS = (DETECTOR, RECOGNISER)


def models_dir(cache_dir: Path | None = None) -> Path:
    if cache_dir is None:
        from .thumbnails import default_cache_dir
        cache_dir = default_cache_dir()
    return cache_dir / "models"


def missing_models(folder: Path) -> list[Model]:
    return [m for m in MODELS if not (folder / m.file).is_file()]


def fetch_models(folder: Path, opener: Callable | None = None,
                 progress: Callable[[int, int], None] | None = None) -> None:
    """Download the models not there yet, each checked against its
    fingerprint before it is put in place (under a « .partiel » name until
    then): a broken download leaves nothing behind."""
    import urllib.request
    opener = opener or urllib.request.urlopen
    folder.mkdir(parents=True, exist_ok=True)
    wanted = missing_models(folder)
    total, done = sum(m.size for m in wanted), 0
    for model in wanted:
        partial = folder / (model.file + ".partiel")
        digest = hashlib.sha256()
        try:
            with opener(model.url) as response, open(partial, "wb") as out:
                while chunk := response.read(1 << 16):
                    digest.update(chunk)
                    out.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
            if digest.hexdigest() != model.sha256:
                raise OSError(f"{model.file}: not the expected file")
            partial.replace(folder / model.file)
        finally:
            partial.unlink(missing_ok=True)


@dataclass(frozen=True)
class Face:
    """A face found on a photo: where (x, y, width, height in parts of the
    upright photo), how sure the detector is, and its signature (128
    float32 of unit length, as bytes)."""

    region: tuple[float, float, float, float]
    score: float
    signature: bytes


class FaceFinder:
    """The models, loaded once: one finder per worker thread (OpenCV's
    objects are not shared between threads). Reads the file, never writes it."""

    def __init__(self, folder: Path) -> None:
        import cv2
        self.cv2 = cv2
        self.detector = cv2.FaceDetectorYN.create(str(folder / DETECTOR.file), "", (320, 320), SCORE, 0.3, 5000)
        self.recogniser = cv2.FaceRecognizerSF.create(str(folder / RECOGNISER.file), "")

    def find(self, path: Path) -> list[Face] | None:
        """The faces of the photo (None: it cannot be read)."""
        import numpy as np
        from PIL import Image, ImageOps

        from .elements import is_decodable
        from .imaging import ensure_heif_support

        if not is_decodable(path):
            return None
        ensure_heif_support()
        try:
            with Image.open(path) as image:
                image.draft("RGB", (SIDE, SIDE))
                upright = ImageOps.exif_transpose(image)
                upright.thumbnail((SIDE, SIDE))
                picture = np.ascontiguousarray(np.asarray(upright.convert("RGB"))[:, :, ::-1])
        except Exception:
            return None
        height, width = picture.shape[:2]
        self.detector.setInputSize((width, height))
        _, rows = self.detector.detect(picture)
        found = []
        for row in rows if rows is not None else ():
            x, y, w, h = (float(v) for v in row[:4])
            if min(w, h) < MIN_FACE:
                continue
            signature = self.recogniser.feature(self.recogniser.alignCrop(picture, row)).flatten()
            signature = signature / (np.linalg.norm(signature) or 1)
            x0, y0 = max(0.0, x), max(0.0, y)
            region = (x0 / width, y0 / height, (min(width, x + w) - x0) / width, (min(height, y + h) - y0) / height)
            found.append(Face(tuple(round(v, 4) for v in region), round(float(row[14]), 3),
                              signature.astype(np.float32).tobytes()))
        return found


class FaceCache:
    """What the analysis found, by file (its path, size and modification
    time: a changed file is looked at again). A cache: thrown away, it is
    found again. Used on the main thread; the workers only compute."""

    def __init__(self, path: Path | None = None) -> None:
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path) if path else ":memory:")
        self.db.executescript(
            "CREATE TABLE IF NOT EXISTS analysed (path TEXT PRIMARY KEY, size INTEGER, mtime REAL,"
            " version INTEGER);"
            "CREATE TABLE IF NOT EXISTS face (path TEXT, k INTEGER, x REAL, y REAL, w REAL, h REAL,"
            " score REAL, signature BLOB, PRIMARY KEY (path, k));")

    def pending(self, elements: Iterable[Element]) -> list[Element]:
        """The photos not analysed yet, or changed since."""
        known = {p: (s, m, v) for p, s, m, v in self.db.execute("SELECT * FROM analysed")}
        return [e for e in elements if e.kind.value == "photo"
                and known.get(str(e.path)) != (e.size, e.mtime, VERSION)]

    def put(self, batch: Iterable[tuple[Element, list[Face] | None]]) -> None:
        """Results of the workers (None: unreadable, not looked at again)."""
        with self.db:
            for element, faces in batch:
                path = str(element.path)
                self.db.execute("DELETE FROM face WHERE path = ?", (path,))
                self.db.execute("INSERT OR REPLACE INTO analysed VALUES (?, ?, ?, ?)",
                                (path, element.size, element.mtime, VERSION))
                self.db.executemany("INSERT INTO face VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                    [(path, k, *f.region, f.score, f.signature) for k, f in enumerate(faces or ())])

    def faces(self, path: Path) -> list[Face]:
        return [Face((x, y, w, h), s, sig) for x, y, w, h, s, sig in self.db.execute(
            "SELECT x, y, w, h, score, signature FROM face WHERE path = ? ORDER BY k", (str(path),))]

    def everything(self) -> list[tuple[Path, int, Face]]:
        """Every face found: (photo, its number on the photo, the face)."""
        return [(Path(p), k, Face((x, y, w, h), s, sig)) for p, k, x, y, w, h, s, sig in self.db.execute(
            "SELECT path, k, x, y, w, h, score, signature FROM face ORDER BY path, k")]

    def count(self) -> tuple[int, int]:
        """(photos analysed, faces found)."""
        return (self.db.execute("SELECT count(*) FROM analysed").fetchone()[0],
                self.db.execute("SELECT count(*) FROM face").fetchone()[0])


def signatures(faces: list[Face]):
    """The signatures as one matrix (a row per face)."""
    import numpy as np
    if not faces:
        return np.zeros((0, 128), np.float32)
    return np.frombuffer(b"".join(f.signature for f in faces), np.float32).reshape(len(faces), -1)


def groups(faces: list[Face], photos: list | None = None, same: float = GROUP) -> list[list[int]]:
    """Faces that look like one person, largest group first (indices in
    ``faces``; a face alike to none is a group of its own). Average
    linkage: two groups join when their faces are alike on average, so a
    chain of faces each a little like the next does not make one person
    of a whole family. ``photos``: the photo of each face; two faces of
    one photo are never one person."""
    import numpy as np
    n = len(faces)
    if n == 0:
        return []
    matrix = signatures(faces)
    alike = matrix @ matrix.T
    members = {i: [i] for i in range(n)}
    seen = {i: {photos[i]} for i in range(n)} if photos is not None else None
    group = list(range(n))
    rows, columns = np.nonzero(np.triu(alike, 1) >= same)
    for k in np.argsort(-alike[rows, columns], kind="stable"):
        a, b = group[rows[k]], group[columns[k]]
        if a == b:
            continue
        if seen is not None and seen[a] & seen[b]:
            continue  # On one photo together: two people.
        if alike[np.ix_(members[a], members[b])].mean() < same:
            continue
        if len(members[a]) < len(members[b]):
            a, b = b, a
        for i in members[b]:
            group[i] = a
        members[a] += members.pop(b)
        if seen is not None:
            seen[a] |= seen.pop(b)
    return sorted((sorted(m) for m in members.values()), key=lambda m: (-len(m), m[0]))
