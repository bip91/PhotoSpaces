# CLAUDE.md — PhotoSpaces

Photothèque de bureau locale, successeur de Picasa, pour un public âgé et peu technique (et un utilisateur avancé sur la même base). Le besoin et les décisions sont dans `docs/` : les lire avant toute décision de conception.

- `docs/01-expression-de-besoin.md` : principes, modèle de données, lots
- `docs/02-lot0-ergonomie.md` : règles d'ergonomie retenues (sélection / marques / actions, vues, vocabulaire des gestes)
- `docs/04-poc-pyside6.md` : périmètre et critères d'acceptation du POC en cours
- `docs/maquette/` : maquette de principe (HTML)

## Étape en cours : POC PySide6

Python 3.12 + PySide6 (Qt Widgets), Linux (GNOME, KDE) et Windows 11.

## Règles absolues

- **Ne JAMAIS modifier les fichiers de l'utilisateur.** Seule exception : les déplacer vers la corbeille interne restaurable. Toute autre écriture se fait dans le cache utilisateur.
- **Seul « Vider la corbeille » détruit**, toujours avec confirmation.
- Aucune écriture dans les fichiers de l'utilisateur sans test aller-retour automatique.

## Architecture

- `src/photospaces/core/` : **aucune dépendance à Qt** (ne jamais importer PySide6 ici). Modèle objet : `Element` (fichier typé : photo, vidéo, autre), `View` (source + filtre), `Selection` (éléments cochés, persistante d'une vue à l'autre), `Trash` (dossier caché à la racine de chaque dossier ouvert + manifeste JSON). Scan des dossiers, dates EXIF (Pillow ; date de modification en repli), recherche par étiquettes (nom, date, dossier, type).
- `src/photospaces/ui/` : PySide6. Fenêtre unique : colonne des vues à gauche (Photos cochées, Derniers ajouts, Dossiers, Corbeille), barre de recherche à étiquettes en haut, grille de vignettes regroupée par jour au centre, barre d'actions en bas.
- Grille en modèle-vue virtualisée ; miniatures en arrière-plan (`QThreadPool`), Pillow + pillow-heif, cache disque clé = chemin + taille + mtime.
- Le modèle objet ne présuppose pas la photo : l'objet de base est un élément typé.

## Comportements d'interface

- Une pastille ronde par vignette : un clic coche ou décoche (pas de Ctrl-clic). La photo courante affiche une barre translucide : ★, Corbeille, Voir en grand, « … ».
- Barre du bas : « n photos cochées, dont m hors de cette vue », Tout cocher, Inverser, Tout décocher, puis les actions ; la corbeille toujours à droite.
- Vue en grand : 1, 2 ou 4 photos, flèches, Cocher, ★, Corbeille, bouton « Fermer ».
- La croix veut toujours dire « retirer d'ici sans rien détruire ». Une fenêtre se ferme par « Fermer », jamais par une croix.
- Une seule `QUndoStack` pour les actions ET les changements de sélection ; bouton Annuler visible.
- Rien n'est masqué : un fichier non image apparaît avec une icône ; un filtre par type réduit la vue.
- L'essentiel toujours visible, sans survol ni clic droit nécessaire ; le complémentaire derrière « … ».
- Texte 15–16 px par défaut, interface en français, vocabulaire sans jargon.

## Méthode

- Commencer par `core/` et ses tests (corbeille aller-retour, aucune écriture hors corbeille et cache), puis l'interface.
- Petits commits, `pytest` vert avant chaque commit.
- Identifiants de code, commentaires et messages de commit en anglais ; textes de l'interface en français.
