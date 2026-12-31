"""The topics of the verbs' menus (docs/06): what a line of a menu is about.

A ``Topic`` is an object, given to the actions that belong to it
(``ActionSpec.topic``); a kind of tag has the one that asks for it
(``KindShown.topic``: « Où » for the places). The bar and the sheet put the
actions of a topic together and never name one: an action added to the
registry is in its menu by itself. No Qt here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    key: str
    title: str
    apart: bool = False  # Its lines are many: behind one, in the menu of an object itself.


ALBUMS = Topic("albums", "Dans un album")
BY_LINK = Topic("by_link", "Envoyer par un lien")
COPIED = Topic("copied", "Copier")
STARS = Topic("stars", "Étoiles")
WHO = Topic("who", "Qui")
WHERE = Topic("where", "Où")
OCCASION = Topic("occasion", "À quelle occasion")
WHAT = Topic("what", "Ce qu'on y voit")
EFFECT = Topic("effect", "Effet")
WHOSE = Topic("whose", "À qui, à quelle heure")  # Cameras.
INVOLVED = Topic("involved", "Qui cela concerne")  # The people of an event.
MOVED = Topic("moved", "Déplacer vers", apart=True)  # A place, an event, a category, in its tree.
ALSO = Topic("also", "Aussi dans", apart=True)
KEPT = Topic("kept", "Le montrer comme il a été gardé")  # An album's slideshow, its book.

QUESTIONS = frozenset({WHO, WHERE, OCCASION, WHAT})  # What one asks of a photo.
