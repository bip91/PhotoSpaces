"""The faces that are evidently someone (docs/05, A16; decided 2026-12-28):
recognised without asking, never written as the person's word. A computation:
it is worked out again from the faces the person named, and from those alone,
so a mistake never leads to another.

Alike is not enough: a stranger looks like someone too. A face is evidently
Lucie when it is alike to her best faces (``EVIDENT``) and clearly less to
anyone else's (``MARGIN``). Measured on 1 226 faces of 43 people named: 79 %
found, none given to another of them; strangers (each person in turn taken as
not named) none, and at most 2 in 10 000 when few people are named.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from .ahead import whole
from .faces import Face, groups, signatures

EVIDENT = 0.55  # Alike at least so much to the person (the mean of her faces it is most alike to).
MARGIN = 0.20  # And so much more than to anyone else.
# A group of faces that looks like someone, not enough to say so: only to set the groups of one
# person side by side. Measured 2026-12-29 (332 groups of known people, each taken as not named):
# the right person for 83 % of those at least so much alike to someone.
NEAR = 0.45
BLOCK = 1024  # Faces compared at a time.
BEST = 3  # Her faces it is most alike to: she changes with age, light, glasses.


class Evident:
    """How much each face found is alike to each person named. Worked out
    again for what changed alone: faces found since (``add``), a person's
    faces named since; all of hers only when one is taken away."""

    def __init__(self) -> None:
        self._matrix = None
        # Of each person: her faces (indices); how much each face is alike to the ``BEST``
        # of them it is most alike to (a row each; -1: she has fewer); and their mean.
        self._alike: dict[str, tuple[frozenset[int], object, object]] = {}

    def start(self, faces: list[Face]) -> None:
        """These are the faces found; what was known is forgotten."""
        self._matrix, self._alike = signatures(faces), {}

    def add(self, faces: list[Face]) -> None:
        """More faces found, after the others."""
        import numpy as np
        if not faces:
            return
        more = signatures(faces)
        self._matrix = np.concatenate([self._matrix, more])
        for person, (hers, best, _) in self._alike.items():
            self._keep(person, hers, np.concatenate([best, whole(self._best(more, hers))]))

    def _keep(self, person: str, hers: frozenset[int], best) -> None:
        self._alike[person] = hers, best, best[:, :min(len(hers), BEST)].mean(axis=1)

    def _best(self, rows, hers: Iterable[int], best=None):
        """How much each of ``rows`` is alike to the faces ``hers`` it is most
        alike to, and to those of ``best``, already known. In steps, a block each."""
        import numpy as np
        columns = self._matrix[sorted(hers)].T
        found = np.empty((len(rows), BEST), np.float32)
        for start in range(0, len(rows), BLOCK):
            scores = rows[start:start + BLOCK] @ columns
            if best is not None:
                scores = np.concatenate([scores, best[start:start + BLOCK]], axis=1)
            every = np.arange(len(scores))
            for k in range(BEST):  # Three passes: twice as quick as a partition.
                if k >= scores.shape[1]:
                    found[start:start + BLOCK, k] = -1
                    continue
                at = scores.argmax(axis=1)
                found[start:start + BLOCK, k] = scores[every, at]
                scores[every, at] = -1
            yield
        return found

    def _follow(self, person: str, hers: frozenset[int]):
        """Her likenesses worked out, once ``hers`` are her faces; in steps."""
        import numpy as np
        before, best, _ = self._alike.get(person, (frozenset(), None, None))
        if hers != before:
            kept, more = before & hers, hers - before
            if len(kept) <= len(before) / 2:  # None yet, or most taken away.
                best, kept, more = None, frozenset(), hers
            elif kept != before:
                # Some taken away: worked out again for the faces they were among the nearest of.
                gone, best = self._matrix[sorted(before - hers)].T, best.copy()
                for start in range(0, len(best), BLOCK):
                    some = slice(start, start + BLOCK)
                    near = (self._matrix[some] @ gone).max(axis=1) >= best[some].min(axis=1) - 1e-5
                    rows = start + np.nonzero(near)[0]
                    best[rows] = yield from self._best(self._matrix[rows], kept)
            if more:
                best = yield from self._best(self._matrix, more, best)
            self._keep(person, hers, best)

    def following(self, named: dict[str, list[int]]) -> Iterator[None]:
        """What ``among`` needs, a little at a time: how much each face is alike to each person."""
        if self._matrix is None or not len(self._matrix):
            return
        for person in self._alike.keys() - named.keys():
            del self._alike[person]
        for person, hers in named.items():
            yield from self._follow(person, frozenset(hers))

    def near(self, bands: list[list[int]], never: Iterable[tuple[int, str]] = ()) -> list[tuple[str, float] | None]:
        """For each group of faces (indices), the person it is most alike to and
        how much, all its faces together; None: near nobody. ``never``: faces
        that cannot be someone (on a photo she is on already, said not to be her)."""
        import numpy as np
        people = list(self._alike)
        if not people or not bands:
            return [None] * len(bands)
        table = np.stack([self._alike[p][2] for p in people])
        row = {p: k for k, p in enumerate(people)}
        for i, person in never:
            if person in row:
                table[row[person], i] = 0
        found = []
        for band in bands:
            scores = table[:, band].mean(axis=1)
            k = int(scores.argmax())
            found.append((people[k], float(scores[k])) if scores[k] >= NEAR else None)
        return found

    def families(self, bands: list[list[int]]) -> list[list[int]]:
        """The groups of faces that look like each other (indices in ``bands``), each by its mean face."""
        import numpy as np
        means = [self._matrix[band].mean(axis=0) for band in bands]
        return groups([Face((0, 0, 1, 1), 1.0, (m / (np.linalg.norm(m) or 1)).astype(np.float32).tobytes())
                       for m in means])

    def among(self, named: dict[str, list[int]]) -> Iterable[tuple[int, str, float]]:
        """(face, person, how much alike) for each face evidently someone, the
        surest first. ``named``: the faces of each person (indices among the
        faces found), as the person said; they come out as well."""
        import numpy as np
        if not named or self._matrix is None or not len(self._matrix):
            return []
        whole(self.following(named))
        people = list(named)
        table = np.stack([self._alike[p][2] for p in people])
        first = table.argmax(axis=0)
        best = table.max(axis=0)
        others = table.copy()
        others[first, np.arange(table.shape[1])] = -1
        second = np.maximum(others.max(axis=0), 0)  # Nobody else named: as if alike to none.
        sure = np.nonzero((best >= EVIDENT) & (best - second >= MARGIN))[0]
        return [(int(i), people[first[i]], float(best[i])) for i in sure[np.argsort(-best[sure], kind="stable")]]
