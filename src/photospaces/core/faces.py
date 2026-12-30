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

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from .recognition import ZOO, AnalysisCache, Model, Recogniser

VERSION = 1  # Of the analysis: a new one looks at every photo again.
SIDE = 1280  # The photo is analysed at most this size (measured: more faces than 960, same time to read).
MIN_FACE = 24  # Pixels of the analysed picture: a smaller face cannot be recognised.
SCORE = 0.8  # YuNet's confidence, at least.
SAME = 0.363  # SFace's cosine similarity for one person, face to face (OpenCV Zoo's threshold).
# To group faces, stricter: at 0.363 a group mixed people (sisters,
# toddlers), at 0.45 the largest groups of ~/Images were one person each
# (looked at, 1 811 faces, 2026-12-19).
GROUP = 0.45


DETECTOR = Model("face_detection_yunet_2023mar.onnx",
                 ZOO + "face_detection_yunet/face_detection_yunet_2023mar.onnx",
                 "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4", 232_589)
RECOGNISER = Model("face_recognition_sface_2021dec.onnx",
                   ZOO + "face_recognition_sface/face_recognition_sface_2021dec.onnx",
                   "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79", 38_696_353)
MODELS = (DETECTOR, RECOGNISER)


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
        from PIL import ImageOps

        from .elements import is_decodable
        from .imaging import opened

        if not is_decodable(path):
            return None
        try:
            with opened(path) as image:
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


