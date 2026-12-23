"""Our part of a photo's XMP sidecar (step 1 of writing beside the photos,
decided 2026-12-20): read and written here, never the photo itself.

The sidecar is ``<photo>.xmp`` (``IMG_1234.JPG.xmp``, darktable's naming: an
``IMG_1234.xmp`` would be shared by a RAW and a JPEG of the same name). It
may belong to another program already (darktable, digiKam…): we only ever
add, replace or remove one ``rdf:Description`` of our own inside its
``rdf:RDF``, by text, so that every other byte stays as it was. A file
written whole by us is removed again when our part goes.

Each write checks itself before touching the disk (the round trip): the
new text, our part taken out, must be the old text byte for byte; it must
parse as XML; it must read back what was written. Otherwise nothing is
written (``SidecarError``). The write is atomic (a temporary file beside
it, then a rename).

Our values are JSON, one element each (``<photospaces:recipe>[…]</photospaces:recipe>``):
the universe stays the source of truth, the sidecar is its projection.
Without Qt.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

NS = "urn:x-photospaces:xmp:1.0/"
PREFIX = "photospaces"
FORMAT = "1"  # Our part's own version.
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"

# A sidecar written whole by us, around our part (``{block}``).
_ALONE = ('<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
          '<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="PhotoSpaces">\n'
          ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
          '{block}'
          ' </rdf:RDF>\n'
          '</x:xmpmeta>\n'
          '<?xpacket end="w"?>\n')
_CLOSE_RDF = re.compile(rb"</((?:[A-Za-z_][\w.-]*:)?)RDF\s*>")


class SidecarError(Exception):
    """A sidecar we cannot change safely (not XMP, not well formed): left untouched."""


def sidecar_path(photo: Path) -> Path:
    return photo.with_name(photo.name + ".xmp")


# -- our block, as text ------------------------------------------------------------------

def _block(values: dict, rdf: str) -> bytes:
    lines = [f'  <{rdf}Description {rdf}about=""\n'
             f'    xmlns:{PREFIX}="{NS}"\n'
             f'   {PREFIX}:format="{FORMAT}">\n']
    for name in sorted(values):
        if not name.isidentifier():
            raise ValueError(f"not a property name: {name!r}")
        text = escape(json.dumps(values[name], ensure_ascii=False, separators=(",", ":")))
        lines.append(f"   <{PREFIX}:{name}>{text}</{PREFIX}:{name}>\n")
    lines.append(f"  </{rdf}Description>\n")
    return "".join(lines).encode("utf-8")


# Our block exactly as we write it, nothing else in it: another program may
# have merged our values into its own description (exiv2 does, darktable with
# it), which is never taken for ours.
_OURS = re.compile(
    rb'[ \t]*<((?:[A-Za-z_][\w.-]*:)?)Description \1about=""\s+xmlns:' + PREFIX.encode() + rb'="'
    + re.escape(NS.encode()) + rb'"\s+' + PREFIX.encode() + rb':format="[^"<>]*">\s*'
    + rb"(?:<" + PREFIX.encode() + rb":(\w+)>[^<]*</" + PREFIX.encode() + rb":\2>\s*)*"
    + rb"</\1Description>[ \t]*\r?\n?")


def _ours(text: bytes) -> re.Match | None:
    """Our block, as we write it (its whole lines)."""
    found = list(_OURS.finditer(text))
    if len(found) > 1:
        raise SidecarError("our part is there more than once")
    return found[0] if found else None


def _scrub(text: bytes) -> bytes:
    """Our values merged by another program into its own description (as
    attributes or elements, under whatever prefix it bound to our namespace),
    taken out one by one; its own properties stay."""
    for prefix in set(re.findall(rb'xmlns:([A-Za-z_][\w.-]*)="' + re.escape(NS.encode()) + rb'"', text)):
        p = re.escape(prefix)
        text = re.sub(rb"[ \t]*<" + p + rb":(\w+)\b[^>]*?(?:/>|>.*?</" + p + rb":\1>)[ \t]*\r?\n?", b"", text,
                      flags=re.S)
        text = re.sub(rb"\s+" + p + rb":\w+=(?:\"[^\"]*\"|'[^']*')", b"", text)
        text = re.sub(rb"\s+xmlns:" + p + rb'="' + re.escape(NS.encode()) + rb'"', b"", text)
    return text


def _others(text: bytes) -> list:
    """What the other programs say, element by element (ours left out): what
    a write must keep, however the text was cut."""
    said = []

    def walk(element, above):
        if element.tag.startswith(f"{{{NS}}}"):
            return
        attributes = tuple(sorted((k, v) for k, v in element.attrib.items() if not k.startswith(f"{{{NS}}}")))
        children = [c for c in element if not c.tag.startswith(f"{{{NS}}}")]
        if element.tag == f"{{{RDF}}}Description" and not children and attributes == ((f"{{{RDF}}}about", ""),):
            return  # A description with nothing but ours.
        here = above + (element.tag,)
        said.append((here, attributes, (element.text or "").strip(), (element.tail or "").strip()))
        for child in children:
            walk(child, here)
    walk(ElementTree.fromstring(text), ())
    return sorted(said)


def strip(text: bytes) -> bytes:
    """The sidecar without our part: what the other programs wrote."""
    found = _ours(text)
    return text if found is None else text[:found.start()] + text[found.end():]


# -- reading -------------------------------------------------------------------------------

def parse(text: bytes) -> dict:
    """Our values in a sidecar's text ({} if none)."""
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        raise SidecarError(f"not well formed: {error}") from error
    values = {}
    for description in root.iter(f"{{{RDF}}}Description"):
        for key, value in description.attrib.items():  # Merged by another program.
            if key.startswith(f"{{{NS}}}") and key != f"{{{NS}}}format":
                values[key[len(NS) + 2:]] = json.loads(value)
        for child in description:
            if child.tag.startswith(f"{{{NS}}}"):
                values[child.tag[len(NS) + 2:]] = json.loads(child.text or "null")
    return values


