"""Events (core/events): the categories written by hand, the person's events
in them, a photo in several, an event in another, their period."""

from datetime import date

from photospaces.core.depicted import DEPICTIVE
from photospaces.core.happened import DATABLE, HAPPENED
from photospaces.core import Library
from photospaces.core.events import EventKinds, EventsSource


def library_with(photos):
    library = Library()
    library.open_folder(photos)
    return library, sorted(library.elements(), key=lambda e: e.name)


def test_the_categories_are_a_tree_with_their_references():
    kinds = EventKinds.load()
    assert {k.name for k in kinds.roots()} == {"Vie de famille", "Fêtes", "Sorties", "Voyages", "École et travail"}
    assert [k.name for k in kinds.lineage("wedding")] == ["Vie de famille", "Mariage"]
    assert dict(kinds.get("wedding").refs)["gedcom"] == "MARR"
    assert dict(kinds.get("concert").refs)["schema"] == "MusicEvent"


def test_a_name_says_its_category_the_longest_words_winning():
    kinds = EventKinds.load()
    assert kinds.guess("Anniversaire de Lucie 2024") == "birthday"
    assert kinds.guess("Anniversaire de mariage de Mamie") == "wedding_anniversary"
    assert kinds.guess("Noël chez Mamie") == "christmas"
    assert kinds.guess("Vacances en Bretagne") == "holidays"
    assert kinds.guess("Chez Paul") is None


def test_events_in_categories_in_each_other_and_a_photo_in_several(photos):
    library, elements = library_with(photos)
    events = library.events
    ids = [e.id for e in elements]
    holidays = DATABLE.put_in_new(library, ids[:4], "Vacances en Bretagne 2024", "holidays").id
    cancale = DATABLE.put_in_new(library, ids[1:2], "Journée à Cancale", parent=holidays).id
    birthday = DATABLE.put_in_new(library, ids[2:3], "Anniversaire de Lucie", "birthday").id
    assert events.category_of(holidays).name == "Vacances"
    assert events.get(cancale).parent == holidays
    assert events.said()[ids[2]] == {holidays, birthday}  # In two events.
    assert set(events.tagged_below(holidays)) == set(ids[:4])
    assert events.title(birthday) == "Anniversaire de Lucie"  # Its category's name is already in it.
    assert events.title(cancale) == "Journée à Cancale (Vacances)"
    categories = [e.name for e in events if e.category]
    assert sorted(categories) == ["Anniversaire", "Vacances", "Vie de famille", "Voyages"]  # Only those used.
    assert [e.name for e in events.events()] == ["Anniversaire de Lucie", "Journée à Cancale",
                                                 "Vacances en Bretagne 2024"]


def test_its_period_is_said_or_read_from_its_photos(photos):
    library, elements = library_with(photos)
    events = library.events
    event = DATABLE.put_in_new(library, [e.id for e in elements], "Week-end", "weekend").id
    days = sorted(e.taken_at.date() for e in elements if e.taken_at)
    assert events.period(event, library) == (days[0], days[-1])
    with library.engine.operation("dire", "test"):
        library.engine.update(event, {"start": "1975-06-14"}, expected_rev=None)
    assert events.period(event, library) == (date(1975, 6, 14), date(1975, 6, 14))


def test_removing_and_undoing(photos):
    library, elements = library_with(photos)
    events = library.events
    ids = [e.id for e in elements]
    holidays = DATABLE.put_in_new(library, ids[:3], "Vacances", "holidays").id
    day = DATABLE.put_in_new(library, ids[:1], "Une journée", parent=holidays).id
    change = HAPPENED.remove(library, ids[:1], holidays)  # From the event and those in it.
    assert ids[0] not in events.tagged(holidays) and ids[0] not in events.tagged(day)
    library.undo_operation(change.operation, "Annuler")
    assert ids[0] in events.tagged(holidays) and ids[0] in events.tagged(day)
    unsaid = EventsSource(None).unsaid(library)
    assert {e.id for e in unsaid} == {e.id for e in elements[3:] if e.kind.value in ("photo", "video")}


