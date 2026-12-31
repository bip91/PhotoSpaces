"""When a film was shot, as its file says it (core/film.py)."""

import os
import struct
from datetime import UTC, datetime, timedelta

import pytest

from photospaces.core import Library
from photospaces.core.exif import read_header
from photospaces.core.film import SINCE, said


def box(kind, *inside):
    data = b"".join(inside)
    return struct.pack(">I4s", len(data) + 8, kind) + data


def mvhd(moment, version=0):
    seconds = int((moment - SINCE).total_seconds())
    return box(b"mvhd", bytes([version, 0, 0, 0]), struct.pack(">QQ" if version else ">II", seconds, seconds), bytes(80))


def film(path, *inside, closed=None):
    path.write_bytes(box(b"ftyp", b"isom") + struct.pack(">I4sQ", 1, b"mdat", 16 + 100) + bytes(100) + box(b"moov", *inside))
    if closed is not None:
        os.utime(path, (closed.timestamp(),) * 2)
    return path


def local(moment):
    return moment.replace(tzinfo=UTC).astimezone().replace(tzinfo=None)


SHOT = datetime(2013, 1, 2, 19, 27, 18)


def test_an_mp4_says_universal_time(tmp_path):
    for version in (0, 1):
        path = film(tmp_path / f"{version}.MP4", mvhd(SHOT, version), closed=local(SHOT) + timedelta(minutes=1))
        assert said(path)[0] == local(SHOT)
    assert said(film(tmp_path / "copied.mp4", mvhd(SHOT)))[0] == local(SHOT)  # Closed another day.


def test_a_camera_that_writes_its_own_clock_is_told_by_the_name_or_the_time_it_was_closed(tmp_path, monkeypatch):
    import time
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    time.tzset()
    try:
        assert said(film(tmp_path / "a.mp4", mvhd(SHOT), closed=SHOT + timedelta(minutes=2)))[0] == SHOT
        assert said(film(tmp_path / "VID_20130102_202715.mp4", mvhd(SHOT)))[0] == datetime(2013, 1, 2, 20, 27, 15)
        assert said(film(tmp_path / "20090102_202715.mp4", mvhd(SHOT)))[0] == local(SHOT)  # Another day: a mere name.
    finally:
        monkeypatch.undo()
        time.tzset()


def apple(**notes):
    keys = [k.encode() for k in notes]
    names = box(b"keys", bytes(4), struct.pack(">I", len(keys)), *(box(b"mdta", b"com.apple.quicktime." + k) for k in keys))
    values = box(b"ilst", *(box(struct.pack(">I", n), box(b"data", bytes(8), v.encode())) for n, v in enumerate(notes.values(), 1)))
    return box(b"hdlr", bytes(24)) + names + values


def test_an_iphone_says_the_hour_of_the_place_and_itself(tmp_path):
    notes = apple(make="Apple", model="iPhone 8 Plus", creationdate="2018-04-29T18:10:50+0200")
    for name, version in (("a.MOV", b""), ("b.mp4", bytes(4))):
        header = read_header(film(tmp_path / name, mvhd(datetime(2018, 4, 29, 16, 10, 50)), box(b"meta", version, notes)))
        assert (header.taken_at, header.camera) == (datetime(2018, 4, 29, 18, 10, 50), "Apple iPhone 8 Plus")


def test_a_clock_never_set_a_broken_file_say_nothing(tmp_path):
    assert said(film(tmp_path / "a.mp4", mvhd(datetime(1970, 1, 1))))[0] is None
    assert said(film(tmp_path / "b.mp4", mvhd(SINCE)))[0] is None
    for n, data in enumerate((b"", b"not a film at all", box(b"moov", b"\0\0\0\x20mvhd"), b"\0\0\0\1moov", b"\0\0\0\2free")):
        path = tmp_path / f"{n}.mov"
        path.write_bytes(data)
        assert said(path) == (None, None, None)


@pytest.mark.parametrize("text", [b"Mon Mar 10 15:04:43 2003\n\0", b"2003:03:10 15:04:43\0"])
def test_an_avi(tmp_path, text):
    path = tmp_path / "a.avi"
    path.write_bytes(b"RIFF\0\0\0\0AVI LIST\0\0\0\0hdrlIDIT" + struct.pack("<I", len(text)) + text)
    assert said(path)[0] == datetime(2003, 3, 10, 15, 4, 43)


def test_films_read_before_are_read_again_once(tmp_path):
    (tmp_path / "p").mkdir()
    path = film(tmp_path / "p" / "a.mp4", mvhd(SHOT)).resolve()
    library = Library()
    root = library.add_folder(tmp_path / "p")
    library.refresh(root)
    library.register_identities(root)
    file = library.file_of(path)
    from photospaces.engine import say
    say(library.engine, {file: {"reading": None, "taken": None}}, "Avant")
    for pending in ([path], []):
        library.close_folder(root)
        library.add_folder(root)
        assert library.pending_dates() == pending
        for p in pending:
            header = read_header(p)
            library.apply_dates([(p, header.taken_at, header.size, header.camera, None)])
    assert library.get(path).taken_at == local(SHOT)
