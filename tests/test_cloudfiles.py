"""A folder of a Nextcloud opened as any folder (core/cloudfiles.py), on a server in memory that
answers as the real one does (seen on Nextcloud 35, 2026-12-31)."""

import io
import json
import urllib.parse
from datetime import datetime
from email.utils import formatdate
from pathlib import Path

import pytest
from conftest import make_photo
from PIL import Image
from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from test_quick import app, index  # noqa: F401 (fixture)

from photospaces.core import Library, ThumbnailCache
from photospaces.core.cloudfiles import Mirror, listed
from photospaces.core.located import LOCATABLE
from photospaces.core.marks import BECOMES, News, becomes
from photospaces.core.nextcloud import Answer, CloudError, CloudSilent, Nextcloud
from photospaces.core.photolibrary import open_universe

BASE = "https://cloud.exemple.org"


class Cloud:
    """``tree``: path → (bytes, mtime, header facts)."""

    def __init__(self, tmp_path):
        self.tmp, self.tree, self.asked, self.mode, self.ranges, self.reads = tmp_path, {}, [], "", True, True
        # What was said there, by path: favourites, tags, comments (who, words), towns; albums by name.
        self.stars, self.tags, self.comments, self.towns, self.albums = set(), {}, {}, {}, {}

    def number(self, path):
        return 100 + list(self.tree).index(path)

    def put(self, path, day, camera="NIKON", mtime=1_720_000_000):
        file = self.tmp / "made.jpg"
        make_photo(file, day, size=(400, 300))
        self.tree[path] = (file.read_bytes(), mtime, day, camera)

    def etag(self, folder):
        inside = sorted((p, v[1], len(v[0])) for p, v in self.tree.items() if p.startswith(folder))
        return f'"{hash(tuple(inside)) & 0xFFFFFFFF:x}"'

    def web(self, method, url, headers, body=None):
        if self.mode == "silent":
            raise CloudSilent("« cloud.exemple.org » ne répond pas.")
        if self.mode == "refused":
            return Answer(401)
        parts = urllib.parse.urlsplit(url)
        path = urllib.parse.unquote(parts.path)
        self.asked.append((method, path))
        assert method in ("GET", "PROPFIND"), "nothing is ever written there"
        if path == "/index.php/core/preview":
            q = dict(urllib.parse.parse_qsl(parts.query))
            data = list(self.tree.values())[int(q["fileId"]) - 100][0]
            with Image.open(io.BytesIO(data)) as image:
                image.thumbnail((int(q["x"]), int(q["y"])))
                out = io.BytesIO()
                image.save(out, "PNG")
            return Answer(200, out.getvalue())
        for place, answer in (("/dav/photos/nina/albums", self.album), ("/dav/comments/files", self.said_of)):
            if place in path:
                return self.answer(answer(path.partition(place)[2].strip("/")))
        inside = path.partition("/dav/files/nina")[2].strip("/")
        if method == "PROPFIND":
            return self.listing(inside)
        if inside not in self.tree:
            return Answer(404)
        data = self.tree[inside][0]
        if not self.ranges:
            return Answer(200, data, {"ETag": "e"})
        first, last = headers["Range"].removeprefix("bytes=").split("-")
        return Answer(206, data[int(first):int(last) + 1], {"ETag": "e"})

    def listing(self, inside):
        before = f"{inside}/" if inside else ""
        rows = [self.folder(inside)]
        rows += [self.folder(before + f) for f in sorted({p[len(before):].split("/")[0] for p in self.tree
                                                         if p.startswith(before) and "/" in p[len(before):]})]
        for n, (path, (data, mtime, day, camera)) in enumerate(self.tree.items()):
            if path.startswith(before) and "/" not in path[len(before):]:
                read = (f"<nc:metadata-photos-size><width>400</width><height>300</height></nc:metadata-photos-size>"
                        f"<nc:metadata-photos-exif><DateTimeOriginal>{day:%Y:%m:%d %H:%M:%S}</DateTimeOriginal>"
                        f"</nc:metadata-photos-exif><nc:metadata-photos-ifd0><Make>{camera}</Make>"
                        f"</nc:metadata-photos-ifd0>") if self.reads and day else ""
                rows.append(self.row(path, f"<d:resourcetype/><d:getetag>e</d:getetag><d:getcontentlength>{len(data)}"
                                     f"</d:getcontentlength><d:getlastmodified>{formatdate(mtime, usegmt=True)}"
                                     f"</d:getlastmodified><oc:fileid>{100 + n}</oc:fileid>"
                                     f"<nc:has-preview>true</nc:has-preview>{read}{self.marks(path)}"))
        return self.answer(rows)

    def marks(self, path):
        tags = "".join(f'<nc:system-tag oc:id="1">{t}</nc:system-tag>' for t, on in self.tags.items() if path in on)
        return (f"<oc:favorite>{int(path in self.stars)}</oc:favorite><nc:system-tags>{tags}</nc:system-tags>"
                f"<oc:comments-count>{len(self.comments.get(path, ()))}</oc:comments-count>"
                f"<nc:metadata-photos-place>{self.towns.get(path, '')}</nc:metadata-photos-place>")

    def album(self, name):
        at = f"/remote.php/dav/photos/nina/albums/{urllib.parse.quote(name)}"
        inside = self.albums.get(name, ()) if name else ()
        return [self.at(at, "")] + [self.at(f"{at}/{self.number(p)}-x.jpg", f"<oc:fileid>{self.number(p)}</oc:fileid>")
                                    for p in inside] + \
            [self.at(at + urllib.parse.quote(a), "") for a in (() if name else self.albums)]

    def said_of(self, number):
        said = self.comments[list(self.tree)[int(number) - 100]]
        at = f"/remote.php/dav/comments/files/{number}"
        return [self.at(at, "")] + [self.at(f"{at}/{n}", (
            f"<oc:message>{text}</oc:message><oc:actorId>{who.lower()}</oc:actorId><oc:verb>comment</oc:verb>"
            f"<oc:actorDisplayName>{who}</oc:actorDisplayName><oc:creationDateTime>{formatdate(1e9 - n, usegmt=True)}"
            f"</oc:creationDateTime>")) for n, (who, text) in enumerate(said)]

    @staticmethod
    def answer(rows):
        return Answer(207, ('<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns" '
                            'xmlns:nc="http://nextcloud.org/ns">' + "".join(rows) + "</d:multistatus>").encode())

    def folder(self, path):
        return self.row(path, f"<d:resourcetype><d:collection/></d:resourcetype><d:getetag>{self.etag(path)}</d:getetag>")

    @classmethod
    def row(cls, path, props):
        return cls.at(f"/remote.php/dav/files/nina/{urllib.parse.quote(path)}", props)

    @staticmethod
    def at(href, props):
        if not props:  # Nothing asked is known of it: as an album answers.
            return (f"<d:response><d:href>{href}</d:href><d:propstat><d:prop><oc:fileid/></d:prop>"
                    "<d:status>HTTP/1.1 404 Not Found</d:status></d:propstat></d:response>")
        return (f"<d:response><d:href>{href}</d:href><d:propstat><d:prop>"
                f"{props}</d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat><d:propstat><d:prop><oc:tags/>"
                f"</d:prop><d:status>HTTP/1.1 404 Not Found</d:status></d:propstat></d:response>")


