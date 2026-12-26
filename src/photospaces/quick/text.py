"""French wording, independent of the system locale."""

from __future__ import annotations

from datetime import date

MONTHS = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)


def number(n: int) -> str:
    """1 234 with a narrow no-break space, as written in French."""
    return f"{n:,}".replace(",", " ")


def plural(n: int, singular: str, plural_form: str | None = None) -> str:
    word = singular if n <= 1 else (plural_form or singular + "s")
    return f"{number(n)} {word}"


def short_date(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"
