"""The base declarations of a photo library (Photothèque space)."""

from __future__ import annotations

from .model import Field, LinkType, ObjectType, Role, Schema, Trait


def photo_schema() -> Schema:
    return Schema().add(
        # Traits.
        Trait("Named", (Field("name", "text", indexed=True),)),
        Trait("Datable", (Field("taken_at", "date", indexed=True, data="date", label="Date",
                                words=("date", "annee", "annees", "an", "mois", "jour")),
                          Field("precision")),
              verbs=("Décaler la date",)),
        Trait("Rateable", (Field("rating", "int", indexed=True, data="stars", label="Note",
                                 words=("note", "notes", "etoile", "etoiles", "prefere", "preferees",
                                        "favori", "favoris")),),
              verbs=("Noter",)),  # 0 to 3 stars.
        # A saved search: its criteria (as the search bar stores them) and
        # what it searches before them.
        Trait("Searching", (Field("query", "list"), Field("base"))),
        # An edit recipe: operations applied when shown, never to the original.
        Trait("Editable", (Field("recipe", "list"),)),
        # « Derniers ajouts »: files copied in the last ``days`` days.
        Trait("Recency", (Field("days", "int"),)),
        # ``path``: relative to the volume's root, POSIX separators.
        # Its folder, type and name are read from the file (a projection
        # kept by the element), not stored in the universe.
        Trait("Stored", (Field("path"), Field("fingerprint", indexed=True), Field("size", "int"),
                         Field("folder", data="path", label="Dossier",
                               words=("dossier", "dossiers", "repertoire"), stored=False),
                         Field("type", data="filetype", label="Type",
                               words=("type", "types", "format", "extension"), stored=False),
                         Field("filename", data="text", label="Nom", words=("nom", "fichier"),
                               stored=False))),
        # What a file says, read from it (core/scan, core/exif): kept in the universe, so
        # that a disk away, a phone or a share not here, still shows its photos with their
        # dates, sizes, cameras (decided 2026-12-28); the cache can be emptied, nothing of it
        # goes. ``mtime``: the file's modification time (with ``size``, to know it unchanged);
        # ``added``: when it was first seen; ``read``: its header read (the rest is then said);
        # ``derived``: the original it is a version of, as its metadata say it.
        Trait("Read", (Field("mtime", "real"), Field("added", "real"), Field("read", "bool"),
                       Field("taken", "date"), Field("width", "int"), Field("height", "int"),
                       Field("camera"), Field("derived"))),
        # ``refs``: the node's references, one per vocabulary (« categories »: « bird.n.01 »;
        # later « wikidata », « geonames »): found again whatever it is renamed (core/vocabulary).
        Trait("Classifying", (Field("roles", "list"), Field("refs", "map")), verbs=("Renommer", "Déplacer")),
        # ``born``, ``died``: no longer written (2026-12-20): a birth is an event (core/events),
        # fed and kept up to date by other tools too; read only if a universe had them.
        Trait("Person", (Field("born", "date", indexed=True), Field("died", "date"),
                         Field("full_name")),
              verbs=("Toutes ses photos", "Sa frise")),
        # Who is on it: links (``tagged``) to the people, not a stored field.
        Trait("Depicts", (Field("people", "list", data="person", label="Personne",
                                words=("personne", "personnes", "qui", "visage", "visages"),
                                stored=False),),
              verbs=("Âge sur la photo", "Qui d'autre ?")),
        # It shows people and things: one can say who and what (« Depicts » and « Shows » are then
        # given by the links). A photo, a video; not a document.
        Trait("Picturing", verbs=("Dire qui est dessus", "Dire ce qu'on y voit")),
        # A thing or a scene (core/things). ``recognised``: the first version's key (« boat »),
        # read only to be turned into a reference (``refs``) once (core/tags.Tags.tidy).
        Trait("Thing", (Field("recognised"),), verbs=("Toutes ses photos",)),
        # What it shows: links (``tagged``) to things, not a stored field.
        Trait("Shows", (Field("things", "list", data="thing", label="Objet",
                              words=("objet", "objets", "quoi", "scene", "paysage"),
                              stored=False),)),
        # A camera (core/cameras): ``model``, as its photos name it (« NIKON Z 5 »: what
        # it is found by, whatever the person calls it); ``offset``: seconds to add to
        # its clock, the person's correction. Not the device the application runs on (A11).
        Trait("Clocked", (Field("model", indexed=True), Field("offset", "int"))),
        # What took the photo: its camera, read from the header (core/cameras), not stored.
        Trait("Captured", (Field("camera", data="choice", label="Appareil",
                                 words=("appareil", "appareils", "camera", "boitier"), stored=False),)),
        # A place (core/places): ``level``, its rank in the base (« country », « region »,
        # « county », « town », or none: the person's own place, « chez Mamie »).
        Trait("Place", (Field("latitude", "real"), Field("longitude", "real"), Field("level")),
              verbs=("Voir sur la carte",)),
        # Where it was taken: links (``tagged``) to places, not a stored field.
        Trait("Located", (Field("places", "list", data="tag", label="Lieu",
                                words=("lieu", "lieux", "ou", "endroit", "ville", "pays", "region"),
                                stored=False),),
              verbs=("Voir sur la carte",)),
        # An event (core/events): its dates, if said (a genealogy imported, an event without
        # a photo); else they are read from its photos.
        Trait("Event", (Field("start", "date"), Field("end", "date")), verbs=("Toutes ses photos",)),
        # What it was taken during: links (``tagged``) to events, not a stored field.
        Trait("Happened", (Field("events", "list", data="tag", label="Événement",
                                 words=("evenement", "evenements", "occasion", "fete", "quand"),
                                 stored=False),)),
        # Step 7: what the interface offers is declared by traits (core/traits.py
        # gives each verb, filter and edit operation its trait).
        Trait("Previewable", verbs=("Voir en grand",)),
        # A face found on a photo (core/naming): a member of the views of the
        # tab « Étiquettes », not an object; its facts are its photo's links.
        Trait("Face", verbs=("Nommer", "Non identifié", "Pas cette personne", "Voir la photo")),
        Trait("Trashable", verbs=("Mettre à la corbeille",)),
        # Its collections: links (``contains``) and rules, not a stored field.
        Trait("Member", (Field("collections", "list", data="collection", label="Collection",
                               words=("collection", "collections", "album", "albums", "regle",
                                      "regles"), stored=False),),
              verbs=("Ajouter à un album", "Retirer de l'album")),
        Trait("Locatable", (Field("latitude", "real"), Field("longitude", "real"))),
        Trait("Checklist"),  # The checked photos, as a container.
        Trait("Checkable", verbs=("Cocher", "Tout cocher", "Inverser", "Tout décocher",
                                  "Voir les photos cochées")),
        # A state, not a type's: an element in the trash can only be put back
        # (or seen); its other traits wait until then (core/traits.IN_TRASH).
        Trait("Restorable", verbs=("Remettre en place",)),
        Trait("Bin", verbs=("Tout remettre en place", "Vider la corbeille")),
        Trait("Volumes", verbs=("Ouvrir un dossier",)),
        # A volume is a file system, known by what the system says of it (core/volumes:
        # « uuid:… », « net:server:/share »), never by where it is mounted.
        # ``writing``: when the universe is projected beside its photos (core/sidecar.POLICIES).
        Trait("Mounted", (Field("fs"), Field("writing"))),
        Trait("Collecting", verbs=("Enregistrer la recherche",)),
        # The views of a collection kept (docs/05 A15): one per presentation
        # (core/viewers: « slideshow », « book »), each with its settings
        # (seconds a photo, the grouping that cuts it into chapters, the
        # template). A slideshow kept is an album, and an album can have
        # several views: decided 2026-12-19. (« presentation », « seconds »,
        # « grouping »: the single view of the first days, still read.)
        # A page of the person's own (docs/05 A15, V4c): the choices it is
        # made of (core/viewers.PageLayout), not its frames.
        Trait("Laid", (Field("pattern"), Field("captions", "bool"), Field("titles", "bool"),
                       Field("margin"), Field("spacing"), Field("fill", "bool"))),
        Trait("Presented", (Field("views", "list"), Field("presentation"), Field("seconds", "int"),
                            Field("grouping")),
              verbs=("Diaporama", "Livre")),
        # Types.
        ObjectType("Element", None, ("Previewable", "Trashable", "Member", "Checkable")),
        ObjectType("Media", "Element", ("Datable", "Rateable", "Locatable", "Captured", "Picturing")),
        ObjectType("Photo", "Media", ("Editable",)),
        ObjectType("Video", "Media"),
        ObjectType("Document", "Element"),
        # Physical: a file represents an element and is on a volume.
        ObjectType("File", None, ("Stored", "Read")),
        ObjectType("Volume", None, ("Named", "Mounted")),
        ObjectType("Subject", None, ("Named", "Classifying")),
        ObjectType("Tag", "Subject"),
        ObjectType("Container", None, ("Named",)),
        ObjectType("Album", "Container", ("Presented",)),
        ObjectType("SavedSearch", "Container", ("Searching", "Presented")),
        ObjectType("Trash", "Container", ("Bin",)),
        ObjectType("PageTemplate", None, ("Named", "Laid")),
        ObjectType("Camera", None, ("Named", "Clocked")),  # Held by the universe: the person's.  # « Gabarit »: held by the space.
        # The space's standard containers (step 6): what the left column lists.
        ObjectType("Everything", "Container"),
        ObjectType("Selection", "Container", ("Checklist",)),
        ObjectType("Recent", "Container", ("Recency",)),
        # The universe is the person's, the same from all their devices; it
        # holds the spaces, each oriented to an activity (docs/05, A11).
        ObjectType("Universe", None, ("Named",)),
        ObjectType("Space", None, ("Named",)),
        ObjectType("PhotoLibrary", "Space", ("Volumes", "Collecting")),  # « Photothèque »: the first kind of space.
        # Roles carried by subject nodes.
        Role("Personne", "Person", "Depicts"),
        Role("Lieu", "Place", "Located"),
        Role("Objet", "Thing", "Shows"),
        Role("Événement", "Event", "Happened"),
        # Kinds of link (docs/05, « Réification », 1): what each goes between, what it carries.
        LinkType("holds", ("Universe", "Space"), (), (Field("as"),)),  # Composition: the space holds it.
        LinkType("represents", ("File",), ("Element",)),
        LinkType("stored_on", ("File",), ("Volume",)),
        LinkType("contains", ("Album",), ("Element",), (Field("position", "int"), Field("caption"))),
        LinkType("in_trash", ("Element",), ("Trash",),
                 (Field("volume"), Field("path"), Field("entry"), Field("stored"), Field("trashed_at"))),
        # A photo shows a subject; ``region``: where (a face: x, y, width, height in parts of the
        # photo); ``by``: what proposed it, if the person confirmed a proposal (provenance).
        LinkType("tagged", ("Element",), ("Subject",),
                 (Field("region", "list"), Field("certainty"), Field("by"))),
        LinkType("rejected", ("Element",), ("Subject",), (Field("region", "list"),)),  # « Pas Lucie ».
        LinkType("unidentified", ("Element",), ("Subject",), (Field("region", "list"),)),
        LinkType("also_in", ("Subject",), ("Subject",), classifies=True),  # « Aussi dans ».
        # Whose camera it is (core/cameras): a person, or the node « Personnes » itself
        # when she is not identified (as a face « Non identifié »).
        LinkType("owned_by", ("Camera",), ("Subject",)),
        # Who an event is about (core/events), and as what (GEDCOM's roles: « principal »,
        # « husband », « wife », « parent », « witness », « guest »): the start of the
        # genealogy. Written by the person or by other tools (a genealogy imported, another
        # space): the journal keeps who (docs/05, « openspaces »).
        LinkType("concerns", ("Subject",), ("Subject",), (Field("role"),)),
    )
