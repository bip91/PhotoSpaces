# Architecture technique et modèle objet

Brouillon ouvert le 17/12/2026. Remplace la question ouverte « Modèle objet des espaces » de [01](01-expression-de-besoin.md). Les points **décidés** sont marqués comme tels ; le reste est une proposition à discuter.

## Objet du document

Le POC a validé l'ergonomie, mais son modèle s'est construit fonction par fonction : le fichier sert d'identité, les types sont une liste fermée, les contenants et les capacités sont des cas particuliers, le travail de l'utilisateur est réparti dans quatre stockages. Ce document fixe le modèle objet et l'architecture du moteur avant de reprendre le code.

Le modèle reprend les concepts d'openspaces (`~/src/openspaces`, `docs/spec.md`) : la photothèque en est le premier cas concret, et les deux réflexions avancent en parallèle.

## Décisions

| # | Décision | Date |
| --- | --- | --- |
| A1 | Modèle orienté objet réel : types hiérarchisés, traits composables, liens typés ; plus de cas particuliers dans l'interface | 17/12/2026 |
| A2 | Concepts et vocabulaire compatibles avec openspaces (glossaire ci-dessous), sans dépendre de son code | 17/12/2026 |
| A3 | Couches : univers (la personne) → espaces (activités) → contenants → objets | 17/12/2026 |
| A4 | Le premier type d'espace est la **Photothèque** ; d'autres types d'espace viendront s'il n'y a pas que des photos | 17/12/2026 |
| A5 | Stockage SQLite sur le poste, pour l'instant | 17/12/2026 |
| A6 | Une photo peut avoir des variantes associées (original, restaurée, recadrée), liées entre elles | 17/12/2026 |
| A7 | Un trait est une unité de comportement transverse ; un aspect est un trait greffé par une coupe ; un type est la coupe implicite « mes instances » | 17/12/2026 |
| A9 | Une seule Photothèque pour commencer : deux objets support, `Universe` (l'univers de la personne, voir A11) et un `Space` unique ; on décide au fur et à mesure sur lequel poser chaque attribut, méthode ou trait. Espaces multiples, perméabilité et univers global seront réifiés plus tard. D'ici là, seules les coutures sont posées (voir « Un seul espace d'abord ») | 18/12/2026 |
| A10 | Le moteur fait foi ; le XMP est sa projection durable et le format d'échange. En contrepartie : sauvegarde automatique de la base de l'univers, projection XMP suffisante pour reconstruire la base, divergences arbitrées (voir « Vérité et projection XMP ») | 18/12/2026 |
| A11 | L'univers est celui de **la personne**, pas du poste : on le retrouve depuis n'importe quel appareil, comme un compte iCloud ou Google. Le poste n'était que le support de départ d'openspaces. Les univers globaux sont les univers de partage (famille, association). Le statut de l'appareil reste à creuser | 18/12/2026 |
| A12 | Les faits sont à l'univers, une seule fois : un objet, un lien (« Nina est sur P ») n'appartient à aucun espace. Un espace **tient** des objets (`holds`) ou les **voit** par perméabilité ; ce qui est propre à son activité devient un objet de l'espace (événement, citation, album) qui pointe vers ceux de l'univers. Le contexte d'un changement (depuis quel espace) est noté dans l'opération, pas dans le lien. La perméabilité est toujours un filtre explicite, jamais une fuite par défaut, entre deux espaces d'un même univers. Entre deux univers, rien ne passe directement : seulement par une **frontière**, le lien entre les deux univers, portée pour chaque espace partagé par un calque de sortie (ce que je montre, vérifié à l'export) et un calque d'entrée (ce que j'accepte) ; c'est là le point de sécurité. Le mode de partage entre univers reste à définir (voir « Faits, espaces, perméabilité ») | 18/12/2026 |
| A13 | Un affichage (grille, bande, liste…) est porté par la vue et demande ; l'aperçu est fourni par l'élément (trait `Previewable`, un décodeur par type) et ne donne que le contenu, jamais la mise en page. Voir « Affichages et aperçus » (à valider) | 19/12/2026 |
| A14 | Un seul langage de critères sur les attributs : une expression (conditions, ET, OU, Sauf, parenthèses) sur des attributs déclarés par les traits, chacun géré selon son type de données. Il sert la barre de recherche, les règles, le regroupement de la grille, et demain la perméabilité et les calques. Voir « Critères : un langage sur les attributs » (à valider) | 19/12/2026 |
| A15 | Vue en grand, diaporama, album mis en page, livre et sorties sont un même mécanisme en trois objets : une **suite** (une vue ou les cochées, son ordre et ses groupes), un **gabarit** (une page à cadres : aperçus, textes par attribut, titres de groupe) et une **présentation**, générique, dont dérivent Parcours (vue en grand), Défilement (diaporama) et Composition (impression, livre, PDF, Web) ; un diaporama ou un livre gardé est un objet de l'univers. Les verbes d'une page viennent des traits de ses éléments ; une sortie passe par le calque de sortie. Voir « Visualiseurs et gabarits » (à valider) | 19/12/2026 |
| A16 | La reconnaissance **propose des liens d'une photo vers un sujet**, et rien de plus : une personne (« Lucie », par la ressemblance des visages), une étiquette (« bateau », « voiture », par un classement de la photo entière). On ne descend pas dans la compréhension de la photo : pas d'objet « partie », pas de hiérarchie de détections ; un visage n'est que la zone portée par le lien. Les membres de vue restent les photos. Chaque reconnaisseur est un objet (`Recogniser`), construit par l'application et composé, pas l'entrée d'un registre ; il propose vers les sujets sous un nœud ; ses propositions se **recalculent** (cache jetable) et deviennent des faits quand on les confirme. Tout se fait sur la page principale. Voir « Sujets et reconnaissance » (à valider) | 20/12/2026 |
| A8 | Les tags porteurs de rôles sont des objets : un nœud joue le rôle de classe pour ce qui est en dessous (prototypes), une feuille comme « Mamie » est une instance persistée | 17/12/2026 |
| A17 | **Univers, espace, collection, frontière** : quatre mots, quatre questions. L'univers (à qui ?) est l'ensemble des objets d'une personne, ou d'un groupe pour l'activité qu'il partage. L'espace (pour faire quoi ?) est une activité, ce qu'on y voit et y fait. La collection (lesquels ?) est un album ou une règle. La frontière (qu'est-ce qui passe, vers qui ?) réunit une collection, un calque, une destination et un sens. Un espace n'est pas une frontière, il en a aucune, une ou plusieurs ; elles sont internes (vers un autre espace du même univers) ou externes (vers un autre univers). Précise A12. **Pas encore stable** (28/12/2026) : espace, calque, frontière et objet-frontière se recouvrent ; à éprouver sur des cas réels avant tout code. Voir « Les frontières d'un espace » | en cours |

## Glossaire

Le vocabulaire est dans [00-glossaire.md](00-glossaire.md), seule référence pour les documents et le code.

## Les couches

```
Univers (la personne)
├── identités partagées par tous ses espaces : personnes, lieux
├── couche physique : volumes, fichiers, empreintes (jamais visible d'un espace partagé)
├── frontières de ses espaces : internes (entre eux), externes (vers un autre univers)
└── Espaces (activités), typés
     ├── « Mes photos »  : Photothèque, privée
     ├── « Famille »     : Photothèque, partagée avec les enfants
     └── « Généalogie »  : Photothèque, partagée avec le cercle
          └── Contenants : dossiers, albums, recherches enregistrées, sélection, corbeille
               └── Objets typés : Photo, Video, Document, Person, Place, Event, Tag…
```

**Une photo n'appartient pas à un espace, elle y participe.** Son identité vit dans l'univers ; un espace la référence par un lien. La même photo sert à « Famille » et à « Généalogie ». C'est le cas qu'openspaces n'a pas encore résolu (ses objets sont rattachés à un seul espace).

**Complexité exposée minimale.** Avec un seul espace, la couche est invisible : la colonne de gauche ressemble à celle du POC. Les espaces apparaissent en tête de colonne à partir du deuxième.

### Le code : quatre couches, une seule direction (décidé le 29/12/2026, fait le 30/12/2026)

| Couche | Dossier | Ce qu'elle sait |
| --- | --- | --- |
| Moteur | `engine/` | objets, traits, liens, journal ; aucun thème |
| Cœur | `core/` | la photothèque : persistance et fonctions métier (relations, vues, recherche, corbeille, retouches…) |
| Présentation | `presentation/` | ce que toute interface doit savoir : actions et cibles, menus et rubriques, colonne (`column`), types de l'onglet « Étiquettes » (`kinds`), affichages, présentations et gabarits, sorties, carte |
| Expressions | `quick/` (Qt) ; plus tard Web, mobile | dessiner, transmettre les gestes |

Rien ne dépend de ce qui est au-dessus, et seule une expression connaît Qt (`tests/test_layers.py`). Le cœur dit ce qui est (un lieu a des coordonnées, une personne est probable pour toute une bande) ; la présentation dit comment on l'offre (un verbe, un mot, une icône). Reste dans le cœur, à sortir : les textes des sources (étiquette, vue vide, titres des groupes) ; et une séance (vue, coches, courante) est encore dans `quick/`.

## Un seul espace d'abord

Décision A9 : la première version n'a qu'un espace, la Photothèque. On ne construit ni la perméabilité, ni plusieurs espaces, ni l'univers global. On pose seulement les coutures qui rendront la réification peu coûteuse :

| Couture | Aujourd'hui | Plus tard |
| --- | --- | --- |
| Objets support | un objet `Universe` (la personne : ses volumes connus, ses préférences, ses identités comme les personnes) et un objet `Space` « Photothèque » qu'il contient ; les contenants (albums, recherches enregistrées, sélection, corbeille) sont rattachés à l'espace | plusieurs `Space` dans l'univers ; plus tard, rattachement à des univers globaux |
| Identité des objets | dans l'univers (la base), jamais rattachée à un espace : aucune colonne « espace » sur les objets | inchangé |
| Participation | implicite : tout objet de l'univers est dans la Photothèque | des liens `participates`, créés par une migration (une requête) |
| Lecture | prévu : les services reçoivent l'espace courant en paramètre ; constaté le 28/12/2026 : sept fichiers lisent `engine.space`, et le moteur refuse un univers à deux espaces. À reprendre avant le deuxième | la perméabilité s'y branche comme filtre, en un seul endroit |
| Attributs propres à un espace | aucun : tout est attribut de l'objet | traits greffés par la coupe « dans cet espace » |

## Types

Héritage simple, parent unique. Un type déclare ses attributs et les traits qu'il compose.

```
Object
├── Element                      ce que l'utilisateur possède et regarde
│   ├── Media
│   │   ├── Photo                objet logique : un fichier principal + compagnons
│   │   │   └── Scan             + verso, date de numérisation
│   │   └── Video
│   └── Document                 sous-types calés sur la hiérarchie MIME
├── File                         fichier physique ; représente un Element
├── Container
│   ├── Folder                   calculé depuis le disque, lecture seule
│   ├── Album                    statique : des liens, dans un ordre
│   ├── SavedSearch              dynamique : une requête (dossier dynamique d'openspaces)
│   ├── Selection                les photos cochées
│   └── Trash
├── Subject                      ce dont parlent les éléments ; arbre à parent unique
│   ├── Tag
│   ├── Person
│   ├── Place
│   └── Event
├── Volume
└── méta-objets : Space, ObjectType, Trait, Recipe, ViewTemplate
```

Points à retenir :

- **Le modèle ne présuppose pas la photo** : un nouveau type d'élément (scan, PDF) est un sous-type, pas une branche du code.
- **Photo et fichier sont distincts.** Une photo regroupe un fichier principal et ses compagnons (RAW + JPEG, photo animée, verso). Un fichier se retrouve par son empreinte s'il est déplacé hors de l'application.
- **Les méta-objets sont des objets** (comme dans openspaces) : un type, un trait, une recette se versionnent et se partagent.

## Traits et aspects

Un trait et un aspect répondent au même problème : les préoccupations transverses, que l'héritage simple ne sait pas ranger. On retrouve les deux moitiés de la programmation orientée aspect (AspectJ) : les déclarations inter-types (ajouter des membres à un type depuis l'extérieur) et les advices (réagir à un point de jonction).

- **Un trait** est une unité de comportement transverse, sans état propre : des attributs, des verbes, des filtres, des vues, et des réactions à des événements.
- **Un aspect** est un trait greffé par une coupe sur les objets qu'elle désigne.
- **Un type** qui compose un trait n'est que le cas le plus simple : la coupe « mes instances ».

Coupes envisagées :

| Coupe | Exemple | Trait greffé |
| --- | --- | --- |
| Instances d'un type | toutes les `Media` | `Datable`, `Rateable` |
| Sous un nœud de l'arbre des sujets | ce qui est sous « Personnes » | `Person` (le nœud), `Depicts` (les photos liées) |
| Dans un espace | les photos de « Généalogie » | certitude d'identification, date en fourchette |
| Par une requête | les photos d'avant 1980 | « raviver une vieille photo » |

L'Aspect d'openspaces (coupe + action) est le cas d'un trait qui ne porte qu'une réaction.

Deux garde-fous :

1. **Visibilité** : un objet liste ses traits et leur provenance (« Datable, par le type Media », « Depicts, par le tag Mamie »). L'échec de la programmation orientée aspect, c'est l'action à distance invisible (invariant 8 d'openspaces).
2. **Conflits explicites** : si deux traits apportent un verbe de même nom, il s'affiche avec sa provenance (traits de Pharo).

La perméabilité n'est ni un trait ni un aspect : c'est un filtre à la lecture, à la frontière d'un espace. En faire des aspects produirait des copies modifiées au lieu d'une projection.

Un trait déclare :

| Déclaration | Effet | Remplace dans le POC |
| --- | --- | --- |
| Attributs | champs validés à l'écriture | champs codés en dur d'`Element` |
| Verbes | apparaissent seuls dans « Que faire ? », « Autres », la barre de la photo, l'historique | registre `ACTIONS` |
| Filtres | apparaissent seuls dans les suggestions de recherche | registre `FACETS` |
| Vues | aperçu, panneau d'informations, éditeur | panneaux codés dans la vue en grand |

Premiers traits :

| Trait | Attributs | Verbes |
| --- | --- | --- |
| `Datable` | date de prise de vue, précision, fourchette | décaler la date |
| `Rateable` | note (★) | marquer préférée |
| `Taggable` | liens vers des sujets | taguer, retirer un tag |
| `Locatable` | position, lieu nommé | placer sur la carte |
| `Previewable` | — (fourni par un décodeur) | voir en grand |
| `Editable` | recette courante | retoucher, revenir à l'original |
| `Trashable` | — | mettre à la corbeille, restaurer |
| `Exportable` | — | exporter, envoyer |
| `Member` (contenants) | — | ajouter à, retirer de |

### Les traits d'une relation (décidé le 29/12/2026, fait pour les lieux, les événements, les personnes et les objets)

**Un trait tient tout ce qui caractérise l'objet qui le porte** : ses champs, ses verbes, ses règles, ce qu'il propose. C'est une classe (`engine/model.Trait`) ; un verbe est une méthode marquée `@verb("Localiser")`, qui reçoit toujours un ensemble (une photo est un ensemble d'une), ne garde que les objets qui portent le trait et fait une seule opération. Le trait n'a pas d'état : les valeurs sont dans les objets et leurs liens.

**Tout type descend d'`Object`** (`engine/model.ROOT`), au-dessus de l'élément et de la photo. Un trait posé sur un type vaut pour ce qui en descend ; rien n'y suppose une photo (essayé avec une « Lettre », localisée et mise dans un événement sans autre code). Le moteur ne connaît aucun thème : la photothèque est déclarée dans `core/photolibrary.py`.

**Une étiquette est une relation, pas un attribut** : Nina, Cancale, « Noël 2024 » sont des objets, avec leurs attributs. Chaque relation a deux traits (`core/related.py`) :

| | Porté par | Verbes communs | Lieux (`core/located.py`) | Événements (`core/happened.py`) | Personnes (`core/depicted.py`) | Objets (`core/shown.py`) |
| --- | --- | --- | --- | --- | --- | --- |
| `Relatable` | le type : peut être relié | confirmer, refuser | `Locatable` : localiser, nouveau lieu, trouvé en ligne | `Datable` : événement, nouvel événement | `Depictive` : nommer, nouvelle personne, pas elle, non identifié | `Picturing` : c'est (une catégorie, par sa clé) |
| `Related` | le lien : est relié | retirer | `Located` : un seul lieu, le nouveau remplace l'ancien | `Happened` : plusieurs événements | `Depicts` : plusieurs personnes sur une photo, une sur un visage | `Shows` : plusieurs catégories |

Une relation ne dit que ce qui lui est propre : `replaced` (un seul sujet, ou plusieurs), `proposals` (ses règles), `subject_confirmed` et `subject_denied` (un événement proposé peut être encore à faire). Les magasins (`PlaceStore`, `EventStore`) ne tiennent que l'arbre des sujets et ce qui est gardé en mémoire (`TagKind`). L'interface lance tout verbe par un seul chemin, `Controller.do(verbe, chemins, …)`.

