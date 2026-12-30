"""Long work cut in steps (core/ahead): prepared a little at a time, dropped
and taken up again, it gives what is worked out at once."""

import pytest

pytest.importorskip("numpy")

from photospaces.core import naming  # noqa: E402
from photospaces.core.ahead import Ahead, whole  # noqa: E402
from photospaces.core.evident import Evident  # noqa: E402
from photospaces.core.faces import FaceCache  # noqa: E402
from photospaces.core.naming import FaceIndex  # noqa: E402

from test_faces import faces_library, person, said  # noqa: E402


def test_work_goes_on_from_where_it_was_and_begins_again_when_things_change():
    begun = []

    def two():
        yield
        yield
        return 3

    def steps():
        begun.append(1)
        return two()
    ahead = Ahead()
    assert whole(steps()) == 3 and len(begun) == 1
    assert ahead.work("a", steps, 0.0) is False  # No time: nothing done.
    assert ahead.work("a", steps, 1.0) is True and len(begun) == 2
    ahead.work("a", steps, 0.0)
    ahead.work("b", steps, 0.0)
    assert len(begun) == 4  # Something changed: begun again.


def shown(index, library):
    return [(m.key, m.state, m.person, m.likeness, m.proposal and m.proposal.subject) for m in index.members(library)]


def test_faces_prepared_a_step_at_a_time_are_those_read_at_once(photos, monkeypatch):
    monkeypatch.setattr(naming, "AT_ONCE", 1)
    monkeypatch.setattr(naming, "STEP", 1)
    cache = FaceCache()
    library, elements = faces_library(photos, cache)
    cache.put([(e, [f]) for e, f in zip(elements, person(20, len(elements), spread=0.1))])
    index = library.faces
    said(library, elements, "Lucie", 0)
    assert index.behind(library)
    named = False
    for step in range(1000):
        if index.prepare(library, 1e-9):
            break
        if step == 4:  # Named while it is being prepared.
            named = said(library, elements, "Lucie", 1)
        if step == 8:  # Asked before it is ready.
            shown(index, library)
    assert named and not index.behind(library)
    assert shown(index, library) == shown(FaceIndex(cache), library)
    assert "named" in {m.state for m in index.members(library)}


def test_faces_taken_away_and_added_at_once_are_followed():
    faces = [f for seed in range(5) for f in person(seed + 60, 12, spread=0.8)]

    def of(evident, named):
        return [(i, p, round(s, 4)) for i, p, s in evident.among(named)]
    followed, anew = Evident(), Evident()
    followed.start(faces)
    anew.start(faces)
    of(followed, {"a": list(range(9)), "b": list(range(12, 20))})
    after = {"a": [0, 2, 3, 4, 5, 6, 7, 8, 10], "b": [12, 13]}
    assert of(followed, after) == of(anew, after) != []
