# Glossaire

Seule référence du vocabulaire de PhotoSpaces : les autres documents et le code s'y conforment. Révisé le 28/12/2026.

- **Code** : l'identifiant dans le code (anglais) ; « — » si le concept n'est pas encore construit.
- **openspaces** : le terme correspondant dans `~/src/openspaces` (docs/spec.md, CLAUDE.md) ; « à proposer » s'il n'y existe pas ; les écarts sont listés en fin de document.
- **Interface** : le mot que voit l'utilisateur, s'il en voit un (vocabulaire sans jargon, voir [02](02-lot0-ergonomie.md)).
- ⚠ : terme à trancher.

## Univers et frontières

En quatre questions (A17) : l'**univers** dit à qui, l'**espace** pour faire quoi, la **collection** lesquels, la **frontière** ce qui passe et vers qui.

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Univers | `Universe` | univers local ⚠ | — | tout ce qui est à la personne : ses espaces, ses objets, leurs liens, son journal ; le même depuis tous ses appareils (A11). Contient l'information sans filtre ; on ne le voit jamais qu'à travers un espace |
| Univers partagé | — | univers global | — | tous les objets d'un groupe (famille, association) pour l'activité qu'il partage ; on n'y verse rien directement, seulement par une frontière |
| Espace | `Space` | espace | « Photothèque » | une activité de la personne, typée (première : `PhotoLibrary`) ; tient des objets, en voit d'autres par ses frontières ; n'est pas une frontière : il en a aucune, une ou plusieurs (A17) ; apporte ses contenants, ses vues, ses actions |
| Perméabilité | — | à proposer | — | ce qu'une frontière laisse passer (types, attributs, liens) et dans quel sens ; souple à une frontière interne, stricte à une frontière externe |
| Calque | — | calque (`Layer`) | — | lecture d'un espace par une personne ou un rôle : ce qu'elle en voit (types, attributs, liens, vues). Plusieurs calques par espace |
| Frontière | — | à proposer | (« Partager avec… ») ⚠ | un passage contrôlé d'un espace, fermé tant qu'on ne l'a pas ouvert : quels objets (une collection), ce qu'on en montre (un calque), vers qui (une destination), dans quel sens. *Interne* entre deux espaces d'un même univers ; *externe* entre deux univers, seule voie de l'un à l'autre et point de sécurité, avec un calque de sortie d'un côté et un calque d'entrée de l'autre. Porte aussi le mode (copie ou référence, ponctuel ou suivi, retrait, correspondances d'identité). À ne pas confondre avec l'objet-frontière d'openspaces, un objet lu par plusieurs calques |
| Calque de sortie | — | à proposer | — | la lecture d'un de mes espaces que je donne à un univers partagé : seul ce qu'il montre sort, vérifié à l'export (filtre d'export, pas seulement d'affichage), liens compris |
| Calque d'entrée | — | à proposer | — | ma lecture de ce qui vient d'un univers partagé : ce que j'en accepte (directement ou en proposition à valider) et comment je le vois chez moi |
| Appareil ⚠ | — | (le poste) | — | ordinateur ou téléphone par lequel la personne voit son univers ; statut à creuser (fenêtre, réplique, support de stockage) |
| Tenir | `holds` (lien) | — | — | composition : l'univers tient ses espaces, un espace tient ses objets et ses contenants |
| Fait | — | — | — | objet ou lien de l'univers (« Nina est sur P ») ; n'appartient à aucun espace (A12) |

## Objets et types

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Objet | `Obj` (table `object`) | objet | — | entité à identité stable, typée, porteuse d'attributs |
| Identité | `id` (UUID), `n` (clé locale) | identité (UUID) | — | deux identités : l'UUID global, seul exposé par l'API ; la clé entière locale `n`, jamais réutilisée, pour les références internes |
| Type | `ObjectType` | type | — | attributs par ses traits, parent unique (héritage de type), traits |
| Trait | `Trait` | trait | — | unité transverse de comportement : des champs (dont les valeurs vivent dans l'objet), des verbes ; projeté dans le cache s'il est indexé |
| Verbe d'un trait | `Verb` (`@verb`, `engine/model`) | — | (« Localiser ») | méthode d'un trait qui agit sur un ensemble d'objets, en une opération annulable |
| Relation | `Relatable`, `Related` | — | — | deux traits : ce qui peut être relié à un sujet (par le type), ce qui l'est (greffé par le lien) |
| Objet racine | `Object` (`ROOT`) | objet | — | au-dessus de tous les types ; ce dont tout descend, quel que soit le thème |
| Aspect | — (rôle greffé) | aspect | — | trait greffé par une coupe sur des objets qui ne le déclarent pas ; toujours visible depuis l'objet (provenance) |
| Coupe | — | coupe (`pointcut`) | — | ce qui désigne les objets où un aspect se greffe ; le type est la coupe implicite d'un trait |
| Rôle | `Role` | — à proposer | « Personne », « Lieu » | aspect porté par un nœud de l'arbre des sujets : ses descendants reçoivent un trait (Person), les éléments liés en reçoivent un autre (Depicts) |
| Provenance | `Provenance` | provenance | — | d'où vient un trait sur un objet : son type, ou quel nœud et quel rôle |
| Élément | `Element` | — | « photo », « vidéo », « fichier » | ce que l'utilisateur voit et annote : `Photo`, `Video` (sous `Media`), `Document` ; représenté par un ou plusieurs fichiers |
| Proposition ⚠ | — | — | « peut-être Lucie », « peut-être bateau » | lien photo → sujet que la reconnaissance propose : un calcul, recalculable, dans le cache jetable ; devient un fait quand la personne le confirme (A16, à valider) |
| Reconnaisseur ⚠ | — | — | — | calcul du registre de la reconnaissance (visages, plus tard objets) : lit la photo et propose des liens vers les sujets d'un nœud ; jamais dans l'univers (A16) |
| Sujet | `Subject` | — | « étiquette » | nœud de l'arbre des sujets (qui, quoi, où) ; ses attributs sont délégués aux descendants |
| Étiquette | `Tag` | (classement) | « étiquette » | sujet qu'on pose sur des éléments |
| Parent | `parent` | prototype (Self) | — | délégation par prototype, dans l'arbre des sujets seulement ; jamais une composition (voir Tenir) ni une filiation |
| Variante | — | objet dérivé | « version retouchée » ⚠ | autre élément dérivé d'un original par une recette |
| Recette | `Recipe` | — | « retouche » | suite d'opérations de retouche appliquée à l'affichage ; l'original n'est jamais modifié |

## Contenants

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Contenant | `Container` | Dossier | — | ce qui regroupe des éléments, sert de cible, porte ses verbes |
| Album | `Album` | Dossier | « album » | contenant dont on pose les éléments, dans l'ordre (liens `contains`) |
| Règle | `SavedSearch` | Dossier dynamique | « règle » | contenant dont les éléments sont calculés par des critères (trait `Searching`) |
| Collection | `Collection` (lecture) | — | « Collections » | album ou règle, même traitement ; peut dire quels objets passent une frontière, sans en être une (A17) |
| Dossier | `FolderSource` | — ⚠ | « dossier » | dossier du disque, tel qu'il est ; à ne pas confondre avec le Dossier d'openspaces, qui est notre contenant |
| Sélection | `Selection` | — | « photos cochées » | éléments cochés, persistante d'une vue à l'autre ; état de séance (contenant éphémère : à trancher) |
| Corbeille | `Trash` | — | « Corbeille » | dossier caché par dossier ouvert, restaurable ; seul « Vider la corbeille » détruit |
| Vue | `View` | vue | — | une source et un filtre : ce que montre la grille |

## Chercher et regrouper (A14, à valider)

| Terme | Code | openspaces | Interface | Définition |
|---|---|---|---|---|
| Attribut | — (`Field` d'un trait) | attribut | le nom du filtre (« Date », « Note ») | champ déclaré par un trait ; un élément additionne ceux de ses traits et de son fichier |
| Type de données ⚠ | — | à proposer | — | la gestion d'un attribut : opérateurs, saisie, libellés, valeurs et comptes, niveaux, regroupement, tri (Date, Chemin, Échelle, Énumération, Texte, Lien) |
| Condition | `Condition` (`NameCriterion`… à renommer) | à proposer | une étiquette de la barre | un attribut, un opérateur, une valeur (« Note : au moins ★★ ») |
| Expression ⚠ | `Expression` (`All`, `Any`, `Not`) ; `Query` : la forme canonique de la barre | `query` (`filter`/`exclude`) | la recherche | arbre de conditions : ET, OU, Sauf, parenthèses ; la barre d'étiquettes en est la forme canonique |
| Origine | `Origin` (`Projection`, `Fact`, `Computed`) | à proposer | — | d'où vient la valeur d'un attribut : lue sur l'élément, fait de l'univers, ou calculée depuis le fichier (en arrière-plan, gardée dans le cache jetable) ; à ne pas confondre avec la provenance d'un trait |
| Niveau | — | à proposer | « Année », « Mois », « Jour » | degré d'un attribut hiérarchique (date, chemin, sujet) |
| Regroupement | `Grouping`, `Group` (`by_day`, `grouping`) | exploration par attribut | « Regrouper par » | partage d'une vue par les valeurs d'un attribut à un niveau ; chaque groupe est une condition |

## Montrer (A15, à valider)

| Terme | Code | openspaces | Interface | Définition |
|---|---|---|---|---|
| Visualiseur | — | — | « Voir en grand », « Diaporama » | une manière de parcourir une suite page par page : une suite, un gabarit, une présentation |
| Suite | à venir (`presentation/viewers.py`) | — | — | ce qu'on parcourt : une vue ou les photos cochées, dans leur ordre, découpées par leur regroupement ; une position courante |
| Gabarit ⚠ | `ViewTemplate`, à venir `Template` | gabarit de vue | « 1 · 2 · 4 », plus tard à nommer | une page à cadres ; méta-objet, partageable ; les gabarits de base sont dans le code |
| Cadre | à venir | — | — | une place d'un gabarit : un aperçu (rôle, proportions, entier ou rogné), un texte (un attribut ou saisi), le titre d'un groupe |
| Livre | `presentation/viewers.Book` (une `Composition`) | — | « Livre » | l'album mis en pages, feuilleté deux pages à la fois, avec les légendes et un titre par chapitre ; une des vues d'un album |
| Diaporama gardé | trait `Presented` d'un album ou d'une règle | — | « Garder en album… », « Diaporama » | un diaporama qu'on garde est un album : ses photos, leur durée, leurs chapitres (décidé le 19/12/2026) |
| Présentation | à venir `Presentation` | rendu | — | le générique : une suite et un gabarit, leurs pages, la position ; dérivés Parcours (vue en grand), Défilement (diaporama), Composition (impression, livre, PDF, Web) ; un diaporama ou un livre gardé est un objet de l'univers |

## Le physique

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Fichier | `File` | Blob (proche) | — | représente un élément (`represents`), sur un volume (`stored_on`) à un chemin relatif ; garde ce qu'il dit (trait `Read` : taille, dates, dimensions, appareil), pour qu'un support absent montre ses photos |
| Volume | `Volume` | — à proposer | — | disque, carte, partage : un système de fichiers, reconnu par son identité (UUID, adresse du partage), jamais par son point de montage ; souvent débranché, ses photos restent connues |
| Oublier un support | — | — | « Oublier ce support… » | seul geste qui oublie ce qu'on sait d'un volume ; « Retirer de la liste » ne fait que le retirer de la colonne |
| Point d'accès | `Access`, `FolderAccess`, `NextcloudAccess` | à proposer | — | ce par quoi un appareil atteint un volume, avec sa configuration propre (en partie locale à l'appareil ; aujourd'hui la table `local_mount`) : le système de fichiers (`FolderAccess`), WebDAV, Nextcloud, un téléphone ; dit ce qu'il sait faire (miniatures, métadonnées, changements, écriture) ; un support s'y utilise connecté (indexé, démontable) ou par import sélectif |
| Empreinte | `fingerprint` | empreinte (Blob) | — | identité du contenu d'un fichier ; deux fichiers de même empreinte sont la même photo ; plus tard, retrouver un fichier renommé |
| Réplique | `replica` | `File` de plus | copie | un des fichiers de même contenu qui portent une photo, sur le même disque ou sur un autre (sauvegarde) |

## Le moteur

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Moteur | `Engine` | moteur d'objets | — | seul chemin d'écriture de l'univers |
| Opération | `operation` | opération | (texte d'Annuler) | un changement voulu, nommé, attribué ; tout passe par une opération |
| Auteur | `author`, `author_kind` | — | — | qui a fait l'opération : la personne (`human`), un assistant (`agent`), l'application (`system`) |
| Événement | `event` | événement | — | un changement élémentaire d'une opération ; création et lien gardent la clé, suppression l'état complet, modification la différence |
| Journal | tables `operation` + `event` | — | « historique » | la suite des opérations et de leurs événements ; ne fait que grandir |
| Annuler | `Engine.undo` | — | « Annuler » | rejouer une opération à l'envers, en nouvelle opération ; Refaire est l'annulation de l'annulation |
| Version | — ⚠ | version (copie complète) | — | chez nous : état courant + journal des différences, sans copie complète (mesuré) |
| Projection | tables `p_*` du cache | — | — | ce qu'on reconstruit depuis l'univers, par la fonction qui l'écrit (tri, recherche) ; jetable |
| Cache | `universe-cache.sqlite`, index, miniatures | — | — | tout ce qui se relit ou se recalcule : jamais le travail de l'utilisateur |
| Divergence | — | divergence | — | écart signalé (base et XMP, deux appareils), jamais corrigé en silence |
| Sauvegarde | `backup` | — | — | copie vérifiée de l'univers, plusieurs générations |
| Reprise | `_take_up_poc_*` | — | — | une seule fois, les données du POC (★, collections) deviennent des opérations système ; la source n'est ni réécrite ni effacée |

## Écarts avec openspaces, à remonter ou à trancher

1. **Univers** : openspaces dit « univers local = le poste ». Chez nous, l'univers est celui de la personne (A11) ; le poste devient l'appareil. À remonter.
2. **Calque et objet-frontière** : repris tels quels. Un calque est une lecture d'un espace par une personne ou un rôle, plusieurs par espace ; nos espaces (Photothèque, Généalogie) restent des activités, pas des calques. Nina, vue par deux espaces ou deux calques, est un objet-frontière. Ajout à remonter : un calque peut servir de **filtre d'export** (calque de sortie d'une frontière), et pas seulement de lecture ; il faut alors garantir que ce qu'il ne montre n'est jamais envoyé.
3. **Espace et partage** : openspaces fait de l'espace la seule frontière de droits et de partage, chaque objet relevant d'un seul espace (limite qu'il note lui-même). Chez nous, les faits sont à l'univers (A12) et le partage entre univers passe par une frontière, portée par des calques d'entrée et de sortie. Résout la limite d'openspaces ; à remonter.
4. **Dossier** : le Dossier d'openspaces est notre contenant (album, règle) ; notre « dossier » est celui du disque. Garder les deux mots, mais ne jamais les traduire l'un par l'autre.
5. **Version** : openspaces garde une copie complète par version ; nous gardons l'état courant et le journal des différences.
6. **Trait** : openspaces ne précise pas où vivent les valeurs ; chez nous, dans l'objet (ou dans le nœud porteur d'un rôle).
7. **Opération** : openspaces distingue humain et IA ; nous ajoutons `system` (l'application elle-même : import, reprise).
8. **Expression** : openspaces reprend la syntaxe `filter`/`exclude` de l'ORM Django pour le dossier dynamique, et a une exploration par attribut à part. Nous en faisons un seul arbre de conditions sur des attributs déclarés par les traits, qui sert aussi au regroupement et aux frontières (perméabilité, calques). À remonter.

## Termes à trancher (⚠)

- **Espace, calque, frontière, objet-frontière** : notions pas encore stables, elles se recouvrent (A17, en cours).
- **Frontière** : le terme est retenu (28/12/2026) ; restent le mot de l'interface (« Partager avec… » ?) et le mode, à définir plus tard.
- **Appareil** : concept ouvert (docs/05, à trancher). **Point d'accès** : décidé le 28/12/2026 (docs/05) ; dossiers et Nextcloud faits.
- **Variante** : mot de l'interface (« version retouchée », « copie retouchée »).
- **Sélection** : état de séance ou contenant éphémère.
- **Version** : garder le mot pour l'état d'un objet à une date, calculé depuis le journal ?
- **Type de données** (ou « gestion ») et **Expression** (ou « requête ») : les mots du langage de critères (A14).

## Actions

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Action | `ActionSpec` | verbe | son nom | un verbe, une cible, un complément ; inscrite au registre, atteinte par la barre, un raccourci ou la saisie (docs/06) |
| Réglage | `Preference` | — | « Réglages » | un choix de la personne sur l'application, dans une catégorie (`Category`) ; se montre par des lignes (`Row`) avec ses boutons et ses options |
| Verbe | `Verb` | — | « Regarder », « Partager », « Ranger », « Qui, où, quoi », « Retoucher », « Corbeille » | un des six mots de la barre, toujours au même endroit ; tient les actions de même intention |
| Rubrique | `Topic` | — | « Où », « Dans un album », « Étoiles » | ce sur quoi porte une ligne du menu d'un verbe ; celle d'un type d'étiquette est la question à laquelle il répond |
| Cible | `Target` | — | « 3 photos cochées », « Cette photo », « Les 23 photos affichées » | ce sur quoi porte une action, choisi avant elle, figé à son lancement, toujours dit. Sortes : `Checked`, `Band`, `One`, `OnScreen`, `Shown`, `Subject`. À ne pas confondre avec la portée (ce qui sort par une frontière) |
| Complément | `argument` | — | — | ce que l'action demande en plus : un album, un nom, une valeur |
