"""The base declarations of a photo library (Photothèque space)."""

from __future__ import annotations

from .model import Field, ObjectType, Role, Schema, Trait


def photo_schema() -> Schema:
    return Schema().add(
        # Traits.
        Trait("Named", (Field("name", "text", indexed=True),)),
        Trait("Datable", (Field("taken_at", "date", indexed=True), Field("precision")),
              verbs=("Décaler la date",)),
        Trait("Rateable", (Field("rating", "int", indexed=True),), verbs=("Préférée",)),
        # A saved search: its criteria (as the search bar stores them) and
        # what it searches before them.
        Trait("Searching", (Field("query", "list"), Field("base"))),
        # An edit recipe: operations applied when shown, never to the original.
        Trait("Editable", (Field("recipe", "list"),)),
        # « Derniers ajouts »: files copied in the last ``days`` days.
        Trait("Recency", (Field("days", "int"),)),
        # ``path``: relative to the volume's root, POSIX separators.
        Trait("Stored", (Field("path"), Field("fingerprint", indexed=True), Field("size", "int"))),
        Trait("Classifying", (Field("roles", "list"),), verbs=("Renommer", "Déplacer")),
        Trait("Person", (Field("born", "date", indexed=True), Field("died", "date"),
                         Field("full_name")),
              verbs=("Toutes ses photos", "Sa frise")),
        Trait("Depicts", verbs=("Âge sur la photo", "Qui d'autre ?")),
        Trait("Place", (Field("latitude", "real"), Field("longitude", "real")),
              verbs=("Voir sur la carte",)),
        Trait("Located", verbs=("Voir sur la carte",)),
        # Types.
        ObjectType("Element"),
        ObjectType("Media", "Element", ("Datable", "Rateable")),
        ObjectType("Photo", "Media", ("Editable",)),
        ObjectType("Video", "Media"),
        ObjectType("Document", "Element"),
        # Physical: a file represents an element and is on a volume.
        ObjectType("File", None, ("Stored",)),
        ObjectType("Volume", None, ("Named",)),
        ObjectType("Subject", None, ("Named", "Classifying")),
        ObjectType("Tag", "Subject"),
        ObjectType("Container", None, ("Named",)),
        ObjectType("Album", "Container"),
        ObjectType("SavedSearch", "Container", ("Searching",)),
        ObjectType("Trash", "Container"),
        # The space's standard containers (step 6): what the left column lists.
        ObjectType("Everything", "Container"),
        ObjectType("Selection", "Container"),
        ObjectType("Recent", "Container", ("Recency",)),
        # The universe is the person's, the same from all their devices; it
        # holds the spaces, each oriented to an activity (docs/05, A11).
        ObjectType("Universe", None, ("Named",)),
        ObjectType("Space", None, ("Named",)),
        ObjectType("PhotoLibrary", "Space"),  # « Photothèque »: the first kind of space.
        # Roles carried by subject nodes.
        Role("Personne", "Person", "Depicts"),
        Role("Lieu", "Place", "Located"),
    )
