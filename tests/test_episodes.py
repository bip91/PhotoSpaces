"""The episodes (core/episodes): what the person said first (events, places,
home), then time; the everyday and « Sans date »; the bands; what she says
on a cell (name, cut, join) makes events, which then decide."""

from datetime import date, datetime, timedelta

import pytest

from photospaces.core.happened import DATABLE
from photospaces.core.located import LOCATABLE
from photospaces.core import Library
from photospaces.core import episodes as episodes_module
from photospaces.core.episodes import Episode, Episodes, Everyday, Undated, period_text

from conftest import make_photo


@pytest.fixture(autouse=True)
def few(monkeypatch):
    """Smaller thresholds, for few photos: an episode from 2, busy from 3."""
    monkeypatch.setattr(episodes_module, "SMALL", 2)
    monkeypatch.setattr(episodes_module, "BUSY", 3)


def shoot(folder, name: str, start: datetime, n: int, every=timedelta(minutes=5)) -> list[str]:
    names = []
    for k in range(n):
        make_photo(folder / f"{name}{k}.jpg", start + k * every)
        names.append(f"{name}{k}")
    return names


def open_library(folder) -> tuple[Library, dict]:
    library = Library()
    library.open_folder(folder)
    return library, {e.path.stem: e for e in library.elements()}


def cells(library):
    return library.episodes.of(library.in_date_order(library.elements()))


def names(cell, p):
    found = {e.path.stem for e in cell.elements}
    return sorted({n.rstrip("0123456789") for n in found})


def test_the_days_of_a_trip_are_one_episode_a_week_later_another(tmp_path):
    shoot(tmp_path, "a", datetime(2024, 2, 11, 10), 2)
    shoot(tmp_path, "b", datetime(2024, 2, 11, 16), 2)  # The same day, hours later.
    shoot(tmp_path, "c", datetime(2024, 2, 12, 11), 2)  # The next day.
    shoot(tmp_path, "d", datetime(2024, 2, 20, 11), 2)  # A week later.
    library, p = open_library(tmp_path)
    found = cells(library)
    assert [type(c) for c in found] == [Episode, Episode]
    assert names(found[0], p) == ["a", "b", "c"] and names(found[1], p) == ["d"]
    assert found[0].days == (date(2024, 2, 11), date(2024, 2, 12))


def test_one_empty_day_between_two_busy_runs_only(tmp_path):
    shoot(tmp_path, "a", datetime(2024, 8, 10, 12), 3)
    shoot(tmp_path, "b", datetime(2024, 8, 12, 15), 3)  # A day without photos between: busy both.
    shoot(tmp_path, "c", datetime(2024, 8, 14, 15), 2)  # Again, but c is not busy.
    library, p = open_library(tmp_path)
    assert [names(c, p) for c in cells(library)] == [["a", "b"], ["c"]]


def test_an_event_decides_and_takes_its_neighbours_a_place_does_not_cut_it(tmp_path):
    shoot(tmp_path, "a", datetime(2024, 2, 11, 10), 2)  # Before the event, untagged.
    shoot(tmp_path, "b", datetime(2024, 2, 12, 10), 2)  # In the event.
    shoot(tmp_path, "c", datetime(2024, 2, 13, 10), 2)  # A monument, a place said.
    shoot(tmp_path, "d", datetime(2024, 2, 14, 10), 2)  # Another event, the next day.
    library, p = open_library(tmp_path)
    trip = DATABLE.put_in_new(library, [p["b0"].id, p["b1"].id], "Voyage en Espagne").id
    LOCATABLE.locate_new(library, [p["c0"].id, p["c1"].id], "Batería")
    DATABLE.put_in_new(library, [p["d0"].id], "Fête")
    found = cells(library)
    assert [names(c, p) for c in found] == [["a", "b", "c"], ["d"]]
    assert found[0].event == trip


