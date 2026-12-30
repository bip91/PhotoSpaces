"""What an outside assistant can ask, one class a tool: what it says of itself, what it
is given, how much the person must have allowed for it."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from photospaces.core.commented import brief
from photospaces.core.elements import Element
from photospaces.core.library import Library
from photospaces.core.search import KIND_LABELS_FR, MONTHS_FR
from photospaces.core.tags import TAGGED

from .permission import COUNT, READ, Permission
from .session import Refused, Session

MOST = 50  # Photos described at once.


def _photos(n: int) -> str:
    return "aucune photo" if not n else f"{n} photo{'s' if n > 1 else ''}"


def _allow(session: Session, needs: Permission) -> None:
    allowed = session.allowed()
    if not allowed.allows(needs):
        what = "La personne n'a permis que de compter : ni noms, ni lieux, ni dates" if allowed.rank else \
            "Cette photothèque n'est pas ouverte aux assistants"
        raise Refused(f"{what}. Elle seule peut le changer, dans l'application : "
                      "« Que faire ? », puis « Assistant extérieur… ».")


class Tool:
    name = ""
    title = ""
    description = ""
    needs: Permission = COUNT
    properties: dict = {}
    required: tuple[str, ...] = ()

    def described(self) -> dict:
        return {"name": self.name, "title": self.title, "description": self.description,
                "inputSchema": {"type": "object", "properties": self.properties,
                                "required": list(self.required), "additionalProperties": False},
                "annotations": {"readOnlyHint": True, "openWorldHint": False}}

    def call(self, session: Session, given: dict) -> str:
        """Its answer; ``Refused`` if it is not allowed, or badly asked."""
        _allow(session, self.needs)
        if missing := [k for k in self.required if k not in given]:
            raise Refused(f"Il manque : {', '.join(missing)}.")
        if extra := set(given) - set(self.properties):
            raise Refused(f"Inconnu : {', '.join(sorted(extra))}.")
        for key, value in given.items():
            wanted = self.properties[key]
            if not isinstance(value, {"string": str, "integer": int}[wanted["type"]]) or isinstance(value, bool):
                raise Refused(f"« {key} » : valeur non comprise.")
            if "enum" in wanted and value not in wanted["enum"]:
                raise Refused(f"« {key} » : {', '.join(wanted['enum'])}.")
        return self.run(session, **given)

    def run(self, session: Session, **given) -> str:
        raise NotImplementedError


HANDLE = {"type": "string", "description": "Un résultat déjà trouvé (« r1 »)"}


class Find(Tool):
    name = "chercher"
    title = "Chercher et compter des photos"
    description = ("Cherche des photos à partir de quelques mots en français : personnes, lieux, événements, albums, "
                   "objets, dates (« 2023 », « juillet 2019 », « entre 2015 et 2018 », « l'été dernier »), « vidéos », "
                   "« deux étoiles », « sans Paul ». Répond par un nombre et un résultat (« r1 ») à réutiliser, "
                   "et dit les mots qui n'ont pas été compris, donc ignorés. « toutes les photos » : tout. Pour une personne, "
                   "seules comptent les photos où elle a été nommée : l'application peut en montrer d'autres, où elle "
                   "croit la reconnaître.")
    properties = {"demande": {"type": "string", "description": "« les photos de Lucie à Granville en 2023 »"},
                  "dans": {**HANDLE, "description": "Chercher seulement dans ce résultat (« r1 »)"}}
    required = ("demande",)

    def run(self, session: Session, demande: str, dans: str = "") -> str:
        request, handle, n = session.find(demande, dans)
        unread = f"Pas compris : {', '.join(f'« {w} »' for w in request.unread)}." if request.unread else ""
        if not handle:
            return " ".join(filter(None, ["Rien de compris sur les photos à chercher.", unread, *request.notes]))
        what = f"{request.subject} : " if request.criteria else ""
        return " ".join(filter(None, [f"{what}{_photos(n)}, résultat {handle}.", unread, *request.notes]))


def _people(library: Library, elements: Iterable[Element]) -> dict[str, list[str]]:
    """Who the person said is on each photo, by name."""
    names, found = {p.id: p.name for p in library.people}, {}
    for link in library.engine.links_from((TAGGED,), [e.id for e in elements]):
        if link.target in names and names[link.target] not in found.setdefault(link.source, []):
            found[link.source].append(names[link.target])
    return found


class Spread(Tool):
    """How the photos of a result are spread; what names something asks more."""

    name = "repartir"
    title = "Répartir un résultat"
    description = ("Compte les photos d'un résultat par année, mois, type de fichier, note, personne, lieu ou "
                   "événement. Avec l'accord « compter seulement » : type et note.")
    ways = {"type": COUNT, "note": COUNT, "annee": READ, "mois": READ, "personne": READ, "lieu": READ,
            "evenement": READ}
    properties = {"resultat": HANDLE, "par": {"type": "string", "enum": list(ways)}}
    required = ("resultat", "par")

    def run(self, session: Session, resultat: str, par: str) -> str:
        _allow(session, self.ways[par])
        library, elements = session.library, session.elements(resultat)
        found = getattr(self, f"_{par}")(library, elements)
        lines = [f"{name} : {n}" for name, n in found]
        return "\n".join(lines) if lines else "Rien n'est dit de ces photos à ce sujet."

    def _type(self, library, elements):
        return Counter(KIND_LABELS_FR[e.kind] for e in elements).most_common()

    def _note(self, library, elements):
        found = Counter(library.stars(e.path) for e in elements)
        return [(f"{n} étoile{'s' if n > 1 else ''}" if n else "sans étoile", found[n]) for n in sorted(found, reverse=True)]

    def _annee(self, library, elements):
        return sorted(Counter(str(e.date.year) for e in elements).items())

    def _mois(self, library, elements):
        found = Counter((e.date.year, e.date.month) for e in elements)
        return [(f"{MONTHS_FR[m - 1]} {y}", n) for (y, m), n in sorted(found.items())]

    def _personne(self, library, elements):
        return Counter(name for names in _people(library, elements).values() for name in names).most_common()

    def _lieu(self, library, elements):
        located = library.places.located()
        return Counter(library.places.title(located[e.id]) for e in elements if e.id in located).most_common()

    def _evenement(self, library, elements):
        said = library.events.said()
        return Counter(library.events.title(s) for e in elements for s in said.get(e.id, ())).most_common()


class Describe(Tool):
    name = "decrire"
    title = "Décrire les photos d'un résultat"
    description = (f"Dit de chaque photo d'un résultat, par date : nom du fichier, jour, lieu, personnes, événements, "
                   f"étoiles, début du commentaire. {MOST} à la fois au plus. Jamais l'image ni son dossier.")
    needs = READ
    properties = {"resultat": HANDLE,
                  "debut": {"type": "integer", "description": "À partir de la combientième (1 : la première)", "minimum": 1},
                  "nombre": {"type": "integer", "description": "Combien (20 par défaut)", "minimum": 1, "maximum": MOST}}
    required = ("resultat",)

    def run(self, session: Session, resultat: str, debut: int = 1, nombre: int = 20) -> str:
        library, elements = session.library, session.elements(resultat)
        first, nombre = max(1, debut), min(MOST, max(1, nombre))
        shown = elements[first - 1:first - 1 + nombre]
        if not shown:
            return "Aucune photo à cet endroit du résultat."
        people, located, events = _people(library, shown), library.places.located(), library.events.said()
        lines = []
        for i, e in enumerate(shown, first):
            place = library.places.title(located[e.id]) if e.id in located else ""
            obj = library.engine.get(e.id)
            comment = brief(obj.attributes.get("comment") or "") if obj is not None else ""
            lines.append(" · ".join(filter(None, [
                f"{i}. {e.name}", f"{e.date.day} {MONTHS_FR[e.date.month - 1]} {e.date.year}", place,
                ", ".join(people.get(e.id, ())),
                ", ".join(library.events.title(s) for s in sorted(events.get(e.id, ()))),
                "★" * library.stars(e.path), f"« {comment} »" if comment else ""])))
        return "\n".join([f"{first} à {first + len(shown) - 1} sur {len(elements)} :", *lines])


class Known(Tool):
    name = "noms"
    title = "Les noms connus"
    description = "Les personnes, lieux, événements ou albums que la photothèque connaît."
    needs = READ
    properties = {"sorte": {"type": "string", "enum": ["personnes", "lieux", "evenements", "albums"]}}
    required = ("sorte",)

    def run(self, session: Session, sorte: str) -> str:
        library = session.library
        names = {"personnes": lambda: [p.name for p in library.people],
                 "lieux": lambda: [library.places.title(p.id) for p in library.places],
                 "evenements": lambda: [library.events.title(e.id) for e in library.events],
                 "albums": lambda: [c.name for c in library.collections if c.is_album]}[sorte]()
        return "\n".join(sorted(names, key=str.casefold)) or "Aucun pour l'instant."


TOOLS: tuple[Tool, ...] = (Find(), Spread(), Describe(), Known())

__all__ = ["TOOLS", "Tool"]
