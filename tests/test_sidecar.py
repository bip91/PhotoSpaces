"""Our part of a photo's XMP sidecar (core/sidecar.py): the round trip. Every
other program's byte kept, the photo never opened, nothing written when in doubt."""

from pathlib import Path

import pytest

from conftest import make_photo
from photospaces.core import sidecar
from photospaces.core.sidecar import SidecarError

DARKTABLE = b"""<?xml version="1.0" encoding="UTF-8"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="XMP Core 4.4.0-Exiv2">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:xmp="http://ns.adobe.com/xap/1.0/"
    xmlns:darktable="http://darktable.sf.net/"
    xmlns:dc="http://purl.org/dc/elements/1.1/"
   xmp:Rating="2"
   darktable:xmp_version="5"
   darktable:history_end="0">
   <darktable:history>
    <rdf:Seq/>
   </darktable:history>
   <dc:subject>
    <rdf:Bag>
     <rdf:li>darktable</rdf:li>
     <rdf:li>\xc3\xa9t\xc3\xa9</rdf:li>
    </rdf:Bag>
   </dc:subject>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
"""

DIGIKAM = (b'<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
           b'<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="XMP Core 4.4.0-Exiv2">\n'
           b' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
           b'  <rdf:Description rdf:about="" xmlns:digiKam="http://www.digikam.org/ns/1.0/"'
           b' digiKam:ColorLabel="3"/>\n'
           b' </rdf:RDF>\n'
           b'</x:xmpmeta>\n'
           + b" " * 200 + b'\n<?xpacket end="w"?>')

ONE_LINE = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            b'<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:Rating="4"/>'
            b'</rdf:RDF></x:xmpmeta>')

OTHER_PREFIX = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/">\r\n'
                b' <r:RDF xmlns:r="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\r\n'
                b'  <r:Description r:about="" xmlns:tiff="http://ns.adobe.com/tiff/1.0/" tiff:Make="NIKON"/>\r\n'
                b' </r:RDF>\r\n'
                b'</x:xmpmeta>\r\n')

RECIPE = [{"op": "orient", "turns": 1, "mirror": False}, {"op": "adjust", "light": 12}]


@pytest.mark.parametrize("old", [DARKTABLE, DIGIKAM, ONE_LINE, OTHER_PREFIX],
                         ids=["darktable", "digikam", "one-line", "other-prefix-crlf"])
def test_our_part_comes_and_goes_every_other_byte_kept(old):
    new = sidecar.merged(old, {"recipe": RECIPE})
    assert sidecar.parse(new) == {"recipe": RECIPE}
    assert sidecar.strip(new) == old
    again = sidecar.merged(new, {"recipe": RECIPE[:1], "version": 2})  # Replaced, not added.
    assert sidecar.parse(again) == {"recipe": RECIPE[:1], "version": 2}
    assert sidecar.strip(again) == old
    assert sidecar.merged(again, {}) == old  # Taken out: the file as it was, to the byte.


def test_a_sidecar_of_our_own_is_made_and_removed_beside_the_photo(tmp_path):
    photo = make_photo(tmp_path / "IMG_1234.JPG")
    before = photo.read_bytes()
    path = sidecar.write(photo, {"recipe": RECIPE})
    assert path == tmp_path / "IMG_1234.JPG.xmp" and sidecar.read(photo) == {"recipe": RECIPE}
    assert path.read_bytes().startswith(b"<?xpacket")
    sidecar.write(photo, {})
    assert not path.exists() and sidecar.read(photo) == {}
    assert photo.read_bytes() == before  # The photo never touched.
    assert sorted(p.name for p in tmp_path.iterdir()) == ["IMG_1234.JPG"]  # Nothing left behind.


