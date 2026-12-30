"""How much an outside assistant may know: the person's choice, kept in her universe,
read again at each question (taken back, it holds at once)."""

from __future__ import annotations

from typing import NamedTuple

KEY = "mcp/permission"


class Permission(NamedTuple):
    rank: int  # A higher one allows what the lower ones do.
    key: str
    label: str

    def allows(self, other: Permission) -> bool:
        return self.rank >= other.rank


NONE = Permission(0, "none", "Aucun accès")
COUNT = Permission(1, "count", "Compter seulement : ni noms, ni lieux, ni dates")
READ = Permission(2, "read", "Compter et lire : noms, lieux, dates, commentaires, jamais les images")
PROPOSE = Permission(3, "propose", "Compter, lire et proposer de noter, localiser, ranger dans un album : "
                                   "rien ne se fait sans votre « Oui »")
PERMISSIONS = (NONE, COUNT, READ, PROPOSE)


def permission(key: str | None) -> Permission:
    """By its key; anything unknown allows nothing."""
    return next((p for p in PERMISSIONS if p.key == key), NONE)


__all__ = ["COUNT", "KEY", "NONE", "PERMISSIONS", "PROPOSE", "READ", "Permission", "permission"]
