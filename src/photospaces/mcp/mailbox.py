"""Where an outside assistant leaves what it proposes, and the application what the person
answered: a small file beside the universe (``assistant.sqlite``). The assistant's side has
no other way to act: the application checks the proposal, shows it, and does it itself if
the person says yes. One at a time: nobody is flooded with questions.

No Qt."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

FILE = "assistant.sqlite"

# Where a proposal stands: asked for, on the screen, agreed to and being done; then what came of it.
ASKED, SHOWN, DOING = WAITING = ("asked", "shown", "doing")
DONE, NOTHING, REFUSED, FAILED, CLOSED = "done", "nothing", "refused", "failed", "closed"

GESTURES = ("Rateable.rate", "Locatable.locate", "Locatable.locate_new", "Member.add", "Member.add_to_new")
"""What may be proposed (keys of core/catalogue): said of photos, undone in one step. Never a file."""


class Proposed(NamedTuple):
    id: int
    gesture: str
    given: dict
    objects: tuple[str, ...]  # The photos, by their identities.
    subject: str  # How they were found: « Lucie · 2023 ».


class Mailbox:
    def __init__(self, data_dir: Path) -> None:
        self.file = Path(data_dir) / FILE

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.file, timeout=5, isolation_level=None)
        db.execute("CREATE TABLE IF NOT EXISTS proposal (id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL,"
                   " state TEXT NOT NULL, gesture TEXT NOT NULL, given TEXT NOT NULL, objects TEXT NOT NULL,"
                   " subject TEXT NOT NULL)")
        return db

    # -- the assistant's side ----------------------------------------------------------------

    def ask(self, gesture: str, given: dict, objects: Sequence[str], subject: str) -> int | None:
        """Its number; None if another one waits for its answer."""
        with closing(self._open()) as db:
            made = db.execute(
                "INSERT INTO proposal (at, state, gesture, given, objects, subject) SELECT ?, ?, ?, ?, ?, ?"
                " WHERE NOT EXISTS (SELECT 1 FROM proposal WHERE state IN (?, ?, ?))",
                (time.time(), ASKED, gesture, json.dumps(given), json.dumps(list(objects)), subject, *WAITING))
            return made.lastrowid if made.rowcount == 1 else None

    def state(self, id_: int) -> str | None:
        with closing(self._open()) as db:
            row = db.execute("SELECT state FROM proposal WHERE id = ?", (id_,)).fetchone()
        return row[0] if row else None

    def withdraw(self, id_: int) -> bool:
        """Nobody took it: taken back. False if it was shown meanwhile."""
        return self._move(id_, ASKED, CLOSED)

    # -- the application's side ----------------------------------------------------------------

    def take(self) -> Proposed | None:
        """What waits, now shown to the person; by this application alone."""
        if not self.file.is_file():
            return None
        with closing(self._open()) as db:
            row = db.execute("SELECT id, gesture, given, objects, subject FROM proposal WHERE state = ? LIMIT 1",
                             (ASKED,)).fetchone()
        if row is None or not self._move(row[0], ASKED, SHOWN):
            return None
        return Proposed(row[0], row[1], json.loads(row[2]), tuple(json.loads(row[3])), row[4])

    def answer(self, id_: int, state: str) -> bool:
        """What came of it; False if it no longer waited."""
        return self._move(id_, SHOWN, state)

    def finish(self, id_: int, state: str) -> None:
        """Agreed to (``DOING``), and now over."""
        self._move(id_, DOING, state)

    def clear(self) -> None:
        """Those left from before (the application stopped): nothing will be done of them."""
        if self.file.is_file():
            with closing(self._open()) as db:
                db.execute("UPDATE proposal SET state = ? WHERE state IN (?, ?, ?)", (CLOSED, *WAITING))

    def _move(self, id_: int, before: str, after: str) -> bool:
        with closing(self._open()) as db:
            return db.execute("UPDATE proposal SET state = ? WHERE id = ? AND state = ?",
                              (after, id_, before)).rowcount == 1


__all__ = ["ASKED", "CLOSED", "DOING", "DONE", "FAILED", "GESTURES", "Mailbox", "NOTHING", "Proposed", "REFUSED", "SHOWN", "WAITING"]
