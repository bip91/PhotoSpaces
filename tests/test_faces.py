"""Faces (core/faces.py: a computation, in a cache) and people
(core/people.py: facts of the universe, when the person names them)."""

import hashlib
import io

import pytest

np = pytest.importorskip("numpy")

from photospaces.core.subjects import NAMED, REMOVABLE
from photospaces.core.depicted import DEPICTIVE, DEPICTS
from photospaces.presentation.bands import offers
from photospaces.core import Library  # noqa: E402
from photospaces.core import faces as F  # noqa: E402
from photospaces.core import recognition as R  # noqa: E402
from photospaces.core.faces import Face, FaceCache, groups  # noqa: E402
from photospaces.core.depicted import Tag, overlap  # noqa: E402


def face(vector, region=(0.1, 0.1, 0.2, 0.2)):
    v = np.asarray(vector, np.float32)
    return Face(region, 0.9, (v / np.linalg.norm(v)).astype(np.float32).tobytes())


def person(seed, n, spread=0.15):
    """``n`` faces of one person: a direction and some noise."""
    rng = np.random.default_rng(seed)
    centre = rng.normal(size=128)
    centre /= np.linalg.norm(centre)
    return [face(centre + rng.normal(size=128) * spread / np.sqrt(128)) for _ in range(n)]


def likely(seed, n, alike=0.5):
    """``n`` faces alike to one another by exactly ``alike``."""
    axes = np.linalg.qr(np.random.default_rng(seed).normal(size=(128, n + 1)))[0].T
    return [face(np.sqrt(alike) * axes[0] + np.sqrt(1 - alike) * axes[i + 1]) for i in range(n)]


def test_faces_of_one_person_are_grouped_and_others_stay_apart():
    a, b = person(1, 6), person(2, 4)
    found = groups(a + b + person(3, 1))
    assert found[:2] == [list(range(6)), list(range(6, 10))] and found[2] == [10]


def test_two_faces_of_one_photo_are_two_people():
    twins = person(4, 2, spread=0.01)
    assert groups(twins) == [[0, 1]]
    assert groups(twins, photos=["p.jpg", "p.jpg"]) == [[0], [1]]


def test_the_cache_keeps_what_was_found_until_the_file_changes(photos):
    library = Library()
    library.open_folder(photos)
    elements = sorted(library.elements(), key=lambda e: e.name)
    cache = FaceCache()
    pending = cache.pending(elements)
    assert len(pending) == len([e for e in elements if e.kind.value == "photo"])
    found = person(5, 2)
    cache.put([(pending[0], found), (pending[1], [])])
    assert cache.faces(pending[0].path) == found and cache.count() == (2, 2)
    assert pending[0] not in cache.pending(elements)
    from dataclasses import replace
    changed = replace(pending[0], mtime=pending[0].mtime + 1)
    assert cache.pending([changed]) == [changed]


def test_the_models_are_put_in_place_only_when_they_are_the_expected_files(tmp_path, monkeypatch):
    good = b"modele"
    model = R.Model("m.onnx", "https://example.invalid/m.onnx", hashlib.sha256(good).hexdigest(), len(good))
    with pytest.raises(OSError):
        R.fetch_models(tmp_path, (model,), opener=lambda url: io.BytesIO(b"autre chose"))
    assert list(tmp_path.iterdir()) == []  # Nothing left behind.
    R.fetch_models(tmp_path, (model,), opener=lambda url: io.BytesIO(good))
    assert (tmp_path / "m.onnx").read_bytes() == good and R.missing_models(tmp_path, (model,)) == []


def test_the_real_models_find_no_face_on_a_plain_photo(photos):
    folder = R.models_dir()
    if R.missing_models(folder, F.MODELS):
        pytest.skip("models not downloaded (tools: fetch_models)")
    pytest.importorskip("cv2")
    path = sorted(photos.rglob("*.jpg"))[0]
    assert F.FaceFinder(folder).find(path) == []