@pytest.fixture
def cloud(tmp_path):
    found = Cloud(tmp_path)
    for i in range(3):
        found.put(f"Photos/Été/IMG {i}.jpg", datetime(2024, 7, 10 + i, 10))
    found.put("Photos/Hiver/neige.jpg", datetime(2024, 1, 2))
    return found


def account(cloud):
    return Nextcloud(BASE, "nina", "nina", lambda: "secret", cloud.web)


@pytest.fixture
def open_library(cloud, tmp_path):
    mirror = Mirror(tmp_path / "en-ligne", lambda: [account(cloud)])

    def make():
        library = Library(engine=open_universe(tmp_path / "data", tmp_path / "cache"))
        library.reach = mirror.access
        library.place = mirror.path_of(account(cloud), "Photos")
        return library
    return make


def test_a_folder_there_shows_what_the_server_says_and_no_photo_is_brought(cloud, open_library):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    assert sorted(e.name for e in library.elements()) == ["IMG 0.jpg", "IMG 1.jpg", "IMG 2.jpg", "neige.jpg"]
    e = next(e for e in library.elements() if e.name == "IMG 1.jpg")
    assert (e.taken_at, e.width, e.height, e.camera) == (datetime(2024, 7, 11, 10), 400, 300, "NIKON")
    assert not library.pending_dates() and library.is_far(e) and not library.is_unplugged(e)
    assert not e.path.exists() and all(method == "PROPFIND" for method, _ in cloud.asked)
    assert library.accesses[library.place].address == "cloud.exemple.org / Photos"


