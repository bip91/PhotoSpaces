"""Long work cut in steps: a generator that yields now and then and returns
what it worked out. Done at once when its result is asked (``whole``), or
ahead of time, a little between two gestures (``Ahead``): one code for both.
No thread: with Python's one lock, seconds of work in another thread slow the
page as much, and what is read here (the universe, the library) is the main
thread's. No Qt: the application says when (quick/preparing).
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from time import perf_counter


def whole(steps: Generator):
    """The work done at once: its result."""
    while True:
        try:
            next(steps)
        except StopIteration as done:
            return done.value


class Ahead:
    """Work being done ahead of time. It keeps what it finds where it is asked
    for; begun again when ``state`` changes, it only does the rest."""

    def __init__(self) -> None:
        self._state = self._steps = None

    def work(self, state, begin: Callable[[], Generator], seconds: float) -> bool:
        """Goes on for about so long; True once there is nothing left."""
        if self._steps is None or self._state != state:
            self._state, self._steps = state, begin()
        end = perf_counter() + seconds
        while perf_counter() < end:
            if next(self._steps, self) is self:
                self._steps = None
                return True
        return False

    def drop(self) -> None:
        """Done otherwise, or no longer true."""
        self._steps = None
