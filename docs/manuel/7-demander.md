# Demander

‹ [Montrer et partager](6-montrer-et-partager.md) · [Sommaire](README.md) · [En cas de souci](8-en-cas-de-souci.md) ›

## « Que faire ? »

Vous ne trouvez pas un bouton ? Tapez un mot dans « Que faire ? », en bas : « album », « tourner », « imprimer ». Chaque ligne dit sur quoi elle agira. « Répéter » refait la dernière action sur les photos cochées maintenant.

## Avec vos mots, en commençant par « ! »

![Une demande](images/demande.png)

Un **!** suivi d'une phrase :

- `! les photos de Lucie à Cancale en 2024`
- `! combien de photos de Paul l'été dernier`
- `! un diaporama de Noël 2024`
- `! mets les photos de Lucie dans l'album Bretagne 2024`

![La carte qui attend votre accord](images/carte-demande.png)

Pour voir, c'est immédiat. Pour changer quelque chose, une carte dit quoi et sur combien de photos : **rien ne se fait sans votre « Oui »**. Si les photos ne sont pas les bonnes, retirez une étiquette en haut.

Les mots non compris sont signalés. Il faut les noms que l'application connaît : « les photos floues » ne lui dit rien. Tout se passe sur votre ordinateur, et on ne peut rien jeter de cette façon.

## Avec un assistant comme Claude (pour les plus avancés)

Un assistant installé sur l'ordinateur peut répondre à des questions sur vos photos, et vous proposer des changements. **C'est coupé tant que vous ne l'autorisez pas.**

> Ce que l'assistant lit part chez l'entreprise qui le fournit. Choisissez l'accord en conséquence.

### L'autoriser

1. Dans « Que faire ? », tapez « assistant », puis choisissez « Assistant extérieur… ».
2. Choisissez un accord :

| Accord | Ce qu'il peut savoir ou faire |
| --- | --- |
| Aucun accès | Rien. C'est le réglage de départ |
| Compter seulement | Des nombres, les types de fichiers, les étoiles. Il peut tout de même vérifier un nom qu'il connaît déjà |
| Compter et lire | Aussi les noms, lieux, dates, événements, commentaires et noms de fichiers |
| Compter, lire et proposer | La même chose, et proposer de noter, de localiser, de ranger dans un album |

Les images elles-mêmes et vos dossiers ne lui sont jamais donnés.

3. Un texte de configuration est copié. Dans Claude Desktop, collez-le dans le fichier de configuration (« mcpServers »), puis relancez-le.

Dans Claude Code, ajoutez le serveur avec la commande `claude mcp add`, en reprenant la commande, les options et la variable `PYTHONPATH` du texte copié.

Vous pouvez retirer l'accord à tout moment, au même endroit. C'est immédiat, mais ce qui a déjà été lu ne se reprend pas.

### Lui demander

- « Combien de photos de Marion en 2024 ? »
- « Quelles sont les années des photos de Jérémie ? »
- « Où ont été prises les photos de l'été 2024 ? »
- « Propose de mettre deux étoiles aux photos du 14 juillet 2024. »

Il compte les photos où la personne est nommée et celles où l'application croit la reconnaître, et doit vous dire lesquelles.

### Quand il propose un changement

![Une proposition d'un assistant](images/assistant.png)

L'application doit être ouverte. Une carte s'affiche : « Voir ces photos » pour vérifier, puis « Oui » ou « Non ». « Annuler » revient en arrière. Il ne peut ni jeter une photo, ni toucher à un fichier.