def test_only_the_folders_changed_are_listed_again(cloud, open_library):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    cloud.asked.clear()
    assert library.refresh(library.place).added == 0
    assert len(cloud.asked) == 1  # The folder itself: nothing under it changed.
    cloud.put("Photos/Hiver/luge.jpg", datetime(2024, 1, 3))
    cloud.asked.clear()
    assert library.refresh(library.place).added == 1
    assert [p.rsplit("/", 1)[-1] for _, p in cloud.asked] == ["Photos", "Hiver"]


def test_the_thumbnail_is_the_servers_and_kept(cloud, open_library, tmp_path):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    path = library.elements()[0].path
    cache = ThumbnailCache(tmp_path / "th")
    kept = cache.get(path, stamp=library.stamp(path))
    with Image.open(kept) as image:
        assert image.size == (256, 192)
    cloud.mode = "silent"
    assert cache.get(path, stamp=library.stamp(path)) == kept and not path.exists()


@pytest.mark.parametrize("ranges", [True, False])
def test_a_photo_brought_is_the_file_there_and_read_as_any(cloud, open_library, monkeypatch, ranges):
    monkeypatch.setattr("photospaces.core.cloudfiles.PIECE", 1000)
    cloud.ranges = ranges
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    e = next(e for e in library.elements() if e.name == "IMG 0.jpg")
    library.accesses[e.root].bring(e.path)
    assert e.path.read_bytes() == cloud.tree["Photos/Été/IMG 0.jpg"][0]
    assert library.is_readable(e) and library.stamp(e.path) is None and e.path.stat().st_mtime == e.mtime
    assert library.refresh(library.place).changed == 0
    cloud.put("Photos/Été/IMG 0.jpg", datetime(2025, 1, 1), mtime=1_730_000_000)  # Another there now.
    assert library.refresh(library.place).changed == 1
    assert library.is_far(library.get(e.path)) and not e.path.exists()


def test_a_photo_changed_on_the_way_is_not_kept(cloud, open_library):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    e = library.elements()[0]
    name = "/".join(e.path.parts[-3:])
    cloud.tree[name] = (cloud.tree[name][0][:-50], *cloud.tree[name][1:])
    with pytest.raises(CloudError, match="a changé"):
        library.accesses[e.root].bring(e.path)
    assert [f.name for f in e.path.parent.iterdir()] == []


@pytest.mark.parametrize("mode", ["silent", "refused"])
def test_a_server_away_loses_nothing_and_what_was_brought_is_still_read(cloud, open_library, mode):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    one, other = library.elements()[:2]
    access = library.accesses[library.place]
    access.bring(one.path)
    cloud.mode = mode
    assert library.refresh(library.place).unplugged and len(library.elements()) == 4
    assert library.unplugged == {library.place} and not library.is_unplugged(one) and library.is_unplugged(other)
    asked = len(cloud.asked)
    assert library.look_for_disks() == ([], []) and access.picture(other.path, 256) is None
    assert len(cloud.asked) == asked  # Left alone a while.

    again = open_library()  # The next launch, still away: all is there.
    again.add_folder(again.place)
    assert len(again.elements()) == 4
    cloud.mode = ""
    access.again()  # Linked again.
    assert library.look_for_disks()[0] == [library.place]
    assert not library.refresh(library.place).unplugged and not library.unplugged


def test_a_server_lost_on_the_way_makes_nothing_look_gone(cloud, open_library):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    cloud.tree.pop("Photos/Hiver/neige.jpg")
    cloud.put("Photos/Été/IMG 9.jpg", datetime(2024, 7, 20))
    whole = cloud.web

    def cut(method, url, *rest):
        if urllib.parse.unquote(url).endswith("Été"):
            cloud.mode = "silent"
        return whole(method, url, *rest)
    cloud.web = cut
    assert library.refresh(library.place).unplugged and len(library.elements()) == 4


