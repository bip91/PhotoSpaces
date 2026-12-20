"""Trim WordNet to a few readable French categories over the 1000 ImageNet classes.

Run once, outside the application (docs/05, A16, « Les catégories des objets »):

    python tools/build_categories.py imagenet_class_index.json NLTK_DATA wn-data-fra.tab OUT.json

- imagenet_class_index.json: the classes in the model's order, with their WordNet ids;
- NLTK_DATA: a folder holding nltk's « wordnet » corpus (WordNet 3.0, Princeton licence);
- wn-data-fra.tab: the French WOLF from the Open Multilingual Wordnet (CeCILL-C), used only
  for the sample names printed; the category names are written here by hand.

Prints the tree, then writes OUT.json: each category's parents, each class's categories.
"""
import json, sys, collections
import nltk
nltk.data.path.insert(0, sys.argv[2])
from nltk.corpus import wordnet as wn

KEPT = {  # synset: French name, written by hand (WOLF names are often learned or wrong)
 "animal.n.01": "Animaux",
  "mammal.n.01": "Mammifères",
   "dog.n.01": "Chiens", "feline.n.01": "Félins", "domestic_cat.n.01": "Chats", "big_cat.n.01": "Grands félins",
   "primate.n.02": "Singes", "equine.n.01": "Chevaux", "bovid.n.01": "Bovins et chèvres", "ungulate.n.01": "Ongulés",
   "rodent.n.01": "Rongeurs", "bear.n.01": "Ours", "aquatic_mammal.n.01": "Mammifères marins",
  "bird.n.01": "Oiseaux",
   "aquatic_bird.n.01": "Oiseaux d'eau", "passerine.n.01": "Passereaux", "bird_of_prey.n.01": "Rapaces",
   "gallinaceous_bird.n.01": "Gallinacés", "parrot.n.01": "Perroquets",
  "fish.n.01": "Poissons", "reptile.n.01": "Reptiles", "snake.n.01": "Serpents", "lizard.n.01": "Lézards",
  "turtle.n.02": "Tortues", "amphibian.n.03": "Amphibiens",
  "insect.n.01": "Insectes", "butterfly.n.01": "Papillons", "beetle.n.01": "Coléoptères",
  "arachnid.n.01": "Araignées et scorpions", "crustacean.n.01": "Crustacés", "mollusk.n.01": "Mollusques",
  "domestic_animal.n.01": "Animaux domestiques",
 "plant.n.02": "Plantes", "plant_part.n.01": "Plantes", "flower.n.01": "Fleurs", "fungus.n.01": "Champignons",
 "food.n.02": "Nourriture", "food.n.01": "Nourriture", "edible_fruit.n.01": "Fruits", "vegetable.n.01": "Légumes",
  "dish.n.02": "Plats", "baked_goods.n.01": "Pâtisseries et pains", "beverage.n.01": "Boissons",
 "geological_formation.n.01": "Paysages", "shore.n.01": "Rivages",
  "natural_elevation.n.01": "Reliefs",
 "conveyance.n.03": "Transports", "car.n.01": "Voitures", "truck.n.01": "Camions", "bus.n.01": "Bus",
  "vessel.n.02": "Bateaux", "boat.n.01": "Bateaux", "aircraft.n.01": "Avions", "locomotive.n.01": "Trains",
  "train.n.01": "Trains", "bicycle.n.01": "Vélos", "motorcycle.n.01": "Motos",
 "structure.n.01": "Constructions", "building.n.01": "Bâtiments", "place_of_worship.n.01": "Lieux de culte",
  "bridge.n.01": "Ponts", "memorial.n.03": "Monuments", "shop.n.01": "Boutiques", "dwelling.n.01": "Habitations",
 "clothing.n.01": "Vêtements", "headdress.n.01": "Couvre-chefs", "footwear.n.02": "Chaussures",
 "furnishing.n.02": "Maison", "piece_of_furniture.n.01": "Meubles", "home_appliance.n.01": "Électroménager",
  "kitchen_utensil.n.01": "Ustensiles de cuisine", "lamp.n.01": "Lampes",
 "container.n.01": "Récipients et sacs",
 "musical_instrument.n.01": "Instruments de musique",
 "sports_equipment.n.01": "Sport", "game_equipment.n.01": "Jeux", "toy.n.01": "Jouets",
 "electronic_equipment.n.01": "Électronique", "computer.n.01": "Ordinateurs", "timepiece.n.01": "Horloges et montres",
 "tool.n.01": "Outils", "weapon.n.01": "Armes",
 "artifact.n.01": "Objets",
}
# The top level: their WordNet parents are not followed.
ROOTS = {"Animaux", "Plantes", "Champignons", "Paysages", "Nourriture", "Transports", "Constructions",
         "Vêtements", "Maison", "Loisirs", "Objets"}
# Groupings WordNet does not make, written by hand.
EXTRA = {"Électroménager": {"Maison"}, "Lampes": {"Maison"}, "Horloges et montres": {"Maison"},
         "Ustensiles de cuisine": {"Maison"}, "Sport": {"Loisirs"}, "Jeux": {"Loisirs"},
         "Jouets": {"Loisirs"}, "Instruments de musique": {"Loisirs"}, "Ordinateurs": {"Électronique"},
         "Chaussures": {"Vêtements"}, "Loisirs": set()}
# Classes placed by hand, by ImageNet name: WordNet misleads for photos.
CLASS_CATS = {"web_site": {"Captures d'écran"}, "bell_cote": {"Lieux de culte"}, "vault": {"Constructions"},
              "promontory": {"Reliefs", "Rivages"}, "sandbar": {"Rivages"}, "seashore": {"Rivages"},
              "street_sign": {"Constructions"}, "traffic_light": {"Constructions"}}
