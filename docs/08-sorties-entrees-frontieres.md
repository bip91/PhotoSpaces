# Sorties, entrées, frontières (réflexion en cours)

Ouvert le 31/12/2026. On définit le besoin et les processus ; **rien n'est décidé ni codé**, sauf mention contraire. Ce document précise A12 et A17 ([05](05-architecture.md), « Les frontières d'un espace »), qui disent « calque » là où l'on dit ici « filtre ». Vocabulaire : [glossaire](00-glossaire.md), à compléter quand les mots seront validés.

## Les cas

| Cas | Ce qui passe | Ce qu'on produit | Emballage | Durée |
| --- | --- | --- | --- | --- |
| **Sortir** | | | | |
| Photos à un ami, sur une clé | l'image | JPEG réduit ou plein | dossier, zip, courriel | une fois |
| Tirages chez le photographe | l'image | JPEG au format du tirage | un fichier par tirage | une fois |
| Livre chez un imprimeur (Photoweb, Cheerz, CEWE…) | image, légendes, titres | pages, couverture | PDF, ou photos dans l'ordre | une fois |
| PDF, impression chez soi | image, légendes, titres | pages | PDF, papier | une fois |
| Page Web | image, légendes, titres | images et texte | dossier, zip | une fois |
| Retoucher ailleurs | le fichier, la retouche | fichier et `.xmp` | dossier | une fois |
| Tout reprendre, quitter l'application | tout | fichiers et description | dossier | une fois |
| **Partager** | | | | |
| Album « Famille » | image, noms, dates | photos et fiches | paquet PhotoSpaces | suivi |
| Cercle de généalogie | image, noms des personnes décédées | photos et fiches | paquet PhotoSpaces | suivi |
| Assistant extérieur (existe : `photospaces/mcp`) | nombres ou fiches, jamais l'image | texte | réponse | tant que l'accord dure |
| **Faire entrer** | | | | |
| Carte, téléphone | les fichiers | éléments | dossier | une fois |
| Photos reçues d'un proche | les fichiers, ses mots en propositions | éléments | dossier, zip | une fois |
| Picasa, Google Takeout | fichiers, albums, noms | éléments, collections | leur format | une fois |
| Contributions de la famille | légendes, noms, à valider | propositions | paquet PhotoSpaces | suivi |

## Le processus de sortie

```mermaid
flowchart TD
    C["Collection<br/>cochées, album, vue"] --> R["1. Réunir"]
    R -->|ne pas partager, disque absent,<br/>rien à produire| K["Reste de côté,<br/>avec la raison"]
    R --> M["2. Montrer<br/>ce qui sort, ce qui reste, la taille"]
    K --> M
    M --> OK{"Accord de<br/>la personne ?"}
    OK -->|non| FIN["Rien n'est écrit"]
    OK -->|oui| P["3. Produire<br/>objet par objet"]
    T["Données de travail<br/>visages, dates, recette"] -.->|servent, ne sortent pas| P
    F["Filtre"] -->|ce qui peut sortir| P
    B["Cahier des charges,<br/>format, gabarit"] -->|ce qu'il faut obtenir| P
    P --> E["4. Emballer<br/>sous un nom provisoire"]
    E --> V{"5. Contrôler<br/>rien hors du filtre ?"}
    F --> V
    V -->|non| X["Tout est retiré,<br/>et on le dit"]
    V -->|oui| D["6. Déposer<br/>dossier, clé, zip, imprimante"]
    D --> N["7. Noter<br/>quoi, quand, pour qui"]
```

**Le filtre est appliqué dans la production**, sur ce qu'elle rend. Elle peut se servir, le temps du travail, d'une donnée qui ne sortira pas : la zone des visages pour ne pas couper une tête, la date pour l'ordre, la recette de retouche pour aplatir. Chaque production déclare donc deux listes : ce dont elle **se sert** et ce qu'elle **rend**. Le filtre porte sur la seconde.

Comme elle voit plus que ce qui sort, l'étape 5 relit le résultat : pas d'en-tête EXIF ou XMP dans les images, pas de nom refusé dans les textes ni dans les noms de fichiers.

## Le processus d'entrée