def test_a_photo_moved_there_keeps_what_was_said_of_it(cloud, open_library):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    e = next(e for e in library.elements() if e.name == "neige.jpg")
    library.set_stars([e.path], 3)
    cloud.tree["Photos/Été/neige.jpg"] = cloud.tree.pop("Photos/Hiver/neige.jpg")
    assert library.refresh(library.place).moved == 1
    now = next(e for e in library.elements() if e.name == "neige.jpg")
    assert now.path.parent.name == "Été" and now.id == e.id and library.stars(now.path) == 3


def test_nothing_goes_to_the_trash_nor_beside_the_photos(cloud, open_library):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    e = library.elements()[0]
    result = library.trash([e.path])
    assert not result.entries and "n'y change rien" in result.failed[0][1]
    assert library.get(e.path) is not None and library.writing(e) == "off"


def test_an_old_server_reads_no_header_the_photo_brought_does(cloud, open_library):
    cloud.reads = False
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    e = library.elements()[0]
    assert e.taken_at is None and not library.pending_dates()
    library.accesses[e.root].bring(e.path)
    assert library.pending_dates() == [e.path]


def test_a_name_from_the_server_never_leaves_the_mirror(cloud):
    rows = [cloud.row(p, "<d:resourcetype/><d:getcontentlength>1</d:getcontentlength>")
            for p in ("Photos/..", "Photos/.caché", "Photos/a\\b", "Photos/bon.jpg")]
    cloud.listing = lambda inside: Answer(207, ('<d:multistatus xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns" '
                                                'xmlns:nc="http://nextcloud.org/ns">' + "".join(rows)
                                                + "</d:multistatus>").encode())
    assert list(listed(account(cloud), "Photos").files) == ["bon.jpg"]


def test_the_mirror_keeps_the_last_brought_within_its_size(tmp_path):
    folder = tmp_path / "en-ligne" / "k" / "h"
    folder.mkdir(parents=True)
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        (folder / name).write_bytes(b"x" * 100)
        QTest.qWait(20)
    (folder / "z.partiel").write_bytes(b"x")
    (folder / ".photospaces-listing.json").write_text("{}")
    Mirror(tmp_path / "en-ligne", list).tidy(250)
    assert sorted(f.name for f in folder.iterdir()) == [".photospaces-listing.json", "b.jpg", "c.jpg"]


def test_a_look_that_failed_long_ago_is_still_a_failure(cloud, open_library, monkeypatch):
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    cloud.mode = "silent"
    files = list(library.accesses[library.place].files())
    monkeypatch.setattr("photospaces.core.cloudfiles.RETRY_S", -1)  # The window was busy meanwhile.
    assert files == [] and library.refresh(library.place, files=files).unplugged and len(library.elements()) == 4


