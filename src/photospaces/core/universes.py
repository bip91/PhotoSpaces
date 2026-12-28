"""Which universe this device opens (decided 2026-12-28): the person's own,
or another one named, beside it, with its own data, cache and settings.

A trial on the photos of someone else (« tempo »: the backup of the person
the software is first built for), two people on one machine to try what
passes between universes, the objectspace: each a universe of its own,
never mixed with the person's. Chosen by ``--universe NAME`` or the
variable ``PHOTOSPACES_UNIVERSE``; nothing given: the person's own, as
always. ``PHOTOSPACES_DATA_DIR`` and ``PHOTOSPACES_CACHE_DIR`` still say
exactly where, above all this (tests, trials).
"""

from __future__ import annotations

import os
import re

VARIABLE = "PHOTOSPACES_UNIVERSE"
_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")


class UniverseNameError(ValueError):
    pass


def check(name: str) -> str:
    """A universe's name: lower-case letters, digits, dashes (it names folders)."""
    if not _NAME.fullmatch(name):
        raise UniverseNameError(f"nom d'univers invalide : {name!r} (lettres minuscules, chiffres, tirets)")
    return name


def chosen() -> str:
    """The universe asked for, "" for the person's own."""
    name = os.environ.get(VARIABLE, "")
    return check(name) if name else ""


def suffix() -> str:
    """What its folders' names take after the application's: « -tempo »."""
    name = chosen()
    return f"-{name}" if name else ""


def choose(name: str) -> None:
    """Open this universe from now on in this process (``--universe``)."""
    os.environ[VARIABLE] = check(name)


__all__ = ["VARIABLE", "UniverseNameError", "check", "choose", "chosen", "suffix"]
