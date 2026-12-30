"""The map view (presentation/maps): one point per place with coordinates, a place by hand
over its parent's area, the rest counted; where to look."""

from photospaces.core.located import LOCATABLE
from photospaces.core import Library
from photospaces.presentation.maps import map_points
from photospaces.core.online import Candidate


def library_with(photos):
    library = Library()
    library.open_folder(photos)
    return library, sorted(library.elements(), key=lambda e: e.name)


def test_points_by_place_a_place_by_hand_counted_in_the_place_it_is_in(photos):
    library, elements = library_with(photos)
    places = library.places
    cancale = Candidate("Cancale", "Cancale, Bretagne, France", 48.68, -1.85,
                        (("France", "country"), ("Bretagne", "region"), ("Cancale", "town")), {"osm": "r1"})
    LOCATABLE.locate_found(library, [elements[0].id, elements[1].id], cancale)
    town = places.find("Cancale").id
    LOCATABLE.locate_new(library, [elements[2].id], "Port de la Houle", parent=town)  # By hand, no coordinates.
    LOCATABLE.locate_new(library, [elements[3].id], "Chez Mamie")  # By hand, nothing above.
    found = map_points(library, elements)
    by_name = {p.name: p for p in found.points}
    assert set(by_name) == {"Cancale"}  # The port counts in it: drawn there, they would cover each other.
    assert len(by_name["Cancale"].elements) == 3 and not by_name["Cancale"].area
    assert found.unplaced == len(elements) - 3
    only_port = map_points(library, [elements[2]]).points[0]
    assert only_port.name == "Cancale" and only_port.area  # Somewhere in Cancale.
    latitude, longitude, zoom = found.view(800, 600)
    assert (round(latitude, 2), round(longitude, 2), zoom) == (48.68, -1.85, 12.0)  # One spot: a town's scale.


def test_the_view_holds_every_point(photos):
    library, elements = library_with(photos)
    places = library.places
    for i, (name, lat, lon) in enumerate((("Brest", 48.39, -4.49), ("Strasbourg", 48.57, 7.75))):
        LOCATABLE.locate_found(library, [elements[i].id], Candidate(name, name, lat, lon, ((name, "town"),), {"osm": name}))
    found = map_points(library, elements)
    latitude, longitude, zoom = found.view(1000, 600)
    assert 48.3 < latitude < 48.7 and abs(longitude - 1.63) < 0.01
    span = 1000 * 0.7 / 256 / 2 ** zoom * 360  # What the width shows, in degrees.
    assert abs(span - (7.75 + 4.49)) < 0.01