def test_naming_faces_makes_a_person_and_links_the_photos(photos):
    library = Library()
    library.open_folder(photos)
    elements = sorted(library.elements(), key=lambda e: e.name)
    people = library.people
    assert list(people) == [] and people.root() is None
    region = (0.3, 0.1, 0.2, 0.25)
    made = DEPICTIVE.identify_new(library, [Tag(elements[0].id, region), Tag(elements[1].id)], " Mamie ")
    mamie = people.get(made.id)
    assert mamie.name == "Mamie" and people.root() is not None
    assert {t.element for t in people.tags(mamie.id)} == {elements[0].id, elements[1].id}
    assert people.on(elements[0].id) == [(mamie, Tag(elements[0].id, region))]
    traits = [p.trait for p in library.engine.traits_of(elements[0].id)]
    assert "Depicts" in traits  # Grafted by the link (docs/05).
    again = DEPICTIVE.identify_new(library, [Tag(elements[1].id), Tag(elements[2].id)], "mamie")  # The same person.
    assert again.id == mamie.id and len(people.tags(mamie.id)) == 3
    gone = DEPICTS.remove(library, [elements[2].id], mamie.id)
    assert len(people.tags(mamie.id)) == 2
    library.engine.undo(gone.operation, "test")
    library.engine.undo(again.operation, "test")
    library.engine.undo(made.operation, "test")
    assert list(people) == []


def test_overlap():
    assert overlap((0, 0, 1, 1), (0, 0, 1, 1)) == 1
    assert overlap((0, 0, 0.5, 0.5), (0.5, 0.5, 0.5, 0.5)) == 0


def faces_library(photos, cache):
    from photospaces.core.naming import FaceIndex
    library = Library()
    library.open_folder(photos)
    library.faces = FaceIndex(cache)
    return library, sorted(library.elements(), key=lambda e: e.name)


def test_faces_are_members_of_views_grouped_by_likeness(photos):
    """À nommer: the faces nobody named, by group of faces alike; a face
    seen once comes last; the search finds a face by its photo."""
    from photospaces.core import Query, View
    from photospaces.core.naming import FaceKey, FacesSource
    cache = FaceCache()
    library, elements = faces_library(photos, cache)
    mamie, stranger = person(8, 4, spread=0.1), person(30, 1)[0]
    cache.put([(e, [f]) for e, f in zip(elements, mamie)]
              + [(elements[4], [Face((0.6, 0.5, 0.15, 0.2), 0.9, stranger.signature)])])
    found = View(FacesSource("unnamed")).elements(library)
    assert {m.key for m in found[:4]} == {FaceKey(e.path, 0) for e in elements[:4]}  # By date in a group.
    assert found[-1].likeness == -1 and len({m.likeness for m in found[:4]}) == 1
    groups = FacesSource("unnamed").groups(found)
    assert [len(g.elements) for g in groups] == [4, 1] and groups[1].title == "Visages vus une seule fois"
    year = elements[0].date.year
    from photospaces.core.attributes import parse_term
    dated = View(FacesSource("unnamed"), Query().add(parse_term(str(year)))).elements(library)
    assert all(m.element.date.year == year for m in dated)


def test_a_person_has_her_faces_then_those_that_look_like_her(photos):
    from photospaces.core.naming import FacesSource, tags
    cache = FaceCache()
    library, elements = faces_library(photos, cache)
    cache.put([(e, [f]) for e, f in zip(elements, likely(9, 5))])
    unnamed = FacesSource("unnamed").elements(library)
    lucie = DEPICTIVE.identify_new(library, tags(unnamed[:2]), "Lucie").id
    mine = FacesSource(person_id=lucie, label="Lucie")
    shown = mine.elements(library)
    assert [m.state for m in shown] == ["named"] * 2 + ["unnamed"] * 3
    assert [g.title for g in mine.groups(shown)] == ["Lucie", "Peut-être Lucie"]
    DEPICTIVE.not_her(library, tags(shown[2:3]), lucie)  # « Pas Lucie »: not proposed again.
    assert len(mine.elements(library)) == 4
    proposal = shown[3].proposal
    assert (proposal.subject, proposal.name, proposal.by) == (lucie, "Lucie", "faces:1")
    assert proposal.score == 1.0 and proposal.region == shown[3].face.region
    DEPICTIVE.identify_new(library, tags(shown[3:4], lucie), "Lucie")  # « C'est Lucie »: the proposal confirmed.
    assert [m.state for m in mine.elements(library)] == ["named"] * 3 + ["unnamed"]
    links = {l.source: l.attributes for l in library.engine.links("tagged", target=lucie)}
    assert links[shown[3].element.id]["by"] == "faces:1"  # Where the fact came from.
    assert "by" not in links[shown[0].element.id]  # Named by hand.


