"""Online services (docs/05, « Services en ligne »): a short list the
person keeps, like Firefox's search engines; each service is an object
that says what it accepts and what it sends, and gives candidates back.
Nothing leaves the machine without the person knowing: the interface warns
before each sending, unless she ticked « Ne plus me prévenir » for that
service (kept on the device, not in the universe). A name of a person is
never sent.

The network is reached through ``fetch(url, headers) -> bytes``, given by
the application (tests give their own: they never go online).

No Qt.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

Fetch = Callable[[str, dict], bytes]
AGENT = "PhotoSpaces/0.1 (photothèque de bureau)"  # Generic: nothing about the person.


def fetch_url(url: str, headers: dict, timeout: float = 15) -> bytes:
    """The network, for real (in a worker thread: it waits)."""
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, **headers})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


@dataclass(frozen=True)
class Candidate:
    """What a service found: a place, with where it is in the world."""

    name: str
    label: str  # As the person chooses it: « Cancale, Ille-et-Vilaine, Bretagne, France ».
    latitude: float | None = None
    longitude: float | None = None
    # From the country down: (name, level), level one of core/places.LEVELS, or « » (a place
    # of its own, a monument); the candidate itself last.
    chain: tuple[tuple[str, str], ...] = ()
    refs: dict = field(default_factory=dict, hash=False)  # « wikidata »: « Q… », « osm »: « relation/… ».


class OnlineService:
    """A service: ``accepts`` what kind of data (« place-name »), ``sends``
    what (said in the warning), ``to`` whom."""

    key = ""
    name = ""
    accepts = ""
    sends = ""
    to = ""

    def __init__(self, fetch: Fetch = fetch_url) -> None:
        self.fetch = fetch

    def search(self, text: str) -> list[Candidate]:
        raise NotImplementedError

    def warning(self, text: str) -> str:
        return f"« {text} » va être envoyé à {self.to}. {self.sends}"


# Nominatim's address parts, by our level; the first found of each wins.
_LEVELS = (("country", ("country",)), ("region", ("state",)), ("county", ("county",)),
           ("town", ("city", "town", "village", "municipality", "hamlet")))
_SETTLEMENTS = {"city", "town", "village", "municipality", "hamlet", "administrative",
                "country", "state", "county"}


class Nominatim(OnlineService):
    """OpenStreetMap's search by name (free, no account; one request at a time)."""

    key = "nominatim"
    name = "OpenStreetMap (Nominatim)"
    accepts = "place-name"
    sends = "Seul le nom tapé part, jamais une photo."
    to = "OpenStreetMap (nominatim.openstreetmap.org)"
    url = "https://nominatim.openstreetmap.org/search"

    def search(self, text: str) -> list[Candidate]:
        query = urllib.parse.urlencode({"q": text, "format": "jsonv2", "addressdetails": 1,
                                        "extratags": 1, "limit": 8, "accept-language": "fr"})
        found = json.loads(self.fetch(f"{self.url}?{query}", {"Accept-Language": "fr"}))
        return [c for c in map(self.candidate, found) if c is not None]

    @staticmethod
    def candidate(item: dict) -> Candidate | None:
        address = item.get("address") or {}
        chain = []
        for level, keys in _LEVELS:
            value = next((address[k] for k in keys if address.get(k)), None)
            if value and (not chain or chain[-1][0] != value):
                chain.append((value, level))
        name = item.get("name") or (chain[-1][0] if chain else "")
        if not name:
            return None
        if item.get("addresstype") not in _SETTLEMENTS and (not chain or chain[-1][0] != name):
            chain.append((name, ""))  # A place of its own: a monument, a beach, a house.
        refs = {}
        if (item.get("extratags") or {}).get("wikidata"):
            refs["wikidata"] = item["extratags"]["wikidata"]
        if item.get("osm_type") and item.get("osm_id"):
            refs["osm"] = f"{item['osm_type']}/{item['osm_id']}"
        try:
            lat, lon = float(item["lat"]), float(item["lon"])
        except (KeyError, TypeError, ValueError):
            lat = lon = None
        label = ", ".join(n for n, _ in reversed(chain))
        return Candidate(name, label or item.get("display_name", name), lat, lon, tuple(chain), refs)


class BrowserService(OnlineService):
    """A service the person's browser opens (like a Firefox search engine):
    nothing comes back into the application."""

    def address(self, **values) -> str:
        raise NotImplementedError


class Wikipedia(BrowserService):
    """The French article of a subject: by its Wikidata identifier if it has
    one (Wikidata sends the browser to the linked article), else a search."""

    key = "wikipedia"
    name = "Wikipédia"
    accepts = "subject"
    sends = "Votre navigateur s'ouvre sur l'article ; seul ce nom part."
    to = "Wikipédia (fr.wikipedia.org)"

    def address(self, name: str = "", wikidata: str = "", **_) -> str:
        if wikidata:
            return f"https://www.wikidata.org/wiki/Special:GoToLinkedPage/frwiki/{urllib.parse.quote(wikidata)}"
        return "https://fr.wikipedia.org/w/index.php?" + urllib.parse.urlencode({"search": name})


class OpenStreetMapMap(BrowserService):
    """A place on OpenStreetMap's map."""

    key = "osm-map"
    name = "OpenStreetMap"
    accepts = "coordinates"
    sends = "Votre navigateur s'ouvre sur la carte ; seules ces coordonnées partent."
    to = "OpenStreetMap (openstreetmap.org)"

    def address(self, latitude: float = 0, longitude: float = 0, **_) -> str:
        return (f"https://www.openstreetmap.org/?mlat={latitude:.5f}&mlon={longitude:.5f}"
                f"#map=14/{latitude:.5f}/{longitude:.5f}")


class OpenStreetMapTiles(OnlineService):
    """The images of the map view (Qt Location's OpenStreetMap plugin draws them): asked
    for the region looked at, kept in the application's cache."""

    key = "osm-tiles"
    name = "OpenStreetMap"
    accepts = "map-tiles"
    sends = ("Les images de la carte sont demandées pour la région que vous regardez : "
             "aucune photo, aucun nom ne part.")
    to = "OpenStreetMap (tile.openstreetmap.org)"
    host = "https://tile.openstreetmap.org/"
    attribution = "© les contributeurs d'OpenStreetMap"

    def warning(self, text: str) -> str:
        return f"La carte vient d'{self.to}. {self.sends}"


class OnlineServices:
    """The person's services (built by the application, given to the page);
    ``enabled`` False: none at all (« Aucun service en ligne »)."""

    def __init__(self, services: list[OnlineService], enabled: bool = True) -> None:
        self.services = list(services)
        self.enabled = enabled

    def __iter__(self):
        return iter(self.services if self.enabled else ())

    def for_data(self, accepts: str) -> OnlineService | None:
        """The service chosen for a kind of data: the first that accepts it."""
        return next((s for s in self if s.accepts == accepts), None)


def the_services(enabled: bool = True) -> OnlineServices:
    """Those the application offers to begin with."""
    return OnlineServices([Nominatim(), Wikipedia(), OpenStreetMapMap(), OpenStreetMapTiles()], enabled)
