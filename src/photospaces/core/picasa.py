"""What Picasa kept of a folder's photos (its « .picasa.ini », one in each folder): her stars,
captions, keywords, albums, the faces she named, and above all her retouches, which Picasa did
not write in the photos: without it they were lost. Read, never written.

The format is not published. What is used here was checked on a real library (150 folders, 1 779
photos, 2026-12-31): ``rotate(n)`` is n quarter turns clockwise of the file's own pixels,
in place of what the camera says; a ``rect64`` is left, top, right, bottom, in parts of those
pixels too. A filter whose meaning is not sure is not guessed: it is left, and counted.

« J'ai de la chance » and the like are ours, near Picasa's, not the same. No Qt.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .edits import Adjust, Balance, Crop, Effect, Orient, Recipe, measure_balance
from .exif import ORIENTATION
from .imaging import opened
from .marks import Marks

NOBODY = "ffffffffffffffff"  # A face she did not name.
BALANCES = {"enhance": (True, True), "autolight": (False, True), "autocolor": (True, False)}  # (colours, tones)
EFFECTS = {"bw": "bw", "sepia": "sepia"}
CAMERA_TURNS = {3: 2, 6: 1, 8: 3}  # EXIF: quarter turns clockwise that put it upright.
RECT = re.compile(r"rect64\((\w{1,16})\)")

Rect = tuple[float, float, float, float]  # Left, top, right, bottom.


def _rect(digits: str) -> Rect:
    digits = digits.zfill(16)  # Its first zeros are not written.
    left, top, right, bottom = (int(digits[i:i + 4], 16) / 65536 for i in (0, 4, 8, 12))
    return left, top, right, bottom


def _turned(rect: Rect, turns: int) -> Rect:
    for _ in range(turns % 4):
        left, top, right, bottom = rect
        rect = 1 - bottom, left, 1 - top, right
    return rect


def _camera_turns(path: Path) -> int:
    with opened(path) as image:
        return CAMERA_TURNS.get(image.getexif().get(ORIENTATION), 0)


@dataclass(frozen=True)
class Retouch:
    """What she did to one photo there; called (in a worker thread: it reads the photo), our recipe."""

    path: Path
    turns: int | None = None
    crop: Rect | None = None
    fill: float = 0.0
    balance: tuple[bool, bool] = (False, False)
    effect: str = ""
    left: tuple[str, ...] = ()  # Filters not taken up.

    def __bool__(self) -> bool:
        return bool(self.turns is not None or self.crop or self.fill or any(self.balance) or self.effect)

    def __call__(self) -> Recipe:
        camera = _camera_turns(self.path)
        turns = camera if self.turns is None else self.turns
        recipe = Recipe().with_operation(Orient(turns - camera))
        if self.crop is not None:
            left, top, right, bottom = _turned(self.crop, turns)
            recipe = recipe.with_operation(Crop(left, top, right - left, bottom - top))
        colours, tones = self.balance
        if colours or tones:
            found = measure_balance(self.path, recipe) or Balance()
            recipe = recipe.with_operation(found.only(colours, tones))
        if self.fill:
            recipe = recipe.with_operation(Adjust(shadows=round(100 * self.fill)))
        if self.effect:
            recipe = recipe.with_operation(Effect(self.effect))
        return recipe


def _retouch(path: Path, said: dict[str, str]) -> Retouch:
    turns = re.search(r"\((\d)\)", said.get("rotate", ""))
    crop, fill, balance, effect, left = None, 0.0, (False, False), "", []
    for one in filter(None, said.get("filters", "").split(";")):
        name, _, values = one.partition("=")
        values = values.split(",")[1:]
        try:
            if name == "crop64":
                crop = _rect(values[0])
            elif name == "fill":  # Twice: the second on what the first gave.
                fill = 1 - (1 - fill) * (1 - min(1.0, max(0.0, float(values[0]))))
            elif name in BALANCES:
                balance = tuple(a or b for a, b in zip(balance, BALANCES[name]))
            elif name in EFFECTS:
                effect = EFFECTS[name]
            else:
                left.append(name)
        except (IndexError, ValueError):
            left.append(name)
    if crop is not None and not (0 <= crop[0] < crop[2] <= 1 and 0 <= crop[1] < crop[3] <= 1):
        crop = None
        left.append("crop64")
    return Retouch(path, int(turns[1]) if turns else None, crop, fill, balance, effect, tuple(left))


def _sections(note: Path) -> dict[str, dict[str, str]]:
    data = note.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:  # An older one, on Windows in French.
        text = data.decode("cp1252", "replace")
    found: dict[str, dict[str, str]] = {}
    here: dict[str, str] = {}
    for line in text.splitlines():
        if line.startswith("[") and line.endswith("]"):
            here = found.setdefault(line[1:-1], {})
        elif "=" in line:
            key, _, value = line.partition("=")
            here[key] = value
    return found


def _faces(path: Path, said: str, people: dict[str, str]) -> list[tuple[str, tuple]]:
    """(her name, where, x, y, width, height in parts of the photo upright)."""
    found = []
    for one in said.split(";"):
        rect, _, contact = one.rpartition(",")
        match, name = RECT.fullmatch(rect), people.get(contact, "") if contact != NOBODY else ""
        if match and name:
            left, top, right, bottom = _turned(_rect(match[1]), _camera_turns(path))
            found.append((name, tuple(round(v, 4) for v in (left, top, right - left, bottom - top))))
    return found


def read(notes: Iterable[Path]) -> Marks:
    """All these files say of the photos beside them that are still there. In a worker thread."""
    said = {}
    for note in notes:
        try:
            said[note.parent] = _sections(note)
        except OSError:
            continue
    albums, people = {}, {}  # Known by any folder, used in others.
    for sections in said.values():
        for section, values in sections.items():
            if section.lower().startswith(".album:"):
                albums[section[7:]] = values.get("name", "").strip()
            elif section.lower() == "contacts2":
                people.update({key: value.split(";")[0].strip() for key, value in values.items()})
    favorites, comments, members, tags, retouches, faces, left = [], {}, {}, {}, {}, {}, 0
    for folder, sections in sorted(said.items()):
        for name, values in sections.items():
            path = folder / name
            if not values or name.lower() in ("picasa", "contacts", "contacts2", "encoding") or \
                    name.startswith(".album") or not path.is_file():
                continue
            if values.get("star") == "yes":
                favorites.append(path)
            if values.get("caption", "").strip():
                comments[path] = values["caption"].strip()
            for token in filter(None, values.get("albums", "").split(",")):
                if albums.get(token):
                    members.setdefault(albums[token], []).append(path)
            for word in filter(None, (w.strip() for w in values.get("keywords", "").split(","))):
                tags.setdefault(word, []).append(path)
            retouch = _retouch(path, values)
            if retouch:
                retouches[path] = retouch
            left += bool(retouch.left)
            if values.get("faces"):
                try:
                    found = _faces(path, values["faces"], people)
                except Exception:  # Not a photo one can read: its faces neither.
                    continue
                if found:
                    faces[path] = tuple(found)
    return Marks(tuple(favorites), comments, {n: tuple(p) for n, p in members.items()},
                 {n: tuple(p) for n, p in tags.items()}, retouches, faces, left)


__all__ = ["Retouch", "read"]