def test_two_places_cut_one_within_the_other_joins_the_same_over_a_week(tmp_path):
    shoot(tmp_path, "a", datetime(2025, 3, 29, 16), 2)
    shoot(tmp_path, "b", datetime(2025, 3, 30, 15), 2)  # The next day, elsewhere.
    shoot(tmp_path, "c", datetime(2025, 5, 1, 15), 2)
    shoot(tmp_path, "d", datetime(2025, 5, 2, 15), 2)  # Within c's place.
    shoot(tmp_path, "e", datetime(2025, 5, 7, 15), 2)  # c's place again, five days later.
    library, p = open_library(tmp_path)
    places = library.places
    LOCATABLE.locate_new(library, [p["a0"].id], "Quiberon")
    LOCATABLE.locate_new(library, [p["b0"].id], "Vannes")
    town = LOCATABLE.locate_new(library, [p["c0"].id], "Carthagène").id
    LOCATABLE.locate_new(library, [p["d0"].id], "Batería", parent=town)
    LOCATABLE.locate(library, [p["e0"].id], town)
    assert [names(c, p) for c in cells(library)] == [["a"], ["b"], ["c", "d", "e"]]


def test_home_is_the_everyday_day_by_day_a_busy_day_there_is_an_episode(tmp_path):
    days = [datetime(2026, 1, d, 14) for d in (3, 4, 5)]
    for k, day in enumerate(days):
        shoot(tmp_path, f"h{chr(97 + k)}", day, 2)
    shoot(tmp_path, "big", datetime(2026, 1, 18, 12), 3)
    library, p = open_library(tmp_path)
    LOCATABLE.locate_new(library, [e.id for e in library.elements()], "Noyal")
    assert library.places.title(library.episodes.home()) == "Noyal"
    found = cells(library)
    assert [type(c) for c in found] == [Everyday, Episode]  # Three days at home: the everyday; the busy one apart.
    assert names(found[0], p) == ["ha", "hb", "hc"] and names(found[1], p) == ["big"]
    assert found[0].days == (date(2026, 1, 1), date(2026, 3, 31))


def test_small_runs_are_the_everyday_of_their_quarter_undated_last(tmp_path):
    shoot(tmp_path, "a", datetime(2024, 1, 5, 10), 1)
    shoot(tmp_path, "b", datetime(2024, 2, 20, 10), 1)
    shoot(tmp_path, "c", datetime(2024, 3, 2, 10), 2)
    shoot(tmp_path, "d", datetime(2024, 5, 2, 10), 1)
    (tmp_path / "notes.txt").write_text("x")
    library, p = open_library(tmp_path)
    found = cells(library)
    assert [type(c) for c in found] == [Everyday, Episode, Everyday, Undated]
    assert [names(c, p) for c in found[:3]] == [["a", "b"], ["c"], ["d"]]
    assert found[-1].condition() is None
    criterion = found[1].condition()
    assert (criterion.start, criterion.end, criterion.label) == (date(2024, 3, 2), date(2024, 3, 2), "Date : 2 mars 2024")


def test_a_band_per_year_a_crowded_year_by_quarter_then_by_month(tmp_path, monkeypatch):
    shoot(tmp_path, "a", datetime(2023, 6, 1, 10), 2)
    for k, day in enumerate((datetime(2024, 1, 3), datetime(2024, 1, 10), datetime(2024, 2, 10),
                             datetime(2024, 7, 1))):
        shoot(tmp_path, f"y{k}", day, 2)
    library, p = open_library(tmp_path)
    assert [(b.title, len(b.episodes)) for b in Episodes.bands(cells(library))] == [("2023", 1), ("2024", 4)]
    monkeypatch.setattr(episodes_module, "CROWDED", 2)
    assert [b.title for b in Episodes.bands(cells(library))] == \
        ["2023", "Janvier 2024", "Février 2024", "Juillet – septembre 2024"]


