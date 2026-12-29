# Actions, cibles et gestes (à valider)

Ouvert le 29/12/2026, revue d'ergonomie : l'outil est devenu moins simple pour son public. Ce document pose le modèle des actions avant la maquette. Rien n'est construit. Vocabulaire : [glossaire](00-glossaire.md) ; règles d'ergonomie : [02](02-lot0-ergonomie.md).

## Principe

**Une action = un verbe + une cible + un complément.** « Ajouter (verbe) les 12 photos cochées (cible) à l'album Bretagne (complément) ».

- Toute action est au registre (`core/actions.ACTIONS`) et s'atteint depuis la barre d'actions.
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
| La vue | barre du bas, rien de coché | « Imprimer · les 240 photos affichées » |
| Une description (plus tard) | la ligne de saisie | « Imprimer · Lucie, 2024 : 31 photos » |

Règles proposées :

1. **La cible est toujours dite**, avec son nombre, là où l'action se lance et dans le texte d'Annuler.
2. **La vue ne sert de cible par défaut qu'à ce qui ne change rien** (regarder, imprimer, PDF). Ce qui modifie ou met à la corbeille demande des coches ou un objet désigné.
3. **La barre du bas n'agit jamais sur la photo courante** : ce serait deviner.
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
- `Target` n'est qu'une liste de chemins et un drapeau `one` : elle ne sait dire ni sa sorte, ni son nom.
- `Invocation` ne garde pas sa cible, et `Target` parle en chemins : pour durer d'un lancement à l'autre, une cible doit parler en identités de l'univers.

## Liste « à faire » (en attente ; la place est réservée)

Idée : une chose à faire est **une action pas encore lancée**, avec sa cible et son complément (peut-être incomplets) : « Imprimer · 12 photos », « Nommer · 40 visages ». Elle se lance, se modifie ou se retire.

Elle pourrait venir de la personne (« Plus tard »), de l'application (une proposition à confirmer, une action qui attend un disque débranché), plus tard d'un assistant, qui y déposerait ses propositions au lieu d'agir.

Ce que cela demande dès maintenant : une action et sa cible enregistrables ensemble. Rien d'autre à construire.

Garde-fous : ce n'est pas une marque sur la photo (l'état « à traiter » a été écarté, voir 02) ; ni pastille d'alerte, ni relance.

À trancher : le sens exact de cette liste, et si la cible est figée (ces 12 photos) ou vivante (les photos sans lieu).

## Assistance

**D'abord, sans modèle de langage** : la ligne de saisie comprend le verbe, la cible et le complément (« imprimer les photos de Lucie 2024 »), avec synonymes, noms connus, dates et fautes de frappe. Elle montre ce qu'elle a compris avant d'agir. Elle réutilise les filtres et le registre.

**Idées gardées pour plus tard, non décidées :**

- Un petit modèle local qui rapproche une phrase d'une action ; ou un petit modèle de langage contraint aux actions existantes. Vitesse et mémoire à mesurer sur le PC de développement.
- Un assistant externe par MCP, pour l'utilisateur avancé : chercher, lire les actions possibles, en proposer. Auteur `agent` au journal, jamais « Vider la corbeille ». Avec un assistant en ligne, noms, lieux et dates sortent de la machine : avertir.
- Une suggestion à la fois, tirée de nos calculs (« 42 photos du 14 juillet : en faire un événement ? »).
- La recherche par le contenu (« plage au coucher du soleil ») : un modèle d'images, sujet distinct.
- Pour décider : une cinquantaine de vraies phrases du public visé, et ce que la saisie sans modèle laisse passer.
