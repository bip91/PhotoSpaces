"""When a film was shot, and with what, as its file says it: MP4, MOV, 3GP (their « moov »),
AVI. Only its headers are read, however long it is. Read only, no dependency.

An MP4 keeps its time in universal time, but some cameras write their clock's there. The name
a phone gives (« VID_20190704_153012 ») or the time the file was closed tells which; else it is
universal time, as the standard says. An iPhone says the hour of the place: the surest.
"""

from __future__ import annotations

import os
import re
import struct
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

BOXED = frozenset({".mp4", ".mov", ".m4v", ".3gp", ".3g2"})
SINCE = datetime(1904, 1, 1)
EARLIEST = 1980  # A clock never set says 1904, 1970: nothing.
MOST = 64 << 20  # What is read of a film at most: hours of it say less.
A_ZONE = timedelta(hours=14)
FILMED = timedelta(hours=1)  # A file is closed when the film ends.
NAMED = re.compile(r"(?<!\d)(\d{4})[-_.]?(\d\d)[-_.]?(\d\d)[-_ .T]?(\d\d)[-_.h]?(\d\d)[-_.m]?(\d\d)(?!\d)")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")

Said = tuple[datetime | None, str | None, str | None]  # When, its maker, its model.


def said(path: Path) -> Said:
    """Nothing (None) of what it does not say, or of a file that is not what it seems."""
    try:
        with open(path, "rb") as file:
            if path.suffix.lower() in BOXED:
                return _boxed(path, file)
            if path.suffix.lower() == ".avi":
                return _avi(file.read(1 << 16)), None, None
    except (OSError, ValueError, struct.error, IndexError, OverflowError):
        pass
    return None, None, None


def _boxed(path: Path, file) -> Said:
    end = os.fstat(file.fileno()).st_size
    at = 0
    while at + 8 <= end:
        file.seek(at)
        head = file.read(16)
        size, kind = struct.unpack(">I4s", head[:8])
        start = 8
        if size == 1:
            size, start = struct.unpack(">Q", head[8:16])[0], 16
        size = size or end - at
        if size < start:
            break
        if kind == b"moov":
            file.seek(at + start)
            return _moov(path, file.read(min(size - start, MOST)))
        at += size
    return None, None, None


def _boxes(data: bytes) -> Iterator[tuple[bytes, bytes]]:
    at = 0
    while at + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        if size < 8:
            return
        yield kind, data[at + 8:at + size]
        at += size


def _moov(path: Path, moov: bytes) -> Said:
    clock, notes = None, {}
    for kind, data in _boxes(moov):
        if kind == b"mvhd":
            seconds = struct.unpack(">Q", data[4:12])[0] if data[0] == 1 else struct.unpack(">I", data[4:8])[0]
            clock = SINCE + timedelta(seconds=seconds)
        elif kind == b"meta":
            notes |= _keys(data)
        elif kind == b"udta":  # Older ones: two bytes of length, two of language.
            notes = {key: text[4:].decode("utf-8", "replace").strip() for key, text in _boxes(data)
                     if key in (b"\xa9mak", b"\xa9mod")} | notes
    maker = notes.get("com.apple.quicktime.make") or notes.get(b"\xa9mak")
    model = notes.get("com.apple.quicktime.model") or notes.get(b"\xa9mod")
    there = notes.get("com.apple.quicktime.creationdate", "")
    if there:
        return _known(datetime.fromisoformat(there[:19])), maker, model
    return _local(path, _known(clock)), maker, model


def _keys(meta: bytes) -> dict[str, str]:
    """Apple's notes: their names in « keys », their values in « ilst », in the same order."""
    if meta[4:8] != b"hdlr":  # An MP4's has a version first.
        meta = meta[4:]
    names, found = [], {}
    for kind, data in _boxes(meta):
        if kind == b"keys":
            names = [name.decode("utf-8", "replace") for _, name in _boxes(data[8:])]
        elif kind == b"ilst":
            for number, value in _boxes(data):
                n = int.from_bytes(number, "big")
                for inside, text in _boxes(value):
                    if inside == b"data" and 0 < n <= len(names):
                        found[names[n - 1]] = text[8:].decode("utf-8", "replace").strip()
    return found


def _known(moment: datetime | None) -> datetime | None:
    return moment if moment is not None and moment.year >= EARLIEST else None


def _local(path: Path, clock: datetime | None) -> datetime | None:
    """The hour on the clock of the place."""
    if clock is None:
        return None
    if (named := NAMED.search(path.stem)) is not None:
        try:
            moment = datetime(*map(int, named.groups()))
        except ValueError:
            moment = None
        if moment is not None and abs(moment - clock) <= A_ZONE:
            return moment
    here = clock.replace(tzinfo=UTC).astimezone().replace(tzinfo=None)
    closed = datetime.fromtimestamp(path.stat().st_mtime)
    as_written = timedelta(0) <= closed - clock <= FILMED and not timedelta(0) <= closed - here <= FILMED
    return clock if as_written else here


def _avi(head: bytes) -> datetime | None:
    """« IDIT »: « Mon Mar 10 15:04:43 2003 », or « 2003:03:10 15:04:43 »."""
    at = head.find(b"IDIT")
    if at < 0:
        return None
    size = struct.unpack("<I", head[at + 4:at + 8])[0]
    text = head[at + 8:at + 8 + min(size, 64)].decode("ascii", "replace").strip("\x00\n\r ")
    if (told := re.fullmatch(r"\w{3} (\w{3}) +(\d+) (\d+):(\d+):(\d+) (\d{4})", text)) is not None:
        month, day, hour, minute, second, year = told.groups()
        return _known(datetime(int(year), MONTHS.index(month.lower()) + 1, int(day), int(hour), int(minute), int(second)))
    if (told := re.match(r"(\d{4})[:/-](\d+)[:/-](\d+)[ /]+(\d+):(\d+)(?::(\d+))?", text)) is not None:
        return _known(datetime(*(int(n or 0) for n in told.groups())))
    return None


__all__ = ["said"]
