"""A folder of a Nextcloud, opened as any folder (docs/05, « Points d'accès »): read by the
linked account (core/nextcloud), nothing ever written there.

Each file has its place in a mirror, a folder of the cache: that is its path here. It is
empty at first: what the server says of the photo (its size, its dates, its dimensions, its
camera) and the thumbnail it makes are enough to show it, search it, tag it. A photo needed
whole (seen large, sent, retouched) is brought to its place (``bring``), and is then read as
any file. The mirror can be thrown away at any time.

The server gives each folder a mark (« etag ») that changes with anything inside it: only the
folders that changed are listed again. No Qt.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
import urllib.parse
import uuid
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path

from photospaces.engine import volume_for

from .access import Access, FolderAccess
from .elements import has_picture
from .exif import Header, camera_name, parse_exif_datetime
from .marks import Marks
from .nextcloud import CloudError, CloudRefused, CloudSilent, Nextcloud
from .packaging import PARTIAL, clean_name
from .scan import accompanies
from .volumes import Place, prefix_of

LISTING = ".photospaces-listing.json"
FORMAT = 2  # 2: the place of each photo.
RETRY_S = 60.0  # A server that did not answer is left alone this long.
PIECE = 8_000_000  # Bytes asked at a time: a video does not fill the memory.
KEPT = 4_000_000_000  # Bytes of photos brought, kept from one launch to the next.

DAV, OC, NC = "{DAV:}", "{http://owncloud.org/ns}", "{http://nextcloud.org/ns}"


def _asking(*props: str) -> bytes:
    return ('<?xml version="1.0"?><d:propfind xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns" '
            f'xmlns:nc="http://nextcloud.org/ns"><d:prop>{"".join(f"<{p}/>" for p in props)}</d:prop></d:propfind>').encode()


FILES = _asking("d:resourcetype", "d:getetag", "d:getlastmodified", "d:getcontentlength", "oc:fileid", "nc:has-preview",
                "nc:upload_time", "nc:metadata-photos-size", "nc:metadata-photos-exif", "nc:metadata-photos-ifd0",
                "nc:metadata-photos-place")
SAID = _asking("oc:fileid", "oc:favorite", "nc:system-tags", "oc:comments-count")
COMMENTS = _asking("oc:message", "oc:actorId", "oc:actorDisplayName", "oc:creationDateTime", "oc:verb")
NUMBER = _asking("oc:fileid")


@dataclass(frozen=True)
class Far:
    """A file there, as the server says it. Named as ``os.stat`` does: what the library reads."""

    st_size: int
    st_mtime: float
    st_ctime: float  # When it was put there.
    file: str = ""  # Its number there: kept when it is moved or renamed.
    preview: bool = False
    taken: str = ""  # As in its header.
    width: int = 0
    height: int = 0
    camera: str = ""
    place: str = ""  # The town the server finds nearest to its coordinates.

    @property
    def header(self) -> Header | None:
        """None: the server did not read it (an old one, a kind of file it does not know)."""
        if not self.width or not self.height:
            return None
        return Header(parse_exif_datetime(self.taken), (self.width, self.height), self.camera or None)


@dataclass(frozen=True)
class Listed:
    """A folder there: its mark, its folders' marks, its files."""

    etag: str
    folders: dict[str, str]
    files: dict[str, Far]


def _safe_name(name: str) -> bool:
    """It is a name, not a way out of the mirror."""
    return bool(name) and not name.startswith(".") and "/" not in name and "\\" not in name and "\0" not in name


def _far(props: ET.Element) -> Far:
    def text(tag: str) -> str:
        return (props.findtext(tag) or "").strip()

    def number(value: str) -> int:
        return int(value) if value.isdigit() else 0
    mtime = _when(text(DAV + "getlastmodified"))
    said = {tag: {e.tag.rpartition("}")[2]: (e.text or "") for e in found} for tag in ("size", "exif", "ifd0")
            if (found := props.find(f"{NC}metadata-photos-{tag}")) is not None}
    exif, ifd0, size = said.get("exif", {}), said.get("ifd0", {}), said.get("size", {})
    return Far(number(text(DAV + "getcontentlength")), mtime, float(number(text(NC + "upload_time"))) or mtime,
               text(OC + "fileid"), text(NC + "has-preview") == "true",
               exif.get("DateTimeOriginal") or exif.get("DateTimeDigitized") or ifd0.get("DateTime") or "",
               number(size.get("width", "")), number(size.get("height", "")),
               camera_name(ifd0.get("Make", "").strip(), ifd0.get("Model", "").strip()) or "",
               text(NC + "metadata-photos-place"))


