# Photothèque post-Picasa — expression de besoin

*13/12/2026 · Bruno Pennec* — source : [document de travail](https://claude.ai/artifact/37BgxqDemWmvYDLFWygk7v) (onglet principal)

## Contexte et objectif

Objectif : un gestionnaire de photos local, simple et durable, pour les anciens utilisateurs de Picasa laissés sans outil depuis 2016. Logiciel libre non commercial, sous licence LGPL ou GPLv3, pour Windows 11 et Linux.

Picasa n'a pas été remplacé pour trois raisons :

- son modèle économique a disparu : il était gratuit pour alimenter les services en ligne de Google, qui l'a abandonné une fois la synchronisation mobile en place ;
- l'usage a basculé vers le smartphone et le cloud ;
- l'offre libre tombe d'un côté ou de l'autre : trop complexe (digiKam) ou pensée pour un serveur façon Google Photos (Immich, PhotoPrism).

Le besoin visé est celui de la photothèque souvenir : décharger ses photos, n'en garder qu'une partie, en retoucher quelques-unes, les annoter, les retrouver et les sortir (album, tirage, partage). Le critère déterminant est l'ergonomie, pas l'étendue fonctionnelle.

## Utilisateurs cibles et parcours

| Profil | Contexte | Attente principale |
| --- | --- | --- |
| Ancien utilisateur de Picasa (ex. le père) | Windows, un seul PC, peu technique, logiciel installé et maintenu par un proche | Trier et retrouver sans effort ; ne jamais perdre une photo |
| Utilisateur avancé (le porteur du projet) | Linux et Windows, des dizaines de milliers de photos, plusieurs disques indépendants, réplications privées | Volume, recherche avancée, réplication et partage sélectif |

Parcours de référence :

1. Décharger : carte SD, téléphone, dossier, scan.
2. Trier : n'en garder qu'environ un tiers.
3. Retoucher quelques photos par préréglages simples.
4. Annoter : qui, où, quoi, de préférence par événement.
5. Sortir : album virtuel, dossier sur le PC, tirage, partage.
6. Retrouver, des mois ou des années plus tard.

Critères mesurables à fixer en phase de cadrage : temps pour trier 300 photos, nombre de clics pour nommer une personne, temps pour retrouver une photo décrite de mémoire.

## Principes structurants

1. **Le moteur fait foi ; le XMP est sa projection durable** (décidé le 18/12/2026, remplace « les fichiers et leur XMP sont la vérité » ; voir [Architecture](05-architecture.md)). Toute modification passe par le moteur et sa base, l'univers. Le moteur écrit le XMP selon une politique réglable par volume : immédiate, différée par lots, manuelle, ou désactivée (support en lecture seule, disque d'un tiers). Le XMP est le format d'échange avec les autres logiciels et les autres univers, et l'assurance de ce qui touche la photo : il porte assez (notes, tags, visages, dates, retouches, identifiant) pour reconstruire la base. Une modification externe du XMP est détectée et signalée comme divergence à arbitrer, jamais fusionnée en silence. En contrepartie, la base de l'univers est sauvegardée automatiquement.
2. **L'original n'est jamais modifié.** La projection des annotations va dans un fichier XMP à côté de la photo, nommé `IMG_1234.jpg.xmp` pour éviter les collisions entre un JPEG et un RAW de même nom.
3. **Le XMP n'est intégré dans le fichier qu'à la sortie** (export, partage, tirage), filtré selon la règle de portée. L'intégration dans les originaux JPEG reste une option volontaire.
4. **Espaces de noms standards d'abord** : `xmp:Rating`, `xmp:Label`, `dc:subject`, `lr:hierarchicalSubject`, MWG Regions pour les visages, IPTC Extension pour les lieux. Un espace de noms propre au projet uniquement pour ce que les normes ne couvrent pas. L'interopérabilité avec digiKam et Lightroom en découle sans couplage entre logiciels.
5. **Chacun reste maître de ses photos.** Une photo partagée n'est jamais fusionnée avec la photothèque du destinataire.
6. **Le cœur du logiciel est minimal, tout le reste est plugin** : formats, imports, retouches, analyses, sorties.
7. **Retouches sous forme d'intentions** : un bouton par intention, au plus un ou deux curseurs. Pas d'outil de type Lightroom. On pourra imaginer plus tard un module d'édition avancé, pour créer de nouvelles fonctions.
8. **Fonctionnement entièrement local**, sans service en ligne obligatoire.