def test_faces_left_unidentified_have_their_view_and_can_be_named_from_it(photos):
    from photospaces.core.naming import FacesSource, tags
    cache = FaceCache()
    library, elements = faces_library(photos, cache)
    cache.put([(e, [f]) for e, f in zip(elements, person(10, 3, spread=0.1))])
    unnamed = FacesSource("unnamed").elements(library)
    left = DEPICTIVE.leave_unidentified(library, tags(unnamed))
    assert FacesSource("unnamed").elements(library) == []
    aside = FacesSource("unidentified").elements(library)
    assert len(aside) == 3 and not any(t.trait == "Depicts" for t in library.engine.traits_of(elements[0].id))
    paul = DEPICTIVE.identify_new(library, tags(aside[:1]), "Paul").id  # Named after all: no longer aside.
    assert len(FacesSource("unidentified").elements(library)) == 2
    assert len(FacesSource(person_id=paul).elements(library)) == 1  # Those left aside are not proposed.


def test_a_group_keeps_its_place_when_some_of_its_faces_are_named(photos):
    """Naming two faces of the largest group: the others stay first, now
    « peut-être … », not sent after the smaller groups."""
    from photospaces.core.naming import FacesSource, tags
    cache = FaceCache()
    library, elements = faces_library(photos, cache)
    big, small = likely(11, 4), likely(12, 3)
    cache.put([(e, [f]) for e, f in zip(elements[:4], big)]
              + [(e, [f]) for e, f in zip(elements[4:7], small)])
    source = FacesSource("unnamed")
    before = source.elements(library)
    first = before[0].likeness
    DEPICTIVE.identify_new(library, tags(before[:2]), "Lucie")
    after = source.elements(library)
    assert [m.likeness for m in after[:2]] == [first, first]
    assert source.groups(after)[0].title == "Visages semblables · peut-être Lucie"


def test_the_action_bar_counts_faces_without_grouping_them(tmp_path, photos, monkeypatch):
    """18 000 faces found once: grouping them at every start froze the application."""
    from photospaces.core import naming
    library = Library()
    root = library.add_folder(photos)
    library.refresh(root)
    cache = FaceCache(tmp_path / "faces.sqlite")
    element = library.elements()[0]
    cache.put([(element, person(1, 2))])
    index = naming.FaceIndex(cache)
    monkeypatch.setattr(naming, "groups", lambda *a, **k: pytest.fail("grouped"))
    assert index.counts(library)["unnamed"] == 2


def test_grouping_by_blocks_is_grouping_at_once():
    from photospaces.core.faces import _alike, signatures
    faces = person(1, 9) + person(2, 7) + person(3, 5)
    matrix = signatures(faces)
    assert _alike(matrix, 0.45, block=4) == _alike(matrix, 0.45, block=100)


def test_many_faces_are_shown_at_once_and_grouped_later_and_the_groups_are_kept(tmp_path, photos, monkeypatch):
    from photospaces.core import naming
    from photospaces.core.naming import FaceIndex, FacesSource
    monkeypatch.setattr(naming, "AT_ONCE", 2)
    cache = FaceCache(tmp_path / "faces.sqlite")
    library, elements = faces_library(photos, cache)
    cache.put([(e, [f]) for e, f in zip(elements, person(8, 4, spread=0.1))])
    asked = []
    library.faces.later = lambda generation, found: asked.append((generation, found))
    source = FacesSource("unnamed")
    waiting = source.elements(library)
    assert len(waiting) == 4 and [g.title for g in source.groups(waiting)] == ["Regroupement des visages en cours…"]
    library.faces.take(asked[0][0], naming.grouped(asked[0][1]))
    assert [g.title for g in source.groups(source.elements(library))] == ["Visages semblables"]

    again = FaceIndex(FaceCache(tmp_path / "faces.sqlite"))  # The next launch: not grouped again.
    monkeypatch.setattr(naming, "groups", lambda *a, **k: pytest.fail("grouped"))
    again.later = lambda *a: pytest.fail("asked")
    assert {m.likeness for m in again.members(library)} == {0}
    again.cache.put([(elements[4], person(9, 1))])  # One more face: the groups kept are no more true.
    assert again.cache.likeness() is None


# -- evidently someone (core/evident) ------------------------------------------------

def evident_library(photos, faces):
    """One face a photo; the source of the faces to name."""
    from photospaces.core.naming import FacesSource
    cache = FaceCache()
    library, elements = faces_library(photos, cache)
    cache.put([(e, [f]) for e, f in zip(elements, faces)])
    return library, elements, FacesSource


def said(library, elements, name, *which):
    region = (0.1, 0.1, 0.2, 0.2)
    return DEPICTIVE.identify_new(library, [Tag(elements[i].id, region) for i in which], name).id


