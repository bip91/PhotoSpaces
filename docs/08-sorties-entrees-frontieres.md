# Sorties, entrées, frontières (réflexion en cours)

Ouvert le 31/12/2026. On définit le besoin et les processus ; **rien n'est codé** ; ce qui est décidé est listé à la fin. Ce document précise A12 et A17 ([05](05-architecture.md), « Les frontières d'un espace »), qui disent « calque » là où l'on dit ici « filtre ». Vocabulaire : [glossaire](00-glossaire.md), à compléter quand les mots seront validés.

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
| **Synchroniser** | | | | |
| Sauvegarde sur un autre disque | tout | fichiers tels quels | dossier | suivi, un seul sens |
| Mes deux ordinateurs | tout | opérations du journal, fichiers | paquet | suivi, deux sens |
| Fichiers `.xmp` à côté des photos (existe : `core/sidecar`) | retouches, plus tard notes et noms | `.xmp` | à côté de la photo | suivi, deux sens |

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

## La synchronisation

Ce n'est pas un troisième cœur : c'est **une sortie et une entrée, plus une mémoire**. La mémoire dit où l'on en était la dernière fois ; sans elle, on ne sait pas distinguer « ajouté ici » de « supprimé là-bas ».

```mermaid
flowchart TD
    ME["Mémoire<br/>le dernier état commun"] --> CP["1. Comparer<br/>ici, là-bas, la dernière fois"]
    ICI["Ici"] --> CP
    LA["Là-bas"] --> CP
    CP -->|changé ici seulement| SO["Sortie"]
    CP -->|changé là-bas seulement| EN["Entrée"]
    CP -->|changé des deux côtés| CF["Divergence<br/>montrée, jamais tranchée seule"]
    CP -->|supprimé d'un côté| SU["Demandé,<br/>jamais propagé d'office"]
    SO --> NM["2. Noter le nouvel état commun"]
    EN --> NM
    CF -->|réponse de la personne| NM
    SU -->|réponse de la personne| NM
    NM --> ME
```

Deux situations à ne pas confondre :

- **chez la même personne** (deux ordinateurs, un disque de sauvegarde, les `.xmp`) : tout passe, et ce qui vient de l'autre côté est sa propre parole ;
- **entre deux personnes** (partage suivi) : le filtre choisit, et ce qui vient de l'autre est une proposition.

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

D'où une enveloppe commune, l'**échange** (réunir ou inventorier, montrer, accord, faire, contrôler, noter), et deux cœurs distincts, que la synchronisation compose. Le paquet PhotoSpaces est le seul cas où produire et lire sont exactement inverses.

## Le noyau

Les objets que tous les cas emploient. Tout le reste en est une dérivée, ajoutée quand un cas la demande.

```mermaid
classDiagram
    class Frontiere {
        nom
        mémoire
        ouverte, suspendue, fermée
    }
    class Interlocuteur {
        qui
        comment on en est sûr
    }
    class Protection {
        chiffrer()
        vérifier()
    }
    class Echange {
        montrer()
        demander l'accord()
        faire()
        contrôler()
        noter()
    }
    class Filtre {
        réponse(nature, objet)
    }
    class Collection {
        les photos
    }
    class Lieu {
        lire()
        déposer()
    }
    class Trace {
        quoi, quand, avec qui
    }
    Echange --> Frontiere : passe par
    Frontiere --> Interlocuteur
    Frontiere --> Filtre : un par sens
    Frontiere --> Protection
    Echange --> Collection
    Echange --> Lieu
    Echange --> Trace : laisse
    Echange <|-- Sortie
    Echange <|-- Entree
    Echange <|-- Synchronisation
    Echange <|-- Service
    Synchronisation o-- Sortie
    Synchronisation o-- Entree
```

- **Frontière** : tout échange en passe une ; c'est elle, et elle seule, qui porte le filtre et la sécurité. Un export ponctuel passe une frontière **éphémère**, faite pour lui ; un partage, une frontière **gardée**, avec sa mémoire. Aucun code n'a donc de chemin pour sortir ou entrer sans elle.
- **Échange** : l'enveloppe commune, une seule écriture de l'accord, de l'arrêt, du contrôle et de la trace.
- **Lieu** : d'où cela vient, où cela va (dossier, clé, imprimante, plus tard un service). Voisin des points d'accès (`core/access`), qui servent à *travailler sur place* ; un lieu sert à *passer*.

Autour, trois familles qui ne se connaissent pas entre elles :

