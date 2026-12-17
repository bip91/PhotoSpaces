"""Engine spike benchmark: a synthetic library of 50 000 photos.

    .venv/bin/python tools/bench_engine.py [folder] [--photos N]

Writes two SQLite files in the folder (a temporary one by default), never
anywhere else.
"""

from __future__ import annotations

import argparse
import random
import statistics
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from photospaces.engine import Engine, photo_schema

random.seed(1)


def timed(label, fn, repeat=1):
    times, result = [], None
    for _ in range(repeat):
        start = time.perf_counter()
        result = fn()
        times.append(time.perf_counter() - start)
    value = statistics.median(times)
    shown = f"{value * 1000:8.1f} ms" if value < 10 else f"{value:8.2f} s "
    print(f"  {label:<58}{shown}" + (f"  (médiane de {repeat})" if repeat > 1 else ""))
    return result


def random_day(start=date(1950, 1, 1), end=date(2026, 12, 1)) -> str:
    return (start + timedelta(days=random.randrange((end - start).days))).isoformat()


def build(engine: Engine, n_photos: int) -> dict:
    with engine.operation("Préparer l'univers", "bench"):
        space = engine.create("Space", {"name": "Mes photos"})
        people = engine.create("Tag", {"name": "Personnes", "roles": ["Personne"]})
        family = engine.create("Tag", {"name": "Famille"}, parent=people)
        friends = engine.create("Tag", {"name": "Amis"}, parent=people)
        persons = [engine.create("Tag", {"name": f"Parent {i}", "born": random_day(date(1900, 1, 1),
                                                                               date(2010, 1, 1))},
                                 parent=family) for i in range(30)]
        persons += [engine.create("Tag", {"name": f"Ami {i}"}, parent=friends) for i in range(170)]
        places_root = engine.create("Tag", {"name": "Lieux", "roles": ["Lieu"]})
        regions = [engine.create("Tag", {"name": f"Région {i}"}, parent=places_root) for i in range(10)]
        places = [engine.create("Tag", {"name": f"Lieu {i}", "latitude": 48.0 + i / 100,
                                        "longitude": -2.0}, parent=random.choice(regions))
                  for i in range(190)]
        events_root = engine.create("Tag", {"name": "Événements"})
        events = [engine.create("Tag", {"name": f"Événement {i}"}, parent=events_root) for i in range(97)]
    subjects = persons + places + events
    for batch in range(0, n_photos, 1000):  # One import operation per thousand photos.
        with engine.operation(f"Import {batch}", "bench"):
            for i in range(batch, min(batch + 1000, n_photos)):
                attrs = {"taken_at": random_day()}
                if random.random() < 0.2:
                    attrs["rating"] = random.randint(1, 5)
                photo = engine.create("Photo", attrs)
                file = engine.create("File", {"path": f"/photos/{i // 500}/IMG_{i:06}.jpg",
                                              "fingerprint": f"{random.getrandbits(128):032x}",
                                              "size": random.randint(1_000_000, 8_000_000)})
                engine.link("represents", file, photo)
                engine.link("participates", space, photo)
                for subject in random.sample(subjects, 2):
                    engine.link("tagged", photo, subject)
    return dict(family=family, persons=persons, regions=regions, places_root=places_root)


def size(path: Path) -> str:
    total = sum(p.stat().st_size for p in path.parent.glob(path.name + "*"))
    return f"{total / 1024 / 1024:.1f} Mo"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?")
    parser.add_argument("--photos", type=int, default=50_000)
    args = parser.parse_args()
    folder = Path(args.folder or tempfile.mkdtemp(prefix="photospaces-bench-"))
    folder.mkdir(parents=True, exist_ok=True)
    universe, cache = folder / "universe.db", folder / "cache.db"
    for p in list(folder.glob("universe.db*")) + list(folder.glob("cache.db*")):
        p.unlink()

    print(f"Dossier : {folder}\n\nConstruction ({args.photos} photos)")
    engine = Engine(universe, cache, photo_schema())
    ids = timed("import : photos, fichiers, liens, journal", lambda: build(engine, args.photos))
    counts = {t: engine.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in ("object", "link", "operation", "event")}
    engine.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    engine.db.execute("PRAGMA cache.wal_checkpoint(TRUNCATE)")
    engine.close()
    print("  " + ", ".join(f"{n} {t}" for t, n in counts.items()))
    print(f"  base de l'univers : {size(universe)}, cache : {size(cache)}")

    print("\nOuverture")
    engine = timed("ouvrir les deux bases, charger l'arbre des sujets",
                   lambda: Engine(universe, cache, photo_schema()))
    timed("toutes les photos, triées par date (la grille)",
          lambda: engine.find("Photo", order="Datable.taken_at"), repeat=5)

    print("\nRecherche")
    family, mamie = ids["family"], ids["persons"][0]
    r = timed("1975-1985, au moins ★★★, quelqu'un de la famille",
              lambda: engine.find("Photo", where=[("Datable.taken_at", ">=", "1975"),
                                                  ("Datable.taken_at", "<", "1986"),
                                                  ("Rateable.rating", ">=", 3)],
                                  tagged=[family], order="Datable.taken_at"), repeat=5)
    print(f"  → {len(r)} photos")
    r = timed("une personne ET une région (sous-arbre)",
              lambda: engine.find("Photo", tagged=[mamie, ids["regions"][0]]), repeat=5)
    print(f"  → {len(r)} photos")
    r = timed("une personne, plus récentes d'abord, 200 premières",
              lambda: engine.find("Photo", tagged=[mamie], order="Datable.taken_at",
                                  descending=True, limit=200), repeat=5)
    print(f"  → {len(r)} photos")
    timed("personnes nées avant 1950", lambda: engine.find("Tag", where=[("Person.born", "<", "1950")]),
          repeat=5)

    print("\nÉcriture")
    target = ids["persons"][1]
    photos = engine.find("Photo", where=[("Datable.taken_at", ">=", "2001")], limit=300)

    def tag():
        with engine.operation("Taguer 300 photos", "bench") as op:
            for photo in photos:
                engine.link("tagged", photo, target)
        return op

    op = timed("taguer 300 photos (une opération)", tag)
    undo = timed("annuler ce tag", lambda: engine.undo(op, "bench"))
    timed("refaire (annuler l'annulation)", lambda: engine.undo(undo, "bench"))

    def rate():
        with engine.operation("Noter 300 photos", "bench"):
            for photo in photos:
                obj = engine.get(photo)
                engine.update(photo, {"rating": 4}, expected_rev=obj.rev)

    timed("noter ★★★★ 300 photos (lecture + écriture optimiste)", rate)
    timed("renommer « Famille » (tout le sous-arbre se réindexe)",
          lambda: _rename(engine, family))

    print("\nModèle")
    photo = r[0] if r else photos[0]
    provenance = timed("traits d'une photo et leur provenance",
                       lambda: engine.traits_of(photo), repeat=20)
    for p in provenance:
        print(f"    {p.trait:<10} par {p.via}")
    timed("historique d'une photo", lambda: engine.history(photo), repeat=20)

    print("\nCache")
    timed("reconstruire toutes les projections", engine.rebuild_projections)
    engine.close()


def _rename(engine, node):
    with engine.operation("Renommer", "bench"):
        engine.update(node, {"name": "Famille proche"}, expected_rev=engine.get(node).rev)


if __name__ == "__main__":
    main()