## Modèle de données

| Notion | Définition | Point de vigilance |
| --- | --- | --- |
| Volume | Disque ou dossier racine, identifié par un marqueur posé à sa racine | Jamais identifié par une lettre de lecteur ou un point de montage |
| Fichier | Fichier physique, identifié par une empreinte de son contenu | Permet de retrouver un fichier déplacé ou copié sans son XMP |
| Photo | Objet logique regroupant un ou plusieurs fichiers, dont un principal | RAW + JPEG, Live Photo, photo animée, rafale, série HDR, scan + verso, version restaurée |
| Événement | Regroupement automatique par écart de temps et de lieu | Dépend de dates justes |
| Personne | Nom associé à des régions de visage (MWG Regions) | Les empreintes faciales restent locales, jamais répliquées |
| Couche d'annotation | Couche du propriétaire et couche locale du destinataire | Aucune fusion entre couches |

**Dates.** `DateTimeOriginal` pour la prise de vue, `DateTimeDigitized` pour le scan. `photoshop:DateCreated` accepte une précision réduite (`1975`, `1982-07`). Les fourchettes (« entre 1970 et 1975 ») vont dans l'espace de noms du projet. Un outil de décalage de date par lot corrige les horloges mal réglées et les fuseaux absents.

**Lieux.** Coordonnées GPS en EXIF pour un point précis. Champs IPTC Extension `LocationCreated` / `LocationShown` pour un lieu sans coordonnées (ville, région, pays). Pas de faux point GPS.

**Provenance.** Chaque date ou lieu porte sa provenance : mesurée, déduite d'une autre photo, déduite d'une trace GPS, saisie à la main. Les valeurs déduites se filtrent et se valident par lot.

## Fonctions attendues

**Import.** Des imports simples dans le cœur : carte SD, dossier, avec lecture du XMP existant. Les sources particulières sont des plugins : téléphone, Google Takeout (dates et lieux à réinjecter depuis les JSON), messageries (date déduite du nom de fichier), anciennes bibliothèques Picasa (`.picasa.ini` et `contacts.xml` convertis en XMP). L'arborescence existante n'est jamais modifiée ; un rangement à l'import est proposé et désactivable.

**Tri.** Mode plein écran, une décision par photo (garder ou écarter), raccourcis clavier, comparaison côte à côte. Pour les rafales et les quasi-doublons, la meilleure photo est présélectionnée. Les photos floues sont signalées. Trois actions distinctes : rejeter (tri initial), retirer d'une sélection (la photo reste dans la photothèque), mettre à la corbeille (suppression en deux étapes). Ctrl-Z partout où c'est possible.

> Note : le Lot 0 a depuis retenu « pas de mode tri séparé » — voir [02-lot0-ergonomie.md](02-lot0-ergonomie.md).

**Retouche.** Des préréglages à un ou deux paramètres : Auto, plus clair / plus sombre, plus chaud / plus froid, redresser (horizon détecté), recadrer pour un format, noir et blanc, raviver une vieille photo. Chaque préréglage est stocké en XMP sous forme de paramètres ; l'interface ne les montre pas.

**Annotation.** Par événement : trois questions posées une fois pour le groupe (qui, où, quoi). Les étiquettes libres restent possibles en complément.

**Visages.** Groupes proposés, validés par lots. Analyse en arrière-plan, reprise après interruption, photos récentes d'abord.

**Lieux.** Report de la position des photos du téléphone sur celles de l'appareil prises au même moment ; corrélation avec une trace GPX ou l'historique des positions ; saisie par nom (GeoNames, hors ligne) ou sur une carte ; glisser des photos sur la carte.

**Recherche.** Une seule barre de saisie. Le logiciel affiche ce qu'il a compris sous forme de critères corrigeables (personne, scène, lieu, date). Recherche par contenu de l'image en complément.