def _told(cloud: Nextcloud, path: str, asked: bytes, fine: tuple[int, ...] = ()) -> Iterator[tuple[list[str], ET.Element]]:
    """What is right in a place there, and the place itself: (its names from it, what was asked)."""
    said = cloud.call("PROPFIND", path, {"Depth": "1", "Content-Type": "text/xml"}, asked, fine)
    if said.status in fine:
        return
    try:
        found = ET.fromstring(said.body)
    except ET.ParseError as error:
        raise CloudError(f"{cloud.host} n'a pas répondu clairement.") from error
    before = urllib.parse.unquote(path).removeprefix("/remote.php")
    for response in found.iter(DAV + "response"):
        inside = urllib.parse.unquote(response.findtext(DAV + "href") or "").partition(before)[2].strip("/")
        props = next((p.find(DAV + "prop") for p in response.iter(DAV + "propstat")
                      if " 200 " in (p.findtext(DAV + "status") or "")), None)
        yield inside.split("/") if inside else [], ET.Element("nothing") if props is None else props


def listed(cloud: Nextcloud, *names: str) -> Listed:
    """One folder, not those inside it."""
    etag, folders, files = "", {}, {}
    for inside, props in _told(cloud, cloud.file(*names), FILES):
        mark = props.findtext(DAV + "getetag") or ""
        if not inside:
            etag = mark
        elif len(inside) == 1 and _safe_name(inside[0]) and len(props):
            if props.find(f"{DAV}resourcetype/{DAV}collection") is not None:
                folders[inside[0]] = mark
            else:
                files[inside[0]] = _far(props)
    return Listed(etag, folders, files)


def _comments(cloud: Nextcloud, file: str) -> str:
    """Those of one file, the first said first; who said it, if not the person."""
    found = []
    for inside, props in _told(cloud, cloud.dav("comments", "files", file), COMMENTS):
        text = (props.findtext(OC + "message") or "").strip()
        if inside and text and (props.findtext(OC + "verb") or "comment") == "comment":
            who = props.findtext(OC + "actorDisplayName") or props.findtext(OC + "actorId") or ""
            mine = props.findtext(OC + "actorId") == cloud.user
            found.append((_when(props.findtext(OC + "creationDateTime")), text if mine or not who else f"{who} : {text}"))
    return "\n\n".join(text for _, text in sorted(found, key=lambda f: f[0]))


def _when(text: str | None) -> float:
    try:
        return parsedate_to_datetime(text or "").timestamp()
    except (TypeError, ValueError):
        return 0.0


