# Actions, cibles et gestes (à valider)

Ouvert le 29/12/2026, revue d'ergonomie : l'outil est devenu moins simple pour son public. Ce document pose le modèle des actions avant la maquette. Construit : les cibles et les verbes dans `core` (`presentation/targets.py`, `presentation/actions.py`), et la barre du bas (`quick/bar.py`). Maquette : [Actions.html](maquette/Actions.html). Inventaire : [07](07-inventaire-des-actions.md). Vocabulaire : [glossaire](00-glossaire.md) ; règles d'ergonomie : [02](02-lot0-ergonomie.md).

## Principe

**Une action = un verbe + une cible + un complément.** « Ajouter (verbe) les 12 photos cochées (cible) à l'album Bretagne (complément) ».

- Toute action est au registre (`presentation/actions.ACTIONS`) et s'atteint depuis la barre d'actions.
- Tout autre bouton est un raccourci : le même verbe, la cible déjà choisie.
- Atteindre n'est pas afficher : peu de verbes visibles, le reste dans leurs menus ou en le tapant.

## La cible

Le mot est « cible » (`Target` dans le code) : « portée » désigne déjà ce qui sort lors d'un partage (règles de portée).

| Cible | D'où | Exemple dit à l'écran |
| --- | --- | --- |
| Les photos cochées | barre du bas | « Corbeille · 12 photos » |
| Une photo | sa barre, son « … », la fiche | « Corbeille · cette photo » |
| Un groupe | le titre d'un jour, d'un épisode, d'une bande | « Tout cocher · 18 janvier » |
| Un objet (album, personne, lieu, dossier) | le « … » de sa ligne | « Renommer · Bretagne » |
| La vue (en grand : la photo affichée) | barre du bas, rien de coché | « Imprimer · les 240 photos affichées » |
| Une description (plus tard) | la ligne de saisie | « Imprimer · Lucie, 2024 : 31 photos » |

Règles proposées :

1. **La cible est toujours dite**, avec son nombre, là où l'action se lance et dans le texte d'Annuler.
2. **La vue ne sert de cible par défaut qu'à ce qui ne change rien** (regarder, imprimer, PDF). Ce qui modifie ou met à la corbeille demande des coches ou un objet désigné.
3. **Dans la grille, la barre du bas n'agit jamais sur la photo courante** : ce serait deviner. **Sauf dans la ligne de saisie** (demandé le 30/12/2026) : sans coche, elle agit sur la photo ou le visage courant, et chaque proposition dit sur quoi (« Nommer : Marie · cette photo »). En grand, sans coche, la photo affichée est seule à l'écran : c'est elle la cible, et la barre le dit.
4. **Les coches hors de la vue comptent, et se disent** (« dont 3 hors de cette vue »).
5. **La cible est figée au lancement** : une question ou une analyse en cours ne la fait pas changer.
6. **Un objet n'est pas ses photos** : « Supprimer l'album » porte sur l'album, « Imprimer l'album » sur ses photos. C'est le verbe qui déclare ce qu'il accepte.

## Les gestes

| Famille | Exemples | Traitement |
| --- | --- | --- |
| Manipuler l'interface | défiler, zoomer, changer la taille des vignettes, ouvrir un volet, flèches | pas une action : ni annulation, ni « Répéter ». Un réglage qui a un nom (« Par mois ») peut aussi s'atteindre par la saisie |
| Régler une valeur | curseur de lumière, cadre, redressement | aperçu pendant le geste ; **une seule action quand on relâche**, avec sa valeur (« Lumière +20 »), donc un pas d'annulation, et répétable sur d'autres photos |
| Désigner | cocher, cocher une plage, glisser | choisit la cible ; déposer sur un album donne en un geste la cible, le verbe et le complément |

## Ce qui manque dans le code

