"""Search benchmark (migration step 8): a synthetic library of 50 000 elements.

    .venv/bin/python tools/bench_search.py [--photos N]

Measures the search as the window runs it: ``View.elements`` (source, then
the query's criteria in memory, then the sort by date) and the suggestions.
The files are not on disk: the library is fed fake paths and stats, its
universe lives in memory, nothing is written anywhere. Python's automatic
collector is off, as in the application (quick/gcguard.py collects between
events, never in the middle of a search).
"""

from __future__ import annotations

import argparse
import gc
import os
import random
import statistics
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

from photospaces.core import (
    AllSource, CollectionCriterion, CollectionSource, DateCriterion, ExtensionCriterion,
    FolderCriterion, FolderSource, Kind, KindCriterion, Library, NameCriterion, Not,
    Query, View, traits,
)
from photospaces.presentation.column import column
from photospaces.presentation.displays import justify, tile_proportions
from photospaces.core.suggest import Suggester
from photospaces.core.attributes import by_day as day_grouping
from photospaces.core.search import RatingCriterion
from photospaces.core.views import collection_members

random.seed(1)
BUDGET = 0.100  # docs/05, step 8: a search under 100 ms.


def timed(label: str, fn, repeat: int = 5):
    times, result = [], None
    for _ in range(repeat):
        gc.collect()  # What the application's timer does between two events.
        start = time.perf_counter()
        result = fn()
        times.append(time.perf_counter() - start)
    value = statistics.median(times)
    mark = "  " if value < BUDGET else "!!"
    count = f"{len(result):>6}" if hasattr(result, "__len__") else "      "
    print(f"{mark} {label:<52}{count}  {value * 1000:7.1f} ms")
    return result


def build(n: int) -> tuple[Library, Path]:
    root = Path(tempfile.mkdtemp(prefix="bench-search-")) / "Photos"
    root.mkdir()
    events = [f"{year} {name}" for year in range(1990, 2027)
              for name in ("Vacances", "Noël", "Anniversaire", "Mariage", "Divers")]
    files, dates = [], []
    start = datetime(1990, 1, 1)
    for i in range(n):
        event = random.choice(events)
        ext = random.choices([".jpg", ".heic", ".mp4", ".pdf"], [80, 12, 6, 2])[0]
        path = root / event / f"IMG_{i:05}{ext}"
        moment = start + timedelta(seconds=random.randrange(37 * 365 * 86400))
        stamp = moment.timestamp()
        files.append((path, os.stat_result((0o100644, 0, 0, 1, 0, 0, 1000 + i, stamp, stamp, stamp))))
        if ext in (".jpg", ".heic"):
            dates.append((path, moment))
    library = Library()
    t = time.perf_counter()
    library.add_folder(root)
    library.refresh(root, files=files)
    library.apply_dates(dates)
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
    elements = list(library.elements())
    album = library.collections.create_album(
        "Pour Mamie", library.ids_of([e.path for e in random.sample(elements, 2000)])).id
    rule = library.collections.create_rule(
        "Photos IMG_1", Query((NameCriterion("IMG_1"), KindCriterion(Kind.PHOTO))), "all").id

    def search(source, *criteria):
        return lambda: View(source).with_query(Query(criteria)).elements(library)

    print(f"\n   recherche (View.elements), budget {BUDGET * 1000:.0f} ms ; « !! » : au-delà\n")
    timed("Toutes les photos, sans critère", search(AllSource()))
    timed("Année : 2019", search(AllSource(), DateCriterion.year(2019)))
    timed("Mois : juillet 2019", search(AllSource(), DateCriterion.month(2019, 7)))
    timed("Nom : IMG_12", search(AllSource(), NameCriterion("IMG_12")))
    timed("Nom : zzz (rien)", search(AllSource(), NameCriterion("zzz")))
    timed("Type : Vidéos", search(AllSource(), KindCriterion(Kind.VIDEO)))
    timed("Type : .heic", search(AllSource(), ExtensionCriterion(".heic")))
    timed("Dossier : 2019 Vacances", search(AllSource(), FolderCriterion(root / "2019 Vacances")))
    timed("Sauf vidéos", search(AllSource(), Not(KindCriterion(Kind.VIDEO))))
    timed("Année 2019 + Photos + Nom IMG_1 + sauf .heic",
          search(AllSource(), DateCriterion.year(2019), KindCriterion(Kind.PHOTO),
                 NameCriterion("IMG_1"), Not(ExtensionCriterion(".heic"))))
    timed("Album « Pour Mamie » (2 000)", search(CollectionSource(album)))
    timed("Album : Pour Mamie, en critère", search(AllSource(), CollectionCriterion(album, "Pour Mamie")))
    timed("Règle « Photos IMG_1 »", search(CollectionSource(rule)))
    timed("Vue Dossier : Photos (tout)", search(FolderSource(root)))
    timed("Vue Dossier : 2019 Vacances", search(FolderSource(root / "2019 Vacances")))

    print("\n   suggestions\n")
    shown = View(AllSource()).elements(library)
    members = lambda cid: collection_members(library, cid)  # noqa: E731
    # As the window does: albums with their photos, rules not computed.
    collections = lambda: [  # noqa: E731
        CollectionCriterion(c.id, c.name, c.is_album, members(c.id) if c.is_album else frozenset())
        for c in library.collections]
    bound = timed("photos des collections (pour les suggestions)", collections)
    timed("traits des éléments montrés", lambda: traits.element_traits(library, shown))
    suggester = timed("Suggester, comptages", lambda: Suggester(shown, bound))
    timed("frappe « vac »", lambda: suggester.suggest("vac"))
    timed("frappe « img_12 »", lambda: suggester.suggest("img_12"))

    # Ratings: 10 % of the photos have stars (1, 2 or 3).
    elements = library.elements()
    for stars in (1, 2, 3):
        library.set_stars([e.path for e in elements[stars::30]], stars)
    paths = frozenset(e.path for e in shown)
    timed("valeurs de « Note » (3 recherches, comptes)",
          lambda: [len(library.rated(n) & paths) for n in (1, 2, 3)])
    timed("Vue Toutes + Note : au moins ★★", search(AllSource(), RatingCriterion(2)))

    print("\n   grille justifiée (à chaque vue et à chaque redimensionnement)\n")
    groups = timed("regroupement par jour (à chaque vue)", lambda: day_grouping().groups(shown))
    by_day = [g.elements for g in groups]
    ratios = timed("proportions (à chaque vue)",
                   lambda: [[tile_proportions(e) for e in items] for items in by_day])
    timed("rangées (à chaque vue et redimensionnement)",
          lambda: [justify(r, 1100, 176, 6) for r in ratios])

    print("\n   colonne de gauche (comptes de chaque contenant)\n")
    timed("1 album, 1 règle", lambda: column(library))
    for i in range(9):
        library.collections.create_rule(f"Règle {i}", Query((NameCriterion(f"IMG_{i}"),)), "all")
    timed("1 album, 10 règles", lambda: column(library))
    timed("photos des collections (10 règles)", collections)


if __name__ == "__main__":
    main()
