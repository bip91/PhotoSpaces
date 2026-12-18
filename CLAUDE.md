# CLAUDE.md — PhotoSpaces

Photothèque de bureau locale, successeur de Picasa, pour un public âgé et peu technique (et un utilisateur avancé sur la même base). Le besoin et les décisions sont dans `docs/` : les lire avant toute décision de conception.

- `docs/00-glossaire.md` : le vocabulaire, seule référence (documents et code)
- `docs/01-expression-de-besoin.md` : principes, modèle de données, lots
- `docs/02-lot0-ergonomie.md` : règles d'ergonomie retenues (sélection / marques / actions, vues, vocabulaire des gestes)
- `docs/04-poc-pyside6.md` : périmètre et critères d'acceptation du POC en cours
- `docs/maquette/` : maquette de principe (HTML)

## Étape en cours : POC PySide6

Python 3.12 + PySide6 (Qt Widgets), Linux (GNOME, KDE) et Windows 11.

## Règles absolues

- **Ne JAMAIS modifier les fichiers de l'utilisateur.** Seule exception : les déplacer vers la corbeille interne restaurable. Toute autre écriture se fait dans le cache utilisateur, ou dans le dossier de données de l'application pour ce qui est le travail de l'utilisateur et ne doit pas se perdre (collections ; décidé le 2026-12-13). Jamais dans les dossiers de photos. Cette dernière interdiction est une règle de la phase actuelle, pas du produit : on teste sur de vraies photothèques, avec du volume (précisé le 2026-12-18). Le produit écrira dans les dossiers de photos (fichiers `.xmp`, selon la politique du volume), une fois le test aller-retour en place ; l'original, lui, n'est jamais modifié.
- **Seul « Vider la corbeille » détruit**, toujours avec confirmation.
- Aucune écriture dans les fichiers de l'utilisateur sans test aller-retour automatique.

## Architecture

