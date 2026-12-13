# Synthèse — comparaison en sens inverse

Source : [document de travail](https://claude.ai/artifact/37BgxqDemWmvYDLFWygk7v), onglet « Synthèse — comparaison inverse ».

Le point de départ familier est le trio arborescence de dossiers, recherche, grille de miniatures avec actions : 13 des 16 logiciels étudiés le proposent, seuls Apple Photos, Google Photos et en partie PictoPy l'abandonnent au profit de la chronologie et du cloud. Pour chaque fonction, ce tableau retient le meilleur modèle observé et propose notre choix, à valider ensemble.

## Le socle familier

| Élément | Meilleur modèle observé | Chez | Choix proposé |
| --- | --- | --- | --- |
| Arborescence | Dossiers réels sans import ; ensembles de collections virtuelles ; catalogues | Picasa, Lightroom, gThumb | Un seul arbre à deux racines : Dossiers (le disque, par volume) et Collections (albums et règles, hiérarchiques) |
| Vue d'ensemble | Chronologie zoomable des années aux jours ; grille continue avec en-tête par dossier | Apple Photos, Picasa | Grille continue par défaut, chronologie zoomable comme seconde vue |
| Grille de miniatures | Taille par curseur ; superpositions réglables ; badges d'état | Picasa, darktable, Lap | Curseur de taille, superpositions au survol, badges (RAW, hors ligne, conflit XMP) |
| Recherche | Barre unique qui filtre en direct ; termes compris affichés en étiquettes ; résultats visuels et textuels séparés | Picasa, Apple Photos, Lap | Recherche et filtres fusionnés dans une seule barre d'étiquettes (modèle Finder de macOS, Apple Photos) : chaque critère, tapé ou cliqué, devient une étiquette avec sa croix, une couleur par famille ; un clic dans la barre déroule les critères en boutons ; la saisie propose des étiquettes ; « Tout effacer » toujours visible. Retenu le 13/12/2026 |
| Filtres | Étiquettes amovibles avec le compte « n sur total » | Lap | Intégrés à la barre de recherche (voir ci-dessus), avec le compte « n sur total » dans la barre |
| Recherches enregistrées | Une recherche devient une collection | digiKam, Lightroom | Une recherche s'enregistre comme règle dans l'arbre des collections |

## Sélection et actions

| Élément | Meilleur modèle observé | Chez | Choix proposé |
| --- | --- | --- | --- |
| Sélection persistante | Bac épinglable ; collection rapide en une touche ; trois sélections rapides | Picasa, Lightroom, gThumb, Lap | La sélection elle-même, toujours visible avec ses actions : le bac n'est pas une notion de plus |
| Actions sur la sélection | Panneau ou module dédié | Lap, darktable | La vue d'actions du bac |
| Actions sur une photo | Superpositions sur la vignette | darktable, Lightroom | Trois ou quatre actions au survol (noter, écarter, retoucher, nommer) |
| Menus | Contre-exemple : une trentaine d'entrées dans le menu contextuel | Lap | Menu scindé : actions fréquentes de l'utilisateur en tête, puis « … » avec recherche |
| Manipulation directe | Glisser sur un album ou la carte ; pinceau d'application | Picasa, Lightroom | Glisser-déposer partout ; pinceau pour les tags et les notes |

## Tri

| Élément | Meilleur modèle observé | Chez | Choix proposé |
| --- | --- | --- | --- |
| Mode de tri | Mode dédié ; drapeaux retenue / rejet avec avance automatique | darktable, Lightroom | Pas de mode séparé : la collection « À traiter » (ou toute sélection) et la vue en grand 1 · 2 · 4, avec Garder / Corbeille et passage automatique aux suivantes (retenu le 13/12/2026) |
| Choisir dans une série | Vues Comparaison et Sélection ; regroupement des semblables | Lightroom, Excire, Lap | Rafales regroupées, meilleure présélectionnée, comparaison côte à côte |
| Aide au tri | Note esthétique, yeux fermés, flou | Excire, Mylio | Signaux d'aide affichés, jamais de décision automatique |
| Suppression | Corbeille interne ; « Supprimés récemment » 30 jours | Shotwell, Apple Photos | Corbeille interne avec délai, Ctrl-Z partout |

## Annotation et organisation

| Élément | Meilleur modèle observé | Chez | Choix proposé |
| --- | --- | --- | --- |
| Événement | Propriétés de dossier (date, lieu, description) ; événements automatiques fusionnables | Picasa, Shotwell | Événements automatiques, nommables, fusionnables ; qui / où / quoi saisis une fois |
| Tags | Tags hiérarchiques ; tags récents ; tags rapides en boutons | digiKam, Lightroom, Lap, Picasa | Arbre de tags porteurs de rôles, tags récents et tags rapides |
| Personnes | Groupes validés par lots ; fusion et déplacement de visages | Picasa, Immich | Idem, et écriture en XMP (MWG Regions), ce qu'Immich ne fait pas |
| Lieux | Glisser sur la carte ; corrélation GPX | Picasa, digiKam, Lightroom | Les deux, plus le report depuis les photos du téléphone |

## Retouche et souvenirs

| Élément | Meilleur modèle observé | Chez | Choix proposé |
| --- | --- | --- | --- |
| Retouche | Corrections en un clic ; curseurs intelligents dépliables ; aperçu en vignette du réglage | Picasa, Apple Photos, LightZone | Préréglages à un curseur, dépliables, avec aperçu |
| Copier une retouche | Copier les réglages vers une sélection | Picasa, Lightroom | Repris |
| Souvenirs | « Ce jour-là » ; souvenirs générés | Lap, Photos de Windows, Apple Photos | « Ce jour-là » dès le début ; souvenirs générés plus tard |

## Fondations techniques visibles

| Élément | Meilleur modèle observé | Chez | Choix proposé |
| --- | --- | --- | --- |
| Synchronisation XMP | Nommage `.jpg.xmp`, cycle lecture / écriture / resynchronisation ; choix fichier ou annexe ; badge de conflit | Immich, digiKam, Lightroom | Politique par volume, badge de conflit à deux choix |
| Volumes | Albums hors ligne ; collections amovibles ; panneau d'état des appareils | Lap, digiKam, Mylio | Volumes consultables débranchés, panneau d'état de la réplication |
| Tâches de fond | Progression visible, pause, reprise après plantage en ignorant le fichier fautif | Lap | Repris |
| Intégration au bureau | Visionneuse par défaut et détection des cartes ; intégration native | Picasa, gThumb, Gwenview | Application par défaut, import à l'insertion, actions dans le gestionnaire de fichiers |
| Assistant | Serveur MCP intégré | darktable | Serveur MCP sur l'API du moteur |

## Ce que personne ne fait encore

- **La vue objet pour l'utilisateur** : un univers d'objets manipulables (photos, personnes, lieux, événements, collections), avec des rôles portés par les tags. À travailler après cette synthèse : c'est ce qui matérialisera la photothèque.
- **La ligne de saisie qui agit sur la sélection**, avec aperçu avant application.
- **Une réplication compréhensible** par un non-technicien : Mylio montre la puissance, et le risque de confusion.
- **Des menus scindés par utilisateur.**

## À valider ensemble

- [ ] L'arbre à deux racines (Dossiers, Collections)
- [ ] La grille continue par défaut, la chronologie en seconde vue
- [ ] Le bac permanent comme vue d'actions sur la sélection
- [ ] Le tri par la collection « À traiter » et la vue en grand (retenu)
- [ ] Les événements automatiques comme unité d'annotation
- [ ] Les préréglages à un curseur dépliables
