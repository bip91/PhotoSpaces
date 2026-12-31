"""Pages that take photos (presentation/links.py)."""

import pytest

from photospaces.presentation.links import FILE, GIVEN, MESSAGE, Link, Links


def test_those_given_are_whole_and_say_nothing_of_the_photos():
    assert len({link.key for link in GIVEN}) == len(GIVEN)
    assert not any(link.wrong() for link in GIVEN) and not any("{" in link.address for link in GIVEN)
    assert {link.brings for link in GIVEN} == {FILE, MESSAGE}


@pytest.mark.parametrize("address", ["", "http://a.org", "javascript:alert(1)", "file:///etc/passwd", "https://a b.org",
                                     "https://", "https://[a.org"])
def test_an_address_is_a_safe_page(address):
    assert Link("", "A", address).wrong()


def test_what_is_kept_is_only_what_the_person_said():
    kept = []
    links = Links("", kept.append)
    links.show(GIVEN[0], False)
    links.put(Link("", "Club", "https://a.org"))
    again = Links(kept[-1], kept.append)
    assert GIVEN[0] not in again.shown(FILE) and again.shown(FILE)[-1].name == "Club"
    assert GIVEN[1].name not in kept[-1]  # One we correct later is corrected for her too.
    again.drop(again.shown(FILE)[-1])
    assert [link.name for link in again] == [link.name for link in GIVEN]
    assert list(Links("{broken", kept.append)) == list(GIVEN)


def test_the_steps_take_any_words_the_person_writes():
    assert Link("", "A", "https://a.org", steps="Le {truc} : {fichier}").told("Été.zip") == "Le {truc} : Été.zip"
    assert "Été.zip" in Link("", "A", "https://a.org").told("Été.zip")
