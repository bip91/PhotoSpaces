# Inventaire des actions (à valider)

Relevé le 29/12/2026 dans le code de la branche `actions`, pour la nouvelle barre. Modèle et règles : [06](06-actions-et-cibles.md). Maquette : [Actions.html](maquette/Actions.html).

Cibles : **C** les photos (ou visages) cochées · **1** une seule · **V** la vue, rien de coché · **O** un objet désigné par sa ligne ou sa carte. Une cible entre parenthèses est à ajouter ; les autres existent.

## Les 55 actions du registre

### Regarder (8)

| Action | Identifiant | Cibles | Raccourcis | Changement |
| --- | --- | --- | --- | --- |
| Voir en grand | `large` | C, 1, (V) | barre de la photo, double clic, Entrée, « En grand » en haut | |
| Diaporama | `slideshow` | C, V, (1) | sous un album, s'il est gardé | en grand : part de la photo affichée |
| Livre | `book` | C, V, (1) | sous un album, s'il est gardé | |
| Sur la carte | `map` | C, V, (1) | « Carte » en haut | |
| Voir la photo d'un visage | `face_photo` | C, 1 | barre du visage | se fond dans « En grand » |
| Voir les photos d'un appareil | `camera_photos` | C, 1, O | « … » de sa carte | |
| Ouvrir avec l'application habituelle | `open_with` | 1 | « … » de la photo ; double clic pour ce qui n'est pas une photo | |
| Montrer le dossier | `show_folder` | 1 | « … » de la photo | |

### Partager (3)

| Action | Identifiant | Cibles | Raccourcis | Changement |
| --- | --- | --- | --- | --- |
| Imprimer… | `print` | C, V, (1), (O) | « Sortir ▾ » du livre | en premier |
| Faire un PDF… | `pdf` | C, V, (1), (O) | « Sortir ▾ » du livre | |
| Faire une page Web… | `web` | C, V, (1), (O) | « Sortir ▾ » du livre | |

### Ranger (5)

| Action | Identifiant | Cibles | Raccourcis | Changement |
| --- | --- | --- | --- | --- |
| Ajouter à un album | `album_add` | C, 1 | fiche | |
| Nouvel album… | `album_new` | C, 1 | fiche | |
| Retirer de l'album | `album_remove` | C, 1 | « … » de la photo, ✕ de la fiche | seulement dans un album |
| Noter | `rate` | C, 1 | fiche | |
| Une étoile de plus | `more_stars` | 1 | barre de la photo | reste un raccourci, hors menu |

### Qui, où, quoi (17, ramenées à 4 rubriques)

| Rubrique | Dire | Confirmer ce qui est proposé | Refuser ou retirer |
| --- | --- | --- | --- |
| **Qui** (visages) | `name_person`, `name_new` | `confirm_person` | `not_person`, `unidentify` |
| **Où** | `locate`, `locate_new`, `locate_online` | `locate_proposed` | `unlocate` |
| **À quelle occasion** | `event`, `event_new` | `event_proposed` | `event_remove`, `event_refuse` |
| **Ce qu'on y voit** | `confirm_thing` avec une catégorie | `confirm_thing` sans catégorie | `refuse_thing` |

Cibles : C et 1 partout. Raccourcis : la fiche ; pour les visages, le titre de leur bande.