- `src/photospaces/core/` : **aucune dépendance à Qt** (ne jamais importer PySide6 ici). Modèle objet : `Element` (fichier typé : photo, vidéo, autre), `View` (source + filtre), `Selection` (éléments cochés, persistante d'une vue à l'autre), `Trash` (dossier caché à la racine de chaque dossier ouvert + manifeste JSON, projection physique de la corbeille de l'univers). Scan des dossiers, dates EXIF (Pillow ; date de modification en repli), recherche par étiquettes (nom, date, dossier, type).
- `src/photospaces/ui/` : PySide6. Fenêtre unique : colonne des vues à gauche (Photos cochées, Derniers ajouts, Dossiers, Corbeille), barre de recherche à étiquettes en haut, grille de vignettes regroupée par jour au centre, barre d'actions en bas.
- Grille en modèle-vue virtualisée ; miniatures en arrière-plan (`QThreadPool`), Pillow + pillow-heif, cache disque clé = chemin + taille + mtime.
- Le ramasse-miettes de Python ne tourne que sur le thread principal (`ui/gcguard.py`, installé au démarrage) : déclenché dans un thread de travail, il détruisait des objets Qt de la fenêtre et faisait planter l'application. Ne jamais réactiver `gc` ; les fixtures Qt des tests l'installent aussi.
- Le modèle objet ne présuppose pas la photo : l'objet de base est un élément typé.

## État de `core/`

- `Library` : dossiers ouverts, éléments, `selection`, corbeille (`trash`, `restore`, `empty_trash`, `trashed`).
- `View(source, query)` avec les sources `AllSource`, `CheckedSource`, `RecentSource`, `FolderSource`, `TrashSource` ; `group_by_day` pour la grille.
- `Query` de critères (`NameCriterion`, `DateCriterion`, `FolderCriterion`, `KindCriterion`) : ET entre familles, OU dans une même famille ; `parse_term` transforme la saisie en étiquette.
- `Selection.snapshot()` / `restore()` servent aux commandes d'annulation de l'interface.
- Collections (`core/collections.py`) : albums (`Album`, liens `contains` ordonnés vers les éléments) et règles (`SavedSearch` : critères + base « all », « recent » ou « checked »), même traitement, dans l'univers et tenus par l'espace ; `CollectionSource` pour les vues. `CollectionStore(engine)` travaille en identifiants d'éléments ; chaque changement renvoie un `Change(id, operation)` à mettre sur la pile par `EngineCommand`. `Library.ids_of(chemins)` / `elements_of(ids)` font le passage avec les chemins de l'interface. `collections.json` du POC est repris une fois (`poc_data`), jamais réécrit. Une collection est aussi un filtre : `CollectionCriterion` (famille COLLECTION, OU entre collections), dont les photos se calculent au moment de la recherche par `Query.bind` (`views.collection_members`) ; une règle qui se cite elle-même ne trouve rien.
- Suggestions de recherche (`core/suggest.py`) : chaque type de filtre (Dossier, Année, Mois, Type, Nom…) est une `Facet` du registre `FACETS` ; un nouveau type de filtre (personnes, lieux, albums) s'y ajoute et apparaît seul dans les suggestions. Champ vide : les types de filtres ; « Dossier : vac » : leurs valeurs ; texte libre : les valeurs de tous les types, puis le nom.
- Actions (`core/actions.py`) : chaque action est une `ActionSpec` du registre `ACTIONS` (nom, thème, mots, argument à choisir ou libre, disponibilité) ; une nouvelle action y apparaît seule dans la ligne « Que faire ? », le menu « Toutes les actions » et l'historique. Ce qui a été lancé est une `Invocation`, gardée dans un historique court (`remember`). L'interface exécute par l'identifiant (`MainWindow.run_action`).
- Retouches (`core/edits.py`) : une `Recipe` (suite d'opérations à paramètres, une par type ; première : `Resize`, jamais d'agrandissement) par photo, attribut `recipe` du trait `Editable` de la photo dans l'univers ; `Library.edits` (`EditStore`) la lit et la pose par chemin, `put` renvoie l'opération (pour `EngineCommand`). L'original n'est jamais modifié, `render` applique la recette à l'affichage, en pixels de l'original même sur un aperçu réduit. Un nouveau type d'opération s'ajoute à `OPERATIONS`. `edits.json` du POC est repris une fois. `core/storage.py` ne fait plus que lire les fichiers JSON du POC pour leur reprise.
- Contenants (`core/containers.py`) : chaque entrée de la colonne de gauche est un contenant tenu par l'espace (`Everything`, `Selection`, `Recent`, `Volume` d'un dossier ouvert, `Album`, `SavedSearch`, `Trash`). Chaque type est un `ContainerKind` du registre `CONTAINERS` (section, ordre, entrées avec source, compte, verbes, icône ; `standard` : créé dans tout espace par `ensure_standard`) ; `column(library)` construit la colonne que `ViewsPanel` dessine. Un nouveau contenant s'ajoute au schéma et au registre, sans code d'interface. `Source.key` nomme la ligne de la vue.
- Traits (`core/traits.py`) : chaque `ActionSpec`, `Facet` et opération de retouche nomme le trait qui le déclare (`trait`, `APPLICATION` pour les verbes du programme). `traits.in_play(library, éléments)` (éléments cochés ou de la vue, leur fichier, l'espace et ses contenants) va dans `ActionContext.traits`, `traits.element_traits` dans `Suggester(traits=...)` : seul ce qu'un objet en jeu porte est offert. Un nouveau trait s'ajoute au schéma (`engine/photos.py`) et ses verbes et filtres le nomment. Le panneau Infos a une section par trait (`ui/viewerpanels.INFO_SECTIONS`) et « Propriétés » (`traits.provenance`). `EditStore.can_take` : une recette ne va qu'à un élément `Editable`.
- `metadata.read_info(path)` : faits bruts du fichier (taille, dimensions, appareil, réglages, GPS), lecture seule ; l'interface les met en mots.
- `ThumbnailCache.get(path)` : sans Qt, à appeler depuis les threads de travail.
- Index SQLite (`core/index.py`) : cache jetable dans le dossier de cache de l'utilisateur, jamais dans les dossiers de photos. Le lien entre l'index et le XMP est reporté à plus tard, hors POC.
- Ouverture en deux temps pour l'interface : `add_folder` affiche ce que l'index connaît sans lire le disque ; `refresh(root, files=...)` remet à jour d'après le disque (`scan.iter_files` peut tourner dans un thread de travail, `refresh` sur le thread principal). 10 000 photos : 0,2 s depuis l'index, puis 0,4 s de vérification.
- Dans les boucles sur tous les éléments, tester l'appartenance à un dossier avec `paths.within(folder)` (comparaison de chaînes), jamais `Path.is_relative_to` : sur 10 000 éléments il coûte des secondes.
- Recherche (étape 8) : `Element` calcule une fois `date`, `day`, `sort_key`, `folded_name`, `extension`, `folder_text` (refaits par `replace`) ; dans une boucle sur tous les éléments, lire ces champs, ne jamais recalculer (`fold`, `Path(...)`, `.parent` coûtent des dizaines de millisecondes sur 50 000) ; compter par texte puis convertir les valeurs distinctes. `Query.predicate()` pour filtrer beaucoup d'éléments. `tools/bench_search.py` mesure (budget 100 ms) : le relancer après tout changement de la recherche, de la colonne ou des suggestions.
- Les dates EXIF manquantes se lisent en arrière-plan : `pending_dates`, `exif.read_capture_date` dans un thread de travail, puis `apply_dates` par lots sur le thread principal (une transaction par appel).

## État de `engine/` (moteur d'objets, docs/05)

- Sans Qt et sans `core` (le cœur s'appuiera dessus). Seul chemin d'écriture : tout se fait dans `engine.operation(nom, auteur, author_kind)` (« human », « agent », « system »), qui journalise un événement par changement ; `engine.undo(op)` rejoue à l'envers, en nouvelle opération.
- `open_universe(data_dir, cache_dir)` : base de l'univers (`universe.sqlite`, travail de l'utilisateur) et cache de projections jetable (`universe-cache.sqlite`). Au premier lancement, objets support `Universe` (l'univers de la personne, le même depuis tous ses appareils ; le statut de l'appareil reste à définir) et un seul `Space` de type `PhotoLibrary`, liés par `holds` (composition) ; `parent` est réservé à l'héritage par prototype de l'arbre des sujets.
- Deux identités : UUID global (l'API ne parle qu'en UUID), clé entière locale `n` jamais réutilisée pour toutes les références.
- Sauvegarde (`engine/backup.py`) : copie SQLite vérifiée, plusieurs générations, à l'ouverture et à la fermeture de l'application si elle est due et si l'univers a changé ; `restore` garde la base remplacée. Une sauvegarde ratée avertit sans bloquer.
- Pas d'optimisation hasardeuse : un seul chemin de code par règle (les projections se reconstruisent par la fonction qui les écrit), pas de cache sans nécessité mesurée.
- `tools/bench_engine.py` mesure le moteur sur 50 000 photos synthétiques.
- Éléments, fichiers, volumes (`engine/media.py`) : un `File` représente un élément (`represents`) et est sur un `Volume` (`stored_on`) à un chemin relatif POSIX ; le point de montage est local (table `local_mount`, hors des objets). `volume_for`, `known_files` (une requête), `register` (une opération), `forget` (garde un élément sur lequel l'utilisateur a travaillé).
- Effets externes (docs/05) : une opération qui touche le disque passe par `engine.perform` (intention, disque, résultat) avec des gestionnaires enregistrés par `register_effect` ; `engine.undo` compense les effets d'abord, tout ou rien ; `recover` remet en état ce qu'une coupure a laissé ; un effet refait doit redonner le même résultat. La corbeille (`core/trash_effects.py`, `Library.trash`, `restore_entries`, `empty_trash`, `undo_operation`) en est le premier usage : lien `in_trash` vers le `Trash` de l'espace, le `File` pointe dans le dossier de corbeille, vider est irréversible.
- La migration du POC vers le moteur suit le plan de docs/05. Étape 1 faite : `Library` a toujours un moteur (en mémoire sans autre précision), chaque dossier ouvert est un volume, `Element.id` est l'identité dans l'univers ; le contrôleur enregistre les nouveaux fichiers par lots (`IDENTITY_BATCH`) sur le fil principal. L'interface garde le chemin comme clé de séance ; les données gardées passent à l'identifiant à leur étape. Étape 2 faite : la ★ est `Rateable.rating` = 5 dans le moteur (`Library.set_favorite` renvoie l'opération) ; `EngineCommand` met une opération du moteur sur la pile d'annulation (Annuler/Refaire rejouent le journal) : une fonction migrée n'a plus de commande Qt à elle. Étapes 3 et 4 faites : collections et retouches (voir plus haut) ; tout le travail de l'utilisateur vit désormais dans l'univers. Étape 5 faite : la corbeille (effets externes). L'interface annule tout par `EngineCommand` → `Library.undo_operation`. Étape 6 faite : les contenants (voir `core/containers.py` plus haut). Étape 7 faite : les traits (voir `core/traits.py` plus haut). Étape 8 faite : la recherche tient en mémoire sous 100 ms sur 50 000 éléments (voir plus haut).

## Tests

`pytest` depuis la racine. `tests/conftest.py` fournit `make_photo` (JPEG avec date EXIF), `snapshot_tree` (contenu et dates de tout un dossier, fichiers cachés compris) et les fixtures `photos` et `read_only`.

## Comportements d'interface

- Une pastille ronde par vignette : un clic coche ou décoche, sans touche à tenir. La photo courante affiche une barre translucide : la Corbeille seule à gauche, puis ★, Voir en grand, « … » groupés à droite ; chaque bouton n'occupe que son carré, le reste de la barre est la photo, pour qu'un clic destiné à la photo ne la jette pas (décidé le 2026-12-13).
- En plus, pour l'utilisateur avancé (décidé le 2026-12-13) : les gestes d'un gestionnaire de fichiers (Explorateur Windows), mais rien n'efface jamais les autres coches. Clic ou flèche : déplace la photo courante et pose l'ancre. Ctrl-clic, Espace, Ctrl-Espace : coche ou décoche une photo et pose l'ancre. Maj-clic, Maj + flèches : coche la plage depuis l'ancre ; la plage suit le curseur (revenir en arrière rend ce que le geste avait coché) ; si l'ancre vient d'être décochée, la plage est décochée. Ctrl + flèches : déplace sans bouger l'ancre. Ctrl-A : coche toute la vue. Maj + flèches : un seul pas d'annulation par geste. Les flèches passent d'un jour à l'autre.
- La vue choisie à gauche est la première étiquette de la barre de recherche (« Dossier : Vacances », « Photos cochées »…) ; sa croix ramène à « Toutes les photos » en gardant les autres critères ; « Tout effacer » retire tout (décidé le 2026-12-13).
- Barre du bas : « n photos cochées, dont m hors de cette vue », Tout cocher, Inverser, Tout décocher, puis les actions ; la corbeille toujours à droite.
- Vue en grand : 1, 2 ou 4 photos, flèches, Cocher, ★, Corbeille, bouton « Fermer ». Boutons à bascule « Infos » et « Retoucher » (un volet à la fois, à droite, qui suit la photo courante ; touche I pour Infos). Retoucher : « S'applique à » cette photo ou les photos cochées, taille (Originale, Grande, Moyenne, Pour courriel, Petite), « Revenir à l'original » ; chaque clic est un pas d'annulation. Une photo retouchée s'affiche au plus à sa taille réelle.
- La croix veut toujours dire « retirer d'ici sans rien détruire ». Une fenêtre se ferme par « Fermer », jamais par une croix.
- Collections : section « Collections » à gauche (albums et règles, même traitement ; une règle n'affiche pas de compte, ni à gauche ni dans les suggestions : ses photos sont cherchées quand on la choisit, décidé le 2026-12-19 ; Renommer… et Supprimer sous la liste, la suppression ne touche aucune photo). Barre du bas : menu « Album » (nouvel album avec les photos cochées, ou ajouter à un album) ; dans un album, « Retirer de l'album ». Barre de recherche : « Enregistrer » fait de la recherche en cours une règle (la vue devient sa base ou un critère). Tout passe par la pile d'annulation.
- Barre du bas (décidé le 2026-12-13) : à gauche le compte et les outils de sélection ; à droite, en haut, la ligne « Que faire ? » (Ctrl+K, complétion) et « Répéter : <dernière action> », qui la refait sur les photos cochées maintenant (sa flèche liste les autres actions récentes) ; en bas, les actions en icônes avec un mot dessous (jamais d'icône seule), « Autres ▾ » pour toutes les actions par thème, la corbeille à droite. Une action impossible reste visible, grisée, avec sa raison. La fenêtre doit tenir sur 1 366 px.
- Une seule `QUndoStack` pour les actions ET les changements de sélection ; bouton Annuler visible.
- Rien n'est masqué : un fichier non image apparaît avec une icône ; un filtre par type réduit la vue.
- L'essentiel toujours visible, sans survol ni clic droit nécessaire ; le complémentaire derrière « … ».
- Texte 15–16 px par défaut, interface en français, vocabulaire sans jargon.

## Méthode

- Commencer par `core/` et ses tests (corbeille aller-retour, aucune écriture hors corbeille et cache), puis l'interface.
- Petits commits, `pytest` vert avant chaque commit.
- Identifiants de code, commentaires et messages de commit en anglais ; textes de l'interface en français.