```mermaid
flowchart TD
    S["Source<br/>carte, téléphone, dossier, zip"] --> I["1. Inventorier<br/>sans rien copier"]
    I --> Q{"2. Reconnaître<br/>déjà dans la photothèque ?"}
    Q -->|oui| DJ["Un fichier de plus de la même photo,<br/>ou rien à faire"]
    Q -->|non| L["3. Lire<br/>selon le format : en-têtes, Picasa, Takeout, paquet"]
    L --> G{"4. Filtre<br/>pour chaque nature de donnée"}
    G -->|accepter| A["Entre tel quel"]
    G -->|proposer| PR["Attend la réponse<br/>de la personne"]
    G -->|refuser| Z["Ignoré, et on le dit"]
    A --> W["5. Montrer<br/>ce qui entre, ce qui est proposé"]
    PR --> W
    Z --> W
    DJ --> W
    W --> O{"Accord ?"}
    O -->|non| FI["Rien ne change"]
    O -->|oui| CO["6. Copier et vérifier,<br/>ou lire sur place"]
    CO --> U["7. Enregistrer<br/>une opération, annulable"]
    U --> J["8. Noter<br/>d'où cela vient, quand"]
```

## Le partage suivi

Une sortie et une entrée de chaque côté, répétées. Rien n'est partagé « en direct » : chacun garde sa copie et reste maître de ses photos ([01](01-expression-de-besoin.md), principe 5).

```mermaid
sequenceDiagram
    participant M as Ma photothèque
    participant F as Frontière « Famille »
    participant S as Photothèque de ma fille
    M->>F: album « Famille », filtre : image, noms, dates
    F->>S: paquet n° 1
    S->>S: son filtre d'entrée accepte ou propose
    Note over M,F: une photo s'ajoute à l'album
    F->>M: une nouvelle photo à envoyer, d'accord ?
    M->>F: oui
    F->>S: paquet n° 2, seulement ce qui a changé
    S->>F: elle propose un nom, une légende
    F->>M: proposition, à valider
    Note over M,S: retirer une photo ne peut être qu'une demande
```

## Ce qui est commun, ce qui ne l'est pas