def wait(done, ms=5000):
    for _ in range(ms // 20):
        if done():
            return True
        QTest.qWait(20)
    return done()


def answer_last(page, text):
    page.questions.answer(page.asked[-1][0], True, text)


E0, E1, E2, SNOW = (*(f"Photos/Été/IMG {i}.jpg" for i in range(3)), "Photos/Hiver/neige.jpg")


def say(cloud):
    cloud.stars = {E0, E1}
    cloud.comments = {E0: [("Zoé", "Quel ciel !"), ("nina", "La plage du matin")]}
    cloud.albums = {"Mer": [E2, E0], "Ailleurs": []}
    cloud.tags = {"Vacances": {E0, E1}, "Chien": {SNOW}}


def by_name(library, path):
    return next(e for e in library.elements() if e.name == Path(path).name)


def test_what_was_said_there_is_taken_up_in_one_step_never_over_what_is_said_here(cloud, open_library):
    say(cloud)
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    one, two = by_name(library, E0), by_name(library, E1)
    library.set_stars([two.path], 1)
    marks = library.accesses[library.place].marks()
    news = News(library, marks)
    assert (news.favorites, list(news.tags), list(news.albums)) == ([one.id], ["Vacances", "Chien"], ["Mer"])
    before = library.engine.last_operation()
    change = news.take("cloud.exemple.org")
    assert library.engine.last_operation() == before + 1
    assert library.stars(one.path) == 3 and library.stars(two.path) == 1
    assert library.engine.get(one.id).attributes["comment"] == "La plage du matin\n\nZoé : Quel ciel !"
    album, = library.collections.albums()
    assert album.name == "Mer" and album.members == (one.id, by_name(library, E2).id)
    assert not News(library, marks).clear  # Said here now: nothing more.
    library.undo_operation(change.operation, "Annuler")
    assert not library.stars(one.path) and not library.collections.albums()
    assert not library.engine.get(one.id).attributes.get("comment")


def test_an_album_of_that_name_here_gets_the_photos_it_lacks(cloud, open_library):
    say(cloud)
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    snow, one, two = (by_name(library, p).id for p in (SNOW, E0, E2))
    library.collections.create_album("mer", [snow, one])
    News(library, library.accesses[library.place].marks()).take("là")
    album, = library.collections.albums()
    assert album.members == (snow, one, two)


@pytest.mark.parametrize("kind, there", [
    (0, lambda lib: lib.collections.albums()[0].members),
    (1, lambda lib: lib.events.said()), (2, lambda lib: lib.people.tagged_below(lib.people.find("Vacances").id)),
    (3, lambda lib: lib.places.located()), (4, lambda lib: lib.things.tagged_below(lib.things.find("Vacances").id))])
def test_a_tag_becomes_what_she_says_and_is_not_asked_again(cloud, open_library, kind, there):
    say(cloud)
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    marks = library.accesses[library.place].marks()
    objects = News(library, marks).tags["Vacances"]
    verb, them, args = BECOMES[kind].gesture(library, "Vacances", objects)
    assert verb(library, them, *args).operation is not None
    assert set(there(library)) == {by_name(library, E0).id, by_name(library, E1).id}
    assert list(News(library, marks).tags) == ["Chien"]
    assert becomes(library, "Vacances")[0] is BECOMES[kind]


def test_the_town_told_is_proposed_the_persons_place_there_first(cloud, open_library):
    cloud.towns = dict.fromkeys((E0, E1, SNOW), "Cancale")
    cloud.put("Photos/Été/IMG 5.jpg", datetime(2024, 7, 10, 10, 20))
    cloud.towns["Photos/Été/IMG 5.jpg"] = "Cancale"
    cloud.put("Photos/Été/IMG 6.jpg", datetime(2024, 7, 10, 10, 30))
    cloud.towns["Photos/Été/IMG 6.jpg"] = "Saint-Malo"  # The same outing, somewhere else.
    library = open_library()
    library.open_folder(library.place, read_dates=False)
    places = library.places

    def proposed():
        return {p.element.name: p.name for p in places.proposals(library).values()}
    assert set(proposed().values()) == {"Cancale", "Saint-Malo"} and len(proposed()) == 5
    LOCATABLE.locate_new(library, [by_name(library, E0).id], "Chez Mamie")
    assert proposed() == {"IMG 5.jpg": "Chez Mamie", "IMG 6.jpg": "Saint-Malo", "IMG 1.jpg": "Cancale",
                          "neige.jpg": "Cancale"}
    LOCATABLE.confirm(library, [by_name(library, E1).id])
    assert places.title(places.located()[by_name(library, E1).id]) == "Cancale"
    link, = library.engine.links_from(("tagged",), [by_name(library, E1).id])
    assert link.attributes["by"] == "nextcloud:1"
    LOCATABLE.deny(library, [by_name(library, SNOW).id, by_name(library, "IMG 6.jpg").id])
    assert proposed() == {"IMG 5.jpg": "Chez Mamie"}


# -- on the page ----------------------------------------------------------------------------

@pytest.fixture
def page(app, cloud, tmp_path):  # noqa: F811
    from photospaces.quick.page import MainPage
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.setValue("accounts/nextcloud", json.dumps([[BASE, "nina", "nina"]]))
    page = MainPage(Library(), settings=settings, outputs=tmp_path / "Sorties", sent=tmp_path / "clip",
                    online_files=tmp_path / "en-ligne")
    page.accounts.web = cloud.web
    page.accounts.vault.get = lambda key: "secret"
    page.asked = []
    page.questions.ask.connect(lambda *args: page.asked.append(args))
    yield page
    page.stop()


def opened(page):
    page.folders.ask()
    answer_last(page, "1")  # « Sur cloud.exemple.org ».
    assert wait(lambda: len(page.asked) == 2)
    assert "Regarder dans « Photos »" in page.asked[-1][-1]
    answer_last(page, "1")
    assert wait(lambda: len(page.asked) == 3)
    assert "Hiver" in page.asked[-1][-1]
    answer_last(page, "0")
    assert wait(lambda: len(page.grid.elements) == 4 and not page.controller.busy())


def test_a_folder_of_the_account_is_opened_from_the_page_and_again_next_time(page):
    opened(page)
    line = page.column.entries[f"folder:{page.library.roots[0]}"]
    assert line.label == "Photos" and line.tooltip == "cloud.exemple.org / Photos"
    assert page.settings.value("folders") in ([str(page.library.roots[0])], str(page.library.roots[0]))
    texts = [m["text"] for m in page.column.lineMenu(line.key)]
    assert "Relire le dossier" in texts and not any("Retouches" in t for t in texts)


def test_a_photo_seen_large_comes_whole_its_thumbnail_meanwhile(page):
    opened(page)
    path = page.grid.elements[0].path
    page.open_large(path)
    before = page.viewer.frames[0]["image"]
    assert before.endswith("-t")
    assert wait(path.exists)
    assert wait(lambda: not page.viewer.frames[0]["image"].endswith("-t"))


def test_photos_are_brought_before_they_are_sent_or_nothing_is(page, cloud, tmp_path):
    opened(page)
    page.grid.mark(index(page, "IMG 0.jpg"))
    page.grid.mark(index(page, "neige.jpg"))
    cloud.mode = "silent"
    page.sendWindow.open("folder", list(page.selection), "Été")
    from photospaces.core.border import PHOTO_ONLY
    page.sending.send("clipboard", list(page.selection), PHOTO_ONLY)
    assert wait(lambda: "rien n'est fait" in page.asked[-1][3])
    cloud.mode = ""
    for access in page.library.accesses.values():
        access.again()
    assert wait(lambda: not page.controller.busy())
    page.sending.send("clipboard", list(page.selection), PHOTO_ONLY)
    assert wait(lambda: len(list((tmp_path / "clip").rglob("*.jpg"))) == 2, 8000)


def test_the_trash_is_greyed_with_its_reason(page):
    opened(page)
    page.grid.mark(0)
    from photospaces.presentation.actions import find
    assert "cloud.exemple.org" in page.actions.suggester().blocked(find("trash"))
    page.grid.trash_one.emit(page.grid.elements[0].path)
    assert len(page.library.elements()) == 4


def test_an_account_forgotten_leaves_its_photos_seen(page):
    opened(page)
    page.accounts._keep([])
    page.controller.look_for_disks()
    assert len(page.library.elements()) == 4 and page.library.unplugged
    page.column.rebuild()
    assert page.column.entries[f"folder:{page.library.roots[0]}"].note == "hors ligne"


def test_what_was_said_there_is_offered_once_at_the_opening(page, cloud):
    say(cloud)
    opened(page)
    assert wait(lambda: len(page.asked) == 4)
    assert "2 favoris, 1 commentaire, 1 album et 2 étiquettes. Reprendre tout cela ?" in page.asked[-1][3]
    answer_last(page, "")
    assert len(page.library.collections.albums()) == 1 and page.controller.undo_stack.undoText().endswith("cloud.exemple.org")
    assert "« Vacances »" in page.asked[-1][2] and "2 photos" in page.asked[-1][3]
    assert page.asked[-1][-1].split("\n")[0] == "Un événement"  # « Vacances » is a kind of event.
    answer_last(page, "0")
    assert [e.name for e in page.library.events.events()] == ["Vacances"]
    assert "« Chien »" in page.asked[-1][2] and page.asked[-1][-1].startswith("Ce qu'on y voit")
    answer_last(page, "5")  # « Rien ».
    asked = len(page.asked)
    root = page.library.roots[0]
    page.controller.rescan(root)
    assert wait(lambda: not page.controller.busy())
    QTest.qWait(200)
    assert len(page.asked) == asked
    entry = next(m for m in page.column.lineMenu(f"folder:{root}") if "Reprendre" in m["text"])
    page.menus.run(entry["id"])
    assert wait(lambda: len(page.asked) == asked + 1) and "1 étiquette." in page.asked[-1][3]


def test_a_server_silent_about_it_is_asked_another_time(page, cloud):
    say(cloud)
    whole = cloud.album
    cloud.album = lambda name: (_ for _ in ()).throw(CloudError("fermé"))
    opened(page)
    QTest.qWait(200)
    assert len(page.asked) == 3
    cloud.album = whole
    page.controller.rescan(page.library.roots[0])
    assert wait(lambda: len(page.asked) == 4)