```mermaid
classDiagram
    direction LR
    class Production {
        se sert de
        rend
        produire(objet)
    }
    class Emballage {
        supports acceptés
        ouvrir()
        ajouter()
        fermer()
    }
    class Lecteur {
        reconnaît(source)
        lire()
    }
    class Gabarit {
        support : pages ou Web
        disposition
    }
    class CahierDesCharges {
        formats
        pixels, couleurs, marges
        poids, pages
    }
    Sortie --> Production
    Sortie --> Emballage
    Entree --> Emballage
    Entree --> Lecteur
    Production --> CahierDesCharges : satisfait
    PagesComposees --> Gabarit : suit
    Production <|-- ImageAplatie
    Production <|-- FichierTelQuel
    Production <|-- PagesComposees
    Production <|-- Fiche
    ImageAplatie <|-- Tirage
```

Comment ils se parlent, pour toute sortie :

```mermaid
sequenceDiagram
    actor P as Personne
    participant E as Sortie
    participant C as Collection
    participant F as Frontière
    participant R as Production
    participant B as Emballage
    participant L as Lieu
    P->>E: Partager, ces photos, là
    E->>C: lesquelles ?
    C-->>E: les photos, et celles de côté
    E->>F: ce que la production rend passe-t-il ?
    F-->>E: oui, non, à quelle condition
    E-->>P: voici ce qui sort et ce qui reste
    P->>E: d'accord
    loop chaque photo ou page
        E->>R: produis
        R-->>E: ce qui est permis, au format demandé
        E->>B: ajoute
    end
    E->>F: le paquet fini est-il conforme ?
    E->>L: dépose
    E-->>P: c'est prêt
```

Ce que dit chaque objet :

