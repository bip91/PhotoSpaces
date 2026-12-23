"""Volumes away: an opened folder whose disk is unplugged keeps its photos."""

import shutil

from photospaces.core.index import Index
from photospaces.core.library import Library
from photospaces.engine import known_files, open_universe


def _open(tmp_path, folder):
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    library = Library(index=Index(tmp_path / "index.sqlite"), engine=engine)
    root = library.add_folder(folder)
    return library, root


def test_an_unplugged_folder_keeps_its_photos_known_and_shown(tmp_path, photos):
    library, root = _open(tmp_path, photos)
    library.refresh(root, read_dates=True)
    while library.register_identities(root):
        pass
    count, ids = len(library), {e.path: e.id for e in library.elements()}
    volume = library._volumes[root]

    shutil.move(photos, tmp_path / "away")  # The disk unplugged.
    library, root = _open(tmp_path, photos)
    assert root in library.unplugged and len(library) == count
    result = library.refresh(root)
    assert result.unplugged and len(library) == count  # Nothing forgotten, nothing emptied.
    assert {e.path: e.id for e in library.elements()} == ids
    assert len(known_files(library.engine, volume)) == count
    assert all(library.is_unplugged(e) for e in library.elements())

    photos.mkdir()  # A mount point without its disk: an empty folder.
    assert library.refresh(root).unplugged and len(library) == count
    photos.rmdir()

    shutil.move(tmp_path / "away", photos)  # Plugged back.
    result = library.refresh(root)
    assert not result.unplugged and root not in library.unplugged
    assert {e.path: e.id for e in library.elements()} == ids
    assert not any(library.is_unplugged(e) for e in library.elements())


def test_a_new_empty_folder_is_simply_empty(tmp_path):
    folder = tmp_path / "Vide"
    folder.mkdir()
    library, root = _open(tmp_path, folder)
    assert root not in library.unplugged and not library.refresh(root).unplugged


def test_an_unplugged_photo_keeps_its_thumbnails_plain_and_edited(tmp_path, photos):
    from photospaces.core.edits import Orient, Recipe
    from photospaces.core.thumbnails import ThumbnailCache
    library, root = _open(tmp_path, photos)
    library.refresh(root, read_dates=True)
    cache = ThumbnailCache(tmp_path / "thumbs")
    path = photos / "Noël" / "Sapin.jpg"
    recipe = Recipe((Orient(1, False),))
    plain, edited = cache.get(path), cache.get(path, recipe)
    assert plain and edited and library.stamp(path) is None

    shutil.move(photos, tmp_path / "away")
    library.refresh(root)
    stamp = library.stamp(path)
    assert stamp is not None and (stamp.width, stamp.height) == (64, 48)
    assert cache.get(path) is None  # Without what the index knows: nothing to go by.
    assert cache.get(path, stamp=stamp) == plain
    assert cache.get(path, recipe, stamp) == edited
