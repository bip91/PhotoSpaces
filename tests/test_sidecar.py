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