- **Collection** : *quelles* photos. Une expression, comme partout (A14). « Ne pas partager », marque posée sur une photo, est une condition toujours ajoutée à la sortie.
- **Filtre** : *quelle nature* de données (image, fichier, date, noms des personnes, lieux, position GPS, légende, commentaire, note…). Ce qu'il ne nomme pas ne passe pas. Une nature peut porter une condition : « noms des personnes, seulement décédées ». Un lien ne passe que si ses deux bouts et lui-même passent.
- **Image ou fichier** : deux natures distinctes. Le fichier emporte tout ce qu'il contient ; l'image est la photo telle qu'on la voit, retouches comprises. Qui laisse passer l'image et non le fichier obtient forcément une photo aplatie, sans métadonnées.
- **Production** : *ce que devient* chaque objet.
- **Cahier des charges** : *ce que demande le destinataire* (un service d'impression, un courriel, une imprimante). Une donnée par destinataire, pas du code. Le filtre l'emporte sur lui.
- **Emballage**, puis **lieu** : le même zip va sur une clé, dans « Sorties » ou dans un message.

Aujourd'hui, `presentation/outputs` mélange ces rôles : `OutputLayer` est une ébauche de filtre (avec une expression, qui revient à la collection), `PdfOutput` et `WebOutput` font la production et l'emballage. Le PDF et la page Web perdent aussi le profil de couleurs de la photo : la production d'image aplatie doit convertir en sRGB.

## Formats, gabarits, cahiers des charges

Trois choses à ne pas confondre :

| | Dit | Exemples |
| --- | --- | --- |
| **Format** | la taille du support | 10 × 15, 15 × 20, A4 couché, livre carré 21 × 21 |
| **Gabarit** | la disposition, pour un support : **pages** ou **Web** | pages : livre (existe : `PageTemplate`), planche de vignettes, une photo par page ; Web : galerie, récit |
| **Cahier des charges** | les exigences du destinataire | sRGB, 300 points par pouce, 3 mm de coupe, couverture à part |

Le gabarit dit donc son support, et le support les emballages possibles : un gabarit de pages donne un PDF, un tirage papier ou le livre d'un imprimeur, sans être refait ; un gabarit Web donne un dossier ou un zip. Choisir un gabarit suffit : l'emballage n'est demandé que s'il en reste plusieurs. Un cahier des charges offre des formats ; un gabarit s'adapte à un format.

Tirages, à 300 points par pouce :

| Format (cm) | Pixels | Une photo 3 × 2 | Une photo 4 × 3 |
| --- | --- | --- | --- |
| 10 × 15 | 1181 × 1772 | entière | à couper |
| 13 × 18 | 1535 × 2126 | à couper un peu | à couper un peu |
| 15 × 20 | 1772 × 2362 | à couper | entière |
| 20 × 30 | 2362 × 3543 | entière | à couper |

Quand le format ne va pas : couper en gardant les visages dans le cadre, ou laisser des bandes blanches. Les photos qui posent problème (tête coupée, trop peu de pixels) sont montrées avant d'écrire.

**Services d'impression**, trois niveaux : préparer un dossier prêt à déposer ; préparer un livre à leur format ; commander par leur interface, quand elle existe. Exigences à relever chez chacun avant de les écrire.

## Droits d'accès ou frontière

Dans openspaces, la frontière est une **autre façon de matérialiser les droits d'accès**, pas encore complètement étudiée (précisé le 31/12/2026).

| | Droits d'accès | Frontière |
| --- | --- | --- |
| Où est la règle | sur chaque objet, pour chaque personne | en un seul endroit, le passage |
| Quand on vérifie | à chaque lecture | au moment de passer |
| Ce que voit l'autre | l'objet lui-même, en partie caché | ce qui a passé, rien d'autre n'existe pour lui |
| Un oubli | l'objet reste visible | l'objet n'est pas passé |
| Retirer | immédiat | ne vaut que pour la suite |

Pour une photothèque locale, la frontière convient mieux : pas de serveur pour vérifier un droit à chaque lecture, et rien à régler photo par photo. À l'intérieur d'un univers, il n'y a donc **aucun droit** : la personne est chez elle.

### Le même filtre, à plusieurs endroits

Le **filtre** est un objet à part : il répond à « ce geste, sur cette nature, de cet objet : oui ou non ? ». Il ne sait pas où on l'applique. La **frontière** en tient un par sens. En local, le seul geste est « passer » ; sur un serveur s'y ajouteraient voir, modifier, commenter, et le filtre dirait alors ce que disent des droits.

| | En local | Sur un serveur (à réfléchir) |
| --- | --- | --- |
| Au cœur | rien : la personne est chez elle, tout est permis | deux possibilités, ci-dessous |
| À la frontière | un filtre par sens | le même |

Sur un serveur, deux intégrations possibles :

1. **le filtre dans le cœur** : chaque lecture et chaque écriture du moteur l'interroge ; tout le code du cœur doit alors y penser, et chaque compte, chaque recherche aussi ;
2. **la session est une frontière** : chaque personne connectée travaille derrière la sienne, le cœur ne connaît toujours aucun droit. C'est ce que fait déjà l'assistant extérieur (`mcp/session` : une copie lue, des réponses selon l'accord, des changements proposés).

Proposition : la seconde, à éprouver. Elle garde un seul point de contrôle, et le cœur identique en local et sur un serveur. Le point dur : un compte ou une recherche doit porter sur ce qui est visible, donc le filtre doit pouvoir devenir une expression de recherche (A14), pas seulement un tri après coup.

Un mot à éviter : « filtre vide ». Un filtre qui ne nomme rien ne laisse **rien** passer. À l'intérieur, en local, il n'y a pas de filtre du tout, ou, s'il en faut un, « Tout », dit explicitement.

**Pour le minimum** : `Filter` ne connaît ni la frontière ni la photothèque ; rien n'est branché dans le cœur.

Ce qui reste à étudier, et que le minimum ne doit pas empêcher : ce que l'autre peut faire de ce qu'il reçoit (lire, contribuer, repartager), les frontières internes entre espaces, une même personne vue par plusieurs frontières.

## Le strict minimum

Ce que construit la grappe 1, à étendre plus tard :

- **`Filter`** : l'ensemble des natures qui passent. Une question, « cette nature passe-t-elle ? », non par défaut.
- **`Border`** : un nom et un filtre. Les deux dans le cœur, sans rien dans l'univers.
- **Une seule porte** : toute sortie reçoit une frontière et ne rend que ce qu'elle laisse passer ; un test refuse une production dont une nature rendue n'est pas déclarée.
- **`Destination`** : `FolderDestination` et `ZipDestination`, dans le menu par le mécanisme commun, les dernières employées d'abord.
- **Deux frontières**, dans le code : « Photo seule » (l'image) pour envoyer et copier ; « Photo et légendes » (l'image, la légende, les titres) pour les PDF, impressions et pages Web.
- **Le contrôle** du résultat avant de le déposer.

Pas encore : l'interlocuteur, la protection, la mémoire, l'entrée, les conditions sur une nature, les filtres faits par la personne. Chacun a sa place dans le noyau ci-dessus et s'ajoute sans changer la question posée à la frontière.

## Copier, coller

Fait le 31/12/2026, premier morceau de la grappe 1. Le geste le plus simple doit rester simple : **Copier** (Ctrl+C) dans la photothèque, **Coller** dans un message, un dossier, un texte. Rien n'est demandé, mais ce qu'on colle a passé une frontière.

```mermaid
flowchart LR
  A[Photos cochées,<br/>sinon la photo courante] --> B[Production<br/>image aplatie, 1 600 px, sRGB]
  B --> C{Frontière<br/>avec ou sans<br/>le nom du fichier}
  C -->|relu : rien d'autre que l'image| D[Presse-papiers]
  C -->|dit plus que l'image| E[Refusé]
  D --> F[Coller : message, dossier, texte]
```

- **Jamais le fichier d'origine**, une image faite pour l'occasion. Elle garde son nom (« IMG_1234.jpg ») ; « Partager », « Copier sans les noms de fichiers » en fait « Photo 01.jpg »… : un nom de fichier peut dire qui, ou où. Deux frontières, « Photo et nom du fichier » et « Photo seule » : le nom est une nature du filtre.
- **Plusieurs formes à la fois** : le presse-papiers offre la même chose sous plusieurs formes, et qui colle prend celle qu'il connaît : des fichiers (Nautilus), une petite page avec les images dedans (un message ; vingt photos au plus), une image quand il n'y a qu'une photo (un dessin, un texte).
- **La simple liste de fichiers gâche les autres formes** (essayé le 31/12/2026) : Firefox n'en montre qu'un fichier à la page, LibreOffice empile les images au même endroit, SoftMaker colle les chemins en texte, donc les dossiers de la personne. Elle n'est offerte que s'il le faut : pas de portail (Windows, à essayer), ou plus de vingt photos. Les gestionnaires de fichiers passent par le portail, ou par la liste propre à GNOME.
- **Thunderbird ne colle pas de fichiers** (lu dans sa version 159, le 31/12/2026) : il ne les prend en pièces jointes que si on les y dépose à la souris. D'où la petite page, « Joindre à un courriel » (ci-dessous), et peut-être plus tard le glisser-déposer vers l'extérieur.
- Les vidéos, documents et photos d'un disque débranché restent de côté, et c'est dit en passant.
- Les copies sont dans le cache, sept jours : un message en cours ne les lit qu'à l'envoi.
- **Ce que contient le presse-papiers** : l'emplacement des fichiers, pas les fichiers ; qui colle va les lire. Il en va de même sous Windows, macOS et Linux (Qt traduit pour chacun).
- **Une application isolée** (snap, Flatpak : le Thunderbird d'Ubuntu) n'a le droit de lire ni notre cache, ni même `/tmp`, car elle a le sien. Les fichiers lui sont donc prêtés par le portail « FileTransfer » du système (`quick/lending`). La lecture a été vérifiée le 31/12/2026 depuis le snap de Thunderbird .

### Joindre à un courriel

Fait le 31/12/2026, première `Destination` avec le presse-papiers (`quick/destinations`, menées par `quick/sending.Sending` : fabriquer, passer la frontière, ranger, remettre). Un nouveau message s'ouvre dans la messagerie de la personne, les photos déjà jointes ; elle écrit à qui, et envoie : rien ne part sans elle.

- **Aucun moyen commun** : un lien « mailto: » ne joint rien. Chaque messagerie est un connecteur dérivé de `Mailer` (`quick/mailers`). La première fois, on demande « Où écrivez-vous vos courriels ? », puis on s'en souvient ; « Changer de messagerie… » se tape dans « Que faire ? ».

```mermaid
classDiagram
  Mailer <|-- Program : installé ici
  Mailer <|-- WebPage : dans le navigateur
  Mailer <|-- Account : à venir
  Program <|-- Thunderbird
  WebPage --> Link : Gmail, Outlook.com, les siens
```

| Sorte | Comment les photos arrivent | État |
| --- | --- | --- |
| `Program` | on lui donne les fichiers, en pièces jointes | Thunderbird sous Linux ; Outlook classique, Evolution, Geary, KMail : à essayer un par un |
| `WebPage` | un nouveau message s'ouvre, les photos attendent dans le presse-papiers : Ctrl+V | Gmail, Outlook.com ; vingt photos au plus |
| `Account` | on dépose un brouillon tout prêt dans le compte | à venir : relier le compte, garder l'accès en lieu sûr, avertir que les photos partent chez le service ; Google vérifie les applications qui créent des brouillons |

- **Un navigateur ne reçoit qu'un fichier** (Firefox 150, essayé le 31/12/2026) : si le presse-papiers contient des fichiers, la page n'en voit qu'un, et rien d'autre. `WebPage` n'y met donc que la petite page.
- **Isolé** (snap, Flatpak), Thunderbird reçoit les photos en prêt, lui seul, le temps de la session.
- **Trop lourd** : au-delà de 18 Mo, on demande d'abord.

### Dossier, clé, zip

Fait le 31/12/2026. « Partager » propose les derniers dossiers utilisés, « Dans un dossier, sur une clé… » et « Dans un seul fichier (zip)… ». Une fenêtre demande le nom et la taille, et dit ce qui part et ce qui reste de côté.

- **Un emballage** (`core/packaging`, `Package` : `FolderPackage`, `ZipPackage`) se remplit photo par photo, sous un nom provisoire ; il ne prend son nom qu'une fois complet, jamais par-dessus un autre. Arrêté, ou le disque plein, il ne laisse rien.
- **Les noms** : celui que la personne donne, puis un numéro dans l'ordre montré ; jamais ceux des fichiers.
- **Pas parmi les photos** : un dossier ouvert dans la photothèque est refusé, avec la raison.

### Envoyer par un lien

Pour beaucoup de photos, un courriel ne suffit plus : on dépose le zip chez un service, et on envoie un lien. Vu le 31/12/2026 :

| Service | Un logiciel peut-il y déposer ? |
| --- | --- |
| WeTransfer | non : accès fermé depuis 2022 |
| SwissTransfer | rien d'officiel trouvé ; gratuit et sans compte par le navigateur |
| Smash | oui, payant après l'essai, avec une clé |
| Nextcloud (Zaclys et d'autres hébergeurs) | **fait** : lien avec mot de passe et date de fin |
| Lufi (logiciel libre, plusieurs hébergeurs) | à vérifier ; chiffré dans le navigateur |

**Nextcloud, premier compte** (fait le 31/12/2026, essayé sur un Nextcloud 35 local, `tools/try_nextcloud.py`) :

- **Relier** : la personne donne l'adresse, puis son accord dans son navigateur. La photothèque ne voit jamais son mot de passe : le serveur lui en donne un à elle, gardé par le trousseau du système (`core/vault`), jamais dans un fichier. « Oublier un Nextcloud… » le rend.
- **Déposer** : un `Package` de plus (`CloudFolder`), rempli photo par photo dans « PhotoSpaces », sous un nom provisoire ; il prend son nom une fois complet, jamais par-dessus un autre. Un dossier plutôt qu'un zip : qui a le lien voit les photos, et peut aussi tout prendre d'un coup.
- **Le lien** a toujours une date de fin (un mois par défaut), et un mot de passe si on veut. Il est demandé au serveur avant le premier envoi : ce que l'hébergeur refuse se sait tout de suite.
- **Protégé** : https seulement, et jamais de redirection suivie avec le mot de passe.

**Le même compte sous deux formes** : une destination (ci-dessus) et un disque qu'on ouvre. Monté par le système (Fichiers de GNOME, « Autres emplacements »), un Nextcloud est déjà reconnu comme un volume ; par le compte relié, un dossier s'ouvre directement, avec les miniatures et les métadonnées du serveur (fait le 31/12/2026, `core/cloudfiles`, docs/05, « Points d'accès »).

**Un lien** (fait le 31/12/2026, `presentation/links`) : une page du Web qui prend des photos, sans accès pour un logiciel. Un seul objet pour toutes, rien en dur : un nom, une adresse, ce qu'on y apporte (un zip à déposer, ou des photos à coller dans un message), ce qu'il faut y faire, la taille la plus grande.

- **Livrés** comme des données (`data/links.json`) : Zaclys (envoi, album), SwissTransfer, Gmail, Outlook.com. L'album de Zaclys décompresse le zip lui-même.
- **La personne** en masque, en modifie, en ajoute (« Réglages », « Destinations »), par un formulaire ; chaque changement s'annule. Seul ce qu'elle a dit est gardé : une adresse livrée que nous corrigeons l'est aussi pour elle.
- **Une adresse à paramètre** : `{titre}` y devient le nom donné aux photos. Sans lui, le site n'apprend rien par l'adresse. En https seulement.
- **La photothèque prépare et ouvre** ; elle ne lit ni ne remplit la page, et n'emprunte pas la connexion du navigateur : ce serait prendre l'identité de la personne, et cela casserait au premier changement de la page. Le zip est aussi dans le presse-papiers : glisser ou coller, deux gestes que tout le monde connaît.

**À venir** : les liens donnés, à revoir et à retirer.

**Dans l'autre sens**, coller des photos dans un dossier ouvert est une entrée (grappe 4) : cela écrit dans les dossiers de photos, ce que la phase actuelle interdit.

## Les destinations, et le menu « Partager »

On partage vers beaucoup d'endroits, et la liste grandira : un dossier, une clé, un zip, un courriel, WhatsApp, un lien chiffré, un service d'impression, une autre photothèque. L'interface ne doit en nommer aucun.

**Une destination est un objet** qui dit ce qu'elle est (`Destination`, et une dérivée par sorte) :

- son nom et ses mots, pour être trouvée à la frappe ;
- son cahier des charges : la taille d'image et l'emballage qui lui conviennent ;
- ce qu'elle a besoin de demander, et rien de plus ;
- si elle passe par Internet, donc l'avertissement ;
- comment elle dépose.

**Le menu** suit la règle des autres (`Choices`, `Find`) : un champ en tête, les cinq destinations employées en dernier, puis le reste à la frappe. Une destination nouvelle y apparaît seule. Tant qu'il y en a cinq ou moins, toutes sont montrées.

**La destination se choisit d'abord**, la fenêtre s'y adapte : pour un courriel, la taille est déjà la bonne ; pour une clé, on ne demande pas le format. Une destination employée est gardée avec ses choix (« Clé USB de Paul », « Grande ») : c'est l'amorce d'une frontière gardée.

| Destination | Ce qu'elle suppose |
| --- | --- |
| Dossier, clé, zip | rien : grappe 1 |
| Courriel | fait : Thunderbird, Gmail, Outlook.com ; ~20 Mo au plus chez la plupart |
| WhatsApp et autres messageries | sur ordinateur, à vérifier : sans doute préparer les photos puis ouvrir l'application, à la personne de les y déposer ; sur un téléphone, le partage du système |
| Lien chiffré en ligne | un hébergeur (un Nextcloud, un service) ; les photos chiffrées **ici**, la clé dans le lien et jamais chez l'hébergeur ; une date de fin ; qui a le lien voit les photos |
| Service d'impression | un connecteur et un cahier des charges : grappe 2 |

**Une nouvelle destination** est la dernière ligne du menu, « Nouvelle destination… », et a son **propre écran** : un service demande une adresse, un compte, un essai, ce qui ne tient pas dans un menu ni dans la fenêtre d'envoi. On y choisit la sorte, puis on ne répond qu'à ses questions (chaque sorte dit les siennes), on essaie, on nomme. C'est surtout l'affaire de la personne qui installe. Un dossier, une clé, un zip n'en ont pas besoin : ils sont là d'office.

Les trois dernières lignes du tableau font sortir des images de l'ordinateur par Internet : toujours un accord explicite, et jamais proposées tant que la personne, ou celle qui l'installe, ne les a pas ajoutées.

## La sécurité, portée par la frontière

Le filtre répond à « qu'est-ce qui passe ? ». Il reste quatre questions, une par risque :

| Question | Le risque | Ce que fait la frontière |
| --- | --- | --- |
| **Qui est en face ?** | envoyer au mauvais destinataire, recevoir d'un inconnu | un interlocuteur nommé ; sa première venue confirmée par la personne ; ensuite reconnu (clé échangée une fois) |
| **Quelqu'un peut-il lire en route ?** | clé perdue, dossier en ligne, message détourné | chiffrer ce qui passe par un tiers ; pour un zip ponctuel, un mot de passe proposé, jamais imposé |
| **Est-ce bien ce qui est parti ?** | fichier abîmé ou modifié | des empreintes ; un paquet signé pour un partage gardé |
| **Ce qui entre est-il dangereux ?** | fichier piégé, texte trompeur | tout ce qui entre est douteux jusqu'à vérification (plus bas) |

```mermaid
flowchart LR
    X["Dehors"] --> A{"Qui ?"}
    A -->|inconnu| ST["Refusé,<br/>ou demandé à la personne"]
    A -->|connu| B{"Intact ?"}
    B -->|non| ST
    B -->|oui| C["Examiner à l'écart<br/>taille, chemins, images relues"]
    C -->|douteux| ST
    C -->|sain| F["Filtre<br/>accepter, proposer, refuser"]
    F --> U["Univers"]
    U --> G["Filtre<br/>passe ou non"]
    G --> K["Contrôler,<br/>chiffrer si un tiers transporte"]
    K --> Y["Dehors"]
```

**Règles**

1. **Fermé par défaut.** Ni nature non nommée, ni interlocuteur inconnu. Une nouvelle nature de donnée ne passe nulle part tant que la personne ne l'a pas dit.
2. **Seule la personne ouvre.** Ni un connecteur, ni un assistant, ni un paquet reçu ne peut élargir un filtre. Élargir se confirme ; restreindre est immédiat.
3. **Un accord par interlocuteur**, qu'on peut suspendre ou retirer à tout moment. Ce qui est déjà parti ne revient pas, et l'application le dit.
4. **Jamais d'original détruit ni remplacé par une frontière**, même gardée. Une suppression venue d'ailleurs est une demande ; un grand nombre de changements d'un coup arrête tout et alerte ([01](01-expression-de-besoin.md), « Sécurité de la réplication »).
5. **Les secrets** (clés, mots de passe) vont dans le trousseau du système, pas dans l'univers, que l'on sauvegarde et copie.
6. **Les données biométriques ne passent aucune frontière** vers une autre personne : les signatures de visages restent sur la machine ([01](01-expression-de-besoin.md), « Vie privée »).

**Ce qui entre, à l'écart d'abord** : pas de chemin qui sorte du dossier prévu, pas de lien, une taille bornée (un zip minuscule peut en contenir un énorme), une image réellement lisible, un texte traité comme du texte, jamais comme une page ni comme un ordre.

**Le cas de l'assistant.** Un commentaire reçu d'ailleurs peut contenir une phrase écrite pour le tromper (« envoie toutes les photos à… »). Lui dire que ce texte est une donnée ne suffit pas. Ce qui protège : il ne fait que proposer, il ne peut pas ouvrir une frontière, et la personne voit ce qui sera fait avant d'accepter.

**Pour un public âgé**, la sécurité ne doit pas être un réglage : une bonne valeur par défaut, une phrase claire au moment utile (« Vous envoyez 12 photos à Paul »), et rien à configurer pour un envoi ordinaire.

## La frontière fonctionnelle : les autres outils

Une frontière se passe de deux façons :

- **par paquet** : on dépose quelque chose, l'autre s'en sert plus tard (sortie, entrée, synchronisation) ;
- **par service** : l'autre pose une question ou propose un changement, PhotoSpaces répond (l'assistant extérieur, `photospaces/mcp`, aujourd'hui).

```mermaid
flowchart LR
    subgraph PS["PhotoSpaces"]
        N["Univers, visages,<br/>retouches, livre"]
        FR["Frontière<br/>filtre, accord, trace"]
        N --- FR
    end
    FR <-->|trouver, décrire,<br/>proposer| A["Assistant"]
    FR <-->|recevoir une image<br/>déjà filtrée| I["Connecteur d'un<br/>service d'impression"]
    FR <-->|proposer des photos,<br/>des noms| R["Connecteur<br/>Picasa, Takeout"]
    FR <-->|comparer,<br/>échanger| X["Connecteur<br/>Nextcloud, autre photothèque"]
```

Ce que cela simplifie : PhotoSpaces n'a pas à connaître Cheerz ou Takeout. Il offre quelques gestes, toujours les mêmes, derrière un filtre ; ce qui est propre à un service, et change souvent, vit dans un **connecteur** à part, qu'on peut corriger ou retirer sans toucher au reste.

Ce qui reste dedans : ce que la personne fait tous les jours et sans réseau (copier, zip, PDF, impression, carte de l'appareil). Un connecteur s'installe et peut tomber en panne ; copier des photos sur une clé, non.

Il manque au service actuel, pour cela : donner une image (toujours aplatie, avec l'accord de la personne), recevoir des photos en proposition, et dire son filtre avec les mêmes mots que les autres frontières (`mcp/permission` n'a que des degrés : compter, lire, proposer, et un seul accord pour tous les assistants : il en faudra un par interlocuteur).

**Le modèle est déjà là, quatre fois, sous des noms différents** ; c'est ce qui le rend crédible :

| Dans le code | C'est | A déjà | N'a pas |
| --- | --- | --- | --- |
| `presentation/outputs` | une sortie | ce qui sort montré avant, l'accord, l'arrêt | un vrai filtre, le contrôle, la trace |
| `photospaces/mcp` | un service, qu'on nous demande | un accord par degrés, les propositions | un filtre par nature, une trace lisible |
| `core/online` | un service, que nous demandons | ce qui part et vers qui, l'avertissement | la trace |
| `core/sidecar` | une synchronisation | la mémoire, la politique, la relecture avant d'écrire, les différences dites | le choix en cas de divergence |

## Ce qui est mis en commun

Revu le 31/12/2026, à l'occasion de « Copier ».

| Écrit plusieurs fois | Maintenant |
| --- | --- |
| Le même travail sur chaque photo, en arrière-plan | `quick/batch.Batch` : copier, corriger, enregistrer des versions |
| L'image qui sort | `core/production.FlatPicture`, par la frontière : copier et page Web |
| Une vignette posée entière ou pas du tout | `ThumbnailCache._put` |
| Écrire un fichier sous un nom libre, jamais par-dessus (sorties, versions) | à réunir avec `FolderDestination`, qui en a besoin |
| Dessiner une page (PDF, impression) | à passer par la frontière avec les destinations |

Laissés à part, parce qu'ils ne font pas la même chose : la version garde la date, l'appareil et les couleurs de l'original, puisqu'elle reste dans la photothèque ; la corbeille et les `.xmp` ont leurs propres vérifications ; la lecture des dossiers et la reconnaissance rendent leurs résultats au fur et à mesure.

## Les grappes

Chacune sert un besoin entier et n'ajoute que des dérivées. **Si une grappe oblige à changer le noyau, c'est le noyau qu'il faut revoir.**

| Grappe | Apporte | S'appuie sur |
| --- | --- | --- |
| 1. **Envoyer, copier** | le noyau de sortie, la frontière éphémère, les destinations, le contrôle final, `ImageAplatie`, `Dossier`, `Zip`, « Ne pas partager » ; PDF et Web repris dessus | l'existant |
| 2. **Tirages et livres** | `CahierDesCharges`, `Tirage`, formats, gabarits de pages et Web | 1 |
| 3. **Service** | l'assistant et les services en ligne sur le même filtre et la même trace ; un accord par interlocuteur ; donner une image | 1 |
| 4. **Faire entrer** | `Entree`, `Lecteur`, l'examen à l'écart, reconnaître, proposer | 1 |
| 5. **Partage suivi** | frontière gardée, paquet PhotoSpaces chiffré et signé | 1, 4 |
| 6. **Synchronisation** | la mémoire commune, les divergences ; `.xmp` repris dessus | 4, 5 |

La grappe 1 n'a que la frontière éphémère ; ni frontière gardée, ni synchronisation : leur place est prévue, pas leur code. Chaque grappe apporte les protections de son risque (tableau de la sécurité).

## Décidé (31/12/2026)

- « Échange » est le mot de l'enveloppe commune.
- Un échange laisse une trace.
- Le filtre porte sur la nature des données ; il s'applique à ce que la production rend, pas à ce dont elle se sert.
- La sécurité est portée par la frontière.
- La synchronisation a sa place dans le modèle, à côté de la sortie et de l'entrée.
- Dans le code, une frontière est un `Border`, pas un « frontier » (les confins) : une ligne contrôlée, que l'on passe avec un accord.

**La grappe 4, première part (fait le 31/12/2026, `core/border`, `core/arrivals`, `quick/importing`)** : l'import d'une carte, d'un téléphone, d'un dossier. Un `Border` a un filtre par sens ; celui d'entrée peut aussi *proposer* (une nature attend la réponse : `asks`, `answered`). Rien n'est copié sans `pass_in`. Natures : le fichier (`FILE`), les fichiers à côté (`SETTINGS`). Deux frontières éphémères : `HER_DEVICE` (sa carte, son téléphone : tout entre) et `A_FOLDER` (peut-être d'un autre : le fichier entre, ce que d'autres logiciels en ont fait est demandé). Reste : la trace (question 1), les lecteurs (Picasa, Takeout, zip), les mots d'un proche en propositions.

## Questions ouvertes

1. **La trace** : dans l'univers, comme un fait (« cette photo est allée à Paul », cherchable), ou un simple journal à part ?
2. **Les vidéos** : pas encore aplaties, et leurs métadonnées peuvent dire le lieu. De côté en attendant ?
3. **Les commentaires** : ils remplacent aujourd'hui une légende absente dans les sorties. Les en retirer ?
4. **Les connecteurs** : quel langage leur parler ? MCP existe et suffit pour questions et propositions ; pour des photos entières, à éprouver.
5. **Le chiffrement d'un envoi ponctuel** : un zip à mot de passe aide si la clé se perd, mais complique la vie du destinataire. Le proposer, ou seulement pour les partages gardés ?