**Un visage n'est pas un objet** : ce qu'on en dit est sur le lien de sa photo, avec sa zone. Les verbes des personnes prennent donc des parties (`Tag` : une photo, ou un visage d'elle) ; ceux de la base (confirmer, refuser, retirer) valent visage par visage. Décidé le 30/12/2026 : le visage reste un lien vers la photo.

**Plusieurs propositions pour une photo** (un oiseau et un bateau) : `confirm` et `deny` prennent la plus probable, sauf si l'on dit laquelle (`named`). Ce qui regarde les photos pour un type d'étiquette lui est donné par l'application (`TagKind.recogniser`). Pour toute relation, la dernière parole l'emporte : dire un sujet retire son refus, le refuser retire ce qui le disait.

## Affichages et aperçus (A13, à valider)

Deux notions séparées, qui ne relèvent pas du même objet.

**L'affichage** (grille, bande, liste, chronologie, carte…) est porté par la vue : c'est une manière de présenter les membres d'un contenant. Il décide s'il montre un aperçu, à quelle taille, et comment il le loge (photo entière, ou rognée au carré pour une bande ou une liste compacte). C'est le méta-objet `ViewTemplate` ; dans le code, un registre des affichages (comme `CONTAINERS`, `ACTIONS`), où chacun déclare ce qu'il demande aux éléments. Un nouvel affichage s'ajoute sans toucher aux éléments.

**L'aperçu** est fourni par l'élément, par le trait `Previewable`, au moyen d'un décodeur. Il ne sait rien de l'affichage qui l'appelle.

**Un décodeur n'est pas un objet de l'univers** : c'est le code qui lit **un format de fichier** (Pillow pour JPEG, PNG, HEIC ; rawpy pour les RAW, depuis le 29/12/2026 ; OpenCV pour l'image d'une vidéo ; plus tard ffmpeg pour les lire, un moteur de rendu pour les PDF, en plugins, voir docs/01). Il implémente un trait (`Previewable`) pour les formats qu'il lit, et déclare lesquels. Un objet n'a pas de décodeurs à lui : il a des traits ; le décodeur employé se choisit par le format du **fichier qui représente l'élément** (le `File`), pas par la catégorie de l'élément (une photo RAW et une photo JPEG ne se lisent pas pareil). Un même fichier sert plusieurs traits : son en-tête donne la date (`Datable`) et les proportions (`Previewable`), ses métadonnées le lieu (`Locatable`) ; ce sont des **lecteurs de format**, chacun au service d'un ou plusieurs traits. Aujourd'hui seul l'aperçu passe par le registre (`core/previews.py`, `DECODERS` par extension) ; la lecture de l'en-tête (`exif.read_header`) et des métadonnées (`metadata.read_info`) y viendront. Règle : **l'aperçu donne le contenu, jamais la mise en page** ; il rend toujours l'image entière, rogner est l'affaire de l'affichage.

Un seul aperçu par élément, qui répond sous plusieurs formes ; chaque affichage demande celle qu'il lui faut :

| Forme | Exemple | Qui s'en sert |
| --- | --- | --- |
| proportions | 4:3, 3:4, panorama | grille justifiée, bande |
| image à une taille | 256 px, 1 024 px, pleine taille | grille, bande, vue en grand |
| une partie | page 3 d'un PDF, image à 10 s d'une vidéo, une photo d'une rafale | vue en grand, survol |
| icône de son type | un document sans décodeur | tous, en repli |
| résumé en mots | nom, date, taille | liste sans aperçu, panneau Infos (étape 7) |

La taille est un paramètre, pas un aperçu de plus : le cache des vignettes garde quelques paliers, clé = fichier, date de modification, palier. Les proportions doivent être connues **avant** l'image, pour composer une grille justifiée : les dimensions sont lues en arrière-plan avec les dates (en-tête du fichier, sans décoder, orientation EXIF comprise) et gardées dans l'index ; d'ici là l'affichage suppose 4:3 et recompose quand elles arrivent.

Premier pas (19/12/2026, fait) : la jointure seulement. Côté éléments, `Previewable` (proportions, image à une taille et partie, icône de repli) ; côté vue, la grille justifiée (rangées de même hauteur, largeur selon les proportions, rangée étirée à pleine largeur sauf la dernière d'un jour ; les éléments sans aperçu en cases carrées) comme premier affichage du registre. Aucun autre affichage n'est construit.

## Les thèmes (décidé le 01/01/2027)

Un thème n'est pas un jeu de couleurs : c'est **un objet qu'on a déjà manipulé**, où chaque chose de l'écran a son équivalent. C'est ce qui a donné une âme au Livre ancien et manquait aux premiers essais (un mur de béton, une table : des décors). Pour en proposer un autre, répondre d'abord à ces questions :

| | Livre ancien | Boîte à souvenirs | Carnet de voyage | Planche-contact | Studio |
|---|---|---|---|---|---|
| Une photo | un tirage collé | un tirage à bord dentelé | tenue au ruban adhésif | une vue du film | le tirage nu |
| Cochée | un sceau de cire | un trombone | un tampon | un cadre au crayon gras | du ruban au sol |
| Un choix parmi quelques-uns | une pièce de titre en cuir | un intercalaire | un ruban de papier | une étiquette en relief | du ruban noir |
| « Peut-être » | un papillon glissé | un mot plié | une note au crayon | une étiquette d'écolier | du ruban blanc |
| La fiche | un rabat cousu | un carton qui se déplie | la page d'en face, sur la spirale | une feuille | une feuille |

« Simple » n'a pas d'objet, exprès. Règles :

- Un thème ne déplace aucun bouton et ne change l'effet d'aucun clic : le manuel vaut pour tous. Seul ajout : dans la Boîte à souvenirs, une photo se retourne (son dos : ce qui est dit d'elle, jamais ce qui est supposé).
- Le texte reste lisible par de vieux yeux (contrastes testés), et le fond derrière une photo jugée en grand n'a presque pas de teinte.
- Le rabat de la fiche : fermé, il est dressé vers la personne ; il se couche et sa charnière glisse vers la gauche ; l'inverse à la fermeture.
- Pas de thème sombre, et rien ne suit ni ne change le thème du bureau.

## Visualiseurs et gabarits (A15, à valider)

Constat (19/12/2026) : la vue en grand (1, 2 ou 4 photos), le diaporama, l'album mis en page, le livre photo, demain une page Web ou une impression, font la même chose : montrer **une suite d'éléments, quelques-uns à la fois, logés dans une page**. Ils diffèrent par trois choix indépendants, qu'on sépare en trois objets plutôt qu'en trois programmes.

**1. La suite : quoi montrer, dans quel ordre.** Une vue (source + expression, A14) ou les photos cochées (« c'est presque pareil ») ; l'ordre est celui de la vue, et son **regroupement** (A14) découpe la suite en chapitres : un diaporama « par mois » a ses cartons de titre, un livre ses sections, sans code propre (chaque groupe porte déjà son titre et sa condition). La suite connaît la position courante ; rien d'autre.

**2. Le gabarit : comment une page est faite.** Un gabarit (`ViewTemplate`, déjà nommé parmi les méta-objets ; « gabarit de vue » d'openspaces : une vue et son rendu, partageable) est une page à **cadres**. Chaque cadre dit ce qu'il reçoit et comment il le loge :
- un **aperçu** : son rôle (« principale », « secondaire »), des proportions souhaitées, entier ou rogné (A13 : l'aperçu donne le contenu, le gabarit la mise en page) ;
- un **texte** : un attribut (A14 : la date, le lieu, un titre, une légende), ou un texte saisi ;
- le **titre d'un groupe** (le carton d'un chapitre).

Le gabarit se remplit seul, page après page, depuis la suite (les cadres d'aperçu prennent les éléments suivants ; il peut préférer un cadre en hauteur pour une photo en hauteur). Les boutons 1, 2, 4 de la vue en grand ne sont alors que trois gabarits simples : « Une », « Deux côte à côte », « Quatre » ; une planche contact est un gabarit à beaucoup de cadres, une page de livre un gabarit avec textes. Les gabarits de base sont dans le code (un registre `TEMPLATES`, comme `DISPLAYS`) ; ceux que la personne règle ou crée sont son travail, donc des objets de l'univers (un méta-objet se versionne et se partage comme le reste, openspaces).

**3. La présentation : une hiérarchie, du générique aux dérivés.** Une présentation générique (`Presentation`) porte ce que toutes font : une suite et un gabarit, les pages qu'ils composent, la position, aller à une page, au chapitre suivant (un groupe), préparer les aperçus des pages voisines. Elle ne connaît ni les éléments ni la mise en page : elle reçoit des pages composées. Les autres en dérivent, sur plusieurs niveaux quand des fonctions sont communes (piste « Visualiseurs » du 19/12/2026) :

```
Presentation (générique : suite + gabarit → pages, position, chapitres)
├── Parcours        interactif : on avance aux flèches, chaque cadre porte les verbes de son élément, panneaux par trait
│   ├── Vue en grand    1 · 2 · 4 ; Comparer (deux d'une rafale), Page par page (PDF) selon les traits
│   └── Retouche        une photo (ou les cochées), les opérations des traits `Editable`, avant / après
├── Défilement      passif : on avance au temps, plein écran, sans commandes
│   └── Diaporama       durée, transition, cartons de chapitre ; plus tard musique
└── Composition     fixe : toutes les pages d'un coup, à une taille physique
    ├── Impression      format du papier, marges
    │   └── Livre photo     couverture, pages en vis-à-vis, export pour un imprimeur
    ├── PDF
    └── Page Web        par le calque de sortie
```

**Éditer est un parcours.** La page de retouche n'est pas un programme à part : c'est un Parcours dont les panneaux sont les opérations que déclarent les traits des éléments (`Editable` : taille, recadrage, lumière… au registre `OPERATIONS`), avec un gabarit « avant / après » (deux cadres sur la même photo, l'un sans recette) et le « S'applique à » de la maquette (`docs/maquette/Retouche`) : cette photo ou les cochées, c'est-à-dire le choix de la suite ; elle s'ouvre depuis la vue en grand sans changer de suite ni de position. De même, mettre en page un livre, c'est parcourir ses pages en mode édition : déplacer une photo d'un cadre à l'autre, saisir une légende ; chaque geste est une opération de la personne, annulable (`EngineCommand`). Le mode édition est une capacité qu'un dérivé ajoute (le Parcours l'a, le Défilement non), pas une quatrième branche.

Chaque dérivé déclare les traits qu'il demande à ses éléments (`Previewable` pour tous ; `Playable` pour lire une vidéo, `Paged` pour un PDF) et n'est offert que là où ils sont en jeu, comme les actions et les filtres ; il ajoute ses réglages (durée, format du papier) et ne redéfinit que ce qui change (avancer, rendre). Un nouveau visualiseur est un dérivé de plus, au registre ; les gabarits suivent la même idée (un gabarit générique à cadres, des dérivés : cadres fixes « Une, Deux, Quatre », rangées justifiées comme la grille pour une planche contact, page à textes).

**Les verbes viennent des traits, comme partout.** Dans une page interactive, chaque cadre porte la barre de son élément, construite comme celle d'une vignette (`ActionSpec.bar`, la place disponible décide de ce qui tient : la même règle que la vignette étroite) ; les panneaux Infos et Retoucher sont des sections par trait (déjà le cas pour Infos). Les visualiseurs offerts dépendent des traits en jeu, comme les actions et les filtres : un PDF offre « page par page », une vidéo « lecture », une rafale « comparer ».

**Ce qui se garde : une présentation est aussi un objet.** Comme pour les contenants (un type au schéma, une manière de faire dans le code), chaque dérivé qui mérite d'être gardé est un type de l'univers : un diaporama, un livre, un album mis en page sont des objets (`Slideshow`, `Book` sous un type `Presentation`) qui pointent vers leur suite (un album, une règle) et gardent leur gabarit, leurs réglages et ce que la personne a forcé à la main (une photo changée de cadre, un texte) : son travail, donc dans l'univers ; la vue en grand, elle, ne se garde pas. Un même album peut ainsi avoir un diaporama et un livre. La **légende d'une photo** se range sur un lien porteur d'attributs : sur le lien `contains` de l'album si elle vaut partout où l'album est montré, sur un lien de la présentation si elle n'est propre qu'au livre ; c'est le point « lien de participation porteur d'attributs » à trancher.

**Décision (19/12/2026) : un diaporama gardé est un album.** Pas de type ni de mot de plus : un album (ou une règle) porte la manière de le montrer, par le trait `Presented` (la présentation, `slideshow` ; ses secondes ; son regroupement, `Datable.taken_at/month`). « Garder » dans le diaporama l'enregistre dans la collection qu'il joue, ou crée un album avec ses photos ; « Diaporama » sous la colonne la rejoue telle qu'elle a été gardée. Une collection n'a donc qu'une présentation gardée pour l'instant ; un livre (V4) posera la question d'en garder plusieurs, ce qui ramènerait aux objets `Slideshow`, `Book` ci-dessus.

**Décision (19/12/2026) : un album est un objet qui peut avoir plusieurs vues.** Son diaporama, son livre, chacun avec ses réglages, sans objet de plus : `Presented.views`, une entrée par présentation (`{presentation, seconds, grouping}` pour le diaporama, `{presentation, template, grouping}` pour le livre) ; la vue unique des premiers jours (`presentation`, `seconds`, `grouping`) se lit encore et passe dans la liste au premier changement. Sous la colonne, un bouton par vue gardée. **La légende d'une photo est sur le lien album → photo** (`contains`, attribut `caption`) : la même photo dit autre chose dans un autre album. Le moteur modifie les attributs d'un lien par `update_link` (événement `relink`, annulable).

**La sortie passe par la frontière.** Exporter un diaporama ou un livre, c'est faire sortir des éléments : la même expression et la même projection d'attributs que le calque de sortie (A12, A14 ; pas de GPS, pas de note), montrées comme un aperçu avant l'envoi. C'est le `render_view(objet, gabarit, calque)` d'openspaces : un objet, un gabarit, un calque. Articulation à remonter : le gabarit d'openspaces rend **un objet** ; ici il rend **une suite d'objets**, paginée.

**Dans le code** (sans Qt dans `core/`, comme le reste) : `presentation/viewers.py` (la suite, `Template` et ses cadres, `Presentation` et ses dérivés, au registre `VIEWERS` : chacun son trait demandé, ses réglages, ses pages) ; la page QML ne fait que dessiner des pages composées par Python (`MainPage` pour l'écran principal, une `ViewerPage` pour la vue en grand), comme pour la grille.

Étapes proposées (on mesure, on n'optimise qu'en fin d'étape) :

| Étape | Contenu |
|---|---|
| V1 ✓ | (fait le 19/12/2026) `presentation/viewers.py` : la présentation générique (suite depuis une vue ou les cochées, avec ses groupes ; gabarit générique et ses dérivés « Une », « Deux », « Quatre » ; pages, position, chapitres) et le registre des visualiseurs ; tests sans Qt |
| V2 ✓ | (fait le 19/12/2026, d'après la maquette `Zoom`) Le premier dérivé, Parcours → Vue en grand, en QML, à la place de `ui/viewer.py` : 1, 2, 4 = gabarits ; barre de chaque cadre par les traits ; Cocher, note, Corbeille ; panneau Infos. Retoucher attend la reprise des retouches (décidée le 18/12/2026), voir V2b |
| V2b | Parcours → Retouche, quand la reprise des retouches sera faite : la page d'édition sur la même suite, panneaux par les opérations des traits, avant / après |
| V3 ✓ | (fait le 19/12/2026) Défilement → Diaporama : ne redéfinit qu'avancer (au temps) et l'habillage (plein écran, fondu, cartons de chapitre par le regroupement de la grille) ; V3b : un diaporama gardé est un album (trait `Presented`) |
| V4a ✓ | (fait le 19/12/2026) Cadres de texte dans les gabarits (`TextFrame` : la légende d'un élément de la page, le titre du chapitre ; `Presentation.text`) ; légendes sur le lien, écrites dans la vue en grand d'un album (« Légende… », un clic sur la légende), dites par le diaporama (gabarit « captioned ») |
| V4b ✓ | (fait le 19/12/2026) Composition (doubles pages, une page neuve par chapitre, son titre en tête de sa première page) → Livre (gabarits « book-one », « book-two », « book-four », photos et légendes) ; un album garde plusieurs vues |
| V4c | Gabarits de la personne dans l'univers |
| V5 ✓ | (fait le 19/12/2026) Les dérivés de Composition (`presentation/outputs.py`) : PDF (Pillow, page par page, A4 à 150 dpi), Impression (QPrinter, pages peintes dans un fil de travail), Page Web (un dossier : `index.html`, photos réencodées sans métadonnées, chapitres, légendes). Tout passe par un calque de sortie (`OutputLayer` : une expression, quels éléments ; une projection, quels attributs ; le premier, « Partage », laisse sortir les légendes et les titres, jamais le lieu, la note ni l'appareil), montré avant l'écriture avec ce qui reste de côté. Écrit dans « Sorties » du dossier de données, jamais à côté des photos, jamais par-dessus un fichier. Cible : 20 à 30 pages ; mesuré : 30 pages de 60 photos de 12 Mpx en 6,3 s (aplats, à remesurer sur de vraies photos) |

À trancher :

- [ ] Le mot de l'interface (⚠) : « gabarit » est juste mais technique ; « modèle de page », « mise en page » ?
- [ ] Un gabarit choisit-il lui-même ses éléments (« la plus nette de la rafale », une photo par jour) ou seulement leur place ? Proposition : seulement leur place ; choisir est l'affaire de la suite (une expression).
- [ ] La vue en grand ouvre-t-elle une fenêtre à part (comme aujourd'hui) ou remplace-t-elle la grille dans la même fenêtre ? Proposition : la même fenêtre, la colonne et la barre du haut repliées, « Fermer » revient à la grille à la même photo.

## L'arbre des sujets : classification et comportement

Un tag classe. S'il est placé sous un nœud porteur de rôle, il apporte aussi un comportement.

| Nœud | Rôle dans le modèle | Ce qu'il porte |
| --- | --- | --- |
| `Personnes` | joue le rôle de classe | la définition : le rôle Personne (trait `Person` pour les nœuds en dessous, trait `Depicts` greffé sur les objets liés) |
| `Famille` | sous-catégorie | éventuellement un trait de plus (liens de parenté) |
| `Mamie` | instance | les valeurs : nom, naissance… |
| `Plage` | tag sans rôle | rien : classification seule |

- **Prototypes** (Self, comme dans openspaces) : chaque nœud est un objet, il hérite de son parent. Un rôle s'applique en dessous du nœud qui le porte ; un attribut absent est cherché le long de la chaîne des parents.
- **Les attributs de la personne vivent dans son nœud**, une seule fois. La photo taguée ne reçoit qu'un lien, qui porte ce qui appartient au couple (zone du visage, certitude). Les comportements de la photo (âge sur la photo, « qui d'autre ? ») lisent les attributs de Mamie à travers le lien.
- **Taguer crée l'instance** au premier usage, avec son seul nom ; rien n'est obligatoire (leçon de Nepomuk).
- **Poser un rôle sur un nœud enrichit tout ce qui est en dessous**, sans toucher aux photos ni migrer de données.
- **Une seule Mamie par univers**, vue de tous les espaces ; la perméabilité décide quels attributs passent.

## La hiérarchie de classement : revue (à valider, 20/12/2026)

Constat : à mesure que les types d'étiquettes arrivent (Personnes, Objets, Lieux), chacun a gagné sa prise en charge (`PeopleStore`, `ThingStore` ; demain les lieux), son vocabulaire (catégories d'objets, GeoNames), ses reconnaisseurs, ses services en ligne, ses comportements (traits greffés). Sans règle commune, la cohérence objet se perd : le type d'étiquette vient aujourd'hui des reconnaisseurs (`MainPage.tag_kinds`), le rôle d'un nœud est une donnée de l'univers, l'objet qui le prend en charge est du code, et rien ne dit lequel décide.

**Une seule hiérarchie, dans l'univers**

```
Étiquettes                         racine, sans rôle : le classement seul
├── Personnes      rôle Personne   prise en charge : People
│   ├── Famille                    une catégorie ; peut porter un rôle de plus (liens de parenté)
│   │   └── Lucie                  une individuelle (des visages)
├── Objets         rôle Objet      prise en charge : Things (vocabulaire : catégories livrées)
│   └── Animaux › Mammifères › Chiens
│       └── Rex                    une individuelle : le chien de la maison
├── Lieux          rôle Lieu       prise en charge : Places (vocabulaire : GeoNames)
├── Événements     rôle Événement  prise en charge : Events (à réfléchir : catégories ? le dernier niveau est de la personne)
│   └── France › Bretagne › Ille-et-Vilaine › Saint-Malo › Fort National
└── Plage                          une étiquette libre, sans rôle : classement seul
```

**Les règles**

1. **Le nœud est l'objet ; le rôle est sa classe.** Un nœud hérite de son parent (prototypes) ; un rôle posé sur un nœud donne ses traits à tout son sous-arbre (`Role` : `node_trait`, `graft_trait` sur les photos liées), le plus proche d'abord. Le rôle est une **donnée de l'univers** : c'est lui qui décide, et l'univers se lit sans le code qui l'a écrit.
2. **Chaque rôle a son objet de prise en charge dans le code**, une classe dérivée d'une base commune (`TagKind`, aujourd'hui `SubjectStore`) : `People`, `Things`, `Places`. Ce qui varie d'un type à l'autre se **redéfinit** dans cette classe (ce que porte le lien : une zone pour un visage, rien pour un objet ; le vocabulaire ; ce qu'on propose ; les services en ligne qui s'appliquent) ; jamais un test sur le type, jamais un registre global. L'objet découle du rôle, pas l'inverse : il lit et écrit les nœuds de son sous-arbre, il ne détient rien que l'univers n'ait pas.
3. **Un rôle inconnu** (venu d'une version plus récente, d'un univers partagé) est pris en charge par la base : classement seul, rien de perdu. C'est le polymorphisme avec un défaut.
4. **L'application compose** : `Tags(engine, [People(…), Things(…), Places(…)])`, construit au démarrage comme `Recognition` ; chaque objet est rattaché au nœud qui porte son rôle. Les types d'étiquettes de l'onglet viennent de là ; un reconnaisseur **propose vers** un type (`FaceRecogniser` vers People, `ObjectRecogniser` vers Things), il ne le définit pas.
5. **Catégorie ou individuelle, ce n'est pas le type qui le dit** : un nœud est une catégorie tant qu'il ne fait que classer ; il devient une individuelle par ce qu'il porte (des visages, des coordonnées, un nom propre). Rex est un chien, Lucie une personne, Fort National un lieu.
6. **Plusieurs parents : le classement suit tous les parents, le comportement ne suit que le premier.** `parent` (unique) porte l'héritage et les rôles ; « aussi dans » est un lien (`also_in`) qui classe sans rien apporter. Les filtres et les comptes suivent les deux (« Objet : Animaux domestiques » trouve les chiens), les traits non. Aucun comportement ne dépend d'un « aussi dans » : c'est ce qui rend le second parent sûr.
7. **Entre types, seulement « aussi dans »** : un monument est *où* (Lieux › … › Mont-Saint-Michel, le lien de la photo) et *quoi* ; le nœud Mont-Saint-Michel peut être « aussi dans » Objets › Constructions › Monuments : ses photos comptent alors parmi les monuments, sans que le lieu devienne un objet.
8. **Un vocabulaire n'est pas l'univers** : les catégories livrées et GeoNames sont des références (code et données), consultées par l'objet de prise en charge ; un nœud n'existe dans l'univers qu'au premier usage, avec la clé de sa référence (`recognised` aujourd'hui ; demain une clé de vocabulaire et l'identifiant Wikidata). Renommer, déplacer, créer dessous : le travail de la personne, dans l'univers.
9. **Les événements, sur la même base** (à réfléchir, noté le 20/12/2026) : un quatrième type sous « Étiquettes » (rôle Événement, prise en charge `Events`), avec, comme les autres, une base creuse de catégories ; le dernier niveau est toujours de la personne (« Anniversaire de Lucie, 2024 », « Bretagne, été 2024 »). Des embryons de catégories existent :
   - *familiaux* : les événements de la généalogie, ceux de GEDCOM (naissance, baptême, mariage, décès, inhumation, diplôme, retraite, émigration…), avec les fêtes de famille (anniversaire, communion) ; ils rejoignent le travail de « Généalogie » ;
   - *institutionnels* : les jours fériés et fêtes nationales (14 juillet, 11 novembre…), d'un calendrier par pays (bibliothèque `holidays`, ou Wikidata) ;
   - *sorties et spectacles* : les sous-types d'`Event` de schema.org (concert, sport, festival, exposition, théâtre, fête…).
   Ce qu'un événement apporterait en propre : une période (ses dates), d'où des propositions par la date : un 14 juillet propose « Fête nationale », la date de naissance d'une personne (`Person.born`) propose « Anniversaire de Lucie » ; et par le temps, comme les sorties des lieux (même découpage par appareil) ; des liens vers ses lieux et ses personnes. Licences des vocabulaires à vérifier avant d'en adopter un.
   **Décidé le 20/12/2026** :
   - *ce qui fait partie d'un événement* : ce que la personne y met (des faits, comme les lieux) ; sa période se déduit de ses photos, sauf des dates dites (une généalogie importée, un événement sans photo) ; les autres photos de la période sont proposées (« Peut-être »), jamais ajoutées d'office ;
   - *un événement peut en contenir d'autres* (« Vacances en Bretagne 2024 » › « Journée à Cancale »), par l'arbre ; une photo peut être dans plusieurs événements (un anniversaire pendant les vacances), à la différence d'un lieu ;
   - *les catégories* : une petite base écrite à la main en français (`core/data/events.json`), avec pour références les étiquettes GEDCOM (« BIRT », « MARR ») et les types de schema.org (« MusicEvent ») ;
   - *les jours fériés* : la bibliothèque `holidays` (licence MIT), par pays ;
   - *les personnes d'un événement* : c'est l'amorce de la base généalogique. Un lien de l'événement vers une personne déjà là (avec ses photos), qui porte son rôle comme en GEDCOM (principal, époux, épouse, parent, témoin) ; l'événement peut venir d'une généalogie importée, sans photo. À terme, la date de naissance d'une personne (`Person.born`) pourrait être celle de son événement « Naissance » plutôt qu'un champ à part (à trancher avec la généalogie).
   **Fait le 20/12/2026 (étape 1)** : `core/events.py`. `EventKinds` (le vocabulaire, `data/events.json`, 44 catégories sous cinq racines : Vie de famille, Fêtes, Sorties, Voyages, École et travail ; `guess(nom)` : la catégorie que dit un nom, les mots les plus longs l'emportent) ; `EventStore` (`Library.events`, clé « events », rôle Événement, traits `Event` : `start`, `end`, et `Happened` greffé sur la photo) : `create(éléments, nom, catégorie, parent)` (le nœud de la catégorie fait au premier usage, `_made`), `add`, `remove` (de l'événement et de ceux qu'il contient), `said`, `period` (dite, sinon de ses photos), `title`, `category_of` ; une opération chacun. `EventsSource` : « À classer » (les photos d'aucun événement, par sortie) ou un événement et ce qu'il contient. Gestes : « Événement… », « Nouvel événement… » (dans l'événement montré ; sinon une question : la catégorie devinée d'abord, les racines, « Sans catégorie »), « Retirer de l'événement » ; « Événement ▾ » dans la barre sur ce type (et « Localiser ▾ » sur les lieux). Filtre « Événement : … » (`TagCriterion` sur `Happened.events`). Le menu de ligne vient du type (`TagKind.row_verbs`, « Renommer… » par défaut). **Étape 2 faite** : `EventStore.proposals` (une proposition par photo, la plus sûre d'abord : l'événement de la plupart des photos de sa sortie, « outings:1 » ; sinon un événement dont elle est dans la période, le plus court, « dates:1 », pas au-delà d'un mois (`LONGEST`) : une photo mise par erreur étirerait la période sur des années ; sinon, pour une photo d'aucun événement, le jour férié où elle a été prise, « holidays:1 », par la bibliothèque `holidays` (France, `COUNTRY`) : « Fête nationale 2024 », l'événement à faire sous sa catégorie). « C'est bien cela » (`confirm` : la provenance gardée sur le lien ; l'événement d'un jour férié fait au premier oui), « Pas cet événement » (`refuse` : lien `rejected` vers l'événement, ou vers la catégorie pour un jour férié). Un événement montre ses photos puis « Peut-être » ; « À classer » titre les sorties proposées (« Peut-être : Noël 2024 · … »). Mesuré le 20/12/2026 : ~/Images, propositions 38 ms, « À classer » 23 ms ; 50 000 photos, 327 et 543 ms : le même dépassement que les lieux (les sorties recalculées), noté pour la revue de fin d'étape. À venir : étape 3 (naissances, anniversaires, les personnes d'un événement et leur rôle). **Étape 3 faite** (décidé le 20/12/2026 : *la date de naissance est dans l'événement*, alimenté et mis à jour aussi par d'autres outils, logique openspaces) : lien `concerns` de l'événement vers la personne, avec son rôle (GEDCOM : principal, époux, épouse, parent, témoin, invité ; `involve`, `people_of`, `events_of`) ; la naissance est l'événement « Naissance de Lucie » sous « Vie de famille › Naissance » dont elle est la personne principale (`set_born` : fait la première fois, sa date changée ensuite, le même chemin pour la personne et pour un autre outil ; `birth`, `born`, `births`) ; `Person.born` n'est plus écrit, relu seulement s'il existait. L'anniversaire est une proposition (« birthdays:2 », de 7 jours avant à 7 jours après, le plus proche d’abord, un jour férié l’emportant sauf le jour même ; après la période, avant les jours fériés ; `Proposal.about` : la personne), confirmée en « Anniversaire de Lucie 2024 » sous « Anniversaire », la personne principale liée. Menus de ligne : une personne, « Date de naissance… » (son infobulle la dit) ; un événement, « Dates… » (vide : d'après ses photos), « Ajouter une personne… » (qui, puis à quel titre). À venir : les personnes d'un événement montrées dans la page, l'import GEDCOM, le décès, l'anniversaire d'une fête décalée au week-end (aujourd'hui le jour même seulement), le pays des jours fériés dans les réglages.

**Ce que cela demande**

- Moteur (fait le 20/12/2026 : `Engine.move`, événement « move », `ALSO_IN`, `descendants(…, also_in=True)`) : une opération « déplacer un nœud » (changer `parent`, journalisée, annulable ; les traits se recalculent comme pour un rôle posé), pour ranger « Personnes » et « Objets » des univers existants sous « Étiquettes », et pour « Déplacer vers… » du menu de ligne ; le lien `also_in`.
- Cœur (fait le 20/12/2026 : `core/tags.py`, `TagKind`, `Tags`, `Library.tags`, `tidy`) : la base `TagKind` (de `SubjectStore`), ses dérivées ; `Tags`, la composition ; `MainPage.tag_kinds` lu de `Tags` ; chaque `Recogniser` nomme le type vers lequel il propose.
- Rien ne change à l'écran : l'onglet « Étiquettes » et sa liste déroulante « Type » restent ce qu'ils sont.

## Réification : ce qui manque (revue du 20/12/2026)

Ce qui est déjà un objet : reconnaisseurs, types d'étiquettes (`TagKind`, `Tags`), critères, présentations, gabarits, recettes, contenants, effets externes. Ce qui ne l'est pas encore, par ordre de ce que l'attente coûterait :

1. **Le type de lien (`LinkType`)** (fait le 20/12/2026 : `engine/model.LinkType`, déclarés dans `photo_schema`, vérifiés par `Engine.link` et `update_link` ; import de 50 000 photos +4 %) : le schéma connaît types, traits, rôles, mais un lien n'est qu'une chaîne (`tagged`, `rejected`, `unidentified`, `also_in`, `contains`, `in_trash`, `holds`, `represents`, `stored_on`). Un type de lien déclare de quoi vers quoi il va, ce qu'il porte (la zone d'un visage, une légende, validée comme un attribut), s'il **classe** (`also_in` : suivi par les filtres et les comptes, sans héritage). Les étiquettes, lieux, événements, la parenté sont surtout des liens.
2. **La référence (`Reference`) et le vocabulaire (`Vocabulary`)** (fait le 20/12/2026 : `core/vocabulary.py` ; `refs` du trait `Classifying` ; `TagKind.vocabulary`, `of`, `_made`, `below`, `tagged_below` pour tous les types ; `recognised` converti une fois par `Tags.tidy`, `LEGACY` ne sert plus qu'à cela) : `recognised` mêle « ce que le reconnaisseur appelle ainsi » et « la clé dans un vocabulaire ». Un nœud porte des références, une par vocabulaire (catégories livrées, WordNet, Wikidata, GeoNames, GEDCOM, jours fériés) ; un vocabulaire est un objet commun (`Categories` en est un), rattaché à son type d'étiquette. `LEGACY` (les clés de la première version) en est le symptôme.
3. **La proposition (`Proposal`)** (fait le 20/12/2026 : `core/proposals.py`, la même pour les visages et les objets ; `Recogniser.provenance` ; `by` sur le lien `tagged` quand la personne confirme une proposition) : « Peut-être Lucie », « Peut-être : Passereaux » sont des tuples propres à chaque source. Une proposition porte la photo, le sujet, le score, ce qui propose (reconnaisseur et version ; demain la sortie voisine, la date, le GPS) : calculée, jamais dans l'univers. Son pendant côté faits : **la provenance d'un fait** (un lien posé à la main, ou une proposition confirmée, de quel reconnaisseur), portée par le lien.
4. **L'appareil photo (`Camera`) et la sortie (`Outing`)** (fait le 20/12/2026 : l'appareil lu avec la date, en une ouverture, `Element.camera`, gardé par l'index ; objet `Camera` (trait `Clocked` : `model`, `offset`) tenu par l'univers, créé quand la personne dit quelque chose de lui, `core/cameras.Cameras` (`Library.cameras`) ; `core/outings.outings` : appareil par appareil, coupé à plus d'une heure de repos, mesuré sur ~/Images : 66 sorties d'au moins 5 photos tiennent 85 % des 2 102 photos datées ; une photo sans date d'EXIF n'est dans aucune. Reste à trancher : si la correction d'horloge change aussi la date montrée par la grille et la recherche, ou seulement les sorties) : le découpage en sorties a besoin de l'appareil, aujourd'hui une marque et un modèle lus dans l'EXIF ; corriger son horloge est un travail de la personne, un fait de l'univers (à distinguer de l'appareil où tourne l'application, A11). La sortie, calculée, est la base commune des lieux et des événements. Avec les lieux.
5. **Les traits ne possèdent pas leurs verbes** : la règle (un trait déclare verbes, filtres, vues) n'est vraie qu'à moitié : des registres globaux (`ACTIONS`, `CONTAINERS`, `DATA_TYPES`, `ORIGINS`, `DECODERS`, `VIEWERS`, `SAVED`, `OPERATIONS`, `TEMPLATES`, `DISPLAYS`, `INFO_SECTIONS`) nomment le trait par une chaîne. Par étapes, en commençant par les verbes des étiquettes, qui iront à leur `TagKind`.
6. **Le contexte de travail (`Perspective`)** (fait le 20/12/2026 : `presentation/perspectives.py` ; `MainPage.perspective`, `perspectives`, `view`, `query`, `selection` lus de la perspective ; un type d'étiquette se retrouve comme on l'a laissé) : `MainPage` tient l'onglet, le type d'étiquette, une vue et une recherche de côté (`_other`), des coches par type (`tag_checks`) : une perspective (vue, recherche, sélection, colonne), une par onglet et par type. Avec la question de la sélection (« À trancher »).
7. **Avec la généalogie** : les liens de parenté (dates, certitude), les sources et preuves d'un fait : des liens porteurs d'attributs (point 1).
8. **Déjà notés** : la photo distincte de son fichier (compagnons RAW + JPEG, verso), l'auteur (une chaîne aujourd'hui ; plusieurs membres d'une famille sur un univers).

Ordre retenu : 1, 2, 3 avant les lieux et les événements, qui en dépendent ; 4 avec les lieux ; 5 par étapes ; 6 avec la sélection.

**Suite de la revue (20/12/2026)**

9. **L'appareil est à quelqu'un** (fait le 20/12/2026 : lien `owned_by` de `Camera` vers une personne, ou vers le nœud « Personnes » lui-même quand elle n'est pas identifiée, comme un visage « Non identifié » ; `Cameras.owner`, `set_owner`). Ce qui en découle, plus tard : qui a pris la photo (l'auteur d'une photo, distinct de qui elle montre), sans rien demander photo par photo.
10. **Les petits objets n'ont pas d'accès à eux** (décidé et commencé le 20/12/2026 : dans l'onglet « Étiquettes », un type « Autres données » après les étiquettes, `core/records.Records` ; sa colonne liste les types d'objets, d'abord « Appareils » ; chaque appareil est une carte (sa dernière photo, son nom, ses photos, son horloge), groupée par propriétaire ; le filtre reste : un appareil est trouvé par ses photos ; ses actions propres viennent de son trait `Clocked` : « Propriétaire… », « Corriger l'horloge… », « Renommer l'appareil… », « Voir ses photos » (onglet Photos, filtre « Appareil : … », attribut `Captured.camera`). Une source dit elle-même comment ses membres se cochent et se trouvent (`found`, `checked`, `photos_of`, `kind_words`) : visages et appareils par le même chemin. À venir : gabarits, vues gardées, et l'édition des données et des liens dans la page) : appareils, gabarits, vues gardées d'un album, personnes sans visage, catégories non utilisées, demain lieux, événements, services en ligne. On ne les atteint qu'à travers un autre (un appareil par une photo, un gabarit par le volet du livre). Il faut une manière unique de les trouver et de les gérer : chaque objet tenu par l'espace ou l'univers, par son type, montré comme un membre de vue (une carte, comme un visage), avec les verbes de ses traits (Renommer, Supprimer, Corriger l'horloge, Propriétaire…). Où le montrer reste à trancher (voir « À trancher »).
11. **La vue en grand est aussi le lieu des faits d'une photo** : ce qu'elle montre (personnes, objets), où, quand, l'appareil et son propriétaire, la légende, la note : lus et corrigés là, avec les gestes de la page principale (une proposition se confirme, un fait se retire par sa croix). Le volet « Infos » devient ce volet, par trait (`INFO_SECTIONS` le préfigure). Sa charte est à reprendre entièrement : elle ne ressemble pas au reste de l'application. Une maquette d'abord (`docs/maquette/`), comme pour les Personnes et les Catégories.

## Sujets et reconnaissance (A16, à valider)

Constat (20/12/2026) : la reconnaissance des visages a d'abord eu son écran à elle (une carte sombre, des groupes, un champ de nom), avec ses propres gestes (un clic met de côté) et ses propres structures (`FoundFace`, `FaceGroup`), hors du modèle des vues. Demain viendra la reconnaissance d'objets, pour des étiquettes (« bateau », « voiture ») : sans modèle commun, un troisième écran. Une première idée en faisait une hiérarchie de parties de la photo (zone, détection, visage, objet) : c'est aller trop loin dans la compréhension de la photo. Ce qui compte est le **lien entre un sujet et l'ensemble de ses photos**, et de pouvoir le **recalculer**.

**Le modèle ne gagne aucun type d'objet.** Il y a deux hiérarchies, et elles existent déjà ou presque :

```
Arbre des sujets (dans l'univers ; un rôle sur un nœud donne un comportement)
├── Personnes        rôle Personne : Lucie, Paul…        lien photo → personne, avec la zone du visage
├── Lieux            rôle Lieu
└── Étiquettes       bateau, voiture, plage…             lien photo → étiquette, sur la photo entière

Reconnaisseurs (dans le code, des objets composés par l'application ; des calculs, jamais dans l'univers)
├── Visages          YuNet + SFace : trouve les visages, propose vers les Personnes par ressemblance
└── Objets           MobileNet V2 : classe la photo entière, propose vers les catégories d'Objets
```

- Un **fait** est un lien de la photo vers un sujet (`tagged`), posé ou confirmé par la personne. Il porte ce qui appartient au couple : pour un visage, sa zone (`region`, MWG Regions dans le XMP) ; pour une étiquette, rien. « Ce n'est pas Lucie », « Non identifié » sont aussi des faits, pour que la proposition ne revienne pas.
- Une **proposition** est un lien que la reconnaissance calcule : « peut-être Lucie », « peut-être bateau ». Elle vit dans le cache jetable, se recalcule à volonté (meilleur modèle, nouvelles photos, nouveaux noms) et devient un fait quand on la confirme. Un reconnaisseur déclare vers quel nœud il propose, ce qu'il lit de la photo et comment il compare ; un nouveau reconnaisseur s'ajoute au registre, sans écran neuf.
- **Les visages évidents sont reconnus d'office** (décidé le 28/12/2026, `core/evident.py`), sans devenir des faits : trois niveaux, *reconnu* (rangé avec la personne, dans ses photos, son compte et la recherche, marqué comme tel, sorti de « À nommer »), *peut-être* (proposé, à confirmer), *à nommer*. Un calcul, refait à chaque changement depuis les seuls visages nommés par la personne : une erreur n'en entraîne pas d'autre ; « Pas Lucie » le retire, « C'est Lucie » en fait un fait. La ressemblance seule ne suffit pas (un inconnu ressemble toujours à quelqu'un) : au moins 0,55 avec ses trois visages les plus proches, et 0,20 de plus qu'avec toute autre personne ; jamais deux fois la même personne sur une photo. Mesuré sur 1 226 visages nommés de 43 personnes : 79 % retrouvés, aucun confondu ; les inconnus (chaque personne retirée tour à tour), aucun attribué, et au plus 2 sur 10 000 quand peu de personnes sont nommées ; 1 769 visages reconnus sur 18 292. À surveiller : frères et sœurs, enfants. À une frontière, un visage reconnu n'est pas un fait : il ne sort pas.
- Un visage n'est pas un objet : c'est la zone qu'un lien porte. Il se montre recadré (`preview(élément, côté, partie)`, A13), sans devenir un membre de vue.

**Tout se fait sur la page principale, en photos.** Les membres de vue restent les photos ; la sélection reste celle des photos ; les gestes sont ceux de la grille.

- Un **sujet** (« Lucie », « Bateau », dans la colonne) montre ses photos ; un regroupement sépare les liens confirmés et les propositions (« Peut-être Lucie »), chacun avec « Tout cocher » ; les verbes des photos cochées : « C'est Lucie », « Ce n'est pas Lucie ». Le même mécanisme sert aux étiquettes.
- **À nommer** (colonne) montre les photos qui portent un visage sans lien, regroupées par ressemblance ; la vignette met le visage en avant ; « Nommer… » se complète comme « Que faire ? » ; « Non identifié » écarte. Une photo à deux visages inconnus apparaît dans deux groupes : c'est le regroupement sur un attribut à plusieurs valeurs (question ouverte plus bas), à régler pour cette vue.
- Le **fond sombre** reste aux présentations (vue en grand, planche contact, diaporama, livre : on regarde) ; le travail se fait sur la page principale. La carte « Visages à nommer » de décembre 2026 est provisoire.

### Les catégories des objets (décidé le 20/12/2026)

Le classeur d'objets connaît 1 000 catégories (ImageNet), trop fines et en anglais (« chickadee », « promontory »). On les range dans un **arbre de catégories** en français, resserré : environ 75 catégories, trois niveaux au plus sous une douzaine de racines (Animaux, Plantes, Paysages, Nourriture, Transports, Constructions, Vêtements, Maison, Loisirs, Objets, Champignons, Captures d'écran).

- **Squelette : WordNet.** Les catégories d'ImageNet sont des entrées de WordNet : chacune y a déjà sa place, et parfois plusieurs parents. L'arbre est produit une fois par `tools/build_categories.py` (WordNet lu par nltk, à la construction seulement) ; l'application n'emporte que le fichier produit, avec les notices de licence (WordNet 3.0, Princeton : libre, notice gardée ; noms français du WOLF : CeCILL-C).
- **Retouches à la main, écrites dans l'outil** : les noms français des catégories (ceux du WOLF sont savants ou faux), les racines lisibles (Maison, Loisirs ne sont pas dans WordNet), les liens absurdes coupés (une voiture est un « contenant » dans WordNet), quelques catégories du modèle replacées d'après de vraies photos (« web_site » → Captures d'écran, clocher → Lieux de culte, promontoire → Reliefs et Rivages).
- **Multi-catégorisation** : une catégorie a un parent (l'héritage de l'arbre des sujets) et peut être **aussi dans** d'autres (Chiens sous Mammifères et Animaux domestiques ; Fruits sous Plantes et Nourriture) ; une catégorie du modèle peut aller dans deux catégories (palais : Bâtiments et Habitations).
- **Score** : celui d'une catégorie est la somme des probabilités de tout ce qu'elle contient ; on propose la catégorie la plus fine qui dépasse le seuil (une photo incertaine pour « Passereaux » reste proposée en « Oiseaux »). Un fourre-tout (« Objets » seul) n'est jamais proposé. Essai sur ~/Images : 2 045 photos sur 2 717 reçoivent une proposition (Rivages 480, Constructions 271, Captures d'écran 159, Passereaux 60, Lieux de culte 49…) ; « Vêtements » (177) attrape surtout des portraits : le modèle voit les habits, pas les personnes.
- **La personne complète** : elle crée, déplace, renomme ses catégories, et qualifie plus fin (« Mésange bleue » sous Passereaux) ; plus tard, un classement des espèces (GBIF, noms vernaculaires français) pour descendre jusqu'à l'espèce, et Places365 pour les scènes. Le vocabulaire de départ n'est pas figé : rien n'empêche d'en changer.

**La colonne en arbre** (onglet « Étiquettes », type Objets) :

- À l'ouverture, seules les racines (fermées), chacune avec le compte de toutes ses photos, sous-catégories comprises : rien n'est caché, seulement replié. Fermé à chaque ouverture, rien de gardé.
- Un clic sur une ligne montre ses photos et ouvre ses sous-catégories (un seul geste, pas de petit triangle à viser) ; un second clic sur une ligne ouverte la referme.
- La catégorie montrée a ses parents ouverts, pour qu'on voie où l'on est.
- Une catégorie à deux parents apparaît sous chacun : la même ligne, les mêmes photos ; ouvrir l'une n'ouvre pas l'autre.
- Une branche sans photo, proposée ou confirmée, n'apparaît pas.
- **Fait le 30/12/2026** (`core/classed.THING`) : un menu par ligne (nouvelle catégorie dessous, renommer, déplacer, « aussi dans… », supprimer une des siennes). L'arbre montré est celui livré, avec ce que dit la personne (`ThingStore.categories`) ; une catégorie à elle est un nœud sans référence, sa clé est son identité. Le clic droit l'ouvrira, mais jamais seul : la ligne choisie montre aussi son « … », qui ouvre le même menu (l'essentiel visible sans clic droit).

### Les lieux (à valider, 20/12/2026)

Fait le 20/12/2026, première étape : `core/places.PlaceStore` (type « Lieux » de l'onglet Étiquettes, prêt sans reconnaisseur, `ready_alone`) ; « À localiser » : les photos non localisées par sortie, la plus récente d'abord, celles sans date à la fin ; « Localiser… » (un lieu connu, le plus utilisé d'abord, « Cancale (Bretagne) ») et « Nouveau lieu… » (fait dans le lieu montré : « Abbaye » dans « Mont-Saint-Michel ») ; une photo est en un seul lieu ; « Pas ici » ; filtre « Lieu : … » sur tout le sous-arbre, par un critère commun aux types d'étiquettes (`TagCriterion`, type de données « tag », attribut `Located.places`). Le niveau d'un lieu (`Place.level` : pays, région, département, commune ; vide pour un lieu de la personne) attend la recherche en ligne.

Deuxième étape (20/12/2026) : les propositions par sortie (`PlaceStore.proposals`, `Proposal` de provenance « outings:1 ») : une photo non localisée reçoit le lieu de la plupart des photos localisées de sa sortie, sauf « Pas ici » (lien `rejected`). « À localiser » titre une sortie « Peut-être : Cancale · … » ; un lieu montre ses photos puis « Peut-être · … ». « C'est bien ici » (`locate_each`, `by` gardé sur le lien), « Pas ici » (retire un lieu dit, refuse un lieu proposé). Mesuré sur 50 000 photos synthétiques : propositions 310 ms (gardées jusqu'au prochain changement de l'univers, des fichiers ou des dates : `Library.dates_read`), éléments de « À localiser » 320 ms, groupes 93 ms (titres à la demande), colonne 31 ms. Mesuré dans la fenêtre sur ~/Images (2 717 photos, 20/12/2026) : « Localiser… » prenait ~115 ms et la première image ~130 ms ; la barre d'actions refaisait ses suggestions 5 fois par geste, le compte des coches était relu 12 fois, `located()` relisait tous les liens à chaque appel. Désormais les actions sont refaites une fois au tour suivant de la boucle (ou quand Python les lit : `Actions.ensure`), les coches ne sont annoncées qu'une fois par tour, `located()` et `rejected()` sont gardés jusqu'au prochain changement de l'univers : ~78 ms, première image ~100 ms ; le reste est surtout la remise à zéro de la grille dans QML (~35 ms). **Dépassement noté pour la revue de fin d'étape** : le découpage en sorties trie 50 000 photos par appareil et date ; le prendre dans l'ordre gardé de la bibliothèque (`in_date_order`) et garder les sorties comme les propositions.

Mesuré sur ~/Images : 16 photos sur 2 769 ont des coordonnées GPS (les appareils photo n'en mettent pas, les copies les perdent). Le GPS ne peut donc être qu'une source de propositions parmi d'autres. Un modèle qui devine le lieu d'après l'image (GeoCLIP…) est écarté : lourd pour la machine visée, et juste au mieux à la région près.

**Un lieu est un sujet, pas un attribut de la photo** : un nœud sous « Lieux » (rôle Lieu, trait `Place`, greffe `Located` sur les photos liées), troisième type de la hiérarchie de classement. Ses coordonnées (un point, une étendue peut-être) sont celles du nœud ; la photo n'a qu'un lien vers lui. Le GPS d'une photo reste un fait du fichier (`metadata.read_info`), qui sert à proposer.

- **Une base creuse** : Pays › Région › Département › Commune, puis les lieux de la personne (« chez Mamie », « Fort National »), qui peuvent en contenir d'autres (Mont-Saint-Michel › Abbaye). Le continent se déduit du pays : un filtre, pas un niveau. La référence est hors ligne : GeoNames (CC BY 4.0 ; communes de plus de 1 000 habitants, ~10 Mo). Comme pour les catégories d'objets, un nœud n'est créé dans l'univers qu'au premier usage, sous son parent.
- **Des filtres à chaque niveau** : « Lieu : Bretagne » trouve tout le sous-arbre (comme « Objet : Animaux »).
- **Le geste principal** : cocher des photos (le plus souvent « Tout cocher » sur un jour), puis « Localiser… » : on tape un nom ; d'abord les lieux connus, complétés comme « Nommer » ; sinon « Chercher « Cancale » en ligne… », une requête explicite (Nominatim ou Photon d'OpenStreetMap, Wikidata pour un monument : coordonnées et chaîne « situé dans »). Le lieu choisi est rangé à sa place dans la base, les photos y sont liées : un pas d'annulation.
- **Les sorties, par appareil** : les propositions se font par tranche de temps, appareil par appareil (marque et modèle de l'EXIF : chaque horloge a son décalage, deux personnes photographient en même temps ailleurs). Le temps seul ne suffit pas (cinq lieux dans un après-midi : les écarts entre lieux valent les pauses sur place) ; on y ajoute le changement de contenu (les catégories des objets déjà analysées : de la mer à une église) et le GPS quand il y en a. Une tranche n'est qu'une proposition : localiser une photo propose « Peut-être : Cancale » au reste de sa tranche ; on corrige avec les gestes habituels. Le découpage se mesure sur de vraies photos avant d'être bâti.
- **Autres propositions** : le GPS (le lieu connu le plus proche, ou le géocodage inverse hors ligne par GeoNames), le nom du dossier (« 2024 Bretagne »).
- **« Identifier le lieu… »**, quand on ne sait pas où c'est : un avertissement d'abord (« Cette photo va être envoyée à … : elle quittera votre ordinateur ») ; une copie réduite et **sans métadonnées** (ni GPS, ni date, ni appareil) est écrite dans le cache, jamais à côté de l'original. Aucun service gratuit, officiel et automatisable sans compte ne reconnaît un lieu sur une photo : par défaut, le navigateur s'ouvre sur un moteur de recherche par l'image (Google Lens, Bing), la personne y dépose la copie et lit la réponse ; l'utilisateur avancé qui a une clé (Google Cloud Vision, un assistant d'IA) reçoit la réponse directement, après le même avertissement. Dans tous les cas, **le nom trouvé finit dans notre base** : il passe par « Localiser… » (Nominatim, Wikidata), qui le range dans la hiérarchie et y lie les photos.
- **Le lien Wikipédia** : un lieu trouvé garde son identifiant Wikidata (`wikidata` : « Q… », une référence stable, données CC0), s'il en a un ; Nominatim le donne souvent avec le résultat (étiquette `wikidata` d'OpenStreetMap), Wikidata le donne pour un monument. On en tire, à la demande : l'article Wikipédia en français (« Voir sur Wikipédia », dans le navigateur), les coordonnées, la chaîne « situé dans » (qui range le lieu dans la hiérarchie). Le même lien vaut pour les catégories d'objets et les espèces : voir « Services en ligne ».
- **Les services en ligne** (Nominatim, Photon, Wikidata, Google Lens…) sont ceux du module commun : voir « Services en ligne ».
- **Monuments** : deux classements distincts, *quoi* (Objets › Constructions › Monuments, reconnu sur l'image) et *où* (Lieux › … › Mont-Saint-Michel, situé par la personne) ; à rendre cohérents dans la revue de la hiérarchie de classement (« À trancher »).
- **L'accès aux vues, rangé** (décidé le 20/12/2026, maquette `docs/maquette/VueEnGrand.html`, deuxième version) : deux familles, chacune à un seul endroit.
  - *Les affichages de la page* : **Grille | En grand | Carte**, un sélecteur en haut à droite (zone Affichage). Les mêmes photos (la vue : la colonne et la recherche restent, la colonne se replie), la photo courante et les coches gardées ; double clic ou Entrée : en grand, Échap : la grille ; plus de « Fermer ». La vue en grand prend ainsi la charte de la page (« rien à voir avec le reste », demandé le 20/12/2026) ; la carte, aujourd'hui posée sur la page, prend la place de la grille. **Fait le 20/12/2026 (étape 1)** : `presentation/displays.DISPLAYS` (grid, large, map), `Display.kind` (lu sur la page) et `setKind`, `MainPage.show_as`, `display_kind` ; la vue en grand et la carte prennent la place de la grille (la colonne, la recherche, les barres restent), un seul affichage à la fois (l'un ouvert ferme l'autre, la carte après son avertissement) ; une autre vue ou recherche, l'affichage montré la suit (`_follow_view` : en grand depuis la photo courante, au dernier gabarit ; la carte sans nouvel avertissement) ; « En grand » part de la photo courante de la grille, au dernier gabarit ; double clic : en grand, une photo. Plus de « Fermer » ni d'« Annuler » en double ; « Voir ▾ » (`Actions.seeMenu`) remplace « En grand » dans la barre ; l'action « Carte » reste (cochées : la carte de celles-ci ; sinon l'affichage). `--display large|map` ouvre la page ainsi. **Étape 2 faite le 20/12/2026** : la vue en grand à la charte de la page (fond `STAGE`, clair) ; chaque photo porte les marques de la grille (pastille, cadre bleu de la cochée, la courante cernée parmi plusieurs : `ring`) et, la courante, la barre translucide de la grille (`Viewer.bar` → `Actions.bar_of` sans « Voir en grand ») ; « … » : « Légende… » (album), « Retoucher… », puis le menu de la grille (`menu_of`) ; rien sous la photo que sa légende ; en tête « Afficher 1 · 2 · 4 », « Infos », « Retoucher » (touche R) ; flèches rondes sur les côtés ; la bande de miniatures en bas (`quick/strip.StripModel`, un modèle de liste : la suite entière, le jour avant sa première photo, les coches redessinées seules ; `stripIndex`, `showAt` → `Browse.show`, `current_index`). Dans la vue en grand, « Voir ▾ › Diaporama » part de la photo courante (rien de coché). Carte, retours du 20/12/2026 : le curseur de la zone Affichage devient le zoom sur la carte (une petite et une grande carte de part et d'autre, `MapView.zoom`, `setZoom`, `stepZoom`, de 2 à 18 ; la molette et le curseur se suivent) ; la carte se recadre quand ses lieux changent ou que d'autres photos sont cochées (signal `refit`), sur les points des cochées s'il y en a (cadre bleu, `checked`), sinon sur tous ; « Tout voir » montre tous les points. **Étape 3 faite le 20/12/2026, la fiche** (`quick/sheet.py`, `SheetPanel.qml`) : à droite de l'affichage, sur la photo courante (de la vue en grand, sinon de la grille ; un visage : sa photo) ; fermée d'abord dans la grille (une languette « ‹ FICHE » au bord droit l'ouvre), ouverte d'abord en grand (bouton « Fiche » de l'en-tête), touche I, « Masquer › » ; chaque affichage garde son choix (`sheet/grid`, `sheet/large`) ; pas de fiche sur la carte. Sections : Quand (jour et heure, appareil et son propriétaire), Où (le lieu, « Localiser… », la proposition de la sortie), Événements (« Ajouter… », la proposition), Personnes (visages nommés et à nommer ; « Nommer… » et un visage à nommer mènent à « Étiquettes › Personnes »), Objets (s'il y a des objets dits ou un reconnaisseur), Note (trois étoiles, un clic sur la note qu'elle a la retire), Albums, « Propriétés du fichier ▸ » (repliées : l'ancien volet Infos de la vue en grand, retiré). Chaque fait s'écrit sur cette seule photo (les menus de la barre pris avec une cible : `Actions.place_menu`, `event_menu`, `album_menu(target)`), sa croix l'en retire sans rien détruire, une proposition se tranche (« C'est cela », « Pas cela ») ; un pas d'annulation chacun. Les autres cochées sont dites ; « Écrire sur les N… » ouvre les menus de la barre (Localiser, Événement, Album, Noter) sur toutes. Retours du 20/12/2026 : les menus de la fiche s'alignent sur son bord droit (`MenuPopup.alignRight`) ; un clic sur un visage ouvre « Nommer ▾ » de la barre sur ce seul visage (`Sheet.faceMenu` : « C'est … », « Pas … », « Nouvelle personne… », les personnes, « Non identifié »), au lieu d'aller à l'onglet « Étiquettes », qui ne retombait pas sur la photo ; un visage se nomme par « Nommer… », dont la question complète les personnes déjà nommées pendant la frappe (accents et casse à part, le début d'un mot d'abord ; `AskName.known`, `Questions.known`, AskDialog : flèches, Entrée, clic), une personne choisie n'est pas créée deux fois ; la fiche ne se calcule qu'une fois par changement et ne s'annonce qu'une fois par tour (`Sheet.refresh`, comme les coches) ; les visages d'une même photo partagent une lecture du fichier (`providers._upright`, les 4 dernières photos lues : six visages 22 à 58 ms au lieu de 142 à 362, mesuré le 20/12/2026) ; « Propriétés du fichier » ne dit que ce que dit le fichier (`viewerpanels.describe_file` : fichier, prise de vue, position GPS s'il y en a ; plus de « Aucun lieu enregistré » contre un lieu dit, ni la liste des traits). À venir : les propositions d'objets dans la fiche, la légende de l'album, des icônes à la manière de la maquette.
  - *Les présentations* : **Diaporama, Livre**, par « Voir ▾ » dans la barre du bas, sur les cochées, sinon la vue (en grand : depuis la photo courante) ; sous un album, ses présentations gardées restent.
  - *Deux niveaux seulement, les mêmes que dans la grille* (décidé le 20/12/2026) : la photo (sa pastille, sa barre translucide : Corbeille à gauche, note et « … » à droite ; rien sous la photo) et les cochées (la barre du bas, seul endroit qui agit sur plusieurs photos).
  - *La fiche* : un volet à droite (touche I), sur la photo courante seule (plus de « S'applique à » : elle signale les autres cochées et renvoie à la barre du bas, « Écrire sur les 6… »), commun à la grille et à la vue en grand : Quand, Où, Événements, Personnes, Objets, Note, Albums, Légende, propriétés ; chaque fait s'y écrit (étiquette et sa croix, « Ajouter… »), une proposition s'y tranche (« C'est cela », « Pas cela ») ; sur les cochées, ce qu'elles ont en commun et « 5 sur 6 » pour le reste.
  - *Retoucher* (proposé le 20/12/2026, maquette, écran 4) : pas un affichage, le volet de droite de la vue en grand (« Fiche | Retouche »), ouvert par « Retoucher » sous la photo, la touche R, ou depuis la grille (qui passe en grand). Sur la photo, le cadre de recadrage (bords et coins) et, dessous, au milieu, le curseur de rotation ; dans le volet, le cadrage (proportions, tourner, miroir), lumière et couleurs (un curseur chacun), des effets en vignettes (à définir, un seul réglage chacun : son intensité), la taille, puis l'historique (un clic y revient ; en gris ce qui peut être refait). Remplace `ui/viewer.py` et son volet.
  - *Retoucher, fait le 20/12/2026* : `core/edits` a ses opérations (`Orient` : quarts de tour et miroir ; `Straighten` : quelques degrés, les coins vides coupés, les proportions gardées, `inner_scale` ; `Crop` : en parts de la photo tournée ; `Adjust` : lumière, contraste, couleurs, chaleur de −100 à +100 ; `Effect` : noir et blanc, sépia, éclatant, doux, ancien, vignette, net, et son intensité ; `Resize`), appliquées toujours dans cet ordre (`ORDER`), une opération sans effet retirée. Le volet « Retouche » (`quick/retouch.Retouch`, `RetouchPanel.qml`) est l'autre onglet de la fiche en grand (`Sheet.mode`) ; « Retoucher », la touche R (aussi depuis la grille, qui passe en grand) ou « Retoucher… » du menu d'une photo l'ouvrent, sur une photo à la fois. Sur la photo, non recadrée pendant la retouche (`Retouch.frame_recipe`), le cadre de recadrage (bords, coins, tiers ; déplacé entier ; les proportions choisies gardées aux coins) et, dessous, le curseur « Redresser » (la photo tourne pendant qu'on le tient) ; en tête « Avant / après » (tenu : l'original) et « Revenir à l'original ». Chaque geste est un pas d'annulation, un curseur quand on le lâche ; l'historique est celui de la séance pour cette photo (un clic y revient, en nouveau pas ; en gris ce qui a été annulé) ; « Faire de même sur les N autres cochées… » reprend la recette (un pas). Les images du fournisseur `large` se retrouvent par fichier et recette (une photo montrée avec plusieurs : les vignettes d'effets). `ui/viewer.py` n'est plus appelé par `quick/`. Retours du 20/12/2026 : pendant la retouche, la photo est montrée entière, tournée à l'écran (ni recadrée ni redressée dans l'image : `frame_recipe` donne `degrees`), le cadre dans la part sans coin vide (`inner_scale` refait en QML), le reste grisé : redresser ne fait plus grossir la photo sous le cadre. La vue en grand garde ses cadres d'une page à l'autre (le `Repeater` par nombre, chaque cadre lit `frames[index]`) : choisir une autre photo à 4 ne refait plus les images (elles clignotaient), et un clic ne détruit plus le cadre sous lui (« big is not defined »). À venir : l'aperçu pendant qu'on tire un curseur de lumière, des effets choisis avec la personne.
  - *Les icônes* : celles de la maquette (en couleur) plaisent davantage que les nôtres, au trait (`ui/icons`) : à reprendre avec la refonte (remarque du 20/12/2026).
  - Dans la vue en grand, les photos gardent les marques de la grille (pastille, contour bleu de la cochée, la courante cernée), une bande de miniatures en bas.
- **La vue carte** (proposée le 20/12/2026 ; **premier passage fait le 20/12/2026** : comme la vue en grand, une carte posée sur la page dans la même fenêtre, mais à la charte de la page, claire ; `presentation/maps.py` : `map_points` (un point par lieu qui a des coordonnées, sa dernière photo, son nombre ; un lieu fait à la main compte dans le point du lieu où il est, dessiné en zone si toutes ses photos sont là ; le reste compté), `MapPoints.view` (centre et zoom qui montrent tout) ; `quick/mapview.py`, `MapView.qml` (Qt Location, greffon osm, notre hôte de tuiles, cache « carte » de l'application, nom générique) ; service `OpenStreetMapTiles` (avertissement d'abord) ; action « Carte » (les cochées, sinon la vue ; dans la barre sur les lieux) ; un clic sur un point : ses photos sur « Photos », filtre « Lieu : … ». À venir : les photos à GPS sans lieu, le regroupement des points proches au dézoom, la carte comme affichage de la grille) : un affichage de plus, à côté de la grille (A13, `presentation/displays`), pas un écran à part. Elle montre les photos de la vue, ou les cochées s'il y en a. Chaque lieu qui a des coordonnées est un point, avec son nom, une petite photo et le nombre de photos. Les photos qui ont un GPS sans lieu dit sont des points sans nom. Un clic sur un point montre ses photos (filtre « Lieu : … »). La décision reste en Python (les points, leurs photos, leur regroupement au zoom), le QML ne fait que dessiner.
  - **La carte** : Qt Location, livré avec PySide6 6.12, et son greffon OpenStreetMap (tuiles de tile.openstreetmap.org). Pas de nouvelle dépendance. En-tête `User-Agent` générique, tuiles gardées dans le cache jetable de l'application, mention « © les contributeurs d'OpenStreetMap » toujours visible : c'est la politique d'usage des tuiles d'OpenStreetMap, à relire avant de livrer.
  - **Rien ne part sans le savoir** : les tuiles demandées disent quelle région on regarde. La carte est donc un service en ligne comme les autres (`OnlineServices`), avec un avertissement à la première ouverture, puis « Ne plus me prévenir ». Sans service en ligne, la vue carte n'est pas offerte.
  - **Ce qu'elle demande d'abord** : les coordonnées des lieux. Celles trouvées en ligne les ont ; un lieu nommé à la main se range par « Chercher en ligne pour le ranger… ». Un lieu sans coordonnées prend celles de son parent (la commune, le département), affiché comme une zone, pas comme un point.
- Plus tard, avec le test aller-retour : écrire le lieu dans le XMP (champs IPTC de lieu, GPS).

## Services en ligne (à valider, 20/12/2026)

Fait le 20/12/2026, premier service : `core/online.py` (`OnlineService`, `Candidate`, `OnlineServices` composé par l'application et donné à la page, `Nominatim` ; le réseau injecté, `fetch`, jamais appelé par les tests ; en-tête `User-Agent` générique, rien sur la personne). Dans la page (`quick/online.py`) : « Chercher le lieu en ligne… » sur des photos cochées ; l'avertissement d'abord (quoi, à qui), avec « Ne plus me prévenir pour ce service » (réglage de l'appareil, `online/<service>/quiet`) ; la requête dans un fil de travail ; les lieux trouvés à choisir (« Cancale, Ille-et-Vilaine, Bretagne, France ») ; le lieu choisi rangé dans pays › région › département › commune, les niveaux qui manquent créés, ceux qui existent retrouvés, ses coordonnées et ses références (`osm`, `wikidata`) gardées, retrouvé ensuite par sa référence (`PlaceStore.locate_found`) : un pas d'annulation. Deux questions de plus : `warn` et `choose`. Constaté à l'usage (20/12/2026) : « Fougères » tapé par « Nouveau lieu… » est resté un lieu à soi, hors de la base, quand « Nozay » cherché en ligne y était rangé : deux gestes voisins, un seul range. Désormais « Nouveau lieu… » (hors d'un lieu montré, un service en ligne étant là) demande d'abord : le chercher en ligne pour le ranger, ou le garder tel quel ; et un lieu nommé à la main (sans niveau ni référence) est repris quand on le cherche en ligne : déplacé sous sa chaîne avec ses photos, pas créé deux fois. **Défaut signalé le 20/12/2026, à reprendre** : dans la fenêtre, le menu de ligne (« … » et clic droit) ne s'ouvre pas sur « Voyage en espagne 2024 » (un événement sous « Voyages ») ; côté Python, `Column.lineMenu` rend bien ses verbes (vérifié). Piste : le menu est déclaré dans le bouton « Type : … » et s'accroche au « … », qui est transparent tant que la souris n'est pas dessus ; aucun clic réel n'avait été essayé, même sur les lieux. Le menu de ligne (décidé le 20/12/2026) : « … » avant le nombre, sur la ligne choisie ou sous la souris, et le clic droit ; ses verbes viennent de l'objet de prise en charge (`PlaceStore.row_verbs` : « Voir sur Wikipédia », « Voir sur la carte », « Chercher en ligne pour le ranger… », « Renommer… »). Wikipédia et la carte ne sont pas dans l'application : le navigateur de la personne s'ouvre (services « par le navigateur », `BrowserService` : `Wikipedia` par l'identifiant Wikidata si on l'a, sinon une recherche ; `OpenStreetMapMap` sur les coordonnées), après le même avertissement ; l'application n'en lit rien, sauf pour remplir ses données (la recherche Nominatim). « Chercher en ligne pour le ranger… » range le lieu de la ligne lui-même, avec ses photos ; s'il était déjà connu par sa référence, ses photos le rejoignent et le lieu fait à la main s'en va. À venir : le même menu pour les autres lignes (catégories : renommer, déplacer, aussi dans, nouvelle catégorie ; personnes), l'interrupteur général dans les réglages.

Un petit module commun, à la manière des moteurs de recherche de Firefox : une liste de services, réglée par la personne, chacun appliqué à un type de données, et non un code par fonction. Il sert aux lieux (« Localiser », « Identifier »), et s'applique à d'autres données : une catégorie d'objets, une espèce, plus tard un texte ou une date.

- **Un service est un objet** (`OnlineService`), pas l'entrée d'un registre : son nom, son icône, ce qu'il **accepte** (un nom, une image, des coordonnées, un sujet d'un type : un trait), ce qu'il **envoie** (dit dans l'avertissement), et sa façon de répondre :
  - *par le navigateur* : une adresse à trous (`https://…?q={nom}`), comme un moteur de Firefox ; rien ne revient dans l'application (Google Lens, Wikipédia, une recherche d'images) ;
  - *par une réponse* : des candidats que l'application lit (nom, coordonnées, identifiant Wikidata, place dans la hiérarchie) : Nominatim, Photon, Wikidata, une API à clé.
- **Les services de la personne** : l'application les construit au démarrage dans un objet `OnlineServices` (des services fournis, ceux qu'elle ajoute, son choix par défaut pour chaque type de données), donné à la page comme `Recognition`. Ajouter un service « par le navigateur » = un nom et une adresse à trous (import OpenSearch possible, le format de Firefox). Les réglages sont propres à l'appareil, pas à l'univers ; un interrupteur général « Aucun service en ligne » ; une clé n'est jamais en clair, mais dans le trousseau du système.
- **Offert par les traits** : comme une action, un service n'est offert que si ce qu'il accepte est en jeu (« Chercher en ligne ▾ » sur un lieu, une catégorie, une photo) ; un nouveau service apparaît seul là où il s'applique.
- **Rien ne part sans le savoir** : chaque envoi passe par un avertissement qui dit quoi et à qui, sauf si la personne y a coché « Ne plus me prévenir pour ce service » (gardé par service, sur l'appareil ; les réglages le montrent et le défont) ; une photo n'est envoyée qu'en copie réduite et sans métadonnées, écrite dans le cache. Un nom de personne n'est jamais envoyé.
- **Ce qui revient finit dans notre base** : un candidat choisi devient un fait (un lieu rangé dans la hiérarchie, l'identifiant Wikidata d'un sujet), un pas d'annulation.
- **L'identifiant Wikidata d'un sujet** (« Q… ») est la référence commune : d'un lieu, d'une catégorie d'objets, d'une espèce (« Mésange bleue »). On en tire l'article Wikipédia en français (« Voir sur Wikipédia »), et pour un lieu ses coordonnées et sa chaîne « situé dans ». Pour les catégories livrées, il est cherché une fois à la construction (`tools/build_categories.py` : Wikidata relie ses entrées à WordNet, version 3.1 quand nous lisons la 3.0 : correspondance à faire, vérifiée à la main sur ~80 catégories) et rangé dans `categories.json` ; pour une catégorie de la personne, par « Chercher sur Wikidata ».

## Variantes et versions

| | Version | Variante |
| --- | --- | --- |
| Ce que c'est | un état des attributs du même objet | un autre objet, dérivé de l'original |
| Exemple | ajout d'un tag, correction de la date | restaurée, recadrée pour un tirage, colorisée |
| Identité | celle de l'objet | la sienne, liée par `derived_from` |
| Contenu | attributs | une recette (paramètres) appliquée à l'original ; un fichier seulement à l'export |

Un espace peut montrer une variante plutôt que l'original : « Généalogie » garde l'original intact, « Famille » montre la version restaurée. L'original n'est jamais modifié.

### Les retouches : quatre étages

| Étage | Ce que c'est | Où ça vit | Nature |
| --- | --- | --- | --- |
| Original | le fichier, représenté par l'élément | volume | jamais modifié |
| Recette | la chaîne de transformation en vigueur, ordonnée | univers (attribut) | ce qu'on applique |
| Journal | l'histoire de la recette : qui l'a changée, quand, comment | univers (opérations) | ce qu'on annule ou consulte |
| Résultat | les pixels de l'original passés par la recette | cache | reproductible, jetable |

- **Arbre de transformations** : dupliquer crée une variante, autre élément lié par `derived_from` avec sa propre recette ; une variante de variante fait un arbre, chaque nœud avec son journal.
- **Reproductibilité** : la clé d'un résultat est l'empreinte de l'original, la recette et la version de l'algorithme de chaque opération (une autre version de Pillow peut changer les pixels). Sans cette clé, pas de cache de résultats.
- **Export = matérialisation** : un résultat envoyé ou enregistré ailleurs devient un vrai fichier, hors de l'univers ; ce n'est plus du cache. À trancher : l'univers garde-t-il la trace (tel original, telle recette, telle date, vers qui), utile pour « ce que j'ai déjà envoyé à la famille » ?

**Décision (18/12/2026) : tout le système de retouche est à reprendre.** L'étape 4 a seulement mis la recette du POC dans l'univers (attribut `recipe` du trait `Editable` de la photo, sans variante) pour finir la migration. La reprise devra trancher : la recette sur l'élément lui-même ou toujours dans une variante ; l'arbre des variantes et ce qu'un espace montre ; la version des opérations et la clé du cache de résultats ; les vignettes (la grille montre encore l'original, seule la vue en grand applique la recette) ; l'export et sa trace ; l'ordre des opérations et leur catalogue au-delà de `Resize`.

## Liens

| Nature | Source → cible | Sens |
| --- | --- | --- |
| `represents` | File → Element | le fichier est une représentation de l'élément |
| `companion` | File → Element | fichier compagnon (RAW, verso, son) |
| `derived_from` | variante → original | avec la recette |
| `contains` | Album → Element | ordonné |
| `holds` | Universe → Space, Space → Object | composition : l'espace tient l'objet (implicite pour tout tant qu'il n'y a qu'un espace, A9) |
| `depicts` | Element → Person / Place / Event | qui, où, quoi |
| `tagged` | Element → Tag | |
| `child_of` | Subject → Subject | l'arbre des sujets, parent unique (dans le moteur : la colonne `parent`, délégation par prototype) |
| `stored_on` | File → Volume | le fichier est sur ce volume, à un chemin relatif |

Une filiation généalogique (« Nina est la fille de… ») est un lien d'un espace Généalogie, jamais le `parent` de l'arbre des sujets.

## Une photo, ses fichiers (décidé le 29/12/2026)

Une photo est un objet composé, et forme un tout quels que soient les fichiers qui la portent :

| Composante | Exemple | Dans l'univers | État |
| --- | --- | --- | --- |
| Réplique sur le même disque | `aisne/` et `sd/` | un `File` de plus, lien `represents` vers le même élément | fait |
| Sauvegarde sur un autre disque | le TOSHIBA | la même chose : un `File` sur un autre `Volume` | fait |
| Fichier d'accompagnement | `.xmp`, `.arp`, `.THM`, `.AAE` | pas un élément ; suit son fichier (corbeille) | fait |
| RAW de la même prise de vue | `DSC_1.NEF`, `DSC_1.JPG` | encore deux éléments, rapprochés à l'affichage | à faire (`companion`) |
| Film d'une Live Photo | `IMG_1.HEIC`, `IMG_1.MOV` | encore deux éléments | à faire (`companion`) |
| Version retouchée | `DSC_1_lzn.jpg` | un autre élément (`derived_from`) : une autre photo, pas une composante | inchangé |

- **Identité par le contenu** : deux fichiers sont la même photo si leur contenu entier est le même (`Stored.fingerprint`), jamais sur la foi de l'en-tête. Seuls les fichiers qui se ressemblent (taille, en-tête) sont lus en entier, une fois, en arrière-plan.
- **Ce qui est dit de la photo l'est une fois**, quel que soit le fichier : note, personnes, lieu, événements, albums, retouche. À la réunion, le travail fait sur chaque fichier est mis ensemble. S'il se contredit (deux recettes, deux noms sur un visage, deux lieux), les photos restent séparées : l'application ne choisit pas la parole de la personne.
- **Un fichier modifié ensuite sur le disque** redevient une photo à part, avec une copie de ce qui était dit.
- **La corbeille prend un fichier**, pas l'objet : l'élément ne disparaît qu'avec son dernier fichier. À trancher : ce que veut dire jeter la photo elle-même quand une sauvegarde est sur un autre disque (docs/01 : une suppression ne se propage jamais seule vers une sauvegarde).
- La réunion est une opération « système » du journal, après une sauvegarde de l'univers ; rien n'est touché sur les disques.

## Critères : un langage sur les attributs (A14, à valider)

Constat (19/12/2026) : une même chose, la date, est décrite à cinq endroits tenus d'accord à la main : le critère et sa famille (filtrer, combiner, enregistrer), `parse_term` (reconnaître « juillet 2024 »), les facettes « Année » et « Mois » (proposer, compter), `group_by_day` (regrouper la grille), le titre et le « Tout cocher » d'un jour. Ce n'est pas une collection de critères mais une hiérarchie d'objets à trois niveaux.

**1. L'expression : le mécanisme général.** Un arbre : la feuille est une *condition* (un attribut, un opérateur, une valeur) ; les nœuds sont ET (« + »), OU, Sauf (« - ») ; les parenthèses sont l'imbrication. Il peut gagner en complexité sans changer de nature. La barre d'étiquettes en est la forme canonique (ET entre attributs, OU dans un même attribut, exclusions) et reste l'interface par défaut ; la syntaxe avec + - ( ) viendra pour l'utilisateur avancé. L'expression s'enregistre (une règle), se lie à la bibliothèque (ce qui vit dans l'univers : note, collection, sujets) et s'évalue en un seul sens : le moteur fait foi ; ce qui est recopié dans l'`Element` (date, dossier, nom) n'est qu'une projection pour aller vite, et un test vérifie que les deux répondent pareil.

**2. La gestion, une par type de données.** Peu nombreuses, elles portent les opérateurs, la saisie (« 2024 », « juillet 2024 », « .heic »), les libellés, les valeurs présentes et leurs comptes (les suggestions), les niveaux, le regroupement et le tri :

| Type de données | Opérateurs | Niveaux, regroupement | Exemples |
|---|---|---|---|
| Date | dans, avant, après, entre | année > mois > jour | prise de vue, naissance |
| Chemin | dans (sous-arbre) | arborescence | dossier |
| Échelle | au moins, exactement | par valeur | note |
| Énumération | est | par valeur | type de fichier |
| Texte | contient | — | nom |
| Lien | est lié à (descendants compris) | arbre des sujets ; plusieurs valeurs | album, étiquette, personne, lieu |
| Géo (plus tard) | près de, dans une zone | | coordonnées |

« Année » et « Mois » ne sont plus deux filtres mais deux niveaux d'une date.

**3. Les attributs, portés par les traits.** Un attribut est un champ d'un trait du schéma (`Rateable.rating`, `Datable.taken_at`), avec son type de données, son libellé et ses mots ; il est offert là où son trait est en jeu (`traits.in_play`), et un élément additionne les attributs de ses traits et de son fichier. Ajouter un champ à un trait le rend filtrable, proposé et regroupable, sans code d'interface. Le moteur parle déjà cette langue (`find` : « Trait.champ », opérateur, valeur).

**Le regroupement** est le partage d'une vue selon les valeurs d'un attribut, à un niveau de sa gestion : la grille par jour, c'est la date au niveau du jour. Chaque groupe est une condition : son titre est son libellé, son « Tout cocher » coche ce qui y répond, un clic sur le titre peut en faire une étiquette de recherche (« regroupement = filtre sur étiquette », piste du 19/12/2026). La zone Affichage pourra offrir « Regrouper par » sans code propre à chacun.

**La même expression aux frontières.** La perméabilité déclare « les types, attributs et traits qui passent », le calque de sortie « ce que je montre » : c'est la même expression, plus une projection (les attributs qui passent : GPS non, note jamais). Un seul langage, déclaré par les traits, sert donc à quatre échelles : la recherche d'une personne âgée, la règle qu'elle garde, l'affichage de la grille, le filtre de sécurité d'un partage. Conséquence de visibilité : ce qui va sortir par un calque se montre comme le résultat d'une recherche, avant l'envoi. Les liens se filtrent comme les objets (A12) : le type Lien est une condition comme une autre. C'est l'articulation à remonter vers openspaces, qui a validé séparément le dossier dynamique (`query` en `filter`/`exclude`) et l'exploration par attribut (type → attribut → valeur).

À trancher :

- [ ] Les types du schéma sont des types de stockage (la note est un `int`, le chemin un `text`) : le champ déclare plutôt son type de données au sens de sa gestion (`stars`, `path`, `date`…), le stockage s'en déduit.
- [ ] Les attributs qui ne sont pas des champs : le type de fichier (le type de l'objet), le dossier (chemin relatif et volume), les albums et les sujets (des liens) : déclarés comme attributs dérivés ou liens.
- [ ] Le regroupement sur un attribut à plusieurs valeurs (album, personne) : une photo dans deux groupes, alors que la grille suppose qu'elle n'y est qu'une fois. D'abord les attributs à valeur unique.
- [ ] Les mots, au glossaire (⚠).

**Provenance d'une valeur** (19/12/2026). Déclarer un attribut ne veut pas dire stocker sa valeur dans l'univers. Trois provenances : un *fait* de l'univers (note, albums, « Mamie est sur la photo »), le travail de la personne ; une *projection* recopiée dans l'élément pour aller vite (date, dossier, nom, type de fichier), le fichier fait foi ; un *calcul* par un fournisseur enregistré, comme les décodeurs d'aperçus (« IA : contient une voiture », un champ EXIF rare), à la demande, au plus gardé dans le cache jetable, et qui ne devient un fait que si la personne le confirme. Un calcul est asynchrone : la condition répond au fil de l'analyse, et la barre de progression montre où elle en est (« 1 200 photos sur 5 000 examinées »). Un attribut calculé n'est offert que là où son trait est en jeu ; à une frontière, il s'évalue chez soi, avant l'envoi.

Étapes proposées, sans travail de performance (on mesure, on optimise en fin d'étape) : E1 (fait le 19/12/2026), l'arbre d'expression (`Expression` : `Condition`, `All`, `Any`, `Not`) remplace les familles et `NotCriterion`, `Query` n'est plus que la forme canonique de la barre, même comportement, règles enregistrées relues ; E2a (fait le 19/12/2026), les attributs déclarés au schéma (`Field.data`, `label`, `words`, `stored`) et une gestion par type de données (`core/attributes.py`, `DATA_TYPES`), d'où les suggestions et la saisie ; E2b (fait le 19/12/2026), l'origine de chaque attribut (`core/origins.py` : projection, fait, calcul asynchrone avec barre de progression) et des conditions sur n'importe quel attribut ; E3 (fait le 19/12/2026), le regroupement de la grille passe par la date au niveau du jour (`by_day`, `Grouping`, `Group`), chaque groupe porte sa condition ; le niveau « Jour » sert à regrouper sans être offert comme filtre.

## Perméabilité

La perméabilité généralise la « règle de portée » de [01](01-expression-de-besoin.md) (au partage, les noms des visages voyagent ; les tags privés et le GPS peuvent être retirés). C'est un objet attaché à la frontière entre deux espaces, qui déclare :

- les types qui passent (Photo oui, Document non) ;
- les attributs et traits qui passent (Person oui, GPS non, ★ jamais) ;
- le sens : lecture seule, ou contribution en retour.

Les identités de l'univers (Mamie, la maison) traversent les espaces : référencées, jamais copiées. La couche physique (chemins, volumes) ne passe jamais vers un espace partagé.

### Faits, espaces, perméabilité (A12)

Exemple : une photo P de Nina, utilisée dans Photothèque et dans Généalogie.

```
Univers (les faits, une seule fois)
  Photo P ──depicts──▶ Nina (rôle Personne ; née en 1921…)

Photothèque                         Généalogie
  holds P                             holds Nina, Mariage 1946, ses sources
  Nina, par l'arbre des sujets        enfant_de, épouse_de (liens de l'espace)
  zone du visage sur depicts          P : vue par perméabilité, ou versée au
  « les photos de Nina »              dossier par une Citation (P ↔ Mariage,
                                      fiabilité, commentaire)
```

1. Un objet ou un lien est à l'univers ; un espace ne possède pas les faits, il les tient (`holds`) ou les voit.
2. Un espace voit ce qu'il tient, les liens entre ces objets, et ce que sa perméabilité laisse passer.
3. Ce qui est propre à une activité devient un objet de l'espace (événement, citation, album) qui pointe vers les objets de l'univers ; seule une donnée légère sur un lien partagé (zone du visage) reste un attribut du lien.
4. Le contexte est dans l'opération (colonne `space`, à ajouter), pas dans le lien : utile à l'historique et au partage, sans cloisonner le fait.
5. L'espace est l'unité de partage : partager Généalogie, c'est partager ce qu'elle tient et voit, à travers son filtre, pas le reste de Photothèque.

Deux sortes de frontières :

- **interne, entre deux espaces d'un même univers.** Une perméabilité souple, c'est la même personne ; il sert à relier les activités (Généalogie voit les photos de Photothèque qui représentent ses individus).
- **externe, entre deux univers.** Rien ne passe d'un univers à un autre directement, ni par une frontière interne. La frontière matérialise le lien entre deux univers (moi et la famille, moi et une association) ; elle est portée par des calques, pour chaque espace partagé :
  - un **calque de sortie** : la lecture de mon espace que je donne à l'univers partagé ; seul ce qu'il montre sort, vérifié à l'export (un filtre d'export, pas seulement d'affichage) ;
  - un **calque d'entrée** : ma lecture de ce qui vient de l'univers partagé, ce que j'en accepte (directement, ou en proposition à valider) et comment je le vois chez moi.

  C'est le point de sécurité de l'architecture. Une même frontière peut porter plusieurs paires de calques (Généalogie, Photos de famille).

La collection dit quels objets, le calque ce qu'on en montre, la frontière vers qui et comment. Le mode de partage reste à définir, plus tard : copie ou référence, ponctuel ou suivi, retrait, correspondances d'identité de part et d'autre (au sens d'openspaces).

Point dur : un lien posé dans un espace privé (Nina identifiée sur une photo privée) ne doit pas sortir du seul fait que ses deux bouts sortent. La règle : un lien ne passe une frontière (perméabilité ou calque de sortie) que si le filtre le laisse passer, comme un objet.

### Les frontières d'un espace (A17)

Exemple : Photothèque a deux frontières externes, « les enfants » (l'album « Famille », avec les noms, sans GPS) et « le club de rando » (l'album « Pyrénées 2019 », sans les noms), et une interne vers Généalogie.

- **Une collection n'est pas une frontière**, elle dit quels objets la passent : le même album peut servir à deux frontières qui n'en montrent pas la même chose.
- **Un album ou une règle, ce n'est pas le même risque.** Un album ne change que par la personne ; une règle accueille seule toute nouvelle photo qui y répond, qui sortirait donc sans qu'on l'ait vue. Proposition : une frontière externe sur une règle demande confirmation pour chaque nouveauté.
- **Pas de sous-espace pour l'instant** (proposition, à valider) : partager une part d'une activité, c'est une collection et une frontière. Un sous-espace ne se justifierait que si l'on y travaille à part (ses propres albums, ses vues, les contributions d'autres personnes).
- **Les supports** (volumes, points d'accès) sont à l'univers et ne passent jamais une frontière. Ce qu'un espace tient, c'est une entrée : tel dossier de tel support.

Écarts du code (constatés le 28/12/2026) :

- aucun objet frontière ; `presentation/outputs.OutputLayer` en est l'ébauche, un calque de sortie fixe dans le code, sans destination, qui n'accepte pas encore une collection ;
- les volumes et la racine des étiquettes (personnes, lieux) sont tenus par l'espace (`holds`), alors qu'ils sont à l'univers : à rattacher avant qu'un deuxième espace existe (les appareils photo le sont déjà) ;
- openspaces : pas d'univers dans le code, chaque objet dans un seul espace (`Object.space`), un calque seulement partagé ou non (`shared`).

## Le moteur

Repris d'openspaces, adapté au poste :

1. **Un seul chemin d'écriture** : les services du moteur. L'interface, le serveur MCP et les plugins appellent les mêmes services.
2. **Chaque modification produit une version et un événement**, attribués (humain ou assistant, avec l'opération d'origine).
3. **L'annulation se déduit du journal** : la pile d'annulation de l'interface rejoue les événements à l'envers, au lieu d'une commande écrite pour chaque fonction.
4. **Écriture optimiste** : chaque mise à jour porte la version lue ; en cas de conflit, refus.
5. **Les attributs sont validés par le type** à chaque écriture.
6. **L'original n'est jamais modifié.** Pendant la phase de test sur des photothèques réelles, rien n'est écrit dans les dossiers de photos, sauf le déplacement vers la corbeille. Le produit y écrira la projection XMP (fichiers `.xmp`, selon la politique du volume), une fois le test aller-retour en place.

Ce qui n'est pas le travail de l'utilisateur reste un **cache jetable** à part : miniatures, index des fichiers, aperçus, vecteurs. On peut l'effacer sans rien perdre.

## Vérité et projection XMP

Décision A10. La base de l'univers fait foi ; le XMP en est la projection, écrite par le moteur selon la politique du volume (immédiate, par lots, manuelle, désactivée).

| Sujet | Conséquence |
| --- | --- |
| Ce qui n'appartient à aucune photo (personnes, rôles, albums, règles, espace, univers) | dans la base seulement ; sauvegarde et export lisible (arbre des sujets, albums) |
| Journal, annulation, attribution | intacts : le XMP est réécrit après coup |
| Supports en lecture seule, volumes débranchés, NAS lents | tout fonctionne ; la projection attend ou reste désactivée |
| Autres logiciels (digiKam, Lightroom) | lisent la projection ; ce qu'ils changent revient comme `Divergence` |
| Deux personnes sur les mêmes photos (NAS familial) | deux univers ; le XMP est leur format d'échange, un changement venu de l'autre est une divergence |
| Une personne sur deux appareils | un seul univers, vu depuis chacun (statut de l'appareil à creuser) ; d'ici là, un seul appareil |
| PC perdu ou réinstallé | restauration de la sauvegarde ; à défaut, reconstruction depuis les XMP pour ce qui touche les photos |

Ce que la décision impose :

1. **Sauvegarde automatique de la base de l'univers** : copies régulières, plusieurs générations, vers un emplacement choisi une fois pour toutes par la personne qui installe. Elle doit exister avant que la base ne contienne le travail de l'utilisateur.
2. **Projection reconstructible** : notes, tags (chemin complet, `lr:hierarchicalSubject`), visages (MWG Regions), dates corrigées, recette de retouche et identifiant UUID de la photo. Rouvrir les dossiers d'une base perdue retrouve chaque photo et son identité.
3. **Divergences** : une vue sobre, qui n'apparaît que s'il y a quelque chose à trancher (« digiKam a changé la note de 12 photos : garder la sienne ou la nôtre ? »).
4. **Lecture de l'existant** : un dossier qui a déjà des XMP est importé par une opération attribuée, visible dans l'historique et annulable.

Écriture dans les dossiers de photos : l'original n'est jamais modifié. Pendant la phase de test sur des photothèques réelles, aucune écriture dans les dossiers de photos (sauf la corbeille). Dans le produit, création de fichiers `.xmp` seulement si la politique du volume l'autorise, désactivée par défaut, jamais par-dessus le `.xmp` d'un autre logiciel sans arbitrage, jamais sans test aller-retour.

## Stockage (SQLite) : vérifié par une maquette

Deux bases distinctes :

| Base | Où | Contenu | Perte |
| --- | --- | --- | --- |
| Univers | dossier de données | espaces, objets, versions, liens, événements, types, traits, recettes, perméabilité | inacceptable : sauvegarde, `.bak`, XMP en projection |
| Cache | dossier de cache | fichiers vus sur les volumes, empreintes, dates EXIF lues, miniatures | sans conséquence : reconstruit par un scan |

Le ★ du POC, rangé aujourd'hui dans le cache, passe dans la base de l'univers : c'est le travail de l'utilisateur.

La maquette du moteur (`src/photospaces/engine/`, mesures par `tools/bench_engine.py`) tient en quatre tables génériques :

```sql
object    (n, id, type, parent, attributes JSON, rev)  -- état courant
link      (n, nature, source, target, attributes JSON) -- liens porteurs d'attributs
operation (id, at, author, name, undoes, undone_by)    -- une action de l'utilisateur ou d'un agent
event     (seq, op, kind, target, before, after)       -- journal, en ajout seul
```

Choix retenus par la maquette :

- **Deux identités** : un UUID global (partage, synchronisation, XMP), stocké une fois en 16 octets ; une clé entière locale `n`, jamais réutilisée, pour toutes les références. L'API ne parle qu'en UUID. Gain mesuré : base divisée par 2,5, recherches 3 à 20 fois plus rapides.
- **Pas de copie complète par version** : l'état courant est dans `object`, l'historique dans le journal. Création et lien n'enregistrent que leur clé, suppression l'état complet, mise à jour ce qui change. Une version passée se relit à rebours depuis l'état courant. Compatible avec la notion de Version d'openspaces, stockée autrement (sa question ouverte « copie complète ou faits immuables »).
- **Annulation tirée du journal** : rejouer une opération à l'envers, comme une nouvelle opération ; refaire, c'est annuler l'annulation.
- **Écriture optimiste** : chaque mise à jour porte le `rev` lu.
- **Projections** : chaque trait déclare ses champs indexés ; le moteur tient une table par trait dans le cache (`p_datable`, `p_rateable`, `p_person`), reconstruite en moins d'une seconde.
- **L'arbre des sujets est en mémoire** (quelques milliers de nœuds au plus) : héritage des rôles et des attributs sans requête.

Mesures sur 50 000 photos synthétiques (100 503 objets, 200 000 liens, 300 503 événements), sur le poste de développement :

| Mesure | Résultat |
| --- | --- |
| Base de l'univers / cache | 41 Mo / 6 Mo |
| Import complet (objets, fichiers, liens, journal) | 10 s (hors lecture EXIF et empreintes) |
| Ouverture des deux bases et de l'arbre | 4 ms |
| Toutes les photos triées par date (la grille) | 110 ms |
| Recherche à trois critères (période, ★, sous-arbre Famille) | 22 ms |
| Une personne ET une région | 11 ms |
| Taguer 300 photos / annuler / refaire | 6 / 9 / 5 ms |
| Noter 300 photos (lecture + écriture optimiste) | 25 ms |
| Traits d'une photo et leur provenance | 0,1 ms |
| Reconstruire toutes les projections | 0,5 s |

Premier essai, avec des UUID en texte partout et l'état complet dans chaque événement : 138 Mo, import de 23 s, recherches de 40 à 70 ms. La moitié du poids venait du journal.

Ce que la maquette ne couvre pas encore : les méta-objets (types et traits sont déclarés dans le code), les espaces et la perméabilité, les variantes, la grille qui affiche aussi le nom et la miniature (une jointure de plus), l'évolution des schémas des traits, les empreintes des fichiers.

## Plan de migration du POC

### Ce qui change

| POC | Cible |
| --- | --- |
| `Element` identifié par son chemin | `Photo` (UUID) + `File` (chemin, plus tard empreinte) |
| `Kind` photo / vidéo / autre | hiérarchie de types |
| `AllSource`, `FolderSource`… et cas particuliers de la colonne | `Container` et ses sous-types |
| `ACTIONS`, `FACETS`, `OPERATIONS` | verbes, filtres et opérations déclarés par les traits |
| ★ dans l'index (cache), collections et retouches en JSON | base de l'univers, un seul chemin d'écriture |
| commandes Qt d'annulation par fonction | annulation tirée du journal |
| `Recipe` par chemin | trait `Editable` (recette courante), puis variantes `derived_from` |

Ce qui se garde : la séparation `core/` et `engine/` sans Qt, la lecture en deux temps (index puis disque), l'index des fichiers comme cache, les miniatures en arrière-plan, la corbeille interne, les tests de non-écriture.

### Règles de la migration

- **L'application marche à chaque étape**, `pytest` vert à chaque commit. On remplace par l'intérieur : `Library` reste la façade de l'interface pendant la migration, et délègue au moteur ce qui a migré.
- **Une donnée de l'utilisateur ne migre qu'une fois**, par une opération attribuée (« Reprise des ★ du POC »), visible dans l'historique. L'ancien stockage n'est plus lu ensuite, et n'est jamais effacé par l'application.
- **La sauvegarde de la base de l'univers existe avant la première donnée** (décision A10).

### Étapes

| # | Étape | Contenu | Ce qui la valide |
| --- | --- | --- | --- |
| 0 ✓ | Moteur en service (fait le 18/12/2026) | `engine/` quitte le statut de maquette : base de l'univers dans le dossier de données, cache à part ; objets support `Universe` et `Space` créés au premier lancement ; version du schéma ; sauvegarde automatique (API de sauvegarde SQLite, plusieurs générations) | tests du moteur ; une base effacée se restaure depuis la sauvegarde |
| 1 ✓ | Identité des photos (fait le 18/12/2026) | chaque fichier d'un dossier ouvert est représenté par un élément de l'univers (`Photo`, `Video`, `Document`) : `File` lié par `represents`, sur un `Volume` (lien `stored_on`) à un chemin relatif ; le dossier ouvert tient lieu de volume, son point de montage est une donnée locale (table `local_mount`, hors des objets) ; enregistrement par lots de 500 (opérations « Import », auteur système) ; `Element.id`. Un fichier disparu est oublié, sauf si l'utilisateur a travaillé sur son élément ; un fichier dans la corbeille reste connu. Écart au plan : sélection, grille et vue en grand gardent le chemin (état de séance, en correspondance un pour un avec l'identifiant) ; les données gardées passent à l'identifiant à leur étape (2 à 4) | identité stable après fermeture, redémarrage, perte de l'index, corbeille, modification du fichier ; 5 000 fichiers : lots de 100 ms, 1 s en tout, identités retrouvées en 0,3 s. Limite connue : un fichier renommé hors de l'application change d'identité (empreintes au lot 1) |
| 2 ✓ | ★ et pont d'annulation (fait le 18/12/2026) | ★ devient `Rateable.rating` (5), opération de la personne (auteur : nom du compte, `current_author`, en attendant les personnes de l'univers) ; reprise unique par dossier des ★ de l'index (opération système, notée dans `meta`, l'index n'est ni relu ni effacé) ; une ★ posée avant l'enregistrement d'un fichier l'enregistre aussitôt ; une commande Qt unique, `EngineCommand`, porte un numéro d'opération : Annuler et Refaire rejouent le journal (« Annuler : … », « Refaire : … »), qui ne fait que grandir ; la grille interroge le moteur à chaque dessin (14 µs par vignette, pas de cache) | ★ suit l'élément (corbeille, redémarrage sans index, contenu modifié, fichier disparu : l'élément est gardé) ; historique d'une photo attribué |
| 3 ✓ | Collections (fait le 18/12/2026) | albums → `Album`, liens `contains` vers les éléments (position en attribut du lien) ; règles → `SavedSearch` (trait `Searching` : critères et base) ; tenus par l'espace (`holds`, A12) ; chaque changement est une opération de la personne, annulée par `EngineCommand` ; reprise unique de `collections.json` en gardant les identifiants (les règles qui citent une collection restent justes), les photos des albums dossier par dossier ; le fichier n'est ni réécrit ni effacé. Le champ `parent` des collections est abandonné : un dossier virtuel sera un contenant tenu par un contenant, pas un prototype | album qui suit l'élément (corbeille, redémarrage, fichier disparu : l'élément reste dans l'album) ; 5 000 photos : vue d'un album de 5 000 en 23 ms, ajout ou retrait d'une photo 15 à 60 ms, liste des albums 19 ms (relue à chaque clic : à surveiller, pas de cache tant que ce n'est pas gênant) |
| 4 ✓ | Retouches (fait le 18/12/2026) | la recette est l'attribut du trait `Editable` de la photo (`recipe`, liste d'opérations ; absent = l'original) ; chaque retouche est une opération de la personne, annulée par `EngineCommand` ; reprise unique de `edits.json`, dossier par dossier (opération système), fichier ni réécrit ni effacé ; plus aucune écriture JSON du travail de l'utilisateur (`storage.write_json` retiré) ; les variantes viendront avec les espaces multiples | vue en grand inchangée pour l'utilisateur ; la recette suit la photo (corbeille, redémarrage) |
| 5 ✓ | Corbeille (fait le 18/12/2026) | une opération peut porter des **effets externes** (table `effect` : type, action, entrée, résultat, état), exécutés par des gestionnaires que `core` enregistre auprès du moteur (`trash_move`, `trash_destroy`) ; intention, disque, résultat ; annulation des effets d'abord, tout ou rien ; `recover` à l'ouverture d'un dossier ; « dans la corbeille » = lien `in_trash` vers le `Trash` de l'espace ; le `File` dit où est le fichier (dans le dossier de corbeille), le lien garde d'où il vient ; reprise des fichiers déjà en corbeille ; vider détruit les fichiers, les éléments et leurs liens, irréversible ; `TrashCommand` et `RestoreCommand` remplacés par `EngineCommand` (qui remet aussi la sélection) | aller-retour, annulation et refaire, coupure en plein geste remise en état au démarrage, divergence signalée ; 5 000 photos : corbeille, annulation, refaire ou vider de 500 photos en 0,5 à 0,6 s |
| 6 ✓ | Contenants (fait le 19/12/2026) | chaque contenant est un objet tenu par l'espace (`holds`) : `Everything` (« Toutes les photos »), `Selection` (« Photos cochées »), `Recent` (« Derniers ajouts », trait `Recency`), `Trash`, créés au premier lancement par une opération système ; les dossiers ouverts sont leurs `Volume`, tenus par l'espace (rattachés à l'ouverture s'ils datent d'avant) ; albums et règles l'étaient déjà. Ce qu'un type de contenant est pour l'interface (section, ordre, nom, membres par sa source, compte, verbes, icône) est déclaré une fois dans un `ContainerKind` du registre `CONTAINERS` (`core/containers.py`) ; `column(library)` donne la colonne, que `ViewsPanel` dessine sans connaître les types ; chaque source a une clé (`Source.key`). Écart au plan : les sources restent les classes de `core/views.py` (le contenant les désigne), l'étiquette de vue reste `View.label` | colonne identique (tests d'interface inchangés) ; un nouveau type de l'univers et son `ContainerKind` suffisent à le faire apparaître (`tests/test_containers.py`) |
| 7 ✓ | Traits (fait le 19/12/2026) | chaque verbe (`ActionSpec.trait`), filtre (`Facet.trait`) et opération de retouche (`Resize.trait`) nomme le trait qui le déclare ; `core/traits.py` donne les traits des objets en jeu (`in_play` : éléments cochés, ou ceux de la vue, avec leur fichier, l'espace et ses contenants ; `APPLICATION` pour les verbes du programme), « Que faire ? » et les suggestions n'offrent que ce qu'un objet en jeu porte. Nouveaux traits du schéma : `Previewable`, `Trashable`, `Member` (sur `Element`), `Locatable` (sur `Media`), `Checklist` (`Selection`), `Bin` (`Trash`), `Volumes` et `Collecting` (`PhotoLibrary`). Le panneau Infos : une section par trait qui a une vue (`INFO_SECTIONS` : Fichier ← `Stored`, Prise de vue ← `Datable`, Lieu ← `Locatable`, Retouche ← `Editable`), puis « Propriétés », chaque trait et sa provenance en mots (« c'est une photo », « son fichier »). Une recette ne se pose que sur un élément `Editable` : retoucher les photos cochées avec une vidéo parmi elles échouait (`SchemaError`) et laisse désormais la vidéo de côté. Écarts au plan : la déclaration va du verbe vers son trait (les registres `ACTIONS`, `FACETS`, `OPERATIONS` restent, chaque entrée nomme son trait) ; `where` (corbeille ou non) reste à côté du trait ; les verbes nommés dans `Trait.verbs` du moteur ne sont que des libellés, non reliés ; pas encore de conflits de verbes de même nom | un trait nouveau du schéma, avec un verbe et un filtre qui le nomment, apparaît pour les photos et pas pour un document (`tests/test_traits.py`) ; un document n'est pas « préférable », n'a pas de filtre Année ; Infos liste les traits et leur provenance |
| 8 ✓ | Recherche (fait le 19/12/2026) | mesuré d'abord (`tools/bench_search.py`, 50 000 éléments, ramasse-miettes comme dans l'application) : le filtrage en mémoire n'était pas lent par principe, mais refaisait pour chaque élément ce qui ne change pas (nom sans accents, extension, jour, objets `Path`), et le tri comparait des `datetime`. `Element` calcule une fois, à sa construction, `date`, `day`, `sort_key`, `folded_name`, `extension`, `folder_text` ; `Query.predicate()` regroupe les critères une fois par recherche ; les comptes par dossier se font sur le texte. **Pas de compilation vers `engine.find`** : la grille a besoin des objets `Element` de toute façon, et la mesure ne la justifie pas ; elle viendra avec les critères dont les données ne vivent que dans l'univers (sujets, personnes, lieux : `find(tagged=...)`) | 50 000 éléments, avant → après : nom 143 → 13 ms, `.heic` 187 → 20 ms, quatre critères 393 → 21 ms, règle 169 → 23 ms, toutes les photos 78 → 55 ms, la plus lente 81 ms (vue d'un dossier de 50 000) ; colonne de gauche 0,7 s → 56 ms, quel que soit le nombre de règles ; frappe dans la recherche 3 à 10 ms. **Décision (19/12/2026)** : une règle n'est pas comptée dans la colonne ni dans les suggestions (chaque compte serait une recherche sur tous les éléments, 15 ms par règle sur 50 000, refaite après chaque changement) ; ses photos sont cherchées quand on la choisit, et la barre de recherche en donne alors le nombre. Compter en arrière-plan a été écarté : son coût grandit avec les règles. Les albums gardent leur compte (une lecture de leurs liens) |

L'ordre suit les dépendances : tout se range par l'identité (1) ; le pont d'annulation se prouve sur la donnée la plus simple (2) avant les collections (3) et les retouches (4) ; la corbeille (5) introduit les effets externes ; les contenants (6) et les traits (7) touchent surtout l'interface, une fois les données en place.

Hors de ce plan : la projection XMP et les divergences (lot 1, avec le test aller-retour), les empreintes, les espaces multiples, l'arbre des sujets dans l'interface (tags, personnes).

#### À faire, hors étapes


- [ ] **Vignettes des photos retouchées** : la grille montre l'original ; le cache des vignettes devra tenir compte de la recette (même clé que les résultats). Avec la reprise des retouches.
- [ ] **Fichier renommé ou déplacé hors de l'application** : aujourd'hui il reçoit une nouvelle identité, et l'élément d'origine, s'il est gardé parce que l'utilisateur y a travaillé, reste sans fichier. À reprendre avec les empreintes (lot 1) : retrouver l'élément, et savoir montrer un élément dont le fichier est introuvable.

### Effets externes (modèle de l'étape 5, validé et construit le 18/12/2026)

Jusqu'ici, une opération ne change que l'univers : tout tient dans une transaction SQLite, et l'annulation rejoue le journal. Mettre à la corbeille **déplace un fichier** : un effet hors de la base, que SQLite ne peut ni annuler ni rendre atomique avec la transaction. C'est la seule écriture permise dans les fichiers de l'utilisateur ; elle doit être aussi sûre que le reste.

**Un effet est déclaré, vérifiable, réversible ou explicitement irréversible.**

| | |
| --- | --- |
| Déclaration | une ligne de la table `effect`, rattachée à l'opération (un état qui change, d'où une table à part plutôt qu'un événement) : son type (`trash_move`, `trash_destroy`), son action (`apply` ou `compensate` : restaurer, c'est compenser une mise à la corbeille), son entrée (volume, chemin relatif d'origine, entrée de corbeille), son résultat, son état (`pending`, `done`, `failed`, `abandoned`) |
| Exécution | par un gestionnaire d'effet enregistré par type, fourni par `core` au moteur au démarrage (le moteur ne connaît pas les fichiers et n'importe jamais `core`) : `apply`, `compensate`, `check` |
| Vérifiable | `check` dit, en regardant le disque, si l'effet est fait, pas fait, ou dans un état inattendu (fichier ni à l'origine ni dans la corbeille) |
| Réversible | `compensate` défait l'effet (remettre le fichier) ; l'annulation de l'opération l'appelle avant de rejouer les événements de la base |
| Irréversible | `trash_destroy` (Vider la corbeille) n'a pas de compensation : l'opération est marquée irréversible, l'annulation la refuse, l'interface vide la pile d'annulation après confirmation (comme aujourd'hui) |

**Ordre : intention d'abord, sur le principe d'un journal d'écriture anticipée.**

1. Transaction 1 : l'opération et ses effets sont écrits à l'état `pending`.
2. Les effets sont exécutés sur le disque, un par un.
3. Transaction 2 : les événements de la base (lien vers la corbeille, retrait de la sélection…) et l'état `done` (ou `failed`) de chaque effet.

Si l'application s'arrête entre 1 et 3 (coupure de courant, plantage), un effet `pending` est retrouvé au démarrage : `check` dit s'il a eu lieu ; on termine l'opération ou on l'abandonne, sans deviner. Une opération partielle (9 fichiers déplacés sur 10, le dixième en lecture seule) ne garde que ce qui a réussi ; les échecs sont rapportés, comme aujourd'hui.

**Annulation** : compensation des effets en ordre inverse, puis événements de la base, en une nouvelle opération qui suit les mêmes trois temps. Si la compensation est impossible (volume débranché, un autre fichier a pris la place), l'annulation échoue proprement : rien n'est changé, la raison est dite à l'utilisateur.

**La corbeille dans l'univers.**

- « Dans la corbeille » devient un lien `in_trash` de l'élément vers le contenant `Trash` de l'espace (une corbeille logique par espace), porteur de la date et de l'entrée physique.
- Le rangement physique ne change pas : dossier caché à la racine de chaque volume, géré par `core/trash.py`, avec son manifeste. Le manifeste devient la **projection physique** de la corbeille, sur le disque de l'utilisateur, utile si l'univers est perdu ; un écart entre les deux est une divergence signalée, jamais corrigée en silence.
- L'élément garde son identité, ses ★, ses albums, sa recette pendant son séjour dans la corbeille.
- Vider la corbeille détruit les fichiers et supprime les éléments et leurs liens dans la même opération (l'événement `delete` garde leur état complet dans le journal, pour l'histoire ; le fichier, lui, est perdu).
- L'interface : `TrashCommand` et `RestoreCommand` disparaissent au profit d'`EngineCommand`, qui apprend à remettre aussi l'état de séance (la sélection d'avant le geste), puisque la sélection n'est pas dans l'univers.

Validé (18/12/2026) : l'intention d'abord ; le manifeste gardé comme projection ; vider la corbeille supprime les éléments ; une corbeille logique par espace.

Appris en construisant :

- **Un effet refait donne le même résultat.** Refaire rejoue le journal (les liens `in_trash`, avec l'entrée de corbeille d'origine) ; si le fichier recevait une nouvelle entrée, l'univers et le disque divergeraient. Le résultat d'un effet sert d'entrée à son inverse, et contient de quoi reproduire le premier résultat (même entrée, même date). Règle générale pour tout effet futur (écriture XMP, export).
- **Le fichier dit où il est.** Pendant son séjour dans la corbeille, le `File` pointe dans le dossier de corbeille ; sinon un nouveau fichier apparu à l'ancien chemin hériterait de l'identité de l'ancien. Le lien `in_trash` garde le chemin d'origine.

## Points de conception qu'elle fait apparaître

- **Effets externes** (étape 5) : une opération qui déplace un fichier n'est pas transactionnelle avec la base. Ordre retenu à préciser : effet d'abord, puis écriture dans le moteur, ou l'inverse avec reprise au démarrage.
- **Fils d'exécution** : une connexion SQLite par fil. Le moteur écrit sur le fil principal, par lots (comme les dates EXIF aujourd'hui) ; les lectures lourdes peuvent avoir leur propre connexion.
- **La sélection et le journal** : la sélection n'est pas le travail de l'utilisateur ; elle reste hors du journal, dans la pile d'annulation de l'interface, à côté des `EngineCommand`. À revoir si elle devient un contenant qu'on garde.

## À trancher

- [x] **Où gérer les objets** (Revue, point 10) : dans l'onglet « Étiquettes », un type « Autres données », avec dessous ses types d'objets ; le filtre et des actions propres à chaque type (décidé le 20/12/2026).

- [ ] *Reporté (A9)* : perméabilité par défaut, univers global.
- [ ] **Sous-espace** (A17) : écarté tant qu'aucun cas réel ne le demande ; proposition à valider.
- [ ] **Mode de partage entre univers** (A12, pour plus tard) : la frontière et ses calques d'entrée et de sortie sont posés ; reste le comment : copie ou référence, ponctuel ou suivi, contribution en retour, retrait d'un objet partagé, correspondances d'identité de part et d'autre, mot de l'interface.
- [ ] **Sélection** : un vrai contenant (nommable, qu'on peut garder comme album) ou un état de l'interface ? Proposition : un contenant éphémère, un par espace.
- [ ] **Attributs propres à un espace** (certitude d'identification en « Généalogie », commentaires en « Famille ») : piste retenue, des traits greffés par la coupe « dans cet espace », dont les valeurs vivent dans l'espace qui les greffe. Stockage à préciser (attributs de l'objet rangés par espace, ou lien de participation porteur d'attributs).
- [ ] **Statut de l'appareil** (A11). L'univers est celui de la personne ; l'espace oriente une activité ; l'appareil se tient entre les deux, peu transparent. Trois lectures possibles, non exclusives :
  - *infrastructure* : une réplique de l'univers et un cache, invisible pour l'utilisateur (modèle iCloud, avec un maître dans le nuage) ;
  - *ancrage physique* : là où les volumes sont branchés, donc où se trouvent réellement les originaux ; sans maître dans le nuage, l'utilisateur doit le voir (« ce disque est branché sur le PC du salon ») ;
  - *contexte d'activité* : le téléphone pour prendre et montrer, le PC pour trier et retoucher ; il croise alors l'espace.

  Sans maître dans le nuage, chaque appareil est un pair qui détient une réplique, et l'univers n'existe que comme la convergence de ces répliques : la réplication porte sur les opérations du journal, les conflits deviennent des divergences. D'ici là, aucune couture n'engage la réponse : le chemin d'un fichier se rattache à un volume (pas à un appareil), et où ce volume est monté reste une donnée locale, hors des objets.
- [x] **Points d'accès (endpoints)** (décidé le 28/12/2026, en conversation). Ce par quoi un appareil atteint un volume, avec sa configuration propre (en partie propre à l'appareil). Aujourd'hui, un seul : le système de fichiers (`local_mount`, `core/volumes`), qui couvre tout ce que le système monte comme un dossier (disque, carte, partage NFS ou SMB monté, sshfs, rclone).
  - **Une hiérarchie d'objets**, pas des drapeaux : une base `Access` (identité du volume, présence, lister avec taille et date, lire en entier ou en partie, capacités) et ses dérivées : `FolderAccess` (le système de fichiers, ce qui existe), `WebDavAccess` (tout serveur WebDAV) et sa dérivée `NextcloudAccess`, `PhoneAccess` (MTP sous Linux, WPD sous Windows), plus tard une dérivée par interface propre (Immich…). Le comportement hors ligne (ce qu'on montre d'un support absent, « Branchez … pour voir mieux ») est celui de la base, au-dessus des montages.
  - **Chaque point d'accès dit ce qu'il sait faire**, l'indexation s'y adapte (méthodes redéfinies, la base donnant le comportement lent mais sûr) : ses miniatures (celles du serveur, sinon faites depuis le fichier), ses métadonnées (celles du serveur, sinon l'en-tête lu), ses changements (seulement ce qui a changé, sinon tout relire), sa vitesse (lent : en arrière-plan, avec une estimation). La relecture à chaque ouverture voulue d'un dossier est le comportement de `WebDavAccess` ; `NextcloudAccess` le rend natif : l'ETag de chaque dossier (on ne descend que dans ce qui a changé), l'identifiant de fichier stable (`oc:fileid`, survit au renommage), les miniatures et les métadonnées du serveur, la connexion par le navigateur (Login Flow : un mot de passe d'application, rien à recopier). WebDAV seul n'est pas fait pour une photothèque (aucune miniature : 10 000 photos, ~40 Go à lire une fois ; aucun journal des changements) : c'est le plancher commun. Une interface propre l'emporte quand elle existe (Immich) ; sur le réseau local, le partage monté (SMB) est plus rapide. Google Drive, OneDrive, Dropbox par rclone (monté, ou servi en WebDAV) : pour l'utilisateur avancé.
  - **Deux usages d'un même support** (téléphone branché, Nextcloud, disque externe), au choix de la personne : *connecté* (indexé sur place, démontable : comme le disque externe aujourd'hui) ou *import sélectif* (les photos cochées copiées sur le PC, la copie vérifiée, jamais par-dessus, ce qui est déjà importé reconnu). Importer donne à l'élément un **second fichier** (la photo logique à plusieurs fichiers du lot 1), pas un nouvel élément : le travail fait sur la photo vue sur le téléphone est gardé, le téléphone peut être vidé. Pendant la phase actuelle, l'import n'écrit que dans le dossier `--xmp` ou dans « Sorties ».
  - **Ce qu'on sait d'un support est dans l'univers** (fait le 28/12/2026) : ce que dit chaque fichier (taille, date de modification, date de prise de vue, dimensions, appareil, « version de ») est gardé sur son `File` (trait `Read`), et un dossier s'ouvre depuis l'univers (`Library._load`), plus depuis l'index : un disque absent, le cache vidé, montre ses photos, cherchables, dans leurs albums et leurs épisodes (avant, elles disparaissaient jusqu'au retour du disque). Seul le geste « Oublier ce support… » (à faire, confirmé, qui dit ce qui sera oublié) les oublie ; « Retirer de la liste » ne fait que le retirer de la liste. Le cache (miniatures, analyses, aperçus) reste jetable : gardé tant qu'on ne le vide pas, refait au retour du support ; vidé, un support absent montre une icône et « Branchez … ». Mesuré : 50 000 fichiers relus de l'univers en 0,39 s ; sur ~/Images (2 834), seconde ouverture 152 ms (153 depuis l'index), ce qui est lu écrit en 587 ms pour 2 722 photos, par lots de 100 (~22 ms chacun) ; univers de 50 000 photos : 32 → 56 Mo. L'index du POC est repris une fois par dossier (`_take_up_index`), puis n'est plus lu ni écrit.
  - **La place sur le PC** : les miniatures, ~11 Ko chacune (mesuré : 110 Mo pour 10 000 photos), toujours gardées ; les aperçus pour la vue en grand (~300 à 500 Ko) seront un choix par support (« Rien », « Mes favorites et mes albums », « Tout », avec ce que cela coûte) ; ce qu'on lit pour voir en grand, un cache borné ; la place prise dite dans le « … » du support.
  - **Fait le 28/12/2026** : `core/access.py`, la base `Access` et `FolderAccess` (une par dossier ouvert, `Library.accesses`, le comportement inchangé) ; chaque appareil sous GVFS (`/run/user/…/gvfs`, un seul montage pour tous) en son propre volume : un téléphone MTP par son nom (fabricant, modèle, numéro de série), un partage SMB par son adresse (le même volume que monté par le système), un appareil photo PTP par le numéro de série que le système donne pour son port USB ; un disque absent demandé par son nom ; les tests de montage qui manquaient (débranché pendant la lecture, un disque dans un dossier absent le cache vidé, un téléphone par GVFS).
  - **Collections exportables avec des supports absents** (demandé le 28/12/2026) : une sortie (PDF, impression, page Web) n'est plus refusée parce qu'un disque est débranché ; elle met de côté les photos d'un support absent et demande d'abord : brancher le support pour tout sortir (cherché, relu, puis redemandé), ou sortir sans elles. Plus tard : sortir en petit depuis les miniatures gardées (une page Web, un aperçu), au choix de la personne.
  - **Un iPhone** (essayé le 28/12/2026) : GVFS n'en monte d'abord que les documents des applications (AFC « port=3 ») ; ses photos sont un autre volume AFC, à monter (`gio mount afc://<UDID>/`, ce que fera `PhoneAccess`). Avec « Photos iCloud » et « Optimiser le stockage », son DCIM est vide par le câble : les originaux sont dans iCloud, qui n'a ni client Linux ni interface ouverte. iCloud est donc une **source à importer** (l'export de privacy.apple.com, ou un téléchargement par l'interface web d'icloud.com à la manière d'`icloudpd`, fragile), au rang de Google Takeout (lot 7), pas un point d'accès connecté ; sous Windows, l'application iCloud en fait un dossier (`FolderAccess`).
  - **Plusieurs univers sur une machine** (décidé le 28/12/2026) : `--universe NOM` ou `PHOTOSPACES_UNIVERSE`, à côté de celui de la personne (`core/universes`) ; premier usage, « tempo », l'univers de la personne pour qui le logiciel est d'abord fait, sur la sauvegarde de ses photos (150 `.picasa.ini` : la reprise de Picasa à essayer sur elle) ; ensuite les échanges entre univers (frontières, calques) et l'objectspace. À trancher plus tard : un univers peut-il vivre sur un support amovible, avec ses photos (séduisant pour un disque qu'on emporte ; mais l'univers est ce qui décrit le support absent) ?
  - À faire : les chemins `\\serveur\partage` de Windows (sans lettre, absents des montages) ; kio-fuse sous KDE (un montage par service, à reconnaître comme GVFS) ; puis `PhoneAccess`, `WebDavAccess` (le plancher commun, si un serveur sans Nextcloud se présente).
  - **`NextcloudAccess` : fait le 31/12/2026** (`core/cloudfiles.py`), lecture seule, par le compte relié. Essayé sur un Nextcloud 35 local et chez Zaclys (même version, un dossier partagé : liste 0,3 s, une photo de 800 Ko 0,4 s ; date, dimensions et appareil dits par le serveur identiques à ceux lus dans les fichiers).
    - **Un miroir** : chaque fichier a sa place dans le cache (`en-ligne/<compte>/<serveur>/…`), c'est son chemin ici. Vide au départ ; `bring` y rapporte le fichier entier, à la date du serveur, et tout le logiciel le lit comme un autre. Borné à 4 Go (`Mirror.tidy`, au lancement), jetable.
    - **Ce que dit le serveur suffit pour montrer, chercher, ranger** : date de prise de vue, dimensions, appareil (`Access.header`), miniature (`Access.picture`). Une date de prise de vue n'est prise que de l'EXIF : `original_date_time` donne la date du fichier quand il n'y en a pas.
    - **Seuls les dossiers changés sont relus** (ETag de chaque dossier) ; un fichier déplacé garde son travail.
    - **Un serveur qui ne répond pas ne fait rien disparaître** : la lecture est tout ou rien et se dit ratée elle-même (`Access.lost`), sans dépendre d'un délai ; il est laissé tranquille une minute ; un accès refusé n'est plus redemandé avant d'être relié (ou « Essayer »).
    - **Ce que la personne y a déjà dit** (fait le 31/12/2026, `core/marks.py`) : `Access.marks()` donne des `Marks` (favoris, commentaires, albums, étiquettes) par fichier ; `News` en garde ce que l'univers ne dit pas encore, jamais à la place de ce qui est dit ici. Proposé une fois, à la première ouverture du dossier, puis par son « … ». Favoris (trois étoiles), commentaires (le nom de qui l'a écrit, si ce n'est pas elle) et albums ensemble, un seul pas d'annulation (`Engine.as_one` : plusieurs gestes en une opération). Une étiquette n'est qu'un mot : la personne dit ce que c'est (`Becomes` : album, événement, personne, lieu, objet), le plus probable d'abord. Un favori ou une étiquette ne change pas l'ETag : chaque dossier est redemandé, d'où la lecture à la demande seulement. Picasa et Takeout donneront aussi des `Marks`.
    - **Le lieu tiré du GPS** (« Cancale », `Access.places_told`) est une proposition (`nextcloud:1`), jamais un fait. Le lieu que la personne a dit pour la même sortie, là où le serveur nomme la même ville, l'emporte (« Chez Mamie »).
    - À faire : reconnaître visages et objets sans tout rapporter (sur l'aperçu de 2 048 px du serveur) ; voir en grand par cet aperçu d'abord ; lire l'en-tête par un morceau du fichier chez un serveur ancien ; relire de temps en temps ; ouvrir le lien donné par quelqu'un (essayé : tout marche sauf les miniatures d'un lien à mot de passe).
- [x] **Destination des sauvegardes** (fait le 31/12/2026, `core/safekeeping.SecondDisk`, `quick/safekeeping`) : une sauvegarde par jour dans le dossier de données, faite à côté (0,6 s pour 41 Mo, sans figer la fenêtre), puis recopiée sur un second disque choisi par la personne, dès qu'il est là. Des générations datées et vérifiées, jamais une synchronisation : une erreur ne remplace pas la bonne copie. Le disque est reconnu comme tout volume ; dans le dossier choisi, « PhotoSpaces/<univers> », rien d'autre n'est touché. Un partage qui se tait ne retient pas la fermeture. « Reprendre une copie… » la prépare (`stage`), le lancement suivant la met en place (`take_staged`), ce qu'elle remplace est gardé. Reste : un export lisible des sujets et des albums.
- [ ] **Évolution des schémas** : un numéro de version par trait et une migration à la lecture ?
- [ ] **La hiérarchie de classement, dans le modèle objet global** (demandé le 20/12/2026) : revue écrite, « La hiérarchie de classement : revue » plus haut ; à valider, puis le moteur (déplacer un nœud, `also_in`) et le cœur (`TagKind`, `Tags`).

## Pistes notées le 19/12/2026 (comparaison avec Picasa)

- **Regroupements** : pas d'en-têtes d'événement à remplir à la main ; un regroupement est un filtre sur étiquette (lieu, personnes, événement… sont des étiquettes). Le jour reste le regroupement par défaut de la grille. Développé par A14 : un regroupement est un attribut à un niveau de sa gestion, chaque groupe une condition.
- **Zone « Affichage »** (à la place de A−/A+ seuls) : taille du texte, taille des vignettes, et choix de l'affichage (grille, bande, liste… : registre `DISPLAYS`, A13). A−/A+ ne fait aujourd'hui grossir que le texte, la mise en page ne suit pas.
- **Notes** (décidé le 19/12/2026) : de 0 à 3 étoiles ; chaque clic sur l'étoile d'une vignette en ajoute une, après 3 on revient à 0 ; un filtre par note. Le trait `Rateable.rating` le porte déjà (la ★ actuelle est `rating` = 5, à reprendre).
- **L'agent ménagère** : la gestion des dossiers (surveillance, nouveaux fichiers, vérifications) sera une fonction d'arrière-plan à bas bruit, qui en réunira bien d'autres ; on ne la voit pas. Pour plus tard.
- **Ouvrir** un élément : à réfléchir (que veut dire le double-clic selon le type d'élément, quel visualiseur).
- **Diaporama, album mis en page, livre photo** (développé par A15) : des visualiseurs d'une collection ou des photos cochées (c'est presque pareil), à caractéristiques propres : classique, avec descriptions, plusieurs images par page avec textes (façon Photobox, CEWE), exportables (Web, imprimante, imprimeur). Un vrai petit module à part ; même famille que l'affichage (A13), et qu'une généalogie sur l'étiquette « personne ».
- **Visualiseurs** (piste du 19/12/2026, développée par A15) : un visualiseur générique et des dérivés par approche, sur plusieurs niveaux si des fonctions sont communes ; les visualiseurs offerts dépendent des traits (aspects) que portent les objets, comme les actions et les filtres. Celui par défaut est la vue en grand à une photo ; les boutons 1, 2, 4 de la vue en grand sont l'amorce du choix entre visualiseurs. Le tri rapide est la planche contact, proche de la grille de l'écran principal.
- **Partager** : choisir un calque de sortie associé à une collection (A12).

## À remonter vers openspaces

Ce que la photothèque oblige à résoudre, et qui vaut pour openspaces :

1. **Un objet partagé entre plusieurs espaces** : identité dans l'univers, participation par lien.
2. **Des espaces typés** (Photothèque) qui apportent leurs types, contenants et vues par défaut.
3. **La perméabilité** comme objet de frontière, filtrant par type et par attribut : rejoint l'orientation sécurité d'openspaces (filtrage par objet ou par attribut au partage). Un espace a plusieurs frontières (A17), internes entre espaces d'un même univers, externes entre univers, celles-ci portées par des calques de sortie (filtre d'export) et d'entrée ; les liens filtrés comme les objets (A12). Mode de partage entre univers à définir.
4. **Les variantes** : un objet dérivé par recette, choisi par espace.
5. **La couche physique** (volume, fichier, empreinte) sous l'univers, jamais exposée à un espace partagé.
6. **Trait et aspect réunis** : un aspect est un trait greffé par une coupe ; l'Aspect d'openspaces en est le cas « une seule réaction ».
7. **Version sans copie complète** : état courant + journal des différences, mesuré sur 300 000 événements ; deux identités (UUID global, clé locale).
8. **L'univers est celui de la personne**, pas du poste (le poste était le support de départ) ; l'appareil est une notion à définir, surtout sans maître dans le nuage.
9. **Les faits sont à l'univers, l'activité à l'espace** (A12) : un espace tient ou voit, il ne possède pas ; ce qui lui est propre est un objet à lui ; le contexte d'un changement est dans l'opération.
10. **Un seul langage de critères** (A14) : une expression sur des attributs déclarés par les traits, gérés par type de données, sert la recherche, les règles (le dossier dynamique), le regroupement d'un affichage (l'exploration par attribut) et les frontières (perméabilité, calques de sortie, avec une projection des attributs). Le filtre de sécurité d'un partage se montre alors comme une recherche.