- Hors du registre : les menus de la colonne (`row_verbs`, menu d'un dossier), les gestes des épisodes, les outils de retouche, les réglages d'affichage.
- Quelques actions ne sont offertes que sur une photo (« Montrer le dossier », « Cocher toute la journée »).
- `Invocation` ne garde pas sa cible, et `Target` parle encore en chemins : pour durer d'un lancement à l'autre, une cible doit parler en identités de l'univers.

## Fonctions en attente : où elles se placent

Relevées dans 01, 02, 05 et CLAUDE.md. L'organisation doit les accueillir sans nouveau bouton permanent.

| Fonction en attente | Verbe | Cible | Complément |
| --- | --- | --- | --- |
| Exporter dans un dossier, préparer un tirage | Partager | photos, album, vue | destination, format, ce qui sort |
| Partager un espace ou une collection avec un autre univers (frontière, A17) | Partager | album, règle, **espace** | destinataire, calque de sortie, ponctuel ou suivi |
| Sauvegarder | réglage dans le « … » du support (décidé le 29/12/2026) | un support | où, quand |
| Pipette « Ceci est gris », horizon détecté, raviver une vieille photo | Retoucher | une photo, puis les cochées | valeur |
| Copier les réglages d'une photo sur d'autres | Retoucher | photos cochées | la recette de la photo source |
| Dupliquer en variante | Retoucher | une photo | nom |
| Choisir entre notre retouche et celle du XMP | Retoucher | photos dont la retouche diffère | laquelle garder |
| Ouvrir dans un éditeur externe | Retoucher | une photo | logiciel |
| Importer (carte, téléphone, Picasa, Takeout) | **Ajouter** | un support | photos choisies, destination |
| Oublier un support | « … » de sa ligne | un support | confirmation |
| Corriger des dates par lot | Qui, où, quand, quoi | photos, appareil | décalage |
| Déplacer ou créer une catégorie, « aussi dans » | « … » de sa ligne | une étiquette | parent |
| Rafales, doublons, photos floues | Ranger (une vue proposée, puis cocher) | vue | — |

Ce que ce relevé apprend :

1. **« Partager » grossira le plus**, et doit être un verbe visible dès maintenant, pas une ligne de « Autres ».
2. **L'espace entier est une cible** qui n'est pas dans la liste plus haut : un objet comme un autre, mais il lui faut un endroit à l'écran d'où le désigner.
3. **Le complément n'est pas toujours un simple nom.** Pour une frontière : à qui, ce qui sort, une fois ou suivi. `Invocation.argument` est un texte ; il faudra un complément structuré, et une étape « voici ce qui va sortir » avant d'agir. `OutputLayer` en est le début.
4. **Un partage suivi est une action qui dure** : verbe, cible vivante (une règle), destination. Il lui faut une action et une cible enregistrables ensemble, en identités de l'univers.
5. **« Ajouter des photos » manque aux six verbes** : il ne porte sur aucune photo déjà là. Sa place est à gauche, avec les dossiers et les supports.

## Assistance

**D'abord, sans modèle de langage** : la ligne de saisie comprend le verbe, la cible et le complément (« imprimer les photos de Lucie 2024 »), avec synonymes, noms connus, dates et fautes de frappe. Elle montre ce qu'elle a compris avant d'agir. Elle réutilise les filtres et le registre.

**Idées gardées pour plus tard, non décidées :**

- Un petit modèle local qui rapproche une phrase d'une action ; ou un petit modèle de langage contraint aux actions existantes. Vitesse et mémoire à mesurer sur le PC de développement.
- Un assistant externe par MCP, pour l'utilisateur avancé : chercher, lire les actions possibles, en proposer. Auteur `agent` au journal, jamais « Vider la corbeille ». Avec un assistant en ligne, noms, lieux et dates sortent de la machine : avertir.
- Une suggestion à la fois, tirée de nos calculs (« 42 photos du 14 juillet : en faire un événement ? »).
- La recherche par le contenu (« plage au coucher du soleil ») : un modèle d'images, sujet distinct.
- Pour décider : une cinquantaine de vraies phrases du public visé, et ce que la saisie sans modèle laisse passer.