def test_proposals_by_holiday_outing_and_period_then_said_or_refused(photos):
    from photospaces.core.happened import BY_HOLIDAY, BY_OUTING
    library, elements = library_with(photos)
    events = library.events
    by_name = {e.name: e for e in elements}
    first, second, third = by_name["IMG_0001.jpg"], by_name["IMG_0002.jpg"], by_name["IMG_0003.jpg"]
    tree = by_name["Sapin.jpg"]

    def proposed():
        return {e.name: (p.name, p.by) for e in elements if (p := events.proposals(library).get(e.id))}
    # Nothing said yet: the public holidays.
    assert proposed() == {"IMG_0001.jpg": ("Fête nationale 2024", BY_HOLIDAY),
                          "IMG_0002.jpg": ("Fête nationale 2024", BY_HOLIDAY),
                          "Sapin.jpg": ("Noël 2023", BY_HOLIDAY)}
    change = DATABLE.confirm(library, [tree.id])  # The event made under « Fêtes › Noël ».
    noel = events.get(change.id)
    assert noel.name == "Noël 2023" and events.category_of(noel.id).name == "Noël"
    assert library.engine.links("tagged", source=tree.id, target=noel.id)[0].attributes["by"] == BY_HOLIDAY
    # An event said: its outing proposed first, then its period.
    holidays = DATABLE.put_in_new(library, [first.id, third.id], "Vacances", "holidays").id
    assert proposed()["IMG_0002.jpg"] == ("Vacances", BY_OUTING)
    DATABLE.deny(library, [second.id])
    assert proposed()["IMG_0002.jpg"] == ("Fête nationale 2024", BY_HOLIDAY)  # Not Vacances again.
    DATABLE.deny(library, [second.id])
    assert "IMG_0002.jpg" not in proposed()
    assert holidays in events.rejected()[second.id]


def test_a_photo_in_the_period_of_an_event_is_proposed(photos):
    from photospaces.core.happened import BY_PERIOD
    library, elements = library_with(photos)
    events = library.events
    by_name = {e.name: e for e in elements}
    event = DATABLE.put_in_new(library, [by_name["IMG_0001.jpg"].id], "Séjour", "holidays").id
    with library.engine.operation("dire", "test"):
        library.engine.update(event, {"start": "2024-07-14", "end": "2024-07-16"}, expected_rev=None)
    p = events.proposals(library)[by_name["IMG_0003.jpg"].id]  # The day after, another outing.
    assert (p.subject, p.by) == (event, BY_PERIOD)


def test_a_long_event_proposes_nothing_by_its_period(photos):
    library, elements = library_with(photos)
    events = library.events
    by_name = {e.name: e for e in elements}
    event = DATABLE.put_in_new(library, [by_name["IMG_0001.jpg"].id], "Une année", "holidays").id
    with library.engine.operation("dire", "test"):
        library.engine.update(event, {"start": "2024-01-01", "end": "2024-12-31"}, expected_rev=None)
    assert by_name["IMG_0003.jpg"].id not in events.proposals(library)  # The day after: not by a year.


def test_days_as_typed():
    from photospaces.core.events import parse_day, parse_period
    assert parse_day("14/06/1975") == date(1975, 6, 14) == parse_day("14 juin 1975") == parse_day("1975-06-14")
    assert parse_day("1er août 2024") == date(2024, 8, 1)
    assert parse_day("31/02/2024") is None and parse_day("bientôt") is None
    assert parse_period("14/07/2024 – 20/07/2024") == (date(2024, 7, 14), date(2024, 7, 20))
    assert parse_period("14/07/2024 au 20/07/2024") == (date(2024, 7, 14), date(2024, 7, 20))
    assert parse_period("20/07/2024 – 14/07/2024") is None


