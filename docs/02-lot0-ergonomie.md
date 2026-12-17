# Lot 0 — Cadrage ergonomique

Source : [document de travail](https://claude.ai/artifact/37BgxqDemWmvYDLFWygk7v), onglet « Lot 0 — Ergonomie ». Les fiches par logiciel (Picasa, digiKam, Lightroom, Immich…) et la grille UI/UX sont restées dans ce document.

Le lot 0 produit des schémas d'interface validés, construits à partir d'une revue des logiciels existants. On ne cherche plus un outil à adopter : on extrait les bonnes pratiques et on décide nous-mêmes.

## Démarche

1. **Grilles de comparaison** : d'abord la grille UI/UX, puis une grille fonctionnelle sur le même modèle.
2. **Une fiche par logiciel de référence**, courte, rédigée sur pièces (documentation, captures, vidéos) : les concepts qui font la valeur du produit, courants ou originaux, et ses éléments d'UX. Pas d'étude complète ni de tests.
3. **Comparaison en sens inverse** : partir de nos critères et de nos orientations, et retenir pour chacun le meilleur modèle observé, ou une solution propre (voir [03-synthese-comparaison.md](03-synthese-comparaison.md)).
4. **Schémas d'ergonomie générale** (écrans principaux, enchaînements), avec pour chaque zone les pistes de détail à approfondir.
5. **Validation itérative**, en descendant progressivement dans le détail. Avis de quelques utilisateurs sur les maquettes, si utile.

## Logiciels de référence

| Logiciel | Ce qu'on y regarde |
| --- | --- |
| Picasa 3.9 | L'étalon : navigation par dossiers, retouches en un clic, simplicité |
| Shotwell | Intégration GNOME, import, événements |
| gThumb, Gwenview | Navigation rapide, intégration au bureau |
| digiKam | Étendue fonctionnelle, gestion des tags et des visages ; ce qu'il ne faut pas reproduire en complexité |
| darktable (table lumineuse), LightZone | Actions superposées aux vignettes, tri par notes et rejet |
| Lightroom Classic | Tri (choix / rejet), collections, mots-clés hiérarchiques |
| Apple Photos, Google Photos | Souvenirs, recherche, visages, ergonomie grand public |
| Immich | Recherche par contenu, visages, chronologie |
| Mylio, Excire, Tonfotos | Modèle local d'abord, IA locale, positionnement « après Picasa » |
| Application Photos de Windows | Ce que l'utilisateur a déjà sous la main |

La licence et le modèle économique n'entrent pas dans l'analyse : on y cherche des idées d'ergonomie.

**Projets libres récents, local d'abord, à surveiller :**

| Projet | Technologie | Statut observé |
| --- | --- | --- |
| Lap | Tauri, Rust, Vue | Testé le 13/12/2026 : version très alpha, a fait planter le poste de test. À revoir plus tard, hors fiches pour l'instant |
| PictoPy | Reconnaissance faciale et recherche entièrement locales | En cours d'examen |
| Fotobinder | Tauri, Rust, Svelte | En cours d'examen |

## Principes ergonomiques de référence

Deux référentiels généraux servent de liste de contrôle : les critères ergonomiques de Bastien et Scapin (INRIA, 1993 : guidage, charge de travail, contrôle explicite, adaptabilité, gestion des erreurs, homogénéité, signifiance des codes et dénominations, compatibilité) et les heuristiques de Nielsen. Les principes ci-dessous les déclinent pour une photothèque.

**Actions**

- **Objet, puis action.** On sélectionne, puis on agit : c'est le principe du Xerox Star et de Smalltalk. La sélection est un objet à part entière, avec ses propres actions.
- **Manipulation directe.** Glisser des photos sur un album, une personne, un lieu, un service de tirage.
- **Actions au plus près de l'objet**, en surimpression sur la vignette ou l'image.
- **Menus stables, actions fréquentes en tête.** Les menus qui se réordonnent seuls désorientent : les menus personnalisés d'Office 2000 en ont fait la démonstration. Les menus scindés (Sears et Shneiderman, 1994) recopient les actions fréquentes en tête sans déplacer les autres ; ils donnent de meilleurs résultats.
- **Palette de commandes.** Chercher une action par son nom au clavier (modèle Ctrl-K ou Ctrl-Maj-P, désormais familier). C'est la passerelle naturelle vers une ligne de saisie en langage naturel.
- **Aperçu avant toute action par lot**, et annulation universelle.

**Visualisation**

- **Vue d'ensemble, zoom et filtre, puis détail à la demande** (principe énoncé par Shneiderman en 1996) : des années jusqu'à la photo, sans rupture.
- **Stabilité spatiale** : chaque élément reste à sa place d'une session à l'autre.
- **État visible** en permanence : sélection, filtres actifs, contexte, tâches de fond.
- **La photo d'abord** : l'interface s'efface devant l'image.

**Organisation**

- **Un univers d'objets manipulables** : photos, personnes, lieux, événements, collections, chacun avec ses vues et ses actions.
- **Collections statiques et dynamiques manipulées de la même façon** : un album énumère des photos, une règle les décrit.
- **Tags et règles** : le tag annote, la règle interroge les tags et les métadonnées.

**Innover sans freiner l'adoption**

- **Loi de Jakob** : les utilisateurs passent l'essentiel de leur temps dans d'autres logiciels et attendent que le vôtre fonctionne de la même façon. Les conventions courantes restent la porte d'entrée.
- **La nouveauté comme accélérateur, jamais comme passage obligé** : tout ce que fait la ligne de saisie reste faisable par manipulation directe.
- **Divulgation progressive** : le débutant voit l'essentiel, l'expert découvre le reste à son rythme.

## Orientations retenues

**Trois règles d'ergonomie, prioritaires sur tout le reste.** Le public visé exprime mal ce qu'il fait et n'explore pas : on part de ce qu'il connaît (les dossiers) et on vise « tout présent à l'écran » plutôt qu'« intuitif ».

1. **L'essentiel toujours visible** : les actions que ce public fait réellement sont à l'écran, en clair, sans survol ni raccourci nécessaire.
2. **Peu de gestes à apprendre** : deux ou trois, pas plus.
3. **Le complémentaire derrière « … »** : ce public ne clique pas sur ce qu'il ne comprend pas, donc les menus avancés ne le gênent pas, tant que l'essentiel reste visible.

**Prolongement pour l'utilisateur avancé, sur la même base.** Pas de bascule globale « mode simple / mode expert » : deux interfaces à maintenir, et un utilisateur perdu le jour où le mode change par erreur. À la place, chaque élément de base se prolonge sur place :

| Élément de base | Prolongement avancé | Condition à respecter dès le socle |
| --- | --- | --- |
| Arbre de dossiers | Collections, règles éditables, ensembles, tags porteurs de rôles | Chaque nœud de l'arbre est un objet typé dès le départ, même affiché comme un simple dossier |
| Recherche par mots | Facettes, syntaxe, recherche enregistrée comme règle | Les étiquettes affichées sont une vraie requête structurée, pas un texte libre |
| Grille de miniatures | Densité, superpositions réglables, regroupement par critère | Grille paramétrable, réglages par défaut sobres |
| Bac | Plusieurs bacs nommés, actions par lot avec aperçu, ligne de saisie et MCP | Le bac est un objet « sélection », pas un état de l'écran |
| Tri garder / écarter | Étoiles, couleurs, comparaison, signaux d'aide, raccourcis | Le raccourci est affiché sur chaque bouton : on passe de la souris au clavier sans rien changer |
| Retouche par pavés | Curseurs fins dépliables, copie de réglages, ouverture dans un éditeur externe | Les réglages sont stockés en paramètres, et l'original n'est jamais touché |
| Volumes et sauvegarde | Règles de portée, politique XMP par volume | Réglages regroupés hors des écrans courants |

Deux garde-fous : toute fonction avancée s'atteint à partir d'un élément de base (jamais d'interface parallèle) ; toute action avancée irréversible demande confirmation, puisque n'importe qui peut tomber dessus.

**Un modèle objet.** L'utilisateur manipule son univers, ses objets et ses collections (sélections, albums, règles). Le fonctionnement et l'implémentation suivent ce modèle, pas seulement l'interface. Les liens avec openspaces sont plus nombreux que prévu : les deux réflexions s'alimentent.

**Une vue d'actions sur la sélection.** La sélection courante a sa propre zone, qui montre ce qu'on peut en faire.

**Des actions contextuelles**, propres à chaque outil (tri, retouche, carte, visages) et au contexte (tri initial ou album).

**Des menus d'actions par utilisateur.** Les actions les plus fréquentes de l'utilisateur en tête, sous forme de menu scindé ; puis « … » qui ouvre les autres actions, avec un champ de recherche.

**Une ligne de saisie qui agit sur la sélection.** Commandes ou langage naturel : « ajoute à l'album Bretagne 2024 », « tague Mamie », « garde la meilleure de chaque rafale ». Le résultat est prévisualisé avant d'être appliqué. Elle s'appuie sur le serveur MCP et un modèle local.

### Tags et règles comme concepts de premier rang

**Tags hiérarchiques porteurs de rôles.** Chaque nœud de l'arbre des tags est un objet. Taguer une photo lui donne un rôle, qui apporte ses comportements : `Personnes` apporte « trouver cette personne » et l'âge sur la photo, `Lieux` la carte, `Événements` une plage de dates, `Tirage` un préréglage d'export. Les comportements se transmettent vers le bas de l'arbre.

- **Mécanisme : les traits** (Schärli, Ducasse, Nierstrasz et Black, 2003 ; Squeak, Pharo). Unités de comportement sans état, composées, avec résolution explicite des conflits. Les plugins fournissent les traits, l'utilisateur les attache à des nœuds de son arbre.
- **Un seul parent par tag**, avec des liens ou des alias pour les rattachements secondaires : pas de losange d'héritage dans l'arbre.
- **Côté photo, plusieurs rôles cohabitent** sans problème ; une action de même nom venant de deux branches s'affiche avec sa provenance.
- **L'état vit dans le tag** (la date de naissance appartient au tag `Mamie`, pas à chaque photo).
- **Portabilité** : le chemin du tag voyage en XMP (`lr:hierarchicalSubject`) ; les traits restent des définitions de l'application.
- Un rôle posé sur un nœud est un aspect au sens de la programmation orientée aspect : un trait greffé par une coupe (« ce qui est sous ce nœud »). Voir [Architecture](05-architecture.md) ; la photothèque sert de premier banc d'essai à openspaces.

**Analyse d'image et assistant, deux couches distinctes.** Les analyseurs (visages, recherche par contenu, objets, flou, doublons) tournent en local dans le moteur, en arrière-plan, sur toute la photothèque. L'assistant conversationnel passe par MCP, à la demande, sur une sélection.

**Une arborescence virtuelle** de dossiers, contenant des collections statiques ou des règles. L'arborescence du disque devient une vue parmi d'autres. À confirmer pendant la revue.

### Sélection, marques, actions : trois notions séparées (retenu le 13/12/2026)

| Notion | Définition | Ce que voit l'utilisateur |
| --- | --- | --- |
| Sélection | Les photos cochées : ce sur quoi portera l'action de la barre du bas. Un clic sur la pastille coche ou décoche, sans touche à tenir ; en plus, pour l'utilisateur avancé, les gestes d'un gestionnaire de fichiers (Ctrl-clic, Maj-clic, Maj + flèches, Ctrl-A), sans jamais effacer les autres coches ; une plage partie d'une photo décochée décoche. Elle survit à la navigation, et Ctrl-Z annule aussi une modification de la sélection | Une case sur chaque vignette ; en bas, « 6 photos cochées, dont 2 hors de cette vue » et un lien pour les voir |
| Marques portées par la photo | Corbeille (récupérable 30 jours) et Préférée (★, facultative). Plus de « garder » : c'est l'état par défaut. Plus d'état « à traiter » : « Derniers imports » suffit | ★ sur la vignette ; la corbeille dans l'arbre, avec son nombre |
| Actions | Ce que je fais aux photos cochées : créer un album, ajouter à, retoucher, marquer préférées, corbeille, traitement par lot… | Barre du bas : outils de sélection (Tout cocher, Inverser, Tout décocher), puis les actions, la corbeille toujours à droite |

**Actions individuelles et actions sur la sélection, selon le modèle objet.** Chaque photo porte ses propres verbes : une barre translucide sur la photo courante (★, corbeille, retoucher, voir en grand, « … ») agit sur elle seule, sans toucher à la sélection. La sélection est elle-même un objet (une collection), et la barre du bas porte ses verbes. Les cibles (albums, personnes, lieux, corbeille) sont aussi des objets : glisser les photos cochées sur l'une d'elles applique son action.

**La colonne de gauche est la liste des vues, extensible.** Chaque entrée est une vue sur une source : Photos cochées (la sélection est une vue comme les autres), Ce jour-là, Derniers imports, Dossiers (le disque, par volume), Collections (albums, règles), Personnes, Lieux, Corbeille. De nouveaux types de vues s'y ajouteront (vidéos, documents, vues fournies par des plugins). En tête, un champ pour chercher une vue, prêt pour le langage naturel, et les suggestions de l'IA pour les photos cochées. Chaque vue est aussi une cible : y glisser les photos cochées applique son action.

**Règle d'apparition.** Une vue montre le contenu de sa source ; une photo n'en disparaît que si elle cesse d'appartenir à cette source. Décocher la fait disparaître de « Photos cochées » seulement ; la retirer d'un album, de cet album seulement ; la corbeille, de partout sauf de la corbeille. Aucun de ces gestes ne détruit le fichier.

**Deux façons de sélectionner, un seul mécanisme.** Par ajout : cocher ce qu'on veut, puis agir. Par retrait : « Tout cocher » sur l'événement, décocher ce qu'on ne veut pas, puis agir. « Inverser » relie les deux. Écarter veut seulement dire retirer de la sélection.

**Pas de mode tri séparé.** Trier, c'est ouvrir « Derniers imports » ou n'importe quelle vue, cocher, agir. La grille sert de planche contact ; « Voir en grand » affiche 1, 2 ou 4 photos avec Cocher, ★, Corbeille et Retoucher, et un passage automatique aux suivantes. La retouche s'ouvre comme un panneau de cette vue et s'applique à la photo ou aux photos cochées.

**À affiner : la sélection.** Comportement quand elle contient des photos hors de la vue courante (confirmation avant une action destructive ?), durée de vie (jusqu'à « Tout décocher », ou réinitialisée à chaque action ?), et sélections nommées pour l'utilisateur avancé.

**Vocabulaire des gestes.** La croix veut toujours dire « retirer d'ici, sans rien détruire » (une étiquette de recherche, une photo de la sélection). La corbeille est visible et récupérable 30 jours. Le seul geste destructif est « Vider la corbeille », avec confirmation, ou le vidage automatique après 30 jours. Une fenêtre se ferme par un bouton « Fermer », jamais par une croix.

**Annulation.** Ctrl-Z partout où c'est possible ; corbeille en deux étapes pour tout le reste.

**Actions superposées à l'image.** Les actions sur une photo (noter, rejeter, retoucher, nommer) apparaissent en transparence sur la vignette ou l'image, plutôt que dans un menu.

**Annotation qui fixe le vocabulaire.** Les réponses à « qui, où, quoi » deviennent des tags structurés (personne, lieu, événement), réutilisés ensuite en saisie. Le vocabulaire se construit par l'usage au lieu d'être défini à l'avance.

**Pas de gamification.** Ni badges ni points ; le plaisir vient du rythme et des souvenirs.

**À voir :** le niveau d'accessibilité (taille des polices et des boutons), après la revue.

**Intuitif et novateur, sans rupture** qui freinerait l'adoption.

## Intégration au bureau

L'application doit pouvoir remplacer Shotwell, gThumb ou l'application Photos de Windows comme application photo par défaut, et s'intégrer au gestionnaire de fichiers.

| Point d'intégration | Linux (GNOME, KDE) | Windows |
| --- | --- | --- |
| Application par défaut | Fichier `.desktop` et associations MIME | Associations de fichiers, « Ouvrir avec » |
| Import à l'insertion d'une carte | Gestionnaire de médias amovibles (type `x-content/image-dcf`) | Lecture automatique (AutoPlay) |
| Gestionnaire de fichiers | Extension Nautilus, menu de service Dolphin | Menu contextuel de l'Explorateur |
| Métadonnées visibles dans le gestionnaire | Selon le gestionnaire | Gestionnaire de propriétés (tags et notes dans l'Explorateur) |

C'est le point de jonction avec openspaces : agir sur une photo, comme sur un objet typé, depuis le gestionnaire de fichiers ou le bureau, sans ouvrir l'application.

## Livrables et suite

1. Une fiche par logiciel de référence, selon la grille de lecture.
2. Une liste compilée des critères et des modèles d'interaction retenus.
3. Des schémas d'ergonomie générale : navigation, tri, annotation, recherche.
4. Pour chaque schéma, les pistes de détail à approfondir.

Si utile, avis de quelques utilisateurs (le père, d'anciens utilisateurs de Picasa) sur les maquettes, sans protocole lourd.

- [ ] Revue des logiciels de référence
- [ ] Compilation et validation des critères
- [ ] Premiers schémas d'ergonomie générale

Maquette de principe : [docs/maquette/](maquette/) (copie de l'[artefact Design](https://claude.ai/artifact/4UdS3paAp4k6oshDXw75BR)).
