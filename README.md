# PhotoSpaces

Photothèque locale, simple et durable, pour les anciens utilisateurs de Picasa.

- **Local d'abord** : aucun service en ligne obligatoire.
- **Les fichiers et leur XMP sont la vérité** : l'original n'est jamais modifié.
- **L'ergonomie avant l'étendue fonctionnelle** : l'essentiel toujours visible, peu de gestes à apprendre.
- Logiciel libre (GPLv3), pour Windows 11 et Linux.

## État

Preuve de concept en Python 3.12 + PySide6 (Qt Quick), à l'essai sur de vrais dossiers de photos.

## Manuel

[Manuel de l'utilisateur](docs/manuel/README.md) : ouvrir ses photos, les retrouver, les ranger, dire qui et où, retoucher, partager, demander avec ses mots.

## Documentation

| Document | Contenu |
| --- | --- |
| [Glossaire](docs/00-glossaire.md) | Le vocabulaire : seule référence pour les documents et le code |
| [Expression de besoin](docs/01-expression-de-besoin.md) | Contexte, principes, modèle de données, fonctions, architecture, priorisation par lots |
| [Lot 0 — Ergonomie](docs/02-lot0-ergonomie.md) | Démarche, logiciels de référence, principes et orientations retenues |
| [Synthèse — comparaison inverse](docs/03-synthese-comparaison.md) | Meilleur modèle observé et choix proposé, fonction par fonction |
| [POC PySide6](docs/04-poc-pyside6.md) | Périmètre, architecture, critères d'acceptation du POC |
| [Architecture](docs/05-architecture.md) | Modèle objet (univers, espaces, types, traits), moteur et stockage — brouillon |
| [Sorties, entrées, frontières](docs/08-sorties-entrees-frontieres.md) | Ce qui sort, ce qui entre, ce qui se partage : cas, processus, objets — réflexion en cours |
| [Maquette](docs/maquette/) | Écran principal, vue en grand, panneau Retouche |

## Développement

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

## Licence

GPLv3, voir [LICENSE](LICENSE).
