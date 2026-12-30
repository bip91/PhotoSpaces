"""Online services (core/online): never online in the tests."""

import json

from photospaces.core.located import LOCATABLE
from photospaces.core.library import Library
from photospaces.core.online import AGENT, Nominatim, OnlineServices

CANCALE = {"name": "Cancale", "addresstype": "town", "lat": "48.676", "lon": "-1.852", "osm_type": "relation",
           "osm_id": 74823, "extratags": {"wikidata": "Q211385"},
           "address": {"town": "Cancale", "county": "Ille-et-Vilaine", "state": "Bretagne",
                       "region": "France métropolitaine", "country": "France"}}
ABBEY = {"name": "Abbaye du Mont-Saint-Michel", "addresstype": "amenity", "lat": "48.636", "lon": "-1.511",
         "osm_type": "way", "osm_id": 1, "extratags": {},
         "address": {"village": "Le Mont-Saint-Michel", "county": "Manche", "state": "Normandie", "country": "France"}}


def nominatim(answer, sent):
    def fetch(url, headers):
        sent.append(url)
        return json.dumps(answer).encode()
    return Nominatim(fetch)


def test_a_place_found_online_comes_with_where_it_is():
    sent = []
    found = nominatim([CANCALE, ABBEY], sent).search("Cancale")
    assert "q=Cancale" in sent[0] and "accept-language=fr" in sent[0]
    assert found[0].chain == (("France", "country"), ("Bretagne", "region"), ("Ille-et-Vilaine", "county"),
                              ("Cancale", "town"))
    assert found[0].label == "Cancale, Ille-et-Vilaine, Bretagne, France"
    assert found[0].refs == {"wikidata": "Q211385", "osm": "relation/74823"}
    assert found[1].chain[-2:] == (("Le Mont-Saint-Michel", "town"), ("Abbaye du Mont-Saint-Michel", ""))
    assert "PhotoSpaces" in AGENT and "@" not in AGENT  # Nothing about the person.
    assert OnlineServices([Nominatim()], enabled=False).for_data("place-name") is None


def test_a_place_found_is_put_in_its_place_in_the_base(photos):
    library = Library()
    library.open_folder(photos)
    elements = library.elements()
    places = library.places
    with library.engine.operation("Bretagne", "test"):  # Already there: found again, not made twice.
        places.new_subject("France", {"level": "country"})
    found = nominatim([CANCALE], []).search("Cancale")[0]
    change = LOCATABLE.locate_found(library, [elements[0].id], found, "nominatim")
    cancale = places.get(change.id)
    assert [p.name for p in places.chain(cancale.id)] == ["France", "Bretagne", "Ille-et-Vilaine", "Cancale"]
    assert [p.level for p in places.chain(cancale.id)] == ["country", "region", "county", "town"]
    assert len([p for p in places if p.name == "France"]) == 1
    node = library.engine.subjects[cancale.id].attributes
    assert node["refs"] == {"wikidata": "Q211385", "osm": "relation/74823"} and node["latitude"] == 48.676
    again = LOCATABLE.locate_found(library, [elements[1].id], found)  # Found again by its reference.
    assert places.located()[elements[1].id] == cancale.id and len(list(places)) == 4
    library.undo_operation(again.operation, "Annuler")
    library.undo_operation(change.operation, "Annuler")
    assert [p.name for p in places] == ["France"]  # What the search made is gone; what was there stays.


def test_a_place_named_by_hand_is_taken_up_when_found_online(photos):
    library = Library()
    library.open_folder(photos)
    elements, places = library.elements(), library.places
    LOCATABLE.locate_new(library, [elements[0].id, elements[1].id], "cancale")  # « Nouveau lieu… », by hand.
    by_hand = places.find("Cancale").id
    found = nominatim([CANCALE], []).search("Cancale")[0]
    LOCATABLE.locate_found(library, [elements[0].id], found, "nominatim")
    assert places.find("Cancale").id == by_hand and len([p for p in places if p.name.casefold() == "cancale"]) == 1
    assert [p.name for p in places.chain(by_hand)] == ["France", "Bretagne", "Ille-et-Vilaine", "cancale"]
    assert places.get(by_hand).level == "town" and set(places.tagged(by_hand)) == {elements[0].id, elements[1].id}
