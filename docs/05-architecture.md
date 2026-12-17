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

## Glossaire

Les identifiants de code reprennent ceux d'openspaces quand le concept existe.

| Concept | Code | openspaces | Remarque |
| --- | --- | --- | --- |
| Univers | `Universe` | univers local | la personne sur son poste : ses espaces, types, identités, préférences |
| Espace | `Space` | `Space` | une activité, partageable selon des modalités ; typé (ici : Photothèque) |
| Perméabilité | `Permeability` | — (à proposer) | ce qui passe d'un espace à un autre, et dans quel sens |
| Contenant | `Container` | `Dossier` | contient des objets, sert de cible, porte ses verbes |
| Objet | `Object` | `Object` | identité UUID stable, jamais réutilisée |
| Type | `ObjectType` | `ObjectType` | attributs, parent unique, traits |
| Trait | `Trait` | traits | comportement sans état : attributs, verbes, filtres, vues |
| Version | `Version` | `Version` | état complet des attributs d'un objet, attribué |
| Variante | `derived object` | objet dérivé | autre objet, dérivé d'un original par une recette |
| Lien | `Link` | `Link` | relation typée entre objets |
| Opération | `Operation` | `Operation` | verbe, humain ou assistant |
| Événement | `Event` | `Event` | journal des modifications ; base de l'annulation |
| Divergence | `Divergence` | `Divergence` | écart signalé, jamais corrigé en silence |
| Fichier | `File` | `Blob` (proche) | fichier physique : volume, chemin, empreinte, type MIME |
| Volume | `Volume` | — | disque, carte, partage réseau ; souvent débranché |

## Les couches

```
Univers (la personne, le poste)
├── identités partagées par tous ses espaces : personnes, lieux
├── couche physique : volumes, fichiers, empreintes (jamais visible d'un espace partagé)
├── règles de perméabilité entre espaces
└── Espaces (activités), typés
     ├── « Mes photos »  : Photothèque, privée
     ├── « Famille »     : Photothèque, partagée avec les enfants
     └── « Généalogie »  : Photothèque, partagée avec le cercle
          └── Contenants : dossiers, albums, recherches enregistrées, sélection, corbeille
               └── Objets typés : Photo, Video, Document, Person, Place, Event, Tag…
```

**Une photo n'appartient pas à un espace, elle y participe.** Son identité vit dans l'univers ; un espace la référence par un lien. La même photo sert à « Famille » et à « Généalogie ». C'est le cas qu'openspaces n'a pas encore résolu (ses objets sont rattachés à un seul espace).

**Complexité exposée minimale.** Avec un seul espace, la couche est invisible : la colonne de gauche ressemble à celle du POC. Les espaces apparaissent en tête de colonne à partir du deuxième.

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

## Traits

Un trait est une unité de comportement sans état propre, composée dans un type ou attachée à un nœud de l'arbre des sujets (tags porteurs de rôles, [02](02-lot0-ergonomie.md)). Il déclare quatre choses :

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

Conflit de noms entre deux traits : le verbe s'affiche avec sa provenance, et l'utilisateur choisit (résolution explicite, comme les traits de Pharo).

## Variantes et versions

| | Version | Variante |
| --- | --- | --- |
| Ce que c'est | un état des attributs du même objet | un autre objet, dérivé de l'original |
| Exemple | ajout d'un tag, correction de la date | restaurée, recadrée pour un tirage, colorisée |
| Identité | celle de l'objet | la sienne, liée par `derived_from` |
| Contenu | attributs | une recette (paramètres) appliquée à l'original ; un fichier seulement à l'export |

Un espace peut montrer une variante plutôt que l'original : « Généalogie » garde l'original intact, « Famille » montre la version restaurée. L'original n'est jamais modifié. Les retouches du POC (rangées par chemin dans `edits.json`) deviennent des variantes.

## Liens

| Nature | Source → cible | Sens |
| --- | --- | --- |
| `represents` | File → Element | le fichier est une représentation de l'élément |
| `companion` | File → Element | fichier compagnon (RAW, verso, son) |
| `derived_from` | variante → original | avec la recette |
| `contains` | Album → Element | ordonné |
| `participates` | Space → Object | l'objet est dans l'espace |
| `depicts` | Element → Person / Place / Event | qui, où, quoi |
| `tagged` | Element → Tag | |
| `child_of` | Subject → Subject | l'arbre des sujets, parent unique |

## Perméabilité

La perméabilité généralise la « règle de portée » de [01](01-expression-de-besoin.md) (au partage, les noms des visages voyagent ; les tags privés et le GPS peuvent être retirés). C'est un objet attaché à la frontière entre deux espaces, qui déclare :

- les types qui passent (Photo oui, Document non) ;
- les attributs et traits qui passent (Person oui, GPS non, ★ jamais) ;
- le sens : lecture seule, ou contribution en retour.

Les identités de l'univers (Mamie, la maison) traversent les espaces : référencées, jamais copiées. La couche physique (chemins, volumes) ne passe jamais vers un espace partagé.