def read(photo: Path) -> dict:
    """Our values beside ``photo`` ({} without a sidecar or our part)."""
    try:
        text = sidecar_path(photo).read_bytes()
    except FileNotFoundError:
        return {}
    return parse(text)


def ours_beside(sidecars: Iterable[Path]) -> list[tuple[Path, dict]]:
    """Of the sidecars found beside photos (core/scan.iter_files), those with
    our part, read: (photo, values). For a worker thread: files read only."""
    found = []
    for path in sidecars:
        name = path.name
        if not name.lower().endswith(".xmp") or "." not in name[:-4]:
            continue  # Not « IMG.JPG.xmp »: not of our naming.
        try:
            text = path.read_bytes()
        except OSError:
            continue
        if NS.encode() not in text:
            continue
        try:
            values = parse(text)
        except (SidecarError, ValueError):
            continue
        if values:
            found.append((path.with_name(name[:-4]), values))
    return found


# -- writing -------------------------------------------------------------------------------

def merged(old: bytes | None, values: dict) -> bytes | None:
    """The sidecar's new text with our ``values`` ({}: our part taken out);
    None: no sidecar any more (it was ours alone). Checked: nothing but our
    part changes."""
    if old is None:
        if not values:
            return None
        new = _ALONE.format(block=_block(values, "rdf:").decode("utf-8")).encode("utf-8")
    else:
        parse(old)  # Well formed, or left alone.
        mine = _ours(old)  # Our block kept as it is; the rest scrubbed of ours.
        base = (_scrub(old) if mine is None
                else _scrub(old[:mine.start()]) + old[mine.start():mine.end()] + _scrub(old[mine.end():]))
        if base != old:  # Ours scattered by another program: gathered back in our block.
            parse(base)
        found = _ours(base)
        if not values:
            new = base if found is None else base[:found.start()] + base[found.end():]
            if new == _ALONE.format(block="").encode("utf-8"):
                return None  # Ours alone: no file left behind.
        elif found is not None:
            rdf = found.group(1).decode("utf-8")
            new = base[:found.start()] + _block(values, rdf) + base[found.end():]
        else:
            closes = list(_CLOSE_RDF.finditer(base))
            if len(closes) != 1:
                raise SidecarError("no single rdf:RDF to write into")
            close = closes[0]
            at = base.rfind(b"\n", 0, close.start()) + 1  # Before the closing line.
            if base[at:close.start()].strip():
                at = close.start()
            new = base[:at] + _block(values, close.group(1).decode("utf-8")) + base[at:]
    # The round trip, before any write.
    if old is not None and (_others(new) != _others(old) or (base == old and strip(new) != strip(old))):
        raise SidecarError("another program's part would change")
    if new is not None and parse(new) != values:
        raise SidecarError("would not read back what was written")
    return new


def write(photo: Path, values: dict) -> Path:
    """Our ``values`` beside ``photo`` ({}: our part taken out, the file
    removed if it was ours alone). Atomic; the photo is never opened."""
    path = sidecar_path(photo)
    try:
        old = path.read_bytes()
    except FileNotFoundError:
        old = None
    new = merged(old, values)
    if new == old:
        return path
    if new is None:
        path.unlink()
        return path
    temporary = path.with_name(f".{path.name}.photospaces-tmp")
    with open(temporary, "wb") as out:
        out.write(new)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temporary, path)
    return path


