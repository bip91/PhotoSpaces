# Glossaire

Seule référence du vocabulaire de PhotoSpaces : les autres documents et le code s'y conforment. Révisé le 18/12/2026.

- **Code** : l'identifiant dans le code (anglais) ; « — » si le concept n'est pas encore construit.
- **openspaces** : le terme correspondant dans `~/src/openspaces` (docs/spec.md, CLAUDE.md) ; « à proposer » s'il n'y existe pas ; les écarts sont listés en fin de document.
- **Interface** : le mot que voit l'utilisateur, s'il en voit un (vocabulaire sans jargon, voir [02](02-lot0-ergonomie.md)).
- ⚠ : terme à trancher.

## Univers et frontières

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Univers | `Universe` | univers local ⚠ | — | tout ce qui est à la personne : ses espaces, ses objets, leurs liens, son journal ; le même depuis tous ses appareils (A11). Contient l'information sans filtre ; on ne le voit jamais qu'à travers un espace |
| Univers partagé | — | univers global | — | univers d'un groupe (famille, association) ; on n'y verse rien directement, seulement à travers un espace pare-feu |
| Espace | `Space` | espace | « Photothèque » | une activité de la personne, typée (première : `PhotoLibrary`) ; tient des objets, en voit d'autres par perméabilité ; apporte ses contenants, ses vues, ses actions |
| Perméabilité | — | à proposer | — | filtre souple entre deux espaces d'un même univers : ce qui passe (types, attributs, liens) et dans quel sens |
| Espace pare-feu ⚠ | — | à proposer | — | espace défini et filtré de l'univers d'origine, seule voie d'un univers à un autre : il exporte, ou permet d'exporter, des objets vers un univers partagé. Le point de sécurité. Nom provisoire (avant : « prisme ») |
| Appareil ⚠ | — | (le poste) | — | ordinateur ou téléphone par lequel la personne voit son univers ; statut à creuser (fenêtre, réplique, support de stockage) |
| Tenir | `holds` (lien) | — | — | composition : l'univers tient ses espaces, un espace tient ses objets et ses contenants |
| Fait | — | — | — | objet ou lien de l'univers (« Marie est sur P ») ; n'appartient à aucun espace (A12) |

## Objets et types

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Objet | `Obj` (table `object`) | objet | — | entité à identité stable, typée, porteuse d'attributs |
| Identité | `id` (UUID), `n` (clé locale) | identité (UUID) | — | deux identités : l'UUID global, seul exposé par l'API ; la clé entière locale `n`, jamais réutilisée, pour les références internes |
| Type | `ObjectType` | type | — | attributs par ses traits, parent unique (héritage de type), traits |
| Trait | `Trait` | trait | — | unité transverse de comportement : des champs (dont les valeurs vivent dans l'objet), des verbes ; projeté dans le cache s'il est indexé |
| Aspect | — (rôle greffé) | aspect | — | trait greffé par une coupe sur des objets qui ne le déclarent pas ; toujours visible depuis l'objet (provenance) |
| Coupe | — | coupe (`pointcut`) | — | ce qui désigne les objets où un aspect se greffe ; le type est la coupe implicite d'un trait |
| Rôle | `Role` | — à proposer | « Personne », « Lieu » | aspect porté par un nœud de l'arbre des sujets : ses descendants reçoivent un trait (Person), les éléments liés en reçoivent un autre (Depicts) |
| Provenance | `Provenance` | provenance | — | d'où vient un trait sur un objet : son type, ou quel nœud et quel rôle |
| Élément | `Element` | — | « photo », « vidéo », « fichier » | ce que l'utilisateur voit et annote : `Photo`, `Video` (sous `Media`), `Document` ; représenté par un ou plusieurs fichiers |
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
| Collection | `Collection` (lecture) | — | « Collections » | album ou règle, même traitement |
| Dossier | `FolderSource` | — ⚠ | « dossier » | dossier du disque, tel qu'il est ; à ne pas confondre avec le Dossier d'openspaces, qui est notre contenant |
| Sélection | `Selection` | — | « photos cochées » | éléments cochés, persistante d'une vue à l'autre ; état de séance (contenant éphémère : à trancher) |
| Corbeille | `Trash` | — | « Corbeille » | dossier caché par dossier ouvert, restaurable ; seul « Vider la corbeille » détruit |
| Vue | `View` | vue | — | une source et un filtre : ce que montre la grille |

## Le physique

| Terme | Code | openspaces | Interface | Définition |
| --- | --- | --- | --- | --- |
| Fichier | `File` | Blob (proche) | — | représente un élément (`represents`), sur un volume (`stored_on`) à un chemin relatif |
| Volume | `Volume` | — à proposer | — | disque, carte, partage, dossier ouvert (pour le POC) ; souvent débranché |
| Point d'accès ⚠ | — (`local_mount`) | — | — | ce par quoi un appareil atteint un volume, avec sa configuration propre (chemin, identifiants, lecture seule) ; local à l'appareil. Aujourd'hui : la table `local_mount` |
| Empreinte | `fingerprint` | empreinte (Blob) | — | identité du contenu d'un fichier ; pour retrouver un fichier renommé (lot 1) |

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
2. **Calque et objet-frontière** : dans openspaces, un calque est la lecture d'un espace par une personne ou un rôle ; un objet-frontière est lu différemment par plusieurs calques. Notre exemple Marie vue par Photothèque et par Généalogie est exactement un objet-frontière. Mais chez nous, Photothèque et Généalogie sont des espaces (des activités), pas des calques d'un même espace. ⚠ À trancher : nos espaces d'un même univers sont-ils les calques d'openspaces, ou le calque reste-t-il un niveau en dessous (plusieurs lectures dans un espace) ?
3. **Espace et partage** : openspaces fait de l'espace la seule frontière de droits et de partage, chaque objet relevant d'un seul espace (limite qu'il note lui-même). Chez nous, les faits sont à l'univers (A12) et le partage passe par un espace pare-feu. Résout la limite d'openspaces ; à remonter.
4. **Dossier** : le Dossier d'openspaces est notre contenant (album, règle) ; notre « dossier » est celui du disque. Garder les deux mots, mais ne jamais les traduire l'un par l'autre.
5. **Version** : openspaces garde une copie complète par version ; nous gardons l'état courant et le journal des différences.
6. **Trait** : openspaces ne précise pas où vivent les valeurs ; chez nous, dans l'objet (ou dans le nœud porteur d'un rôle).
7. **Opération** : openspaces distingue humain et IA ; nous ajoutons `system` (l'application elle-même : import, reprise).

## Termes à trancher (⚠)

- **Espace pare-feu** : alternatives possibles, *sas* (passage contrôlé entre deux milieux), *espace d'échange*, *espace frontière* (mais confusion avec objet-frontière), *douane*. « Passerelle » est pris dans openspaces (LiteLLM).
- **Calque** : voir écart 2.
- **Appareil**, **Point d'accès** : concepts ouverts (docs/05, à trancher).
- **Variante** : mot de l'interface (« version retouchée », « copie retouchée »).
- **Sélection** : état de séance ou contenant éphémère.
- **Version** : garder le mot pour l'état d'un objet à une date, calculé depuis le journal ?
