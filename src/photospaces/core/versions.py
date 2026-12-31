"""« Enregistrer comme version » (decided 2026-12-20, as LightZone does with
its « _lzn »): the photo as edited, a JPEG beside its original (or in the
outputs folder, where writing beside the photos is not allowed yet), named
``IMG_1234_ps.jpg`` (``_ps2``… : never over a file). The original is never
touched.

The version is a still picture: its recipe goes on living on the original.
It carries, in its own XMP, the recipe it was made with and the original's
name (``xmpMM:DerivedFrom``, the standard field; LightZone keeps
``relativePath``), so it is known as a version wherever it goes, and opened
again from the original. Its EXIF is the original's (the date first: it
sorts beside it), upright (the pixels are turned already).

Without Qt: ``save_version`` is called from a worker thread, the recipe read
before on the main one.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from .edits import Recipe, render
from .sidecar import NS, PREFIX, parse

SUFFIX = "_ps"
QUALITY = 92
ORIENTATION = 0x0112
XMP_MM = "http://ns.adobe.com/xap/1.0/mm/"


def version_path(original: Path, folder: Path | None = None, suffix: str = SUFFIX) -> Path:
    """The first free name: ``IMG_1234_ps.jpg``, then ``IMG_1234_ps2.jpg``…"""
    original = Path(original)
    folder = Path(folder) if folder is not None else original.parent
    extension = original.suffix if original.suffix.lower() in (".jpg", ".jpeg") else ".jpg"
    n = 1
    while True:
        candidate = folder / f"{original.stem}{suffix}{'' if n == 1 else n}{extension}"
        if not candidate.exists():
            return candidate
        n += 1


def _xmp(original: Path, recipe: Recipe) -> bytes:
    """The version's own XMP: where it comes from, and how it was made."""
    from xml.sax.saxutils import escape, quoteattr
    import json
    text = escape(json.dumps(recipe.to_list(), ensure_ascii=False, separators=(",", ":")))
    packet = (
        '<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="PhotoSpaces">\n'
        ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
        '  <rdf:Description rdf:about=""\n'
        f'    xmlns:xmpMM="{XMP_MM}"\n'
        '    xmlns:xmp="http://ns.adobe.com/xap/1.0/"\n'
        f'   xmpMM:DerivedFrom={quoteattr(original.name)}\n'
        '   xmp:CreatorTool="PhotoSpaces"/>\n'
        '  <rdf:Description rdf:about=""\n'
        f'    xmlns:{PREFIX}="{NS}"\n'
        f'   {PREFIX}:format="1">\n'
        f'   <{PREFIX}:recipe>{text}</{PREFIX}:recipe>\n'
        f'   <{PREFIX}:original>{escape(json.dumps(original.name, ensure_ascii=False))}</{PREFIX}:original>\n'
        '  </rdf:Description>\n'
        ' </rdf:RDF>\n'
        '</x:xmpmeta>\n'
        '<?xpacket end="w"?>')
    data = packet.encode("utf-8")
    parse(data)  # Well formed, or nothing written.
    return data


def save_version(original: Path, recipe: Recipe, folder: Path | None = None) -> Path:
    """Write the photo as edited, full size, at the first free name; returns
    it. Never over a file (created exclusively); the original only read."""
    from .imaging import opened

    original = Path(original)
    with opened(original) as image:
        size = max(image.size)
        exif = image.getexif()
        icc = image.info.get("icc_profile")
    rendered = render(original, size, recipe)
    if rendered is None:
        raise OSError(f"{original.name} ne se lit pas")
    picture, _ = rendered
    exif[ORIENTATION] = 1  # Upright already.
    target = version_path(original, folder)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.photospaces-tmp")
    options = {"quality": QUALITY, "exif": exif.tobytes(), "xmp": _xmp(original, recipe)}
    if icc:
        options["icc_profile"] = icc
    picture.save(temporary, "JPEG", **options)
    try:
        while True:
            try:
                os.link(temporary, target)  # Fails if a file is there: never over it.
                break
            except FileExistsError:
                target = version_path(original, folder)
            except OSError:  # No hard links here (some disks): checked just before.
                if target.exists():
                    target = version_path(original, folder)
                    continue
                os.replace(temporary, target)
                return target
    finally:
        temporary.unlink(missing_ok=True)
    return target


def derived_from(path: Path) -> str | None:
    """The original's name a version says it comes from (ours, or another
    program's in the standard field), None if it says nothing."""
    from PIL import Image
    try:
        with Image.open(path) as image:
            xmp = image.info.get("xmp")
    except Exception:
        return None
    if not xmp:
        return None
    from xml.etree import ElementTree
    try:
        root = ElementTree.fromstring(xmp if isinstance(xmp, bytes) else xmp.encode("utf-8"))
    except ElementTree.ParseError:
        return None
    for element in root.iter():
        found = element.attrib.get(f"{{{XMP_MM}}}DerivedFrom")
        if found:
            return found
        if element.tag == f"{{{XMP_MM}}}DerivedFrom" and element.text:
            return element.text.strip()
    return None


__all__ = ["SUFFIX", "derived_from", "save_version", "version_path"]