**Sorties.** Album virtuel, export en dossier, préparation au tirage, partage. Le XMP est intégré à la copie, filtré selon la règle de portée.

## Volumes, réplication et partage

**Volumes.** La photothèque est un ensemble de volumes, souvent débranchés. L'index conserve les miniatures et les métadonnées des volumes absents : on peut chercher disque débranché, et le logiciel indique quel disque brancher.

**Index à deux niveaux.**

- Un index par volume, à sa racine (base SQLite et cache des miniatures) : un disque reste lisible seul, branché sur un autre poste.
- Un index agrégé sur le PC, qui reprend les index de volume et garde les miniatures des disques absents.
- Les deux sont jetables : la vérité est dans la base de l'univers, et le XMP permet de la reconstruire pour ce qui touche les photos.

**Réplication = requête enregistrée + destination.** Un seul mécanisme couvre trois usages :

| Usage | Exemple de règle | Destination |
| --- | --- | --- |
| Sauvegarde | tout | disque B |
| Partage | tag:famille ET NON tag:privé | PC du père |
| Sauvegarde inverse | tout le PC du père | disques du porteur |

**Règles de partage.**

- La règle s'applique aussi aux métadonnées : les noms des visages voyagent, les tags privés et le GPS peuvent être retirés.
- Chez le destinataire, le fichier et la couche du propriétaire sont en lecture seule ; le destinataire ajoute sa propre couche, qui ne remonte jamais.
- Le destinataire peut « adopter » une photo : il en fait une copie indépendante qu'il possède.

**Sécurité de la réplication.**

- Corbeille avec délai de grâce sur chaque volume.
- Suppressions jamais propagées automatiquement vers une sauvegarde.
- Alerte si un grand nombre d'empreintes changent d'un coup (erreur, corruption, rançongiciel).

**Transport.** Syncthing (licence MPL) pour le pair-à-pair chiffré. Le logiciel décide quoi répliquer, Syncthing s'occupe du transport.

## Architecture en plugins

Le cœur se limite à six briques : volumes, identité des photos, lecture et écriture du XMP, index, règles de portée, interface de tri et de navigation. Tout le reste est plugin, chargé seulement s'il est présent et retirable en cas de problème.

| Famille de plugins | Exemples |
| --- | --- |
| Décodeurs (formats) | HEIC (libheif), RAW (LibRaw), vidéo |
| Imports (sources) | Téléphone, Google Takeout, messageries, bibliothèques Picasa, module scan |
| Préréglages de retouche | Auto, lumière, chaleur, redresser, recadrer, noir et blanc, vieille photo |
| Analyses | Visages, recherche par contenu, flou, doublons |
| Lieux | Index GeoNames, tuiles de carte hors ligne (PMTiles) par région, corrélation de traces GPX |
| Sorties | Dossier, tirage, partage |

**Module scan.** Le scan est un fichier créé par le logiciel : l'EXIF peut y être écrit directement. Fonctions envisagées : date de prise de vue estimée, découpage de plusieurs tirages scannés ensemble, verso rattaché comme image compagnon, restauration des couleurs fanées.

**Architecture technique envisagée.** Un moteur local exposé en API et une interface web, embarquée dans Tauri sur le poste. Le choix du langage du moteur (Python ou Rust) se fait sur deux critères : les performances d'indexation et la facilité d'installation sous Windows.

> Note : la preuve de concept est partie sur Python + PySide6 — voir [04-poc-pyside6.md](04-poc-pyside6.md).

**Serveur MCP.** Un adaptateur fin au-dessus de l'API du moteur, livré en plugin, pour qu'un assistant IA interroge et annote la photothèque.

- Outils en lecture : rechercher, lire les métadonnées d'une photo, lister les événements et les personnes, obtenir une miniature.
- Outils en écriture : taguer, noter, annoter un événement, valider un groupe de visages. Toujours en couche locale, avec confirmation pour les modifications par lot.
- Usages visés : recherche en langage naturel, aide à l'annotation par lots, légendes, rapprochement avec l'arbre généalogique.
- Garde-fous : écoute locale uniquement (stdio ou localhost) ; les règles de portée s'appliquent aussi à l'assistant ; un modèle local par défaut, car envoyer des miniatures à un modèle en ligne revient à sortir les photos de la machine ; aucune suppression exposée.

