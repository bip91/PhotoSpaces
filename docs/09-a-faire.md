# Ce qui reste à faire

**La 0.9 est la version de bêta** (décidé le 31/12/2026) : l'indispensable et les finitions, essayée et empaquetée, d'abord pour Linux seul (0.9.0), Windows ensuite, publiée sur GitHub, où les versions se prennent ensuite.

Trié le 31/12/2026, à partir de tout ce qui était noté « à faire » dans les documents. **La seule liste à tenir à jour** : le détail reste dans le document cité.

## 0.9 : l'indispensable, dans cet ordre

1. ~~**Nextcloud** : reprendre favoris, commentaires, albums, lieux, étiquettes~~ : fait le 31/12/2026.
2. ~~**Sauvegarde du travail sur un autre disque**~~ : faite le 31/12/2026, avec « Reprendre une copie… ». À l'écran, « Noms, albums, retouches » : « sauvegarde » ferait croire aux photos.
3. ~~**Reprise de Picasa**~~ : faite le 31/12/2026 (`core/picasa`) : retouches, étoiles, légendes, mots-clés, albums ; visages aussi, mais essayés seulement sur des exemples. Reste : les noms gardés hors des dossiers (`contacts.xml`) ; le redressement et les effets, dont le sens des nombres n'est pas sûr ; importer un dossier Picasa par copie laisse ses retouches là-bas (l'ouvrir sur place les reprend).
4. ~~**Importer** depuis une carte SD, un téléphone branché~~ : fait le 31/12/2026 (`core/arrivals`) ; à essayer avec de vrais appareils (carte, Android, iPhone) (confirmé nécessaire le 31/12/2026 ; [08](08-sorties-entrees-frontieres.md), « Le processus d'entrée »).
5. ~~**Écrire les `.xmp` à côté des photos**~~ : ouvert le 31/12/2026, disque par disque, « Jamais » tant qu'on n'a rien choisi ; quand deux retouches diffèrent, la personne choisit.
6. **Publier la 0.9** : un installeur pour Windows 11, une AppImage pour Linux, sans intégration continue ([10](10-publier.md)) ; la page du projet à jour, les versions à télécharger, et l'application qui dit qu'une nouvelle est là. L'AppImage se fabrique et s'essaie (31/12/2026) ; 2,2 s au lancement, accepté ; reste Windows : à commencer tôt, il dira ce qui manque.
7. ~~**Vidéos, pour la compatibilité seulement**~~ (décidé et fait le 31/12/2026) : reconnues, datées, rangées et cherchées comme les photos, ouvertes par le lecteur de l'ordinateur. Pas de lecture dans l'application. La date des MP4, MOV, 3GP et AVI vient de leur en-tête (`core/film`).

## 0.9 : les finitions

- ~~« À propos » et « Aide »~~ : faits le 31/12/2026 (F1, `presentation/manual`, `quick/help`) ; le manuel est lu tel quel. Le didacticiel aussi (« Premiers gestes, pas à pas », `presentation/lessons`). Ses images d'écran se refont d'une commande (`tools/manual_pictures.py`). Une fenêtre d'accueil au démarrage : pas indispensable.
- ~~Mise à jour depuis l'application ; une seule fenêtre par photothèque~~ : faites le 31/12/2026 ([10](10-publier.md)). Restent : le même geste sous Windows ; signer les versions.
- ~~La sélection, en bas à gauche : des icônes~~ : fait le 31/12/2026.
- ~~L'AppImage dans le menu des applications, proposée au premier lancement~~ : fait le 31/12/2026, avec les premiers gestes (« Bienvenue »).
- Marque « Ne pas partager » ; le PDF et l'impression par la frontière.
- Revoir et retirer les liens donnés.
- « Oublier ce support… » ; un disque qui revient à un autre endroit ; dire `volume_notes` et `trash_divergences`.
- Visages et objets sur les photos en ligne, par l'aperçu du serveur ; relire de temps en temps.
- Épisodes : la fenêtre « Couper » ; ouvrir un épisode par ses photos plutôt que par sa période.
- ~~Une allure à nous, à la place de « Qt brut »~~ : six thèmes (01/01/2027, [05](05-architecture.md), « Les thèmes »). Restent : retourner une photo aussi en grand ; les essayer sous Windows.
- L'import depuis un appareil photo branché par câble (Nikon Z 5, PTP par GVFS) : la recherche dit où elle en est, mais reste lente ; à mesurer, l'appareil branché.
- Revue des lenteurs notées, et du lancement (environ 2 s).

## V1, après la bêta

- **RAW et JPEG en un seul élément** : une photo, ses fichiers, c'est le concept même (décidé le 31/12/2026 ; [05](05-architecture.md), « Une photo, ses fichiers »).

## Après la V1

- Rester en arrière-plan après la fermeture, pour rouvrir aussitôt : écarté pour l'instant (31/12/2026 ; GNOME n'a pas toujours d'icône de barre système, un disque resterait tenu). À revoir, en réglage éteint au départ.
- OneDrive (simple : lecture seule, dates, GPS, miniatures ; l'application à déclarer chez Microsoft), Google Drive (droit restreint, à faire vérifier par Google), Google Photos par son export Takeout (son interface ne laisse plus lire une photothèque depuis mars 2025).
- Partages Windows `\\serveur\…` et montages de KDE (kio-fuse), à essayer un peu avant.
- Lire les vidéos dans la vue en grand ; Live Photos.
- Pipette « Ceci est gris ».
- Coller, glisser des photos dans l'application ; les glisser au-dehors.
- Brouillon de courriel dans un compte relié ; tirages par un service.
- Partage suivi et synchronisation entre personnes ; sous-espaces.
- Web, mobile ; numérisation ; traces GPX ; musique du diaporama.
- Notes et étiquettes écrites par darktable ou digiKam.

## V2 : la sauvegarde des photos

- Copier ses photos sur un disque externe ou un disque du réseau, sans dépendre d'un service en ligne : incrémental, avec retour en arrière ; au besoin chiffré, pour un dépôt de longue durée chez un hébergeur. Le type reste à définir (demandé le 31/12/2026).

## V2 : les panoramas

- Assembler des photos en un panorama, dans l'application (demandé le 31/12/2026).
- Les fichiers `.pto` de Hugin : les reconnaître, et réunir le panorama, son `.pto` et ses photos, comme une version et ses originaux.

## Abandonné

- Le moteur en Rust : les mesures n'en montrent pas le besoin.
- Le banc d'essai des logiciels concurrents, prévu avant de développer.
- Le WebDAV sans Nextcloud : ni miniatures ni journal des changements.
- Les cases des documents 02 à 05 déjà faites ou tranchées depuis.