def test_another_programs_sidecar_is_kept_as_it_was(tmp_path):
    photo = make_photo(tmp_path / "DSC_3427.JPG")
    path = sidecar.sidecar_path(photo)
    path.write_bytes(DARKTABLE)
    sidecar.write(photo, {"recipe": RECIPE})
    assert sidecar.read(photo) == {"recipe": RECIPE}
    sidecar.write(photo, {})
    assert path.read_bytes() == DARKTABLE  # Still there, to the byte.
    assert sorted(p.name for p in tmp_path.iterdir()) == ["DSC_3427.JPG", "DSC_3427.JPG.xmp"]


@pytest.mark.parametrize("bad", [b"not xml at all", b"<x:xmpmeta xmlns:x='adobe:ns:meta/'/>",
                                 DARKTABLE.replace(b"</dc:subject>", b"")],
                         ids=["garbage", "no-rdf", "broken"])
def test_a_sidecar_we_cannot_change_safely_is_left_alone(tmp_path, bad):
    photo = make_photo(tmp_path / "IMG_1.JPG")
    path = sidecar.sidecar_path(photo)
    path.write_bytes(bad)
    with pytest.raises(SidecarError):
        sidecar.write(photo, {"recipe": RECIPE})
    assert path.read_bytes() == bad
    assert sorted(p.name for p in tmp_path.iterdir()) == ["IMG_1.JPG", "IMG_1.JPG.xmp"]


def test_values_are_escaped_and_read_back():
    values = {"caption": "Café <d'été> & \"ciel\"", "recipe": []}
    new = sidecar.merged(None, values)
    assert sidecar.parse(new) == values
    assert b"<d'" not in new


def test_nothing_changes_nothing_is_written(tmp_path):
    photo = make_photo(tmp_path / "IMG_2.JPG")
    path = sidecar.write(photo, {"recipe": RECIPE})
    text, stamp = path.read_bytes(), path.stat().st_mtime_ns
    sidecar.write(photo, {"recipe": RECIPE})  # The same again: the file not rewritten.
    assert path.read_bytes() == text and path.stat().st_mtime_ns == stamp


# What exiv2 (darktable with it) makes of our block when it writes the file:
# our values merged into its own description, as attributes.
MERGED = DARKTABLE.replace(
    b'''    xmlns:dc="http://purl.org/dc/elements/1.1/"
   xmp:Rating="2"''',
    b'''    xmlns:dc="http://purl.org/dc/elements/1.1/"
    xmlns:photospaces="urn:x-photospaces:xmp:1.0/"
   photospaces:format="1"
   photospaces:recipe="[{&quot;op&quot;:&quot;orient&quot;,&quot;turns&quot;:1,&quot;mirror&quot;:false}]"
   xmp:Rating="2"''')
# Or as elements, under a prefix of its own.
MERGED_ELEMENTS = DARKTABLE.replace(
    b'''   <darktable:history>''',
    b'''   <ns1:recipe xmlns:ns1="urn:x-photospaces:xmp:1.0/">[{"op":"orient","turns":1,"mirror":false}]</ns1:recipe>
   <darktable:history>''')


@pytest.mark.parametrize("old", [MERGED, MERGED_ELEMENTS], ids=["attributes", "elements"])
def test_our_values_merged_by_another_program_are_read_and_gathered_back(old):
    assert sidecar.parse(old) == {"recipe": RECIPE[:1]}
    new = sidecar.merged(old, {"recipe": RECIPE})
    assert sidecar.parse(new) == {"recipe": RECIPE}  # Once, in our block: the merged values gone.
    assert new.count(b"urn:x-photospaces") == 1
    assert sidecar.merged(new, {}) == DARKTABLE  # Its own part exactly as before ours came.
    assert sidecar.merged(old, {}) == DARKTABLE


def test_its_description_is_never_taken_for_ours():
    """Its description declares our namespace: still its own, every property kept."""
    new = sidecar.merged(MERGED, {"recipe": RECIPE})
    for kept in (b'xmp:Rating="2"', b"darktable:xmp_version", b"<darktable:history>", "été".encode()):
        assert kept in new