def test_naming_an_episode_makes_its_event_then_it_decides(tmp_path):
    shoot(tmp_path, "a", datetime(2025, 3, 29, 16), 2)
    shoot(tmp_path, "b", datetime(2025, 3, 30, 15), 2)
    library, p = open_library(tmp_path)
    (both,) = cells(library)
    change = library.episodes.name(both, "Anniversaire de Léa")
    assert change.operation is not None
    event = library.events.get(change.id)
    assert event.name == "Anniversaire de Léa" and event.parent is not None  # Under its category, guessed.
    (again,) = cells(library)
    assert again.event == change.id
    library.episodes.name(again, "Les 18 ans de Léa")  # Named again: renamed.
    assert library.events.get(change.id).name == "Les 18 ans de Léa"


def test_a_cut_makes_two_events_one_step_to_undo(tmp_path):
    shoot(tmp_path, "a", datetime(2025, 3, 29, 16), 2)
    shoot(tmp_path, "b", datetime(2025, 3, 30, 15), 2)
    library, p = open_library(tmp_path)
    (both,) = cells(library)
    change = library.episodes.cut(both, 1, "Quiberon", "La mer avec Marion")
    first, second = cells(library)
    assert names(first, p) == ["a"] and names(second, p) == ["b"]
    assert library.events.get(second.event).name == "La mer avec Marion"
    assert library.events.get(first.event).name == "Quiberon"
    library.undo_operation(change.operation, "Annuler")
    assert len(cells(library)) == 1 and cells(library)[0].event is None
    with pytest.raises(ValueError):
        library.episodes.cut(both, 0, "x", "y")


def test_a_cut_episode_that_was_an_event_keeps_it_for_the_first_part(tmp_path):
    shoot(tmp_path, "a", datetime(2025, 3, 29, 16), 2)
    shoot(tmp_path, "b", datetime(2025, 3, 30, 15), 2)
    library, p = open_library(tmp_path)
    trip = DATABLE.put_in_new(library, [e.id for e in library.elements()], "Bretagne").id
    (both,) = cells(library)
    library.episodes.cut(both, 1, "Quiberon", "Vannes")
    first, second = cells(library)
    assert first.event == trip and library.events.get(trip).name == "Quiberon"
    assert set(library.events.tagged(trip)) == {p["a0"].id, p["a1"].id}


def test_joining_takes_the_event_of_either_or_makes_one(tmp_path):
    shoot(tmp_path, "a", datetime(2024, 2, 11, 10), 2)
    shoot(tmp_path, "b", datetime(2024, 2, 17, 10), 2)  # Six days later: two episodes.
    shoot(tmp_path, "c", datetime(2024, 3, 17, 10), 2)
    library, p = open_library(tmp_path)
    first, second, third = cells(library)
    with pytest.raises(ValueError):
        library.episodes.join(first, second)
    event = library.episodes.join(first, second, "Espagne").id
    joined, third = cells(library)
    assert joined.event == event and names(joined, p) == ["a", "b"]
    library.episodes.join(joined, third)  # The first's event takes the other's photos.
    (alone,) = cells(library)
    assert alone.event == event


def test_the_period_in_words():
    assert period_text(date(2024, 2, 11), date(2024, 2, 15)) == "11 – 15 février 2024"
    assert period_text(date(2025, 3, 30), date(2025, 4, 1)) == "30 mars – 1er avril 2025"
    assert period_text(date(2023, 12, 30), date(2024, 1, 2)) == "30 décembre 2023 – 2 janvier 2024"
    assert period_text(date(2024, 2, 1), date(2024, 2, 1)) == "1er février 2024"


def test_a_busy_day_is_all_its_photos_not_its_last_run(tmp_path):
    shoot(tmp_path, "a", datetime(2024, 8, 10, 12), 3)
    shoot(tmp_path, "b", datetime(2024, 8, 10, 17), 1)  # A last small run that day.
    shoot(tmp_path, "c", datetime(2024, 8, 12, 15), 3)
    library, p = open_library(tmp_path)
    assert [names(c, p) for c in cells(library)] == [["a", "b", "c"]]
