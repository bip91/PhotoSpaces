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

from collections.abc import Iterable

from .faces import Face, signatures

EVIDENT = 0.55  # Alike at least so much to the person (the mean of her faces it is most alike to).
MARGIN = 0.20  # And so much more than to anyone else.
BEST = 3  # Her faces it is most alike to: she changes with age, light, glasses.


class Evident:
    """How much each face found is alike to each person named. A person's
    likenesses are kept until her named faces change: naming one works out
    hers alone."""

    def __init__(self) -> None:
        self._generation: int | None = None
        self._matrix = None
        self._alike: dict[str, tuple[tuple[int, ...], object]] = {}

    def among(self, generation: int, faces: list[Face], named: dict[str, list[int]]
              ) -> Iterable[tuple[int, str, float]]:
        """(face, person, how much alike) for each face evidently someone, the
        surest first. ``named``: the faces of each person (indices in
        ``faces``), as the person said; they come out as well."""
        import numpy as np
        if not named or not faces:
            return []
        if generation != self._generation:
            self._generation, self._matrix, self._alike = generation, signatures(faces), {}
        for person in self._alike.keys() - named.keys():
            del self._alike[person]
        for person, hers in named.items():
            key = tuple(sorted(hers))
            if person not in self._alike or self._alike[person][0] != key:
                scores = self._matrix @ self._matrix[list(key)].T
                if len(key) > BEST:
                    scores = np.partition(scores, len(key) - BEST, axis=1)[:, -BEST:]
                self._alike[person] = key, scores.mean(axis=1)
        people = list(named)
        table = np.stack([self._alike[p][1] for p in people])
        first = table.argmax(axis=0)
        best = table.max(axis=0)
        others = table.copy()
        others[first, np.arange(table.shape[1])] = -1
        second = np.maximum(others.max(axis=0), 0)  # Nobody else named: as if alike to none.
        sure = np.nonzero((best >= EVIDENT) & (best - second >= MARGIN))[0]
        return [(int(i), people[first[i]], float(best[i])) for i in sure[np.argsort(-best[sure], kind="stable")]]