## Contraintes transverses

**Licences (LGPL ou GPLv3).**

| Composant | Licence | Statut |
| --- | --- | --- |
| exiv2 | GPL | Compatible en GPLv3 (exiv2 est sous GPLv2 ou ultérieure) ; en LGPL, passer par Exempi (BSD) ou ExifTool en processus séparé |
| libheif, libvips | LGPL | Compatible |
| LibRaw | LGPL ou CDDL | Compatible |
| ONNX Runtime | MIT | Compatible |
| YuNet, SFace (OpenCV Zoo) | MIT, Apache 2 | Compatible, préféré pour les visages |
| Poids InsightFace | Recherche non commerciale | À éviter pour une distribution libre |
| Syncthing | MPL | Compatible, en processus séparé |
| Données GeoNames, OpenStreetMap | CC-BY, ODbL | Attribution requise |

Choix entre les deux licences : la GPLv3 lève la contrainte sur exiv2 mais impose la GPL aux plugins liés au cœur ; la LGPL laisse les plugins libres de leur licence.

> Note : le dépôt a été créé avec une licence GPLv3 (`LICENSE`).

Le décodage HEVC (HEIC) reste couvert par des brevets même avec du code libre ; c'est une raison de plus pour le livrer en plugin.

**Performances.** Viser plus de 100 000 photos. Sur un PC modeste sans carte graphique, les analyses prennent des heures : traitement en arrière-plan, reprise après interruption, interface utilisable pendant ce temps.

**Qualité du développement assisté par agents.** Les agents donnent la vitesse, pas la stabilité (cas de Lap : plus de 100 commits par mois, une seule personne, plantage sous Linux). Garde-fous dès le lot 1 : tests automatiques sur le cœur et l'écriture XMP, intégration continue sur Linux et Windows, versions de test séparées des versions stables, relecture humaine des changements du cœur, aucune écriture dans les fichiers de l'utilisateur sans test aller-retour.

**Accessibilité.** Grandes polices, fort contraste, cibles de clic larges, aucune fonction accessible uniquement au survol ou par clic droit, vocabulaire sans jargon.

**Vie privée.** Les empreintes faciales (données biométriques) restent sur la machine et ne sont jamais répliquées. Suppression du GPS possible au partage.

## Questions ouvertes

- [ ] Copie partagée quand le propriétaire supprime l'original : elle disparaît ou elle reste chez le destinataire ?
- [ ] Vidéos dans la version 1, au moins les clips du téléphone ?
- [ ] Format des recettes de retouche en XMP : sous-ensemble de `crs:` (Adobe Camera Raw) pour la compatibilité, ou espace de noms propre ?
- [ ] Identité d'une photo : empreinte du fichier entier, ou des seuls pixels si l'intégration du XMP dans les originaux est activée ?
- [ ] Langage du moteur : Python ou Rust, à trancher après la preuve de concept.
- [ ] Mise à jour du logiciel chez un utilisateur peu technique : automatique, ou pilotée à distance par le proche qui l'a installé ?
- [ ] **Modèle objet des espaces, à reprendre dans la partie Architecture** (noté le 13/12/2026, hors POC ergonomie). La colonne de gauche devient une hiérarchie d'objets typés qui tient compte des univers. Tout nœud est un espace : il sait ce qu'il contient (éléments, sous-espaces), porte ses propres verbes et sert de cible. Les dossiers en sont une spécialisation, les collections (albums, règles) un type d'espace, comme la corbeille et la sélection ; personnes et lieux suivront, avec les traits. À trancher : ce qu'est un univers (familles d'objets : Photos, Personnes, Lieux ; univers créés par l'utilisateur : Famille, Travail ; ou les deux). Dans le POC, la colonne, les étiquettes de vue et les actions sont encore des cas particuliers de l'interface.
- [ ] Banc d'essai des outils existants (digiKam, Immich, PhotoPrism, Mylio, Excire, Tonfotos) : à mener avant de développer, pour confirmer qu'aucun ne répond déjà au besoin.

## Au-delà de la photo : d'autres types d'éléments