## Le moteur

Repris d'openspaces, adapté au poste :

1. **Un seul chemin d'écriture** : les services du moteur. L'interface, le serveur MCP et les plugins appellent les mêmes services.
2. **Chaque modification produit une version et un événement**, attribués (humain ou assistant, avec l'opération d'origine).
3. **L'annulation se déduit du journal** : la pile d'annulation de l'interface rejoue les événements à l'envers, au lieu d'une commande écrite pour chaque fonction.
4. **Écriture optimiste** : chaque mise à jour porte la version lue ; en cas de conflit, refus.
5. **Les attributs sont validés par le type** à chaque écriture.
6. **Rien n'est écrit dans les fichiers de l'utilisateur**, sauf le déplacement vers la corbeille et, plus tard, la projection XMP avec test aller-retour.

Ce qui n'est pas le travail de l'utilisateur reste un **cache jetable** à part : miniatures, index des fichiers, aperçus, vecteurs. On peut l'effacer sans rien perdre.

## Stockage (SQLite)

Deux bases distinctes :

| Base | Où | Contenu | Perte |
| --- | --- | --- | --- |
| Univers | dossier de données | espaces, objets, versions, liens, événements, types, traits, recettes, perméabilité | inacceptable : sauvegarde, `.bak`, XMP en projection |
| Cache | dossier de cache | fichiers vus sur les volumes, empreintes, dates EXIF lues, miniatures | sans conséquence : reconstruit par un scan |

Schéma de la base de l'univers, calqué sur le modèle d'openspaces (lot 1) : `space`, `object_type`, `trait`, `object`, `version` (attributs JSON, empreinte, auteur, nature), `link`, `event`, `permeability`. Le ★ du POC, rangé aujourd'hui dans le cache, y passe : c'est le travail de l'utilisateur.

## Ce qui change dans le POC

| POC | Cible |
| --- | --- |
| `Element` identifié par son chemin | `Photo` (UUID) + `File` (empreinte) |
| `Kind` photo / vidéo / autre | hiérarchie de types |
| `AllSource`, `FolderSource`… et cas particuliers de la colonne | `Container` et ses sous-types |
| `ACTIONS`, `FACETS`, `OPERATIONS` | verbes, filtres et opérations déclarés par les traits |
| ★ dans l'index, collections et retouches en JSON | base de l'univers, un seul chemin d'écriture |
| commandes Qt d'annulation par fonction | annulation tirée du journal |
| `Recipe` par chemin | variante `derived_from` avec sa recette |

Ce qui se garde : la séparation `core/` sans Qt, la lecture en deux temps (index puis disque), les miniatures en arrière-plan, la corbeille interne, les tests de non-écriture.

## À trancher

- [ ] **Vérité : moteur ou XMP.** Proposition : le moteur est la vérité vivante, le XMP en est une projection écrite par le moteur et un format de passage entre espaces et vers l'extérieur ; une modification externe du XMP devient une `Divergence` à arbitrer, pas une fusion silencieuse (openspaces interdit la synchronisation bidirectionnelle). Contredit le principe 1 de [01](01-expression-de-besoin.md) : à décider.
- [ ] **Import** : une photo arrive dans l'univers et l'espace courant la référence aussitôt, ou l'import se fait toujours dans un espace choisi ?
- [ ] **Perméabilité par défaut** : proposition, ouverte entre les espaces privés de la personne, fermée vers un espace partagé.
- [ ] **Espaces imbriqués** (« Généalogie » > « Branche Pennec ») ou à plat, la structure interne relevant des contenants ?
- [ ] **Univers global** (compte « Famille » commun) : dans cette spec, ou seulement l'univers local en préservant la possibilité ?
- [ ] **Sélection** : un vrai contenant (nommable, qu'on peut garder comme album) ou un état de l'interface ? Proposition : un contenant éphémère, un par espace.
- [ ] **Attributs propres à un espace** (certitude d'identification en « Généalogie », commentaires en « Famille ») : partition des attributs par portée (univers ou espace) dans la version, ou objet de lecture par couple (espace, objet), proche du typage par calque d'openspaces ?
- [ ] **Versions** : copie complète des attributs (comme openspaces) ; à vérifier sur 50 000 photos annotées par lot.

## À remonter vers openspaces

Ce que la photothèque oblige à résoudre, et qui vaut pour openspaces :

1. **Un objet partagé entre plusieurs espaces** : identité dans l'univers, participation par lien.
2. **Des espaces typés** (Photothèque) qui apportent leurs types, contenants et vues par défaut.
3. **La perméabilité** comme objet de frontière, filtrant par type et par attribut : rejoint l'orientation sécurité d'openspaces (filtrage par objet ou par attribut au partage).
4. **Les variantes** : un objet dérivé par recette, choisi par espace.
5. **La couche physique** (volume, fichier, empreinte) sous l'univers, jamais exposée à un espace partagé.