class NextcloudAccess(Access):
    """``base``: where the account's own folder is in the mirror; ``cloud()``: the account,
    None once it is no longer linked."""

    read_only = True

    def __init__(self, root: Path, base: Path, cloud: Callable[[], Nextcloud | None]) -> None:
        super().__init__(root)
        self.base, self._cloud = base, cloud
        self._failed: float | None = None  # When it last did not answer.
        self._known: dict[str, Listed] = self._remembered()  # By folder, from the account's own.
        self._here = {os.path.join(folder, name) for folder, _, names in os.walk(root) for name in names
                      if not name.startswith(".") and not name.endswith(PARTIAL)}

    # -- the account ----------------------------------------------------------------

    @property
    def names(self) -> tuple[str, ...]:
        """The folder there."""
        return self.root.relative_to(self.base).parts

    @property
    def host(self) -> str:
        return self.base.name

    @property
    def address(self) -> str:
        return " / ".join((self.host, *self.names))

    def _there(self, path: Path) -> tuple[str, ...]:
        return path.relative_to(self.base).parts

    def _account(self) -> Nextcloud:
        cloud = self._cloud()
        if cloud is None:
            raise CloudError(f"{self.host} n'est plus relié : « Réglages », « Destinations ».")
        if self._resting:
            raise CloudSilent(f"« {self.host} » ne répond pas.")
        return cloud

    @property
    def _resting(self) -> bool:
        return self._failed is not None and time.monotonic() - self._failed < RETRY_S

    def _asked(self, ask: Callable[[Nextcloud], object]):
        """What ``ask`` finds; a server that does not answer is noted, and left alone a while."""
        try:
            found = ask(self._account())
        except CloudSilent:
            if not self._resting:
                self._failed = time.monotonic()
            raise
        except CloudRefused:
            self._failed = math.inf  # Asked again and again, a server would shut its door.
            raise
        self._failed = None
        return found

    # -- here or not ------------------------------------------------------------------

    def settle(self, engine, now):
        volume = volume_for(engine, self.base, f"nextcloud:{self.base.parent.name}", self.host)
        self.places = (Place(self.root, volume, prefix_of(self.root, self.base), disk=self.host),)

    def reachable(self, holds_files):
        """Not asked here (the main thread waits for no server): what the last answer said."""
        return self._cloud() is not None and not self._resting

    def gone(self):
        return not self.reachable(True)

    def again(self):
        self._failed = None

    def is_away(self, path):
        return self.away and not self.is_here(path)

    def disk_name(self, path):
        return self.host

    def why_away(self, path):
        return f"« {self.host} » ne répond pas"

    note = "hors ligne"

    # -- its files --------------------------------------------------------------------

    def files(self, sidecars=None):
        """All or nothing: a server lost on the way makes no photo look gone."""
        try:
            known = self._asked(self._list)
        except CloudError as error:
            self.lost, self.said_wrong = True, str(error)
            if self._failed is None:  # It answered, and refused.
                self._failed = time.monotonic()
            return
        self.lost, self.said_wrong = False, ""
        self._known = known
        self._remember()
        self._drop_changed()
        for folder, found in known.items():
            names = {n.lower() for n in found.files}
            at = self.base.joinpath(*folder.split("/")) if folder else self.base
            for name, far in found.files.items():
                if not accompanies(name, names):
                    yield at / name, far

    def _list(self, cloud: Nextcloud) -> dict[str, Listed]:
        found: dict[str, Listed] = {}

        def look(folder: str, etag: str) -> None:
            before = self._known.get(folder)
            now = before if before is not None and etag and before.etag == etag else \
                listed(cloud, *(folder.split("/") if folder else ()))
            found[folder] = now
            for name, mark in now.folders.items():
                look(f"{folder}/{name}" if folder else name, mark)
        look("/".join(self.names), "")
        return found

    def _drop_changed(self) -> None:
        """What was brought and is no longer as it is there: to bring again."""
        for text in list(self._here):
            path = Path(text)
            far = self._said(path)
            try:
                st = path.stat()
                same = far is not None and (st.st_size, st.st_mtime) == (far.st_size, far.st_mtime)
            except OSError:
                same = False
            if not same:
                self._here.discard(text)
                path.unlink(missing_ok=True)

    def _remembered(self) -> dict[str, Listed]:
        try:
            said = json.loads((self.root / LISTING).read_text("utf-8"))
            if said["format"] != FORMAT:
                return {}
            return {folder: Listed(etag, folders, {n: Far(**f) for n, f in files.items()})
                    for folder, (etag, folders, files) in said["folders"].items()}
        except (OSError, ValueError, TypeError, KeyError):
            return {}

    def _remember(self) -> None:
        said = {f: (found.etag, found.folders, {n: asdict(far) for n, far in found.files.items()})
                for f, found in self._known.items()}
        try:
            _whole(self.root / LISTING, json.dumps({"format": FORMAT, "folders": said}).encode())
        except OSError:
            pass  # A full disk: all is listed again next time.

    def _said(self, path: Path) -> Far | None:
        *folder, name = self._there(path)
        found = self._known.get("/".join(folder))
        return found.files.get(name) if found is not None else None

    def header(self, path):
        far = self._said(path)
        return far.header if far is not None else None

    # -- a photo, small or whole --------------------------------------------------------

    def is_here(self, path):
        return str(path) in self._here

    def picture(self, path, side):
        far = self._said(path)
        if far is None or not far.file or not (far.preview or has_picture(path)):
            return None
        asked = urllib.parse.urlencode({"fileId": far.file, "x": side, "y": side, "a": 1, "forceIcon": 0})
        try:
            said = self._asked(lambda cloud: cloud.call("GET", f"/index.php/core/preview?{asked}", fine=(404, 400)))
        except CloudError:
            return None
        return said.body if said.status == 200 else None

    def bring(self, path):
        far = self._said(path)
        if far is None:
            raise CloudError(f"« {path.name} » n'est plus sur {self.host}.")
        if self.is_here(path) and path.is_file() and path.stat().st_size == far.st_size:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(f"{uuid.uuid4().hex[:12]}{PARTIAL}")
        try:
            with open(partial, "wb") as file:
                self._asked(lambda cloud: self._fetch(cloud, path, far, file))
            os.utime(partial, (far.st_mtime, far.st_mtime))  # As it is there: the same file for the library.
            os.replace(partial, path)
        finally:
            partial.unlink(missing_ok=True)
        self._here.add(str(path))

    def _fetch(self, cloud: Nextcloud, path: Path, far: Far, file) -> None:
        etag, done = None, 0
        while done < far.st_size:
            last = min(done + PIECE, far.st_size) - 1
            said = cloud.call("GET", cloud.file(*self._there(path)), {"Range": f"bytes={done}-{last}"})
            mark = next((v for k, v in said.headers.items() if k.lower() == "etag"), "")
            whole = said.status == 200  # It gives all of it, whatever was asked.
            if (whole and done) or (etag is not None and mark != etag) or \
                    len(said.body) != (far.st_size if whole else last - done + 1):
                raise CloudError(f"« {path.name} » a changé sur {self.host} : relisez le dossier.")
            file.write(said.body)
            etag, done = mark, done + len(said.body)

    # -- what is said of them there ---------------------------------------------------------

    tells = True
    says_by = "nextcloud:1"

    def marks(self):
        """A star or a tag does not change a folder's mark: each folder is asked again."""
        return self._asked(self._marks)

    def _marks(self, cloud: Nextcloud) -> Marks:
        paths = {far.file: self.base / folder / name for folder, found in self._known.items()
                 for name, far in found.files.items() if far.file}
        favorites, comments, tags = [], {}, {}
        for folder, found in self._known.items():
            if not found.files:
                continue
            for _, props in _told(cloud, cloud.file(*filter(None, folder.split("/"))), SAID):
                file = props.findtext(OC + "fileid") or ""
                if file not in paths:  # A folder.
                    continue
                if props.findtext(OC + "favorite") == "1":
                    favorites.append(paths[file])
                for tag in props.iter(NC + "system-tag"):
                    if tag.text and tag.text.strip():
                        tags.setdefault(tag.text.strip(), []).append(paths[file])
                if (props.findtext(OC + "comments-count") or "0") != "0" and (text := _comments(cloud, file)):
                    comments[paths[file]] = text
        return Marks(tuple(favorites), comments, self._albums(cloud, paths), {t: tuple(p) for t, p in tags.items()})

    def _albums(self, cloud: Nextcloud, paths: dict[str, Path]) -> dict[str, tuple[Path, ...]]:
        """Of each, its photos in the folder opened, the first taken first (the server keeps no order)."""
        found, there = {}, ("photos", cloud.user, "albums")
        for inside, _ in _told(cloud, cloud.dav(*there), NUMBER, fine=(404,)):  # 404: a server without « Photos ».
            if inside:
                numbers = [p.findtext(OC + "fileid") for _, p in _told(cloud, cloud.dav(*there, inside[0]), NUMBER)]
                here = [paths[n] for n in numbers if n in paths]
                if here:
                    found[inside[0]] = tuple(sorted(here, key=lambda p: (self._said(p).taken, p.name)))
        return found

    _places: tuple = (None, {})  # Worked out once for what is known.

    def places_told(self):
        if self._places[0] is not self._known:
            self._places = (self._known, {self.base / folder / name: far.place for folder, found in self._known.items()
                                          for name, far in found.files.items() if far.place})
        return self._places[1]

    def web_address(self, path):
        cloud, far = self._cloud(), self._said(path)
        return f"{cloud.server}/index.php/f/{far.file}" if cloud is not None and far is not None and far.file else ""


