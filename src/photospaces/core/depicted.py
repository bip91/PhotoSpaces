"""Who is on it: the traits ``Depictive`` (any photo or video) and
``Depicts`` (once said). The people themselves are core/people.

A photo is linked to a person with where the face is, so the verbs take
parts (``Tag``): a photo, or a face of it. A face is no object of its own:
what is said of it is on its photo's links, with its region.

No Qt.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from photospaces.engine import Field, Link
from photospaces.engine.model import verb

from .collections import Change
from .parameters import AName, ASubject
from .proposals import Proposal
from .related import NOTHING, Relatable, Related
from .tags import REJECTED, TAGGED

if TYPE_CHECKING:
    from .library import Library

Region = tuple[float, float, float, float]  # x, y, width, height, in parts of the upright photo.
COVERS = 0.4  # Two regions are of the same face when they are this much one (``overlap``).
# « Non identifié » (decided 2026-12-20): a face the person does not want to
# name, a stranger in the background. A link from the photo to the node
# « Personnes », with the face's region: the person's work, so in the
# universe; not « tagged », so the photo does not depict anyone by it.
UNIDENTIFIED = "unidentified"


@dataclass(frozen=True)
class Tag:
    """A photo, or a face of it (``region``; None: on the photo, not placed)."""

    element: str
    region: Region | None = None
    by: str | None = None  # What proposed it, if the person confirmed a proposal (provenance).


def overlap(a: Region, b: Region) -> float:
    """How much two regions are one (intersection over union)."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    w = max(0.0, min(ax + aw, bx + bw) - max(ax, bx))
    h = max(0.0, min(ay + ah, by + bh) - max(ay, by))
    union = aw * ah + bw * bh - w * h
    return w * h / union if union > 0 else 0.0


def region_of(link: Link) -> Region | None:
    region = (link.attributes or {}).get("region")
    return tuple(region) if region else None


def covers(link: Link, tag: Tag) -> bool:
    """The link is about this very face."""
    region = region_of(link)
    return region is not None and tag.region is not None and overlap(region, tag.region) >= COVERS


def parts(objects: Iterable[str | Tag]) -> list[Tag]:
    """Photos and faces, each once; a photo's identity alone is the whole photo."""
    return list(dict.fromkeys(o if isinstance(o, Tag) else Tag(o) for o in objects))


class Depicts(Related):
    """Several people on a photo, one on a face."""

    def __init__(self) -> None:
        super().__init__("Depicts", "people", (
            Field("people", "list", data="person", label="Personne", stored=False,  # Read from the links.
                  words=("personne", "personnes", "qui", "visage", "visages")),))

    def on_photos(self, library: Library, tags: Iterable[Tag]) -> dict[str, list[Link]]:
        """Everyone's links, by photo."""
        return super().links(library, dict.fromkeys(t.element for t in tags))

    def links(self, library: Library, objects: Iterable[str | Tag]) -> dict[Tag, list[Link]]:
        """Of a photo, everyone's; of a face, the links that cover it."""
        wanted = parts(objects)
        on = self.on_photos(library, wanted)
        found = {t: [link for link in on.get(t.element, ()) if t.region is None or covers(link, t)] for t in wanted}
        return {t: links for t, links in found.items() if links}

    def relate(self, library: Library, objects: Iterable[str | Tag], subject: str, by: str | None = None) -> None:
        """A face takes the link that said her on the photo without a place, else its
        own; what was said of it before goes (someone else, « non identifié », « pas elle »)."""
        engine, wanted = library.engine, parts(objects)
        said: dict[str, list[Link]] = {}
        for link in engine.links_from((TAGGED, UNIDENTIFIED, REJECTED), dict.fromkeys(t.element for t in wanted)):
            said.setdefault(link.source, []).append(link)
        hers: dict[str, list[tuple[str, Region | None]]] = {}  # By photo: her links, each with its region.
        for element, links in said.items():
            hers[element] = [(link.id, region_of(link)) for link in links
                             if link.nature == TAGGED and link.target == subject]
        gone: set[str] = set()
        for tag in wanted:
            over = [link for link in said.get(tag.element, ()) if covers(link, tag) and link.id not in gone
                    and (link.nature == UNIDENTIFIED or (link.nature == TAGGED) != (link.target == subject))]
            self.unlink(library, over)
            gone.update(link.id for link in over)
            there = hers.setdefault(tag.element, [])
            if there and (tag.region is None or any(r and overlap(r, tag.region) >= COVERS for _, r in there)):
                continue
            carried = {"region": list(tag.region) if tag.region else None, "by": tag.by or by}
            carried = {k: v for k, v in carried.items() if v is not None}
            unplaced = next((i for i, (_, r) in enumerate(there) if r is None), None)
            if unplaced is not None:  # Said to be on the photo: now one knows where.
                engine.update_link(there[unplaced][0], carried)
                there[unplaced] = (there[unplaced][0], tag.region)
            else:
                there.append((engine.link(TAGGED, tag.element, subject, carried or None), tag.region))

    def refuse(self, library: Library, objects: Iterable[str | Tag], subject: str) -> None:
        """What said her there goes, on the photo without a place too; refused face by face."""
        wanted = parts(objects)
        on = self.on_photos(library, wanted)
        links = {link.id: link for t in wanted for link in on.get(t.element, ()) if link.target == subject
                 and (t.region is None or region_of(link) is None or covers(link, t))}
        self.unlink(library, links.values())
        for t in wanted:
            library.engine.link(REJECTED, t.element, subject, {"region": list(t.region)} if t.region else None)


