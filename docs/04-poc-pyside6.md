# POC PySide6 — spécification

Source : [document de travail](https://claude.ai/artifact/37BgxqDemWmvYDLFWygk7v), onglet « POC PySide6 ».

Le POC fait tourner la maquette validée sur de vrais dossiers de photos du poste, pour la tester avec de vraies photos. Il ne touche jamais aux fichiers de l'utilisateur, sauf pour les déplacer vers une corbeille interne restaurable.

## Périmètre

| Inclus | Exclus pour l'instant |
| --- | --- |
| Ouvrir un ou plusieurs dossiers (lecture seule) | Projection XMP (le moteur fait foi, voir [Architecture](05-architecture.md)) |
| Colonne des vues : Photos cochées, Derniers ajouts, Dossiers, Corbeille | Tags et arbre des sujets dans l'interface |
| Grille de vignettes regroupée par jour, pastilles rondes, barre translucide sur la photo courante | IA (visages, recherche par contenu, suggestions) |
| Sélection par coches, persistante d'une vue à l'autre ; Tout cocher, Inverser, Tout décocher | Retouche |
| Vue en grand 1 · 2 · 4 avec Cocher, ★, Corbeille | Réplication, volumes amovibles, carte |
| Corbeille interne avec restauration ; « Vider » confirmé | Import depuis une carte |
| Barre de recherche à étiquettes : nom de fichier, date, dossier, type | Ligne de saisie en langage naturel, MCP |
| Bouton Annuler visible et Ctrl-Z, y compris pour la sélection | Installeur Windows |

Écarts décidés depuis : index SQLite comme cache des fichiers (13/12/2026) ; albums, règles et retouche simple ajoutés pour éprouver l'ergonomie ; moteur d'objets et base de l'univers en service, avec sauvegarde automatique (étape 0 de la migration, 18/12/2026, voir [Architecture](05-architecture.md)).

## Architecture

- **`core/`** : paquet Python sans aucune dépendance à Qt. Modèle objet (élément, vue, sélection), scan des dossiers, lecture des dates EXIF, corbeille, recherche. Testé avec pytest.
- **`ui/`** : PySide6 (Qt Widgets). *Décidé le 2026-12-19 : l'interface passe à Qt Quick, QML (`quick/`), après un essai mesuré (voir CLAUDE.md) ; `ui/` reste l'application jusqu'à ce que `quick/` en fasse autant.* Grille en modèle-vue (`QAbstractListModel` + `QListView` en mode icônes, ou vue personnalisée) pour n'afficher que les vignettes visibles. Miniatures générées en arrière-plan (`QThreadPool`).
- **Miniatures** : Pillow, plus pillow-heif pour le HEIC ; cache sur disque dans le dossier de cache de l'utilisateur, clé = chemin + taille + date de modification.
- **Corbeille** : un dossier caché à la racine de chaque dossier ouvert (évite les copies entre disques) et un manifeste JSON (chemin d'origine, date) pour la restauration. Vidée seulement par « Vider la corbeille », avec confirmation.
- **Annulation** : une pile d'annulation unique (`QUndoStack`) pour les actions et les changements de sélection.

## Règles d'ergonomie à respecter

- L'essentiel toujours visible ; peu de gestes ; le complémentaire derrière « … ».
- Un clic coche ou décoche (pas de Ctrl-clic) ; la barre du bas indique « n photos cochées, dont m hors de cette vue ».
- La croix retire sans rien détruire ; la corbeille est récupérable ; seul « Vider la corbeille » détruit. Les fenêtres se ferment par « Fermer ».
- Texte à 15–16 px par défaut, réglage de taille général ; interface en français.
- Par défaut, rien n'est masqué : les fichiers qui ne sont pas des images apparaissent avec une icône ; un filtre par type réduit la vue.

## Critères d'acceptation

- [ ] Un dossier de 10 000 photos s'ouvre et montre les premières vignettes en moins de 2 secondes ; le défilement reste fluide.
- [ ] Les coches survivent à un changement de vue ; « Photos cochées » les montre toutes.
- [ ] Corbeille puis restauration rendent le fichier identique à sa place d'origine (test automatique).
- [ ] Aucune écriture hors de la corbeille interne et du cache (test automatique sur un dossier en lecture seule).
- [ ] Ctrl-Z annule une mise à la corbeille et un changement de sélection.
- [ ] Fonctionne sous Linux (GNOME et KDE) et sous Windows 11.

## Prompt de démarrage pour Claude Code

```markdown
Tu démarres le POC d'une photothèque de bureau en Python 3.12 + PySide6 (Qt Widgets), sous Linux et Windows 11.

Objectif : tester une ergonomie simple, pour un public âgé et peu technique, sur de vrais dossiers de photos.
L'application ne modifie JAMAIS les fichiers de l'utilisateur, sauf pour les déplacer vers une corbeille interne restaurable.

Architecture :
- core/ : paquet sans dépendance Qt. Modèle objet : Element (fichier typé : photo, vidéo, autre), View (source + filtre), Selection (ensemble d'éléments cochés, persistant), Trash (dossier caché à la racine de chaque dossier ouvert + manifeste JSON). Scan des dossiers, dates EXIF (Pillow ; date de modification en repli), recherche par étiquettes (nom, date, dossier, type). Tests pytest.
- ui/ : PySide6. Fenêtre unique : colonne des vues à gauche (Photos cochées, Derniers ajouts, Dossiers, Corbeille), barre de recherche à étiquettes en haut (chaque critère = une étiquette avec croix), grille de vignettes regroupée par jour au centre, barre d'actions en bas.
- Grille en modèle-vue virtualisée ; miniatures en arrière-plan (QThreadPool), Pillow + pillow-heif, cache disque clé = chemin + taille + mtime.

Comportements :
- Chaque vignette a une pastille ronde : un clic coche ou décoche (pas de Ctrl-clic). La photo courante affiche une barre translucide : ★, Corbeille, Voir en grand, …
- Barre du bas : « n photos cochées, dont m hors de cette vue », Tout cocher, Inverser, Tout décocher, puis les actions ; la corbeille toujours à droite.
- Vue en grand (fenêtre) : 1, 2 ou 4 photos, flèches, Cocher, ★, Corbeille, bouton « Fermer » (jamais de croix pour fermer).
- Corbeille : récupérable ; « Vider la corbeille » est le seul geste destructif, avec confirmation.
- Une seule QUndoStack pour les actions ET les changements de sélection ; bouton Annuler visible.
- Rien n'est masqué : un fichier non image apparaît avec une icône ; un filtre par type réduit la vue.
- Texte 15-16 px par défaut, interface en français.

Méthode : commence par core/ et ses tests (corbeille aller-retour, aucune écriture hors corbeille et cache), puis l'interface. Petits commits, tests verts avant chaque commit, un fichier CLAUDE.md qui reprend ces règles. Identifiants de code en anglais, textes de l'interface en français.
```