def _whole(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f".{uuid.uuid4().hex[:12]}{PARTIAL}")
    try:
        partial.write_bytes(data)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


class Mirror:
    """The folders of the cache where the accounts' photos have their place; says how a folder
    opened is reached (``Library.reach``). ``clouds()``: the accounts linked."""

    def __init__(self, folder: Path, clouds: Callable[[], Iterable[Nextcloud]]) -> None:
        self.folder, self.clouds = Path(folder).resolve(), clouds

    def _base(self, cloud: Nextcloud) -> Path:
        return self.folder / hashlib.sha256(cloud.key.encode()).hexdigest()[:16] / clean_name(cloud.host)

    def path_of(self, cloud: Nextcloud, *names: str) -> Path:
        """The place here of a folder there."""
        return self._base(cloud).joinpath(*names)

    def access(self, root: Path) -> Access:
        if not root.is_relative_to(self.folder):
            return FolderAccess(root)
        base = self.folder.joinpath(*root.relative_to(self.folder).parts[:2])
        return NextcloudAccess(root, base, lambda: next((c for c in self.clouds() if self._base(c) == base), None))

    def tidy(self, kept: int = KEPT) -> None:
        """The photos brought longest ago go, beyond ``kept`` bytes; before any folder is
        opened: none is being read."""
        brought = []
        for folder, _, names in os.walk(self.folder):
            for name in names:
                if name.startswith("."):
                    continue
                path = os.path.join(folder, name)
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                brought.append((0.0 if name.endswith(PARTIAL) else st.st_ctime, st.st_size, path))
        total = 0
        for when, size, path in sorted(brought, reverse=True):
            total += size
            if total > kept or not when:
                try:
                    os.unlink(path)
                except OSError:
                    pass


__all__ = ["Far", "Listed", "Mirror", "NextcloudAccess", "listed"]
