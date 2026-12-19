"""The application never writes in the user's files, except to move them to
the internal trash. Thumbnails go to the cache folder only."""

from photospaces.core.attributes import by_day
from photospaces.core import (
    AllSource, CheckedSource, FolderSource, Library, Query, RecentSource,
    ThumbnailCache, TrashSource, View, parse_term,
)
from photospaces.core.scan import TRASH_DIR_NAME

from conftest import snapshot_tree


def browse_everything(lib, photos, cache):
    lib.open_folder(photos)
    root = photos.resolve()
    for source in (AllSource(), CheckedSource(), RecentSource(), TrashSource(),
                   FolderSource(root / "Noël")):
        view = View(source, Query().add(parse_term("2024")))
        by_day().groups(view.elements(lib))
        for element in View(source).elements(lib):
            cache.get(element.path)
    lib.selection.check_all(e.path for e in lib.elements())
    lib.selection.invert(e.path for e in lib.elements())


def test_browsing_writes_nothing(photos, tmp_path):
    before = snapshot_tree(photos)
    browse_everything(Library(), photos, ThumbnailCache(tmp_path / "cache"))
    assert snapshot_tree(photos) == before


def test_read_only_folder_can_be_browsed(photos, tmp_path, read_only):
    read_only(photos)
    before = snapshot_tree(photos)
    cache = ThumbnailCache(tmp_path / "cache")
    browse_everything(Library(), photos, cache)
    assert snapshot_tree(photos) == before
    assert any(cache.folder.rglob("*.jpg"))


def test_trash_writes_only_in_the_trash_folder(photos):
    before = snapshot_tree(photos)
    lib = Library()
    lib.open_folder(photos)
    target = photos.resolve() / "Noël" / "Sapin.jpg"
    lib.trash([target])
    after = snapshot_tree(photos)
    changed = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
    outside_trash = {k for k in changed if not k.startswith(TRASH_DIR_NAME)}
    assert outside_trash == {"Noël/Sapin.jpg"}  # Only the moved file is gone.