def test_a_birth_is_an_event_and_a_birthday_is_proposed(photos):
    from photospaces.core.happened import BY_BIRTHDAY
    from photospaces.core.events import CONCERNS
    from photospaces.core.depicted import Tag
    library, elements = library_with(photos)
    events = library.events
    by_name = {e.name: e for e in elements}
    DEPICTIVE.identify_new(library, [Tag(by_name["IMG_0003.jpg"].id)], "Mamie")
    mamie = library.people.find("Mamie").id
    change = events.set_born(mamie, date(1950, 12, 25), "Mamie")
    birth = events.get(change.id)
    assert birth.name == "Naissance de Mamie" and events.category_of(birth.id).name == "Naissance"
    assert events.people_of(birth.id) == [(mamie, "principal")]
    assert events.born(mamie) == date(1950, 12, 25)
    events.set_born(mamie, date(1950, 12, 24), "Mamie")  # Changed: the same event.
    assert events.birth(mamie).id == birth.id and events.born(mamie) == date(1950, 12, 24)
    events.set_born(mamie, date(1950, 12, 25), "Mamie")
    tree = by_name["Sapin.jpg"]  # 25 December 2023: her birthday before Christmas.
    p = events.proposals(library)[tree.id]
    assert (p.name, p.by, p.about) == ("Anniversaire de Mamie 2023", BY_BIRTHDAY, mamie)
    made = DATABLE.confirm(library, [tree.id]).id
    assert events.category_of(made).name == "Anniversaire" and events.people_of(made) == [(mamie, "principal")]
    assert library.engine.links(CONCERNS, source=made)[0].attributes["role"] == "principal"


def test_who_an_event_is_about_and_as_what(photos):
    from photospaces.core.depicted import Tag
    library, elements = library_with(photos)
    events = library.events
    DEPICTIVE.identify_new(library, [Tag(elements[0].id)], "Paul")
    paul = library.people.find("Paul").id
    wedding = DATABLE.put_in_new(library, [elements[1].id], "Mariage de Paul et Marie", "wedding").id
    events.involve(wedding, paul, "witness")
    assert events.people_of(wedding) == [(paul, "witness")]
    events.involve(wedding, paul, "husband")  # Changed, not twice.
    assert events.people_of(wedding) == [(paul, "husband")]
    assert [e.id for e in events.events_of(paul)] == [wedding]
    assert events.involve(wedding, paul, "husband").operation is None


def test_a_born_said_before_events_is_still_read(photos):
    from photospaces.core.depicted import Tag
    library, elements = library_with(photos)
    DEPICTIVE.identify_new(library, [Tag(elements[0].id)], "Lucie")
    lucie = library.people.find("Lucie").id
    with library.engine.operation("avant", "test"):
        library.engine.update(lucie, {"born": "2010-03-02"}, expected_rev=None)
    assert library.events.born(lucie) == date(2010, 3, 2)


def test_a_birthday_is_proposed_a_week_around_the_holidays_winning_on_their_day(photos):
    from photospaces.core.depicted import Tag
    library, elements = library_with(photos)
    events = library.events
    by_name = {e.name: e for e in elements}
    DEPICTIVE.identify_new(library, [Tag(by_name["Sapin.jpg"].id)], "Paul")
    paul = library.people.find("Paul").id
    events.set_born(paul, date(1980, 7, 18), "Paul")  # The photos of 14 and 15 July 2024: days before.

    def proposed(name):
        p = events.proposals(library).get(by_name[name].id)
        return p and p.name
    assert proposed("IMG_0003.jpg") == "Anniversaire de Paul 2024"  # Three days before.
    assert proposed("IMG_0001.jpg") == "Fête nationale 2024"  # The holiday, on its day.
    events.set_born(paul, date(1980, 12, 28), "Paul")
    assert proposed("Sapin.jpg") == "Noël 2023"
    events.set_born(paul, date(1980, 12, 25), "Paul")
    assert proposed("Sapin.jpg") == "Anniversaire de Paul 2023"  # His very day.
    events.set_born(paul, date(1981, 1, 1), "Paul")
    assert proposed("Sapin.jpg") is None or proposed("Sapin.jpg") == "Noël 2023"