# -- step 2: beside the photos, a projection of the universe -------------------------------

def test_a_sidecar_beside_its_photo_is_not_an_element(tmp_path):
    from photospaces.core.scan import iter_files
    for name in ("IMG_1.JPG", "IMG_1.JPG.xmp", "IMG_1.JPG.arp", "IMG_1_OK.JPG", "IMG_1_OK.JPG.out.arp",
                 "IMG_2.CR2", "IMG_2.xmp", "IMG_3.jpg.out.pp3", "IMG_3.jpg", "seul.xmp", "seul.arp",
                 "pano.pto", "notes.txt"):
        (tmp_path / name).write_bytes(b"x")
    assert sorted(p.name for p, _ in iter_files(tmp_path)) == [
        "IMG_1.JPG", "IMG_1_OK.JPG", "IMG_2.CR2", "IMG_3.jpg", "notes.txt", "pano.pto", "seul.arp", "seul.xmp"]


def test_the_recipes_are_written_beside_the_photos_undoing_too(photos):
    """Each recipe in its photo's sidecar, after the journal: an undo writes
    again; nothing but sidecars written, the photos never touched; where it
    stopped is kept, a new start goes on from there."""
    from conftest import snapshot_tree
    from photospaces.core.edits import Orient, Recipe
    from photospaces.core.library import Library
    lib = Library()
    lib.open_folder(photos)
    lib.set_writing(photos.resolve(), "now")
    before = snapshot_tree(photos)
    sapin = photos.resolve() / "Noël" / "Sapin.jpg"
    writer = sidecar.SidecarWriter(lib)
    assert writer.flush() == 0
    op = lib.edits.put({sapin: Recipe((Orient(1, False),))})
    assert writer.flush() == 1
    assert sidecar.read(sapin) == {"recipe": [{"op": "orient", "turns": 1, "mirror": False}]}
    lib.set_stars([sapin], 2)  # Another change of the photo: nothing to write.
    assert writer.flush() == 0
    lib.engine.undo(op, lib.author)
    assert writer.flush() == 1
    assert not sidecar.sidecar_path(sapin).exists()  # Ours alone: gone with the recipe.
    lib.edits.put({sapin: Recipe((Orient(2, False),))})
    again = sidecar.SidecarWriter(lib)  # A new start: what was not written yet.
    assert again.flush() == 1 and sidecar.read(sapin)["recipe"][0]["turns"] == 2
    after = snapshot_tree(photos)
    assert {k: v for k, v in after.items() if not k.endswith(".xmp")} == before


def test_a_sidecar_it_cannot_change_is_left_and_said(photos):
    from photospaces.core.edits import Orient, Recipe
    from photospaces.core.library import Library
    lib = Library()
    lib.open_folder(photos)
    lib.set_writing(photos.resolve(), "now")
    sapin = photos.resolve() / "Noël" / "Sapin.jpg"
    sidecar.sidecar_path(sapin).write_bytes(b"not xml")
    writer = sidecar.SidecarWriter(lib)
    lib.edits.put({sapin: Recipe((Orient(1, False),))})
    assert writer.flush() == 0 and sapin in writer.failed
    assert sidecar.sidecar_path(sapin).read_bytes() == b"not xml"
    assert lib.edits.get(sapin)  # The recipe stays in the universe.


def test_only_inside_the_folder_allowed_each_scope_on_its_own(photos):
    """« --xmp DOSSIER »: written inside it alone; another scope later (every
    folder) takes up every recipe, those written already as the others."""
    from photospaces.core.edits import Orient, Recipe
    from photospaces.core.library import Library
    from photospaces.core.paths import within
    lib = Library()
    lib.open_folder(photos)
    root = photos.resolve()
    lib.set_writing(root, "now")
    sapin, bretagne = root / "Noël" / "Sapin.jpg", root / "2024 Bretagne" / "IMG_0001.jpg"
    trial = sidecar.SidecarWriter(lib, within(root / "Noël"), scope="folder:Noël")
    lib.edits.put({sapin: Recipe((Orient(1, False),)), bretagne: Recipe((Orient(2, False),))})
    assert trial.flush() == 1
    assert sidecar.read(sapin) and not sidecar.sidecar_path(bretagne).exists()
    everywhere = sidecar.SidecarWriter(lib)
    assert everywhere.flush() == 1 and sidecar.read(bretagne)["recipe"][0]["turns"] == 2