class Depictive(Relatable):
    """May show someone: a photo, a video; not a document."""

    saying = "Nommer"

    def __init__(self) -> None:
        super().__init__("Depictive", DEPICTS)

    def carried(self, engine, objects: Iterable[str | Tag]) -> list[Tag]:
        """The photos that carry it, and the faces of these."""
        wanted = parts(objects)
        photos = set(super().carried(engine, (t.element for t in wanted)))
        return [t for t in wanted if t.element in photos]

    @verb("Nommer", ASubject("person", "une personne", "people"))
    def identify(self, library: Library, objects: list[Tag], person: str) -> Change:
        """Someone known."""
        return self._related(library, objects, person)

    @verb("Nouvelle personne", AName("name", "le nom de la personne"))
    def identify_new(self, library: Library, objects: list[Tag], name: str) -> Change:
        """Someone by her name: the person who has it, or a new one."""
        return self._related_to_made(library, objects, name, lambda: library.people.made(name))

    @verb("Pas cette personne", None)  # On faces, not photos: designated on the screen.
    def not_her(self, library: Library, objects: list[Tag], person: str) -> Change:
        """These faces are not this person: what said so goes (she may have been said on
        the photo without a place), and she is never proposed there again."""
        faces = [t for t in objects if t.region is not None]
        if not faces:
            return NOTHING
        with library.engine.operation(f"Pas : {self.relation.names(library, [person])}", library.author) as op:
            self.relation.refuse(library, faces, person)
        return Change(person, op)

    @verb("Non identifié", None)
    def leave_unidentified(self, library: Library, objects: list[Tag]) -> Change:
        """Nobody to name: these faces are not asked about again."""
        faces = [t for t in objects if t.region is not None]
        if not faces:
            return NOTHING
        with library.engine.operation(f"Non identifiés ({len(faces)})", library.author) as op:
            root = library.people.made_root()
            for tag in faces:
                library.engine.link(UNIDENTIFIED, tag.element, root, {"region": list(tag.region)})
        return Change(root, op)

    def _proposed(self, library: Library, objects: Iterable[Tag],
                  named: Mapping[str, str] | None = None) -> dict[Tag, Proposal]:
        """By face, not by photo (core/naming: what its group looks like)."""
        wanted = {(t.element, t.region): t for t in objects if t.region is not None}
        faces = getattr(library, "faces", None)  # None: no recogniser composed.
        members = faces.members(library) if wanted and faces is not None else ()
        return {wanted[key]: m.proposal for m in members
                if m.proposal is not None and (key := (m.element.id, m.region)) in wanted}


DEPICTS = Depicts()
DEPICTIVE = Depictive()
