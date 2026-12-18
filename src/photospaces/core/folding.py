"""Text compared the way people type it: lower case, without accents."""

from __future__ import annotations

import unicodedata


def fold(text: str) -> str:
    """Lower case, without accents (« Noël » → « noel »)."""
    if text.isascii():  # Most file names: ten times faster.
        return text.lower()
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))