# -- step 3: the policy of each disk, and reading our part back --------------------------------

def _lib(photos):
    from photospaces.core.library import Library
    lib = Library()
    lib.open_folder(photos)
    return lib, photos.resolve()


def test_nothing_is_written_on_a_disk_that_never_writes(photos):
    from photospaces.core.edits import Orient, Recipe
    lib, root = _lib(photos)
    sapin = root / "Noël" / "Sapin.jpg"
    writer = sidecar.SidecarWriter(lib)
    lib.edits.put({sapin: Recipe((Orient(1, False),))})
    assert lib.writing_of_root(root) == "off"
    assert writer.flush(("now", "batch", "manual")) == 0 and not sidecar.sidecar_path(sapin).exists()
    lib.set_writing(root, "now")  # Set on later: every recipe of its disk is taken.
    writer.take_volume(lib.volume_of(root))
    assert writer.flush() == 1 and sidecar.read(sapin)


def test_what_waits_for_the_person_waits_across_starts(photos):
    from photospaces.core.edits import Orient, Recipe
    lib, root = _lib(photos)
    sapin = root / "Noël" / "Sapin.jpg"
    lib.set_writing(root, "manual")
    writer = sidecar.SidecarWriter(lib)
    lib.edits.put({sapin: Recipe((Orient(1, False),))})
    assert writer.flush() == 0 and writer.flush(("now", "batch")) == 0
    assert [e.path for e in writer.waiting()] == [sapin]
    again = sidecar.SidecarWriter(lib)  # A new start: still waiting.
    assert [e.path for e in again.waiting()] == [sapin]
    assert again.flush(("now", "batch", "manual")) == 1 and again.waiting() == []
    lib.set_writing(root, "batch")
    lib.edits.put({sapin: Recipe((Orient(2, False),))})
    assert again.flush() == 0 and again.flush(("now", "batch")) == 1


def test_a_recipe_beside_a_photo_is_taken_up_or_said(photos):
    """Read back: a recipe the universe never had is taken; one that differs,
    or one the person took away since, is not: said."""
    from photospaces.core import scan
    from photospaces.core.edits import Orient, Recipe
    lib, root = _lib(photos)
    sapin, other = root / "Noël" / "Sapin.jpg", root / "2024 Bretagne" / "IMG_0001.jpg"
    sidecar.write(sapin, {"recipe": [{"op": "orient", "turns": 1, "mirror": False}]})
    sidecar.write(other, {"recipe": [{"op": "orient", "turns": 3, "mirror": False}]})
    found: list = []
    files = list(scan.iter_files(root, found))
    assert sidecar.sidecar_path(sapin) in found and all(not p.name.endswith(".xmp") for p, _ in files)
    ours = sidecar.ours_beside(found)
    assert sorted(p for p, _ in ours) == sorted([sapin, other])
    lib.edits.put({other: Recipe((Orient(2, False),))})
    operation, differing = lib.take_up_sidecars(ours)
    assert operation is not None and lib.edits.get(sapin) == Recipe((Orient(1, False),))
    assert differing == [other] and lib.edits.get(other) == Recipe((Orient(2, False),))
    lib.edits.put({sapin: Recipe()})  # Back to the original: the XMP still says the old one.
    operation, differing = lib.take_up_sidecars(ours)
    assert operation is None and sorted(differing) == sorted([sapin, other])
    assert not lib.edits.get(sapin)
