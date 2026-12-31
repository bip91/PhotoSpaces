# Contribuer

Le plus utile pendant la 0.9 : l'essayer, et [dire ce qui coince](https://github.com/bip91/PhotoSpaces/issues/new/choose). Une phrase qu'on relit deux fois est un défaut à signaler.

## Lancer le code

```bash
git clone https://github.com/bip91/PhotoSpaces.git
cd PhotoSpaces
python3 -m venv .venv               # Python 3.12 ou plus récent
source .venv/bin/activate
pip install -e ".[dev,faces]"       # « faces » : les visages, les objets, l'image des vidéos
pytest
python -m photospaces --universe essai ~/un-dossier-de-photos
```

`--universe essai` tient tout à part de votre vraie photothèque : données, cache et réglages.

## Les règles qui ne se discutent pas

- **Aucun fichier de la personne n'est modifié.** Les seules écritures permises, et leurs conditions, sont dans [CLAUDE.md](CLAUDE.md), « Règles absolues ».
- Seul « Vider la corbeille » détruit, après confirmation.
- Ni photo personnelle ni vrai nom dans le dépôt : les images du manuel sont dessinées (`tools/manual_pictures.py` les refait toutes).

Le code, ses commentaires et les messages de commit sont en anglais ; l'interface et les documents en français simple. Les tests passent avant chaque commit. Avant un gros changement, ouvrez une demande pour en parler.

## Comment c'est fait

Quatre couches, une seule direction : `engine` (le moteur d'objets) → `core` (les fonctions, sans Qt) → `presentation` (ce qu'on offre, sans Qt) → `quick` (Qt Quick). Un test le vérifie.

| Document | Contenu |
| --- | --- |
| [Glossaire](docs/00-glossaire.md) | Le vocabulaire, pour les documents et le code |
| [Expression de besoin](docs/01-expression-de-besoin.md) | Pour qui, pourquoi, les principes |
| [Ergonomie](docs/02-lot0-ergonomie.md) | Les règles retenues ; [la comparaison](docs/03-synthese-comparaison.md) dont elles viennent |
| [POC](docs/04-poc-pyside6.md) | Le périmètre et les critères du premier essai |
| [Architecture](docs/05-architecture.md) | Univers, types, traits, moteur, stockage |
| [Actions et cibles](docs/06-actions-et-cibles.md) | Ce qu'on fait, et à quoi ; [l'inventaire](docs/07-inventaire-des-actions.md) |
| [Sorties, entrées, frontières](docs/08-sorties-entrees-frontieres.md) | Ce qui sort, ce qui entre |
| [À faire](docs/09-a-faire.md) | La seule liste tenue à jour |
| [Publier](docs/10-publier.md) | Fabriquer l'AppImage, sortir une version |
| [Maquettes](docs/maquette/) | Les écrans dessinés avant d'être faits |

En contribuant, vous acceptez que votre travail soit publié sous la même licence, la GPL version 3 ou suivante.
