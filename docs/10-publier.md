# Publier : les paquets

Décidé le 31/12/2026 : pas d'intégration continue ; les versions sortent quand la personne qui tient le projet le décide, faites sur ses machines et déposées dans « Releases » sur GitHub. **Deux fichiers seulement** : un installeur pour Windows 11, une AppImage pour Linux.

## Linux : pourquoi une AppImage

| | Pour | Contre |
|---|---|---|
| **AppImage** | un fichier, toutes les distributions (GNOME, KDE), sans mot de passe ni dépôt ; notre Python et notre Qt dedans ; aucun bac à sable | n'entre pas seule dans le menu ; ne se met pas à jour seule |
| Flatpak | dans la logithèque, mises à jour comprises | bac à sable : l'application doit voir tous les disques, leur identité, les téléphones montés, prêter des fichiers aux autres programmes. Il faudrait lui ouvrir presque tout, et tout essayer de nouveau |
| Snap | installé d'office sous Ubuntu | même bac à sable ; peu présent ailleurs |
| `.deb` | naturel sous Debian et Ubuntu | une famille seulement ; Python et PySide6 y diffèrent d'une version à l'autre |
| `pip` | rien à fabriquer | un terminal : pas pour ce public |

L'AppImage est donc le moindre travail pour le plus de machines, et ne change rien au comportement de l'application. Ses deux manques se comblent chez nous : au premier lancement, elle propose de se mettre dans le menu (ce que fait déjà `tools/install_desktop.py`) ; l'application dit qu'une nouvelle version est là. À revoir après la bêta : Flatpak, pour être trouvée dans les logithèques.

**Le démarrage, à mesurer avant de décider** : une AppImage est un disque compressé, lu à la demande, pas déballé en entier ; le premier lancement est plus long. Si l'écart avec l'application installée se sent (plus d'une seconde ici), on la livre moins compressée, ou l'on prend autre chose.

À surveiller : la fabriquer sur une distribution ancienne (la glibc de la machine de fabrication est la plus ancienne acceptée) ; prendre le lanceur récent, qui ne demande pas `libfuse2`, absente d'Ubuntu ; le poids (Qt, OpenCV).

## Windows 11

Un installeur ordinaire (PyInstaller pour rassembler, Inno Setup pour installer), pour la personne seule, sans droits d'administrateur. **Il se fabrique sous Windows** : pas depuis Linux. Sans signature payante, Windows avertit au premier lancement : à expliquer dans la page.

Machine : un des Windows installés en double amorçage, pour les essais seulement. L'application n'y a jamais été lancée. À essayer d'abord : lecteurs et leur numéro de série, corbeille, chemins longs et accents, trousseau, courriel, presse-papiers.

## Avant chaque version

Les tests verts sur les deux systèmes ; l'installation essayée sur une machine sans Python ; un univers de la version d'avant ouvert sans perte ; les notes de version en français simple ; l'empreinte SHA-256 des deux fichiers.
