# Publier : les paquets

Décidé le 31/12/2026 : pas d'intégration continue ; les versions sortent quand la personne qui tient le projet le décide, faites sur ses machines et déposées dans « Releases » sur GitHub. **Deux fichiers seulement** : un installeur pour Windows 11, une AppImage pour Linux. La première version, 0.9.0, est pour Linux seul (décidé le 31/12/2026).

## Linux : pourquoi une AppImage

| | Pour | Contre |
|---|---|---|
| **AppImage** | un fichier, toutes les distributions (GNOME, KDE), sans mot de passe ni dépôt ; notre Python et notre Qt dedans ; aucun bac à sable | n'entre pas seule dans le menu ; ne se met pas à jour seule |
| Flatpak | dans la logithèque, mises à jour comprises | bac à sable : l'application doit voir tous les disques, leur identité, les téléphones montés, prêter des fichiers aux autres programmes. Il faudrait lui ouvrir presque tout, et tout essayer de nouveau |
| Snap | installé d'office sous Ubuntu | même bac à sable ; peu présent ailleurs |
| `.deb` | naturel sous Debian et Ubuntu | une famille seulement ; Python et PySide6 y diffèrent d'une version à l'autre |
| `pip` | rien à fabriquer | un terminal : pas pour ce public |

L'AppImage est donc le moindre travail pour le plus de machines, et ne change rien au comportement de l'application. Ses deux manques se comblent chez nous : au premier lancement, elle propose de se mettre dans le menu (`core/menuentry` ; aussi dans « Réglages », « Démarrage » ; déplacée, elle corrige le menu dès qu'on l'ouvre de sa nouvelle place) ; l'application dit qu'une nouvelle version est là. À revoir après la bêta : Flatpak, pour être trouvée dans les logithèques.

**La fabriquer** : `packaging/appimage.sh` (demande docker). Dans un conteneur Ubuntu 24.04, la plus ancienne acceptée (décidé le 31/12/2026 ; Debian 12 est laissée de côté), PyInstaller réunit l'application (`packaging/photospaces.spec`), puis le tout est compressé derrière le lanceur officiel, qui ne demande pas `libfuse2` (version datée, empreinte vérifiée). `photospaces --check` dit ce qui manquerait dans le paquet ; essayé dans une Ubuntu 24.04 et une Fedora sans Python.

**Le démarrage, mesuré le 31/12/2026** (photothèque vide, sans carte graphique ; médiane de 3) :

| | Poids | Après un redémarrage | Lancements suivants |
|---|---|---|---|
| Installée dans un dossier | 540 Mo | 5,1 s | 1,0 s |
| AppImage, très compressée | 165 Mo | 4,4 s | 2,2 s |
| AppImage, peu compressée | 209 Mo | 4,4 s | 2,1 s |
| AppImage, sans compression | 528 Mo | 6,4 s | 1,6 s |

Au-dessus de la seconde d'écart fixée : son disque est démonté à chaque fermeture, tout est relu à chaque lancement ; la compression n'y change presque rien. **Accepté** (31/12/2026) : ce n'est qu'au lancement. Pas d'installation qui se déballe : deux copies de versions différentes sur le même ordinateur, on ne saurait plus laquelle est ouverte.

En mesurant : OpenCV se chargeait à chaque lancement, pour savoir s'il était là ; corrigé.

## Windows 11

Un installeur ordinaire (PyInstaller pour rassembler, Inno Setup pour installer), pour la personne seule, sans droits d'administrateur. **Il se fabrique sous Windows** : pas depuis Linux. Sans signature payante, Windows avertit au premier lancement : à expliquer dans la page.

Machine : un des Windows installés en double amorçage, pour les essais seulement. L'application n'y a jamais été lancée. À essayer d'abord : lecteurs et leur numéro de série, corbeille, chemins longs et accents, trousseau, courriel, presse-papiers.

## Le nom

**PhotoSpaces** partout (décidé le 31/12/2026) : menu, fenêtre, fichier. « Photothèque » reste le mot courant pour ce qu'elle tient, et la retrouve dans le menu (`GenericName`, `Keywords`).

## Le numéro

Majeur.Mineur.Correction : 0.9.0 pour la bêta, puis 0.9.1…, 1.0.0. Il s'écrit à un seul endroit, `src/photospaces/__init__.py` ; l'Aide, le nom de l'AppImage et l'assistant extérieur le lisent là.

## Publier une version, et ce qui se passe chez les gens

1. Changer le numéro, écrire ce qui change en français simple dans `docs/versions/<numéro>.md`, refaire les images du manuel si l'écran a changé (`tools/manual_pictures.py`), enregistrer, puis `packaging/publish.sh` : les tests, l'AppImage, sa vérification, puis l'étiquette `v0.9.0` après « oui ».
2. Sur GitHub, déposer le fichier (**toujours** `PhotoSpaces-x86_64.AppImage`, sans numéro : c'est ce nom que l'application cherche), coller le texte de `docs/versions`, publier, sans cocher « pre-release » : le lien « Télécharger » du README mène à la dernière version qui n'en est pas une. « Publiée » veut dire cela : une « Release » de GitHub sur laquelle on a cliqué « Publish ». Avant, personne ne la voit : ni un brouillon ni une étiquette seule ne sont proposés (une « pre-release », si).
3. Chaque application regarde une fois par jour (« Réglages », « Internet » : « Jamais »), propose la nouvelle une seule fois, et après « Mettre à jour » : copie les noms, albums et retouches ; télécharge ; compare l'empreinte à celle que donne GitHub ; lance la nouvelle pour lui demander son numéro ; garde l'ancienne (« Y revenir… ») ; prend sa place, sous le même nom de fichier. À la moindre erreur, rien n'est remplacé.

L'empreinte protège d'un fichier abîmé, pas d'un compte GitHub volé : une signature à nous reste à faire. Sous Windows, et depuis le code, l'application ouvre seulement la page (`core/releases.Installation` ; l'installeur Windows en sera une autre dérivée).

## Avant chaque version

Les tests verts sur les deux systèmes ; l'installation essayée sur une machine sans Python ; un univers de la version d'avant ouvert sans perte ; les notes de version en français simple ; l'empreinte SHA-256 des deux fichiers.
