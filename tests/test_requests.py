"""Requests in one's own words (« ! »): what the rules understand, and say they do not."""

from datetime import date

import pytest

from photospaces.core.search import (
    All, CollectionCriterion, DateCriterion, Not, PersonCriterion, TagCriterion, ThingCriterion,
)
from photospaces.presentation.actions import ACTIONS, ActionContext
from photospaces.presentation.requests import Dates, Kinds, Names, Ratings, Requests

PEOPLE = ("Lucie", "Paul", "Mamie", "Jean-Marc", "Marion")
PLACES = ("Granville", "Cancale", "Bretagne", "Honfleur", "Italie")
EVENTS = ("Anniversaire de Lucie", "Mariage de Paul", "Noël")
THINGS = ("bateau", "chien", "oiseau", "plage", "montagne")
ALBUMS = ("Pour Mamie", "Été 2019")


def keyed(names):
    return tuple((n.lower(), n) for n in names)


CONTEXT = ActionContext(checked=3, albums=keyed(ALBUMS), everyone=keyed(PEOPLE), places=keyed(PLACES),
                        events=keyed(EVENTS), things=keyed(THINGS))
NAMED = ([(n, PersonCriterion(n, n)) for n in PEOPLE] + [(n, TagCriterion(n, n)) for n in PLACES]
         + [(n, TagCriterion(n, n, "Happened.events", "Événement", "events")) for n in EVENTS]
         + [(n, CollectionCriterion(n, n)) for n in ALBUMS] + [(n, ThingCriterion(n, n)) for n in THINGS])


def read(text, **more):
    readers = [Names(NAMED, ["Chat"]), Dates(date(2026, 12, 30)), Kinds(), Ratings()]
    return Requests(readers, CONTEXT, **more).read(text)


@pytest.mark.parametrize("text, subject", [
    ("les photos de Lucie à Granville en 2023", "Lucie · Granville · 2023"),
    ("les fotos de lucie a granvile", "Lucie · Granville"),  # Slips of the finger.
    ("montre-moi Paul et Marion ensemble", "Paul et Marion"),
    ("Paul ou Marion à Cancale", "Paul · Marion · Cancale"),
    ("je voudrais revoir les photos du mariage de Paul", "Mariage de Paul"),  # Not Paul as well.
    ("où sont mes photos de bateaux ?", "bateau"),
    ("tout ce qu'on a pris en août 2020 en Bretagne", "Bretagne · août 2020"),
    ("mes plus belles photos de Marion", "Marion · ★★★"),
    ("les vidéos de Lucie", "Lucie · Vidéos"),
    ("Lucie sans Paul", "Lucie · sans Paul"),
    ("les photos prises à Honfleur", "Honfleur"),
    ("montre celles où on était en Italie", "Italie"),  # Looked for, not said of the photos.
    ("Jean-Marc, l'été dernier", "Jean-Marc · été 2026"),
    ("entre 2015 et 2018", "2015 – 2018"),
    ("photos du 14 juillet 2024", "14 juillet 2024"),
    ("l'année dernière à la montagne", "montagne · 2025"),
])
def test_which_photos(text, subject):
    found = read(text)
    assert (found.subject, found.invocation, found.unread, found.notes) == (subject, None, (), ())


@pytest.mark.parametrize("text, subject, action, argument", [
    ("un diaporama des photos de Mamie", "Mamie", "slideshow", ""),
    ("imprime les photos de Lucie en Italie", "Lucie · Italie", "print", ""),
    ("fais un PDF de l'anniversaire de Lucie", "Anniversaire de Lucie", "pdf", ""),
    ("mets ces photos dans l'album Pour Mamie", "", "album_add", "pour mamie"),
    ("ajoute les photos de Paul à Cancale à l'album Été 2019", "Paul · Cancale", "album_add", "été 2019"),
    ("crée un album Vacances avec les photos de Cancale", "Cancale", "album_new", "Vacances"),
    ("crée un album avec les photos de Lucie", "Lucie", "album_new", ""),  # Its name will be asked.
    ("nouvel album « Les fleurs de Marion »", "", "album_new", "Les fleurs de Marion"),
    ("ces photos ont été prises à Honfleur", "", "locate", "honfleur"),
    ("là c'était à Cancale", "", "locate", "cancale"),
    ("c'est Marion sur ces photos", "", "person_on", "marion"),
    ("c'est l'anniversaire de Lucie", "", "event", "anniversaire de lucie"),
    ("donne trois étoiles à ces photos", "", "rate", "3"),
    ("enlève les étoiles", "", "rate", "0"),
    ("elles sont trop sombres, arrange-les", "", "correct", ""),
    ("tourne-la à gauche", "", "turn_left", ""),
    ("mets les photos de Paul en noir et blanc", "Paul", "effect", "bw"),
    ("oups, reviens en arrière", "", "undo", ""),
    ("agrandis le texte", "", "bigger", ""),
])
def test_what_to_do(text, subject, action, argument):
    found = read(text)
    assert (found.subject, found.invocation.action, found.invocation.argument, found.unread) == \
        (subject, action, argument, ())


def test_what_is_not_understood_is_said():
    assert read("les photos floues de Paul").unread == ("floues",)
    found = read("Paul à gauche")  # No verb: nothing is turned.
    assert found.invocation is None and found.unread == ("gauche",)
    assert not read("quel temps fera-t-il demain ?").understood
    assert read("ajoute-les à l'album Voyages").unread == ("Voyages",)
    assert "un album que je connaisse" in read("ajoute-les à l'album Voyages").notes[0]
    assert "quelle année" in read("Lucie en juillet").notes[0]
    assert "« Chat »" in read("les chats de Mamie").notes[0]  # A word known, said of no photo yet.
    assert "pas une date" in read("31 février 2020").notes[0]
    c_est = read("c'est Paul en 2019")  # Of the photos designated, never of all those of 2019.
    assert c_est.criteria == () and c_est.unread == ("2019",)


@pytest.mark.parametrize("text", [
    "supprime toutes les photos de Paul", "jette les photos floues", "vide la corbeille", "efface tout",
    "envoie un mail à Lucie", "mets ces photos sur Facebook",
])
def test_nothing_is_thrown_away_nor_sent(text):
    found = read(text)
    assert found.refused and not found.criteria and found.invocation is None


def test_no_action_that_throws_away_can_be_asked():
    assert all(not s.said for s in ACTIONS if s.id in ("trash", "empty_trash", "delete", "restore_all"))


def test_what_is_not_offered_is_not_understood():
    found = read("un diaporama de Lucie", offered=lambda spec, described: False)
    assert found.invocation is None and found.subject == "Lucie"


def test_the_criteria():
    together, out = read("Paul et Marion sans Lucie").criteria
    assert isinstance(together, All) and isinstance(out, Not)
    assert read("été 2019").criteria == (CollectionCriterion("Été 2019", "Été 2019"),)  # Its name first.
    assert read("été 2018").criteria == (
        DateCriterion(date(2018, 6, 21), date(2018, 9, 20), "été 2018", "Période"),)
    assert read("hiver 2018").criteria[0].end == date(2019, 3, 19)