EXTRA_ROOTS = {"Captures d'écran"}
# WordNet links that read wrong: a wheeled vehicle is a container there.
CUT = {("wheeled_vehicle.n.01", "container.n.01")}
FR = collections.defaultdict(list)
for line in open(sys.argv[3], encoding="utf-8"):
    if not line.startswith("#"):
        k, rel, w = line.rstrip("\n").split("\t")[:3]
        if rel == "fra:lemma" and k.endswith("-n"): FR[k].append(w)

idx = json.load(open(sys.argv[1]))
classes = [wn.synset_from_pos_and_offset('n', int(idx[str(i)][0][1:])) for i in range(1000)]
kept = {wn.synset(k): v for k, v in KEPT.items()}
# Synsets sharing a French name are one category (Bateaux, Trains, Nourriture).
name_of = lambda s: kept[s]

def paths(s):
    for path in s.hypernym_paths():
        names = [a.name() for a in path]
        if not any(a in names and b in names for a, b in CUT):
            yield path

def kept_parents(s):
    """The nearest kept synsets above s on every path, by name."""
    if kept[s] in ROOTS: return set()
    found = set()
    for path in paths(s):
        for a in reversed(path[:-1] if path[-1] == s else path):
            if a in kept and a != s:
                found.add(kept[a]); break
    return found

cat_parents = collections.defaultdict(set)
for s, n in kept.items():
    cat_parents[n] |= {p for p in kept_parents(s) if p != n}
for n, ps in EXTRA.items():
    cat_parents[n] = (set() if n in ROOTS else {p for p in cat_parents[n] if p != "Objets"}) | ps
class_cats = {}
for i, s in enumerate(classes):
    cats = set()
    for path in paths(s):
        for a in reversed(path):
            if a in kept: cats.add(kept[a]); break
    class_cats[i] = cats
for i in range(1000):
    if idx[str(i)][1] in CLASS_CATS: class_cats[i] = set(CLASS_CATS[idx[str(i)][1]])
for n in EXTRA_ROOTS: cat_parents[n] = set()
# drop a category of a class when another of its categories is below it
def ancestors(n, seen=None):
    seen = set() if seen is None else seen
    for p in cat_parents[n]:
        if p not in seen: seen.add(p); ancestors(p, seen)
    return seen
for i, cats in class_cats.items():
    cats = {c for c in cats if not any(c in ancestors(o) for o in cats if o != c)}
    class_cats[i] = cats - {"Objets"} if len(cats) > 1 else cats  # the catch-all only alone

members = collections.defaultdict(list)
for i, cats in class_cats.items():
    for c in cats: members[c].append(i)
def total(n): return len({i for c in [n] + [m for m in cat_parents if n in ancestors(m)] for i in members[c]})
children = collections.defaultdict(list)
for n, ps in cat_parents.items():
    for p in ps: children[p].append(n)
roots = sorted({n for n in cat_parents if not cat_parents[n]}, key=lambda n: -total(n))
label = lambda i: idx[str(i)][1].replace("_", " ")
fr = lambda i: (FR.get(f"{classes[i].offset():08d}-n") or [None])[0]
def show(n, depth):
    extra = f"  (aussi sous {', '.join(sorted(cat_parents[n] - {stack[-1]}))})" if len(cat_parents[n]) > 1 and stack else ""
    sample = ", ".join((fr(i) or label(i)) for i in members[n][:4])
    print(f"{'    '*depth}{n} — {total(n)}{extra}" + (f"   [{len(members[n])} : {sample}…]" if members[n] else ""))
    stack.append(n)
    for c in sorted(children[n], key=lambda c: -total(c)): show(c, depth + 1)
    stack.pop()
stack = []
for r in roots: show(r, 0)
lost = [i for i, c in class_cats.items() if not c]
print(f"\nsans catégorie : {len(lost)} ;", ", ".join(label(i) for i in lost[:60]))
multi = [i for i, c in class_cats.items() if len(c) > 1]
print(f"plusieurs catégories : {len(multi)} ; ex.", "; ".join(f"{label(i)} → {' + '.join(sorted(class_cats[i]))}" for i in multi[:15]))
# Each category's key: its first WordNet synset, or a word for those WordNet lacks.
KEYS = {"Loisirs": "leisure", "Captures d'écran": "screenshots"}
for synset, name in KEPT.items():
    KEYS.setdefault(name, synset)
NOT_PROPOSED = {"Objets"}  # A catch-all says nothing: never proposed alone.
NOTICE = ("Categories built by tools/build_categories.py from WordNet 3.0 (Copyright 2006 by Princeton "
          "University. All rights reserved; WordNet licence: permission to use, copy, modify and distribute "
          "for any purpose, this notice kept) and the WOLF, Wordnet Libre du Français (CeCILL-C). "
          "See CATEGORIES-NOTICE.txt.")
order = []
def walk(n):
    if n not in order:
        order.append(n)
        for c in sorted(children[n], key=lambda c: -total(c)): walk(c)
for r in roots: walk(r)
out = {"notice": NOTICE, "categories": [
    {"key": KEYS[n], "name": n, "parents": [KEYS[p] for p in sorted(cat_parents[n], key=order.index)],
     "classes": sorted(members[n]), **({"proposed": False} if n in NOT_PROPOSED else {})}
    for n in order if total(n)]}
with open(sys.argv[4], "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
    f.write("\n")