L'outil est d'abord une photothèque, mais demain il devra aussi montrer des vidéos et des documents. Ce n'est pas implémenté au départ, mais le socle doit le permettre dès le lot 1.

- **Le modèle objet ne présuppose pas la photo.** L'objet de base est un « élément » typé : photo, vidéo, scan, document. Les annotations (personnes, lieux, événements, tags) s'appliquent à tous les types.
- **Les décodeurs deviennent des visionneuses par type**, livrées en plugins : aperçu et vignette d'une vidéo, d'un PDF, d'un document bureautique.
- **Par défaut, rien n'est masqué dans la vue dossiers.** Un fichier qui n'est pas une image apparaît quand même, avec une icône ou un aperçu. Sinon l'utilisateur croit l'avoir perdu, alors qu'il est simplement invisible parce que ce n'est pas une photo. Un filtre classique par type d'élément (photos, vidéos, documents…), dans la barre de filtres, réduit la vue au type choisi.
- **Métadonnées** : le XMP couvre aussi les vidéos et les PDF (fichiers annexes ou intégrés selon le format).
- C'est le même mouvement que les types d'objets de base d'openspaces : la photothèque en est un premier cas concret.

## Pistes d'avancement

1. **Ergonomie** : maquette du socle simple (dossiers, recherche, grille, bac, tri, retouche par pavés), validée avec le père.
2. **Modèle objet** : spécification technique des éléments typés, des collections, des tags porteurs de rôles et des traits.
3. **Métadonnées** : schéma XMP, politique de synchronisation par volume, gestion des conflits.
4. **Moteur** : volumes, identité par empreinte, index, tâches de fond ; audit de Lap pour les modules réutilisables.
5. **Prolongement avancé** : vérifier pour chaque élément de base qu'il se prolonge sur place.
6. **Autres types d'éléments** : vidéo, documents, scans, gardés en tête dès le modèle objet, implémentés plus tard.
7. **Réplication et partage** : règles de portée, transport.
8. **Assistant** : serveur MCP sur l'API du moteur.
9. **Nom et famille** : nom de l'application et rattachement à openspaces.

## Proposition de priorisation (à arbitrer)

Deux règles guident l'ordre proposé. D'abord stabiliser le modèle de données, car il coûte cher à changer ensuite. Ensuite livrer tôt le minimum utile à l'utilisateur peu technique, sans intelligence artificielle, pour tester l'ergonomie sur un cas réel.

1. **Lot 0 — Cadrage.** Revue de l'ergonomie des logiciels de référence, critères validés ensemble, schémas d'interface générale validés par itérations. *Livrable : schémas d'ergonomie générale validés.*
2. **Lot 1 — Socle.** Volumes, identité par empreinte, photo logique multi-fichiers, lecture et écriture XMP, index par volume et index agrégé, miniatures, import depuis carte SD et dossier. *Critère : 50 000 photos indexées ; aller-retour XMP validé avec digiKam.*
3. **Lot 2 — Minimum utile.** Tri plein écran et corbeille, chronologie et événements, annotation qui / où / quoi par événement (saisie manuelle), recherche par critères, décalage de dates par lot, export en dossier. *Critère : l'utilisateur peu technique trie 300 photos seul.*
4. **Lot 3 — Reprise de l'existant et retouche.** Import des bibliothèques Picasa ; préréglages de retouche.
5. **Lot 4 — Analyses.** Visages, recherche par contenu, rafales et doublons, flou.
6. **Lot 5 — Lieux.** Report depuis les photos du téléphone, traces GPX, GeoNames, carte hors ligne.
7. **Lot 6 — Réplication et partage.** Règles de portée, couches propriétaire / locale, Syncthing, sécurité des suppressions.
8. **Lot 7 — Extensions.** Module scan, imports téléphone / Takeout / messageries, vidéo.

La réplication vient tard : c'est la brique la plus risquée, et elle sert surtout l'utilisateur avancé. En attendant, une synchronisation Syncthing brute des dossiers suffit pour sauvegarder le PC d'un proche.

Hors périmètre : développement RAW avancé, calques, retouche locale, service en ligne.

Protocole détaillé du lot 0 : [02-lot0-ergonomie.md](02-lot0-ergonomie.md).
