"""Sites that take photos by a form only (docs/08): the application makes the zip and opens the
page in the person's browser, where she is already known; she puts it there herself. No Qt."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Site:
    key: str
    name: str
    address: str  # Says nothing of the photos.
    steps: str  # What she does there; {}: the file.
    most: int  # Bytes it takes for free: above, asked first.
    words: tuple[str, ...] = ()


SITES = (
    Site("zaclys-envoi", "Zaclys, envoi de fichiers", "https://zzz.zaclys.com/envoi,124",
         "Glissez « {} » sur la page, ou choisissez-le par « Parcourir ». Dites à qui l'envoyer : "
         "chacun reçoit un lien.", 200_000_000),
    Site("zaclys-album", "Zaclys, album", "https://zzz.zaclys.com/partage-photos-facile,a75",
         "Ouvrez votre album, puis « Ajouter dans cet album », et choisissez « {} » : "
         "les photos en sortent toutes seules.", 50_000_000),
    Site("swisstransfer", "SwissTransfer", "https://www.swisstransfer.com/fr-ch",
         "Glissez « {} » sur la page : elle vous donne un lien, ou l'envoie par courriel. "
         "Sans compte.", 50_000_000_000),
)

__all__ = ["SITES", "Site"]