Changements : dans chaque rubrique, **un seul « dire »** (les noms connus, puis « Quelqu'un d'autre… », « Un autre lieu… »), qui propose lui-même de créer ou de chercher en ligne. « Confirmer » et « Refuser » n'apparaissent que s'il y a une proposition, **avec son nom** (« C'est Lucie », « Pas à Cancale »).

### Retoucher (1 au registre, 14 dehors)

| Action | Identifiant | Cibles | Raccourcis | Changement |
| --- | --- | --- | --- | --- |
| Enregistrer comme version | `save_version` | C, 1 | tête de l'écran de retouche | quitte « Partager » |

### Corbeille (4)

| Action | Identifiant | Cibles | Raccourcis | Changement |
| --- | --- | --- | --- | --- |
| Mettre à la corbeille | `trash` | C, 1 ; jamais V | barre de la photo, Suppr | |
| Remettre en place | `restore` | 1, (C) | barre de la photo, dans la corbeille | |
| Tout remettre en place | `restore_all` | O (la corbeille) | | seulement dans la corbeille |
| Vider la corbeille… | `empty_trash` | O (la corbeille) | | seulement dans la corbeille, confirmée |

### Hors des six verbes (17)

| Où | Actions | Pourquoi |
| --- | --- | --- |
| À gauche de la barre, avec le compte | `check_all`, `clear`, `invert`, `show_checked` | elles désignent la cible. « Inverser » passe dans la saisie : rarement utile |
| « … » d'une photo | `check_day` | désigne ; double « Tout cocher » du titre du jour |
| En haut | `undo`, `save_search` | déjà là : « Annuler », « Enregistrer » |
| « Affichage ▾ » | `bigger`, `smaller` | manipulent l'interface |
| Colonne, « + Ajouter des photos… » | `open_folder` | ne porte sur aucune photo déjà là |
| Colonne, « … » de « Personnes », d'« Objets » | `recognise` (une valeur par reconnaisseur : visages, objets) | travail de fond sur toute la photothèque |
| Colonne, « … » du disque | `write_sidecars` | réglage du support |
| « … » d'un appareil (**O**) | `camera_owner`, `camera_owner_new`, `camera_clock`, `camera_rename` | portent sur l'appareil, pas sur ses photos. Un seul « Propriétaire… » |
| Disparaît | `info` | la fiche dit la même chose, et mieux |

Toutes restent atteignables en les tapant dans « Que faire ? », sauf `info`.

## Ajouté avec la barre (29/12/2026)

- `retouch` (Retoucher) : ouvre les outils sur la photo, ou sur les cochées l'une après l'autre. « Retouche » a quitté « Grille | En grand | Carte » ; « Terminé » ou Échap ramène d'où l'on vient.
- `person_on`, `person_on_new` (Qui) : dire qui est sur des photos, sans désigner de visage.
- `say_thing` (C'est : une catégorie), séparée de « C'est bien cela » ; aussi hors de l'onglet « Étiquettes » (remplace `thing_on`).
- `new_thing` (30/12/2026 : une catégorie de la personne, dite des photos ; dans le champ de `say_thing`) et, sur la catégorie elle-même, `thing_photos`, `thing_add`, `thing_also`, `thing_not_in` ; `move` (« Déplacer vers ») pour une catégorie, un lieu, un événement (31/12/2026).
- Un menu ne montre que les cinq noms dits en dernier (lieux, personnes, événements, objets, albums), et un champ en tête qui filtre tous les autres à la frappe, puis propose d'en ajouter un (« Nouveau lieu « Dinan » », « Chercher « Dinan » en ligne ») (30/12/2026). Il remplace « Un autre lieu… », « Quelqu'un d'autre… », « Nouvel album… », « Choisir… », « Tous les albums ». Sur « Qui, où, quoi », il cherche dans toutes les questions à la fois.
- `large` accepte la vue.
- Le menu d'un verbe se fait depuis le registre, par rubrique (`presentation/topics`, `presentation/menus`, sans Qt) ; la fiche prend le même, sur sa photo. Le menu d'un visage et celui des objets aussi (30/12/2026) ; « Chercher les objets sur ces photos » (`look_objects`, `look_faces`) y est proposé pour celles que la reconnaissance n'a pas vues, une ou plusieurs.
- Les quatre actions des appareils sont dans « Qui, où, quoi » quand on en coche, et non dans le « … » de leur carte : plusieurs appareils se disent ainsi d'un coup.

## Ce qui agit sans être au registre

À y faire entrer, pour être tapé, annulé et présenté comme le reste.

| Cible | Actions | Aujourd'hui dans |
| --- | --- | --- |
| Une photo → Retoucher | tourner, miroir, redresser, recadrer, corriger automatiquement, régler lumière et couleurs, effet, force de l'effet, taille, revenir à l'original ; retirer le recadrage, le redressement, la correction ; faire de même sur les cochées | écran de retouche |
| Une photo d'un album | légende | en grand, livre |
| Dossier, disque | relire, retirer de la liste, quand écrire les retouches | « … » |
| Épisode | nommer, couper, rattacher au précédent ou au suivant | « … » de sa case |

Les réglages du diaporama et du livre (durée, mise en page, ordre) restent chez eux : ils manipulent la présentation ouverte.

## Ce que l'inventaire révèle

1. **La cible n'était décrite que par oui ou non** (`needs_checked`). Fait le 29/12/2026 : chaque action déclare les cibles qu'elle accepte, et refuse les autres.
2. **« Retoucher » est presque tout entier hors du registre.** « Corriger automatiquement » sur 12 photos cochées est impossible aujourd'hui, sauf à en retoucher une puis à copier : or la mesure doit se faire photo par photo.
3. (Fait le 30/12/2026.) **La fiche court-circuite le registre** pour les étoiles, les ✕, « C'est cela » et les objets. Le résultat est annulable, mais deux chemins font la même chose.
4. **« Voir la photo » avec plusieurs visages cochés n'ouvre que la première**, sans le dire.
5. **Dans la corbeille, on remet une photo ou toutes**, jamais quelques-unes : rien ne s'y coche.
6. (Fait le 30/12/2026.) **On ne peut supprimer ni un lieu ni un événement** créé par erreur, alors qu'une personne ou un album, oui.
7. (Fait le 30/12/2026.) **Un même objet a ses verbes à deux endroits** : boutons sous la colonne pour un album, « … » pour un lieu, les deux pour une personne. Tout va dans « … ».
8. **« Pas elle » est écrit sur le bouton quelle que soit la personne** : dire son nom, « Pas Paul ».

## Tranché et à trancher

- **Visages cochés** : « Regarder », « Partager » et « Ranger » agissent sur leurs photos ; ni retouche ni corbeille (fait).
- **« Inverser »** : seulement en le tapant (fait). « Cocher toute la journée » reste dans le « … » d'une photo.
- **Cocher dans la corbeille**, pour en remettre quelques-unes : utile, mais après la barre.

## Ordre de construction proposé

1. `presentation/actions` : chaque action dit son verbe et ses cibles ; `Target` dit sa sorte et son nom. Sans rien changer à l'écran. **Fait le 29/12/2026.**
2. La barre du bas : les six verbes, la cible en tête de leurs menus. **Fait le 29/12/2026.** « Que faire ? » et « Répéter » restent (étape 4).
3. « Corriger automatiquement », « Revenir à l'original » et les effets au registre, sur plusieurs photos. **Fait le 30/12/2026**, avec « Tourner » et « Miroir » (en le tapant) : verbes du trait `Editable` (`core/editable`), un pas d'annulation pour toutes ; chaque photo est mesurée pour elle-même, en arrière-plan (`quick/correcting`, « Arrêter » ne change rien).
4. ~~Le champ du haut cherche et agit ; « Que faire ? » et « Répéter » partent.~~ **Abandonné le 30/12/2026** : « Granville » y serait à la fois un filtre et un lieu à donner aux photos cochées ; en haut on cherche, en bas on demande. À la place (fait le 30/12/2026) :
   - « Répéter » n'offre que ce qui a été fait à des photos désignées (`ActionSpec.repeats`), plus « Tout décocher » ni « Agrandir le texte » ;
   - « Que faire ? » offre aussi les filtres, « Montrer : Granville », qui deviennent une étiquette du champ du haut. D'abord si rien n'est coché, ou si on les demande (« montrer Granville ») ; sinon après ce qu'on peut faire des photos cochées.
   - Avant l'étape 5, séparer le geste (cœur) de son offre (présentation). **Fait le 30/12/2026** : un geste est le verbe d'un trait, qui dit ce qu'il prend (`@verb(label, paramètres)`, `core/parameters`) ; `ActionSpec.does` le nomme, et ne garde que les mots, la place et le moment où l'offrir. La note et les albums sont devenus des traits avec leurs verbes (`core/rated`, `core/member`).
5. Les « … » de la colonne, puis la fiche, par le registre. **Fait le 30/12/2026** :
   - Un album, une règle, une personne, un lieu, un événement ont leurs gestes dans le cœur (`core/subjects`, traits `Named`, `Removable`, `Person`, `Event`) : renommer, supprimer, date de naissance, dates, ajouter une personne. Ils sont au catalogue, dans le « … » de la ligne, et se tapent dans « Que faire ? » quand l'objet est montré.
   - Supprimer vaut aussi pour un lieu ou un événement : aucune photo n'est touchée, ce qu'il contenait remonte d'un niveau, une question s'il est dit sur des photos, un pas d'annulation. Ce que l'application a nommé (« Toutes les photos », les catégories) ne se renomme ni ne se supprime ; une catégorie se renomme.
   - Plus de boutons sous la colonne : tout est dans « … », les vues gardées d'un album (Diaporama, Livre) comprises.
   - La fiche passe par le registre pour les étoiles, les ✕, « C'est cela » et « Pas cela » : « Répéter » les connaît.
   - Reste hors du registre : le menu d'un dossier (il parle d'un disque et d'un chemin), les gestes d'un épisode.

## Un commentaire sur chaque photo (demandé et fait le 30/12/2026)

Quelques mots, ou une histoire, sur une photo ou sur toutes les cochées : « Commentaire… » dans « Qui, où, quoi », dans la fiche, ou en tapant « commentaire Chez Mamie ». La mise en forme Markdown est facultative, jamais expliquée à qui ne la connaît pas. Sur plusieurs photos dont les commentaires diffèrent, la fenêtre dit qu'ils seront remplacés. On cherche dedans par « Commentaire : … ».

Il est distinct de la légende, propre à la place d'une photo dans un album. Mais il en tient lieu là où il n'y en a pas (décidé et fait le 30/12/2026) : diaporama, livre, PDF, impression et page Web montrent la légende de l'album, sinon le premier paragraphe du commentaire, sans sa mise en forme ; la fenêtre d'avant une sortie le dit. Reste à voir : s'il s'écrit à côté des photos (`dc:description` du `.xmp`).

## Demander avec « ! » (décidé le 30/12/2026, première version faite le même jour)

« Que faire ? » reste une complétion exacte. Une demande qui commence par « ! » s'adresse à un assistant : un mode avancé, que l'on ne rencontre pas par hasard. Dans l'ordre :

1. **Le catalogue** : chaque geste du cœur dit son nom, ce qu'il prend, sur quoi il agit, sans rien de l'écran. **Fait le 30/12/2026** (`core/catalogue`) pour les photos : note, albums, lieu, événement, personnes, objets, retouche. Un argument faux ne fait rien et dit pourquoi. Restent hors du catalogue : la corbeille, les visages (désignés à l'écran), les appareils.
2. **MCP**, sur ce catalogue : d'abord la lecture seule (chercher, compter, décrire), puis les gestes annulables, auteur `agent`. Jamais « Vider la corbeille ». Désactivé par défaut. **Lecture seule faite le 30/12/2026.**
3. **Un modèle local extrêmement petit**, derrière « ! », pour aider la personne. À mesurer sur le PC de développement, la plus ancienne machine visée, avant de promettre quoi que ce soit : temps de réponse, mémoire, part de demandes comprises.

Deux règles :

- **L'assistant prépare, la personne valide** : les étiquettes se posent en haut, l'action attend un bouton qui dit sur combien de photos.
- **Le moins de données possible sort** : la recherche s'exécute ici, et l'assistant reçoit d'abord un nombre et une poignée de résultat (« 34 photos, r1 »), sur laquelle il peut continuer (« r1, à Granville », « r1 dans un album »). Les noms, lieux, dates, chemins ne sont donnés que si la demande les exige et que la personne l'a permis ; les images, jamais sans accord. À noter : les mots de la demande elle-même (« Lucie », « Granville ») partent avec elle vers un modèle en ligne ; seul le modèle local n'envoie rien.

### MCP (fait le 30/12/2026)

Un assistant installé sur l'ordinateur (Claude Desktop, ou tout client MCP) peut interroger la photothèque, l'application ouverte ou non. Il ne peut rien y changer : il travaille sur une copie de l'univers, en mémoire.

**Désactivé par défaut.** « Que faire ? », puis « Assistant extérieur… », propose quatre accords, relus à chaque question : le retirer vaut aussitôt.

| Accord | Ce qui sort |
| --- | --- |
| Aucun accès (par défaut) | Rien |
| Compter seulement | Des nombres, les types de fichiers, les étoiles |
| Compter et lire | Aussi les noms, lieux, dates, événements, commentaires, noms de fichiers. Jamais les images, ni les dossiers |
| Compter, lire et proposer | La même chose ; il peut proposer de noter, localiser, ranger dans un album |

Six outils : `chercher` (les mêmes mots que « ! » ; répond « 34 photos, résultat r1 », et ce qui n'est pas compris), `repartir` (un résultat par année, personne, lieu…), `decrire` (50 photos au plus), `noms`, `proposer`, `reponse`.

À savoir :

- « Compter seulement » ne donne aucun nom, mais répond à « combien de photos de Lucie ? » : celui qui connaît un nom peut le vérifier.
- Pour une personne, le nombre est celui de l'écran : les photos où elle est nommée et celles où l'application la reconnaît, comptées à part (« dont 16 où l'application croit la reconnaître »).

**Proposer un changement.** L'assistant n'écrit jamais dans la photothèque : il dépose sa proposition dans un fichier à part, et l'application ouverte la montre sur une carte.

- La carte dit le geste, le nombre de photos et comment elles ont été trouvées : « Oui, sur ces 5 photos », « Voir ces photos », « Non ».
- L'application vérifie tout elle-même et écrit la carte avec ses mots, jamais avec ceux de l'assistant.
- Une seule proposition à la fois. « Oui » fait un seul pas d'« Annuler », noté dans le journal comme fait par un `agent`.
- Un lieu ou un album qui n'existe pas n'est créé que si l'assistant le demande expressément ; sinon les noms proches lui sont dits.
- Application fermée, ou accord retiré : rien n'est fait, et l'assistant le sait.
- Jamais la corbeille, ni un fichier. Les événements, les personnes et les commentaires pourront s'ajouter de la même façon.
- Ensuite : un journal lisible de ce qui a été demandé.

### Première version, par des règles (faite le 30/12/2026)

« ! un diaporama de Lucie à Granville en 2023 ». Rien ne sort du PC, aucun modèle.

- **Pendant la saisie**, la liste dit ce qui est compris (« Montrer Lucie · Granville · 2023, puis : Diaporama »), et dessous, en gris, ce qui ne l'est pas, mot pour mot (« Pas compris : « floues » »).
- **Entrée** pose les étiquettes en haut. S'il y a quelque chose à faire, une carte au-dessus de la barre l'annonce et attend : « Oui, sur ces 30 photos » ou « Non ». Elle suit les étiquettes : en retirer une, mal comprise, change le nombre.
- **Sans dire quelles photos** (« ! donne deux étoiles »), l'action porte sur les photos cochées, comme toute ligne de « Que faire ? ».
- **Compris** : personnes, lieux, événements, albums, objets, dossiers connus, une faute de frappe pardonnée ; « sans Paul » ; « Paul et Manon » ensemble, « Paul ou Manon » l'un ou l'autre ; jour, mois, année, « entre 2015 et 2018 », « l'été dernier » ; vidéos ; étoiles, « mes plus belles » ; « combien ».
- **Jamais** : jeter ou envoyer. La réponse dit comment le faire soi-même.
- Chaque action dit elle-même comment on la demande (`ActionSpec.said`) : une nouvelle action s'ajoute là, sans toucher au reste.

À voir à l'usage : les phrases de vraies personnes (les règles sont écrites d'après des demandes inventées), et garder ici les demandes non comprises, si la personne l'accepte.

### Essai de modèles locaux (30/12/2026)

Hors de l'application (llama.cpp, processeur seul), sur le PC de développement (Ryzen 5 2500U, 6 Go), 60 demandes en français, noms inventés. « Juste » : filtres, action et argument tous bons.

| | Juste | Modification proposée à tort | Attente médiane | Mémoire |
| --- | --- | --- | --- | --- |
| Gemma 3 270M, tout | 3 / 36 | 5 | 2,0 s | 480 Mo |
| LFM2.5 350M, tout | 4 / 36 | 18 | 1,4 s | 510 Mo |
| Qwen3.5 0,8B, tout | 25 / 60 | 9 | 2 à 3 s (10 s la première) | 1 Go |
| Règles pour les noms, Qwen pour l'action | 37 / 60 | 4 | 0,6 s | 1 Go |
| Règles, Qwen si elles ne reconnaissent aucun verbe | 46 / 60 | 4 | 0 ou 0,6 s | 1 Go |
| Règles seules (noms connus, dates, une quinzaine de verbes) | 56 / 60 | 1 | < 10 ms | 0 |

Les règles ont été écrites en connaissant les demandes : leur score est flatteur, à refaire sur de vraies phrases d'autres personnes. Les modèles ont été pris tels quels, avec une seule consigne chacun, sans entraînement ; aucun de plus d'un milliard de paramètres n'a été essayé.

**Constat** : à cette taille et sans entraînement, un modèle n'apporte rien aux règles, il les dégrade.