def test_a_face_evidently_someone_is_recognised_never_a_fact(photos):
    library, elements, Faces = evident_library(photos, person(20, 4, spread=0.1))
    lucie = said(library, elements, "Lucie", 0, 1)
    hers = Faces(person_id=lucie)
    shown = hers.elements(library)
    assert [m.state for m in shown] == ["named"] * 2 + ["recognised"] * 2
    assert hers.groups(shown)[1].title.startswith("Reconnus automatiquement")
    assert Faces("unnamed").elements(library) == []
    assert len(library.people.tags(lucie)) == 2  # The universe holds the person's word alone.
    from photospaces.core import Query, View
    from photospaces.core.search import PersonCriterion
    from photospaces.core.views import AllSource
    assert len(View(AllSource(), Query().add(PersonCriterion(lucie, "Lucie"))).elements(library)) == 4
    counted = library.faces.counts(library)
    assert counted[lucie] == 4 and counted[f"recognised:{lucie}"] == 2

    from photospaces.core.naming import tags
    DEPICTIVE.not_her(library, tags(shown[2:3]), lucie)  # « Pas Lucie »: the others stay.
    assert [m.state for m in hers.elements(library)] == ["named"] * 2 + ["recognised"]


def test_a_face_between_two_people_is_nobody_s_evidently(photos):
    """Alike enough to Anne, but nearly as much to her sister."""
    axes = np.eye(128)
    anne, sister = axes[0], 0.6 * axes[0] + 0.8 * axes[1]
    between = face(anne + sister)
    library, elements, Faces = evident_library(photos, [face(anne), face(sister), between])
    said(library, elements, "Anne", 0)
    assert len([m for m in library.faces.members(library) if m.state == "recognised"]) == 2  # Only Anne known.
    said(library, elements, "Zoé", 1)
    assert [m.element.id for m in Faces("unnamed").elements(library)] == [elements[2].id]


def test_a_recognised_face_is_no_reference_for_others(photos):
    """A chain, each alike to the next only: naming the first recognises the
    second, not the third through it."""
    axes = np.eye(128)
    chain = [face(np.cos(a) * axes[0] + np.sin(a) * axes[1]) for a in (0.0, 0.9, 1.8)]
    library, elements, Faces = evident_library(photos, chain)
    said(library, elements, "Lucie", 0)
    assert [m.state for m in sorted(library.faces.members(library), key=lambda m: m.name)] == [
        "named", "recognised", "unnamed"]


def test_one_person_is_not_recognised_twice_on_a_photo(photos):
    cache = FaceCache()
    library, elements = faces_library(photos, cache)
    a, b, c = person(21, 3, spread=0.1)
    from dataclasses import replace
    cache.put([(elements[0], [a]), (elements[1], [b, replace(c, region=(0.6, 0.1, 0.2, 0.2))])])
    said(library, elements, "Lucie", 0)
    states = [m.state for m in library.faces.members(library) if m.element is elements[1]]
    assert sorted(states) == ["recognised", "unnamed"]


def test_likenesses_followed_are_those_worked_out_at_once():
    """Faces found meanwhile, faces named, one taken away: the same as from scratch."""
    from photospaces.core.evident import Evident
    faces = [f for seed in range(6) for f in person(seed + 40, 9, spread=0.8)]
    named = {"a": [0, 1, 2, 3, 4], "b": [9, 10], "c": [18]}

    def of(evident, named):
        return [(i, p, round(s, 4)) for i, p, s in evident.among(named)]
    followed = Evident()
    followed.start(faces[:30])
    of(followed, {"a": [0, 1], "b": [9, 10, 11]})
    followed.add(faces[30:])
    whole = Evident()
    whole.start(faces)
    assert of(followed, named) == of(whole, named) != []