| | Sortie | Entrée | |
| --- | --- | --- | --- |
| Montrer, demander l'accord, pouvoir arrêter | oui | oui | **commun** |
| Filtre par nature de donnée | passe ou refusé | accepté, proposé ou refusé | **commun**, une réponse de plus à l'entrée |
| Emballage | dossier, zip, paquet | dossier, zip, paquet | **commun** pour ces trois ; PDF, papier et Web ne se relisent pas |
| Lieu | destination | source | **commun** (à voir : les points d'accès, `core/access`) |
| Ne jamais écraser, vérifier, noter | oui | oui | **commun** |
| Le cœur du travail | **produire** : de nos objets vers une forme | **lire** : d'une forme vers nos objets | différent : lire Picasa n'est l'inverse d'aucune production |
| Reconnaître ce qu'on a déjà | seulement en partage suivi | toujours | différent |
| Le risque | en dire trop | croire trop vite | différent |
| Revenir en arrière | impossible une fois parti | une opération, annulable | différent : l'accord pèse plus à la sortie |

D'où une enveloppe commune, l'**échange** (réunir ou inventorier, montrer, accord, faire, contrôler, noter), et deux cœurs distincts. Le paquet PhotoSpaces est le seul cas où produire et lire sont exactement inverses.

## Les objets

```mermaid
classDiagram
    class Frontiere {
        nom
        destinataire
        sens
        ce qui est passé
    }
    class Echange {
        montrer()
        faire()
        controler()
        noter()
    }
    class Filtre {
        natures permises
        reponse(nature)
    }
    class Production {
        se sert de
        rend
        produire(objet)
    }
    class CahierDesCharges {
        proportions, pixels
        couleurs, marges
        poids, pages
    }
    class Emballage {
        ouvrir()
        ajouter()
        fermer()
    }
    Frontiere --> Echange : répète
    Frontiere --> Filtre : un par sens
    Echange <|-- Sortie
    Echange <|-- Entree
    Echange --> Filtre
    Echange --> Emballage
    Sortie --> Production
    Sortie --> CahierDesCharges
    Entree --> Lecteur
    Production <|-- ImageAplatie
    ImageAplatie <|-- Tirage
    Production <|-- FichierTelQuel
    Production <|-- PagesComposees
    Production <|-- Fiche
    Lecteur <|-- LecteurFichiers
    Lecteur <|-- LecteurPicasa
    Lecteur <|-- LecteurTakeout
    Lecteur <|-- LecteurPaquet
    Emballage <|-- Dossier
    Emballage <|-- Zip
    Emballage <|-- Pdf
    Emballage <|-- Papier
    Emballage <|-- Paquet
```

- **Collection** : *quelles* photos. Une expression, comme partout (A14). « Ne pas partager », marque posée sur une photo, est une condition toujours ajoutée à la sortie.
- **Filtre** : *quelle nature* de données (image, fichier, date, noms des personnes, lieux, position GPS, légende, commentaire, note…). Ce qu'il ne nomme pas ne passe pas. Une nature peut porter une condition : « noms des personnes, seulement décédées ». Un lien ne passe que si ses deux bouts et lui-même passent.
- **Image ou fichier** : deux natures distinctes. Le fichier emporte tout ce qu'il contient ; l'image est la photo telle qu'on la voit, retouches comprises. Qui laisse passer l'image et non le fichier obtient forcément une photo aplatie, sans métadonnées.
- **Production** : *ce que devient* chaque objet.
- **Cahier des charges** : *ce que demande le destinataire* (un service d'impression, un courriel, une imprimante). Une donnée par destinataire, pas du code. Le filtre l'emporte sur lui.
- **Emballage**, puis **destination** : le même zip va sur une clé, dans « Sorties » ou dans un message.
- **Frontière** : l'échange qu'on garde et qu'on répète. Un export ponctuel est un échange sans frontière gardée.

Aujourd'hui, `presentation/outputs` mélange ces rôles : `OutputLayer` est une ébauche de filtre (avec une expression, qui revient à la collection), `PdfOutput` et `WebOutput` font la production et l'emballage. Le PDF et la page Web perdent aussi le profil de couleurs de la photo : la production d'image aplatie doit convertir en sRGB.

## Formats, gabarits, cahiers des charges

Trois choses à ne pas confondre :

| | Dit | Exemples |
| --- | --- | --- |
| **Format** | la taille du support | 10 × 15, 15 × 20, A4 couché, livre carré 21 × 21 |
| **Gabarit** | la disposition | livre (existe : `PageTemplate`), planche de vignettes, une photo par page ; page Web en galerie ou en récit |
| **Cahier des charges** | les exigences du destinataire | sRGB, 300 points par pouce, 3 mm de coupe, couverture à part |

Un cahier des charges offre des formats ; un gabarit s'adapte à un format.

Tirages, à 300 points par pouce :

| Format (cm) | Pixels | Une photo 3 × 2 | Une photo 4 × 3 |
| --- | --- | --- | --- |
| 10 × 15 | 1181 × 1772 | entière | à couper |
| 13 × 18 | 1535 × 2126 | à couper un peu | à couper un peu |
| 15 × 20 | 1772 × 2362 | à couper | entière |
| 20 × 30 | 2362 × 3543 | entière | à couper |

Quand le format ne va pas : couper en gardant les visages dans le cadre, ou laisser des bandes blanches. Les photos qui posent problème (tête coupée, trop peu de pixels) sont montrées avant d'écrire.

**Services d'impression**, trois niveaux : préparer un dossier prêt à déposer ; préparer un livre à leur format ; commander par leur interface, quand elle existe. Exigences à relever chez chacun avant de les écrire.

## Questions ouvertes

1. **La trace** d'une sortie ponctuelle : la garder (« déjà envoyé à Paul le 3 mai ») ou non ?
2. **Les vidéos** : pas encore aplaties, et leurs métadonnées peuvent dire le lieu. De côté en attendant ?
3. **La source et la destination** : le même objet que les points d'accès, ou un voisin ?
4. **« Assistant extérieur »** : son accord (`mcp/permission`) est déjà une frontière avec un filtre. Le reprendre dans ce modèle ?
5. **Les commentaires** : ils remplacent aujourd'hui une légende absente dans les sorties. Les en retirer ?
