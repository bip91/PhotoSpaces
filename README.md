<p align="center"><img src="src/photospaces/quick/icons/photospaces.svg" width="96" alt=""></p>
<h1 align="center">PhotoSpaces</h1>
<p align="center"><b>Vos photos, rangées et retrouvées sur votre ordinateur. Simple, en français, libre.</b><br>
Pour celles et ceux qui aimaient Picasa.</p>

<p align="center">
<a href="https://github.com/bip91/PhotoSpaces/releases/latest"><b>Télécharger</b></a> ·
<a href="docs/manuel/README.md">Le manuel</a> ·
<a href="https://github.com/bip91/PhotoSpaces/issues/new/choose">Signaler un problème</a>
</p>

![L'écran principal : les photos jour par jour, la recherche en haut, les actions en bas](docs/manuel/images/grille.png)

> **Version d'essai (0.9), pour Linux.** Gardez, comme toujours, une copie de vos photos sur un autre disque. Windows 11 viendra ensuite.

## Ce qu'elle promet

- **Vos photos ne sont jamais modifiées.** Une retouche, un nom, un lieu sont notés à part.
- **Rien n'est perdu par erreur.** « Annuler » revient en arrière ; la corbeille rend ce qu'on y met. Seul « Vider la corbeille » est définitif.
- **Vos photos restent chez vous.** Ni compte, ni publicité, ni statistiques. Une photo ne part que si vous l'envoyez.

## Ce qu'on y fait

| | |
| --- | --- |
| **Retrouver** | par date, dossier, personne, lieu, événement, objet ; ou en l'écrivant : « ! les photos de Lucie à Cancale en 2024 » |
| **Ranger** | des albums, des étoiles, des commentaires ; les visages reconnus sur votre ordinateur, que vous nommez |
| **Retoucher** | recadrer, redresser, éclaircir, corriger d'un clic ; revenir à l'original quand on veut |
| **Montrer** | diaporama, livre, PDF, impression, page Web |
| **Envoyer** | par courriel, sur une clé, par un lien ; sans le lieu, ni les noms, ni la date |
| **Reprendre** | le travail fait dans Picasa ; les photos d'une carte, d'un téléphone, d'un Nextcloud |

Elle lit les JPEG, PNG, WebP et TIFF, les photos d'iPhone (HEIC) et les fichiers RAW. Les vidéos se rangent et se cherchent avec les photos ; c'est le lecteur de l'ordinateur qui les joue.

| Retoucher | Retrouver par épisodes |
| --- | --- |
| ![Recadrer et corriger une photo](docs/manuel/images/retouche.png) | ![Les photos par voyage et par fête](docs/manuel/images/episodes.png) |

*Les images d'exemple sont des dessins.*

## L'installer, sous Linux

Il faut un ordinateur 64 bits (Intel ou AMD) et un système de 2024 ou plus récent : Ubuntu 24.04, Linux Mint 22, Fedora 40, Debian 13, ou après.

1. Ouvrez **[la dernière version](https://github.com/bip91/PhotoSpaces/releases/latest)** et cliquez, en bas, sur `PhotoSpaces-x86_64.AppImage` (environ 170 Mo). C'est un seul fichier : gardez-le où vous voulez, par exemple dans votre dossier personnel.
2. Clic droit sur le fichier, « Propriétés », et autorisez-le à s'exécuter **comme un programme** (selon le système, dans « Permissions »).
3. Double-cliquez dessus. Elle propose de se mettre dans le menu des applications, et de vous guider pour les premiers gestes.

Ou dans un terminal :

```bash
chmod +x PhotoSpaces-x86_64.AppImage
./PhotoSpaces-x86_64.AppImage
```

**Les nouvelles versions** : l'application regarde une fois par jour s'il y en a une, et demande avant de se mettre à jour.

**Pour la retirer** : « Réglages », « Démarrage », « Retirer du menu », puis supprimez le fichier. Vos noms, albums et retouches restent dans `~/.local/share/photospaces` ; vos photos n'ont pas bougé.

## Ce qui passe par Internet

L'application marche sans Internet. Elle demande une fois par jour à GitHub s'il existe une nouvelle version, sans rien dire de vous (« Réglages », « Internet », « Jamais » l'arrête). Le reste ne part que si vous le demandez : la carte et la recherche d'un lieu (OpenStreetMap), le téléchargement de quoi reconnaître visages et objets, vos envois. [Le détail](docs/manuel/8-en-cas-de-souci.md#ce-qui-sort-de-lordinateur).

## Un problème, une idée ?

[Dites-le ici](https://github.com/bip91/PhotoSpaces/issues/new/choose), avec vos mots. Cette page est publique : **n'y mettez ni photo personnelle ni nom de famille.**

## Pour qui veut regarder dedans

Python 3.12, Qt Quick (PySide6), SQLite. [Lancer le code, les documents de conception, contribuer](CONTRIBUTING.md).

Licence : [GPL, version 3 ou suivante](LICENSE).

---

**In English.** PhotoSpaces is a local photo library for Linux, in the spirit of Picasa, made for people who are not at ease with computers. It never alters your photos, needs no account, and recognises faces on your own machine. The interface is in French only for now.