class FaceCache(AnalysisCache):
    """The faces found, by file (core/recognition.AnalysisCache)."""

    version = VERSION
    _tables = ("CREATE TABLE IF NOT EXISTS face (path TEXT, k INTEGER, x REAL, y REAL, w REAL, h REAL,"
               " score REAL, signature BLOB, PRIMARY KEY (path, k));"
               # The faces grouped (core/naming), kept from one launch to the next;
               # « grouped »: at which likeness, empty once the faces found change.
               "CREATE TABLE IF NOT EXISTS likeness (path TEXT, k INTEGER, grp INTEGER, PRIMARY KEY (path, k));"
               "CREATE TABLE IF NOT EXISTS grouped (same REAL);")

    def __init__(self, path: Path | None = None) -> None:
        super().__init__(path)
        self._kept: list[str] = []  # The photos whose faces changed in this session.
        self._paths: dict[str, Path] = {}  # One ``Path`` a photo: made, and hashed, once.

    @property
    def generation(self) -> int:
        """One more each time the faces found change."""
        return len(self._kept)

    def changed_since(self, generation: int) -> list[Path]:
        """The photos whose faces changed after ``generation``."""
        return list(map(Path, dict.fromkeys(self._kept[generation:])))

    def _keep(self, path: str, faces: list[Face] | None) -> None:
        gone = self.db.execute("DELETE FROM face WHERE path = ?", (path,)).rowcount
        if faces or gone:
            self._kept.append(path)
            self.db.execute("DELETE FROM grouped")
        self.db.executemany("INSERT INTO face VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            [(path, k, *f.region, f.score, f.signature) for k, f in enumerate(faces or ())])

    def faces(self, path: Path) -> list[Face]:
        return [Face((x, y, w, h), s, sig) for x, y, w, h, s, sig in self.db.execute(
            "SELECT x, y, w, h, score, signature FROM face WHERE path = ? ORDER BY k", (str(path),))]

    def everything(self) -> list[tuple[Path, int, Face]]:
        """Every face found: (photo, its number on the photo, the face)."""
        return [face for some in self.reading() for face in some]

    def reading(self, step: int = 1000) -> Iterator[list[tuple[Path, int, Face]]]:
        """``everything``, some at a time."""
        rows = self.db.execute("SELECT path, k, x, y, w, h, score, signature FROM face ORDER BY path, k")
        while some := rows.fetchmany(step):
            yield [(self._path(p), k, Face((x, y, w, h), s, sig)) for p, k, x, y, w, h, s, sig in some]

    def _path(self, text: str) -> Path:
        path = self._paths.get(text)
        if path is None:
            path = self._paths[text] = Path(text)
        return path

    def likeness(self) -> dict[tuple[Path, int], int] | None:
        """The group of each face alike to others, if kept and still true."""
        if self.db.execute("SELECT same FROM grouped").fetchone() != (GROUP,):
            return None
        return {(self._path(p), k): g for p, k, g in self.db.execute("SELECT path, k, grp FROM likeness")}

    def keep_likeness(self, likeness: dict[tuple[Path, int], int]) -> None:
        with self.db:
            self.db.execute("DELETE FROM likeness")
            self.db.execute("DELETE FROM grouped")
            self.db.executemany("INSERT INTO likeness VALUES (?, ?, ?)",
                                [(str(path), k, g) for (path, k), g in likeness.items()])
            self.db.execute("INSERT INTO grouped VALUES (?)", (GROUP,))

    def count(self) -> tuple[int, int]:
        """(photos analysed, faces found)."""
        return self.analysed(), self.db.execute("SELECT count(*) FROM face").fetchone()[0]


class FaceRecogniser(Recogniser):
    """Faces: proposes people (« Personnes »), by likeness (core/naming)."""

    key = "faces"
    proposes_to = "people"
    label = "Personnes"
    what = "Recherche des visages"
    verb = "Reconnaître les visages"
    models = MODELS
    batch = 4  # Each photo takes most of a second.

    def finder(self, folder: Path) -> FaceFinder:
        return FaceFinder(folder)


def signatures(faces: list[Face]):
    """The signatures as one matrix (a row per face)."""
    import numpy as np
    if not faces:
        return np.zeros((0, 128), np.float32)
    return np.frombuffer(b"".join(f.signature for f in faces), np.float32).reshape(len(faces), -1)


def _alike(matrix, same: float, block: int = 1024) -> tuple[list[int], list[int]]:
    """The pairs of faces alike (rows, columns), the most alike first; worked
    out a block of faces at a time, never the whole table in memory."""
    import numpy as np
    rows, columns, scores = [], [], []
    for start in range(0, len(matrix), block):
        alike = np.triu(matrix[start:start + block] @ matrix[start:].T, 1)
        r, c = np.nonzero(alike >= same)
        rows.append((r + start).astype(np.int32))
        columns.append((c + start).astype(np.int32))
        scores.append(alike[r, c])
    order = np.argsort(-np.concatenate(scores), kind="stable")
    return np.concatenate(rows)[order].tolist(), np.concatenate(columns)[order].tolist()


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
    members = {i: [i] for i in range(n)}
    # The sum of a group's signatures: the mean likeness of two groups is the product of their
    # sums over their sizes, without the table of every pair (18 000 faces: 1.3 GB).
    sums = matrix.astype(np.float64)
    seen = {i: {photos[i]} for i in range(n)} if photos is not None else None
    group = list(range(n))
    refused: dict[tuple[int, int], int] = {}  # Two groups not joined, and their size then: asked again once grown.
    for i, j in zip(*_alike(matrix, same)):
        a, b = group[i], group[j]
        if a == b:
            continue
        pair, size = (a, b) if a < b else (b, a), len(members[a]) + len(members[b])
        if refused.get(pair) == size:
            continue
        if (seen is not None and not seen[a].isdisjoint(seen[b])  # On one photo together: two people.
                or sums[a] @ sums[b] < same * len(members[a]) * len(members[b])):
            refused[pair] = size
            continue
        if len(members[a]) < len(members[b]):
            a, b = b, a
        for k in members[b]:
            group[k] = a
        members[a] += members.pop(b)
        sums[a] += sums[b]
        if seen is not None:
            seen[a] |= seen.pop(b)
    return sorted((sorted(m) for m in members.values()), key=lambda m: (-len(m), m[0]))