def test_what_is_said_and_found_is_followed_as_read_anew(photos):
    """A gesture reads again the faces of its photos alone: as every face read again."""
    from photospaces.core.naming import FaceIndex, tags
    cache = FaceCache()
    library, elements = faces_library(photos, cache)
    index, people = library.faces, library.people

    def check():
        def of(i):
            return sorted((m.key, m.state, m.person, m.likeness, m.proposal and m.proposal[1:]) for m in i.members(library))
        assert of(index) == of(FaceIndex(cache))
    group = likely(50, 6)
    cache.put([(e, [f]) for e, f in zip(elements[:4], group)])
    check()
    found = index.members(library)
    named = DEPICTIVE.identify_new(library, tags(found[:2]), "Lucie")
    check()
    DEPICTIVE.leave_unidentified(library, tags(found[2:3]))
    check()
    cache.put([(e, [f]) for e, f in zip(elements[4:6], group[4:])])  # An analysis goes on.
    check()
    refused = DEPICTIVE.not_her(library, tags([m for m in index.members(library) if m.proposal][:1]), named.id)
    check()
    NAMED.rename(library, [named.id], "Lucie B.")
    check()
    library.engine.undo(refused.operation, "test")
    check()
    DEPICTS.remove(library, [found[0].element.id], named.id)
    check()
    cache.put([(elements[0], [])])  # Looked at again: no face any more.
    check()


def test_every_face_named_is_named_even_on_a_photo_she_is_on_already(photos):
    """« C'est Lucie » on a band left the faces of photos already linked to her."""
    library = Library()
    library.open_folder(photos)
    people = library.people
    one, two = [e.id for e in library.elements()][:2]
    here, there = (0.1, 0.1, 0.2, 0.2), (0.6, 0.1, 0.2, 0.2)
    lucie = DEPICTIVE.identify_new(library, [Tag(one, here), Tag(two)], "Lucie").id
    DEPICTIVE.identify_new(library, [Tag(one, here), Tag(one, there), Tag(two, there)], "Lucie")
    assert sorted((t.element, t.region) for t in people.tags(lucie)) == sorted(
        [(one, here), (one, there), (two, there)])  # The second photo's link: placed.


def test_groups_likely_of_one_person_are_side_by_side(photos):
    """Asked 2026-12-29: several groups of someone known, checked and named
    at once; they do not move while she names them."""
    import numpy as np
    from photospaces.core.naming import FacesSource, tags

    def turned(angle, axis):  # Alike to the first axis by the cosine of the angle.
        v = np.zeros(128, np.float32)
        v[0], v[axis] = np.cos(angle), np.sin(angle)
        return Face((0.1, 0.1, 0.2, 0.2), 0.9, v.tobytes())
    library, elements = faces_library(photos, cache := FaceCache())
    # Marion's group, two more 0.5 alike to hers (0.25 to each other: other groups), a stranger's larger than each.
    marion, one, two = turned(0, 1), turned(np.pi / 3, 2), turned(np.pi / 3, 3)
    other = np.zeros(128, np.float32)
    other[9] = 1
    stranger = Face((0.6, 0.6, 0.2, 0.2), 0.9, other.tobytes())
    from photospaces.core import naming
    faces = [marion, marion, one, one, two, two]
    cache.put([(e, [f, stranger] if k < 3 else [f]) for k, (e, f) in enumerate(zip(elements, faces))])
    index = library.faces
    # Grouped as at a stricter threshold: these made-up faces are exactly at 0.5.
    keys = [(p, k) for p, k, _ in cache.everything()]
    of = {(e.path, 0): 1 + k // 2 for k, e in enumerate(elements[:6])}
    index.take(cache.generation, {key: of.get(key, 0) for key in keys})
    source = FacesSource("unnamed")
    source.elements(library)
    lucie = DEPICTIVE.identify_new(library, tags([m for m in index.members(library) if m.likeness == 1]), "Marion")
    opened = FacesSource("unnamed")  # Chosen again.

    def shown(source):
        return [(g.value[0], g.title, len(g.elements)) for g in source.groups(source.elements(library))]
    near = "Visages semblables · ressemblent à Marion"
    assert shown(opened) == [(2, near, 2), (3, near, 2), (0, "Visages semblables", 3)]
    said = [[(v.action, v.argument, v.label) for v in offers(opened, g.elements)]
            for g in opened.groups(opened.elements(library))]
    aside = ("unidentify", "", "Non identifiés")
    assert said == [[("confirm_person", lucie.id, "C'est Marion"), aside]] * 2 + [[aside]]
    DEPICTIVE.not_her(library, tags([m for m in index.members(library) if m.likeness == 2]), lucie.id)
    assert [g for g, _, _ in shown(opened)] == [2, 3, 0]  # Nothing moves while she works.
    again = shown(FacesSource("unnamed"))
    assert dict((g, t) for g, t, _ in again) == {0: "Visages semblables", 2: "Visages semblables", 3: near}
    REMOVABLE.delete(library, [lucie.id])
    assert {t for _, t, _ in shown(opened)} == {"Visages semblables"}
