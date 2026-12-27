"""End-of-step review benchmark: what the tab « Étiquettes » and the sheet
cost on a synthetic library of 50 000 photos taken in outings.

    .venv/bin/python tools/bench_review.py [--photos N]

Places, events, versions, the unplugged state: what bench_search.py does not
reach. As there, the files are not on disk, the universe lives in memory,
nothing is written anywhere, and Python's automatic collector is off.
"""

from __future__ import annotations

import argparse
import gc
import os
import random
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

from photospaces.core import Library
from photospaces.core.attributes import grouping
from photospaces.core.events import EventsSource, events_column
from photospaces.core.tags import TAGGED
from photospaces.core.places import PlacesSource, places_column

from bench_search import BUDGET, timed  # noqa: F401  (same marks, same budget)

random.seed(2)
CAMERAS = ["NIKON Z 5", "Canon EOS 600D", "iPhone 12", "Pixel 7", "DMC-TZ7"]


def build(n: int) -> tuple[Library, Path]:
    """Outings of 5 to 60 photos, a few hours apart at most, over 20 years,
    one camera each; one photo in 50 a version of the one before it."""
    root = Path(tempfile.mkdtemp(prefix="bench-review-")) / "Photos"
    root.mkdir()
    files, headers, i = [], [], 0
    moment = datetime(2006, 1, 1, 9)
    while i < n:
        camera = random.choice(CAMERAS)
        folder = root / f"{moment:%Y}" / f"{moment:%Y-%m-%d}"
        for _ in range(min(random.randint(5, 60), n - i)):
            moment += timedelta(seconds=random.randint(5, 900))
            version = i % 50 == 49
            path = folder / (f"IMG_{i - 1:05}_ps.jpg" if version else f"IMG_{i:05}.jpg")
            stamp = moment.timestamp()
            files.append((path, os.stat_result((0o100644, 0, 0, 1, 0, 0, 1000 + i, stamp, stamp, stamp))))
            headers.append((path, moment, (4000, 3000), camera, f"IMG_{i - 1:05}.jpg" if version else None))
            i += 1
        moment += timedelta(hours=random.randint(3, 24 * 6))
    library = Library()
    t = time.perf_counter()
    library.add_folder(root)
    library.refresh(root, files=files)
    library.apply_dates(headers)
    while library.register_identities(root, 500):
        pass
    print(f"   construction de {n} éléments : {time.perf_counter() - t:.1f} s")
    return library, root


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--photos", type=int, default=50_000)
    args = parser.parse_args()
    gc.disable()
    library, root = build(args.photos)
    elements = library.elements()

    # A photo in four located, one in eight in an event: what a person has said after a while,
    # whole outings' worth at once (a place, an event, per stretch of 40 photos). Linked in one
    # operation, as many gestures would have.
    places = [library.places.locate([elements[0].id], name=f"Lieu {k}").id for k in range(200)]
    events = [library.events.create([], f"Événement {k}").id for k in range(300)]
    engine = library.engine
    with engine.operation("bench", "bench"):
        for start in range(40, len(elements), 40):
            stretch = elements[start:start + 40]
            place = random.choice(places)
            for e in stretch[::4]:
                engine.link(TAGGED, e.id, place)
            if start % 160 == 0:
                event = random.choice(events)
                for e in stretch[::2]:
                    engine.link(TAGGED, e.id, event)
    a_place, an_event = places[0], events[0]

    print(f"\n   onglet « Étiquettes », budget {BUDGET * 1000:.0f} ms ; « !! » : au-delà\n")

    def fresh(fn):  # What a gesture costs: the universe changed, links too, nothing kept.
        def run():
            library.engine.changes += 1  # As one more event in the journal: every kept answer stale.
            library.engine.link_changes += 1
            return fn()
        return run

    def starred(fn):  # After a star given, a recipe: what was read from the links is kept.
        def run():
            library.engine.changes += 1
            return fn()
        return run
    timed("Lieux : propositions", fresh(lambda: library.places.proposals(library)))
    source = PlacesSource(None)
    members = timed("Lieux : « À localiser », éléments", fresh(lambda: source.elements(library)))
    timed("Lieux : « À localiser », groupes", lambda: source.groups(members))
    timed("Lieux : un lieu, éléments", fresh(lambda: PlacesSource(a_place, "Lieu 0").elements(library)))
    timed("Lieux : colonne", fresh(lambda: places_column(library)))
    timed("Événements : propositions", fresh(lambda: library.events.proposals(library)))
    source = EventsSource(None)
    members = timed("Événements : « À classer », éléments", fresh(lambda: source.elements(library)))
    timed("Événements : « À classer », groupes", lambda: source.groups(members))
    timed("Événements : un événement, éléments",
          fresh(lambda: EventsSource(an_event, "Événement 0").elements(library)))
    timed("Événements : colonne", fresh(lambda: events_column(library)))

    print("\n   « Les meilleures » (core/best)\n")
    library.set_stars([e.path for e in elements[::30]], 2)  # One photo in thirty starred.
    library.set_stars([e.path for e in elements[::300]], 3)
    shown = library.in_date_order(elements)
    by_year, by_month = grouping("Datable.taken_at", "year"), grouping("Datable.taken_at", "month")

    def every_year():  # What the grid shows by year: every cell, its photo and its caption.
        for year in by_year.groups(shown):
            for cell in library.best.cells(by_year, year.elements):
                cell.best, cell.caption
    timed("par année : toutes les cases, leur photo, leur légende", fresh(every_year))
    timed("par année : la même chose après une étoile donnée", starred(every_year))
    timed("par mois : les cases de toute la bibliothèque (sans leur photo)",
          fresh(lambda: [library.best.cells(by_month, m.elements) for m in by_month.groups(shown)]))
    a_month = max(by_month.groups(shown), key=lambda m: len(m.elements))

    def one_month():
        for cell in library.best.cells(by_month, a_month.elements):
            cell.best, cell.caption
    timed(f"par mois : un mois ({len(a_month.elements)} photos), ses jours, photo et légende", fresh(one_month))
    timed("par mois : la même chose après une étoile donnée", starred(one_month))

    print("\n   Les épisodes (core/episodes)\n")

    def episodes():  # What the grid shows: every cell, its band, its photo.
        cells = library.episodes.of(shown)
        library.episodes.bands(cells)
        pick = library.best.picker()
        for cell in cells:
            pick(cell.elements)
        return cells
    cells = timed("toutes les cases, leurs bandes, leur photo", fresh(episodes))
    print(f"      ({len(cells)} cases)")
    timed("la même chose après une étoile donnée", starred(episodes))

    print("\n   fiche et grille\n")
    original = next(e for e in elements if e.name == "IMG_00048.jpg")
    timed("versions d'une photo (fiche)", lambda: library.versions_of(original))
    timed("débranché ? (toute la grille, rien de débranché)",
          lambda: [library.is_unplugged(e) for e in elements])
    library.unplugged.add(root)
    timed("débranché ? (toute la grille, un disque débranché)",
          lambda: [library.is_unplugged(e) for e in elements])
    library.unplugged.discard(root)


if __name__ == "__main__":
    main()