# When the universe is written beside the photos of a disk (docs/05 A10: the
# policy of the volume), its words for the person; « off » until said.
POLICIES = {
    "off": "Jamais",
    "now": "Aussitôt",
    "batch": "De temps en temps",
    "manual": "Quand je le demande",
}


class SidecarWriter:
    """The universe projected beside the photos: each photo's recipe in its
    sidecar. It follows the journal (``Engine.touched_since``): what changed
    since its last write is written, undoing included; where it stopped is
    kept in the universe's bookkeeping, so a write cut short is done at the
    next start. The first time, every recipe there is.

    When, by the policy of each photo's disk (``Library.writing``, POLICIES):
    « now » at each ``flush``, « batch » at a flush that says so (from time to
    time, at closing), « manual » when the person asks; what waits is kept
    (``held``), across starts too. « off »: never; set on later, its disk's
    recipes are all taken (``take_volume``). ``allowed(path)``: where the
    phase lets anything be written at all (decided 2026-12-20: only a folder
    said, ``--xmp``). A sidecar it cannot change safely, a folder it cannot
    write in: left as they are, the recipe stays in the universe (``failed``).
    ``scope``: names ``allowed``, each scope following the journal on its own."""

    META = "sidecars/seq"
    HELD = "sidecars/held"

    def __init__(self, library, allowed=lambda path: True, scope: str = "all") -> None:
        self.library = library
        self.allowed = allowed
        self.failed: dict[Path, str] = {}
        self.meta = f"{self.META}/{scope}"
        self.held_meta = f"{self.HELD}/{scope}"
        engine = library.engine
        seq = engine.meta(self.meta)
        if seq is None:  # First time: every recipe there is.
            self._pending = self._recipes()
            self._seq = engine.event_seq()
        else:
            self._seq, self._pending = engine.touched_since(int(seq), "recipe")
        self._pending |= set(json.loads(engine.meta(self.held_meta) or "[]"))
        self._changes = engine.changes

    def _recipes(self) -> set[str]:
        return {i for i, _ in self.library.engine.having("Media", "recipe")}

    def pending(self) -> set[str]:
        """The objects to write again (the journal read up to now)."""
        engine = self.library.engine
        if engine.changes != self._changes:
            self._seq, touched = engine.touched_since(self._seq, "recipe")  # Only the recipe is written.
            self._pending |= touched
            self._changes = engine.changes
        return self._pending

    def take_volume(self, volume: str) -> None:
        """A disk whose policy now writes: every recipe on it, to write."""
        library = self.library
        for element in library.elements_of(sorted(self._recipes())):
            where = library.where(element.path)
            if where is not None and where[0] == volume:
                self.pending().add(element.id)

    def writes_beside(self, path: Path) -> bool:
        """Something may be written beside this photo: the phase lets it, and
        its disk's policy is not « off » (a version saved: core/versions)."""
        element = self.library.get(path)
        return element is not None and self.allowed(path) and self.library.writing(element) != "off"

    def waiting(self) -> list:
        """The photos whose recipe waits for a later write (« batch », « manual »)."""
        library = self.library
        return [e for e in library.elements_of(sorted(self.pending()))
                if self.allowed(e.path) and library.writing(e) in ("batch", "manual")]

    def flush(self, when: tuple[str, ...] = ("now",)) -> int:
        """Write what is pending on the disks whose policy is in ``when``; the
        rest waits (or is dropped, on a disk that never writes). Returns how
        many sidecars were written."""
        pending = self.pending()
        if not pending:
            return 0
        library = self.library
        recipes = library.edits.recipes()
        written, held = 0, set()
        for element in library.elements_of(sorted(pending)):
            policy = library.writing(element)
            if policy == "off" or not self.allowed(element.path):
                continue
            if policy not in when:
                held.add(element.id)
                continue
            recipe = recipes.get(element.id)
            try:
                before = read(element.path) if sidecar_path(element.path).exists() else {}
                values = {**before, "recipe": recipe.to_list()} if recipe else \
                    {k: v for k, v in before.items() if k != "recipe"}
                if values != before:
                    write(element.path, values)
                    written += 1
                self.failed.pop(element.path, None)
            except (SidecarError, ValueError):
                self.failed[element.path] = ("un autre logiciel a laissé son fichier XMP dans un état "
                                             "qu'on ne peut pas compléter sans risque")
            except OSError:
                self.failed[element.path] = "le dossier n'accepte pas l'écriture"
        pending.clear()
        pending |= held
        library.engine.set_meta(self.meta, str(self._seq))
        library.engine.set_meta(self.held_meta, json.dumps(sorted(held)))
        return written


__all__ = ["FORMAT", "NS", "POLICIES", "SidecarError", "SidecarWriter", "merged", "parse", "read", "sidecar_path", "strip",
           "write"]
