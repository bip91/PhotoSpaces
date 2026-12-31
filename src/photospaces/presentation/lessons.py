"""« Premiers gestes »: the few that everything rests on, learnt by doing them on one's own
photos. Each ``Lesson`` says what to do, where on the screen, and knows when it is done: by
looking at what changed, never by the click it came from (a key does as well). No Qt."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class Seen:
    """What the lessons look at, as it is now."""

    folders: int = 0
    checked: int = 0
    albums: frozenset[tuple[str, int]] = frozenset()  # (its id, how many photos)
    searched: frozenset[str] = frozenset()  # The criteria.
    can_undo: bool = False
    undone: int = 0  # Times, since the beginning.


class Lesson:
    title: ClassVar[str]
    text: ClassVar[str]
    where: ClassVar[str]  # A place of the screen, the presentation knows it.

    def wanted(self, now: Seen) -> bool:
        """Worth learning, for who begins now."""
        return True

    def possible(self, now: Seen) -> bool:
        """There is something to do it on, its turn come; else it is passed over."""
        return True

    def done(self, before: Seen, now: Seen) -> bool:
        """``before``: when it was shown."""
        raise NotImplementedError


class OpenFolder(Lesson):
    title = "Ouvrir un dossier"
    text = "Cliquez sur « Ouvrir un dossier… », puis choisissez celui où sont vos photos, par exemple « Images ». " \
           "Elles restent où elles sont."
    where = "photos"

    def wanted(self, now: Seen) -> bool:
        return not now.folders

    def done(self, before: Seen, now: Seen) -> bool:
        return now.folders > before.folders


class Check(Lesson):
    title = "Cocher des photos"
    text = "Cliquez sur le rond, en haut à droite d'une photo. Cochez-en deux. " \
           "C'est ainsi qu'on désigne les photos sur lesquelles agir ; un second clic décoche."
    where = "photos"

    def done(self, before: Seen, now: Seen) -> bool:
        return now.checked >= 2 and now.checked > before.checked


class MakeAlbum(Lesson):
    title = "Les ranger dans un album"
    text = "En bas, cliquez sur « Ranger », puis « Nouvel album ». Appelez-le « Essai ». " \
           "Un album ne déplace pas les photos : il les réunit."
    where = "tidy"

    def possible(self, now: Seen) -> bool:
        return now.checked > 0

    def done(self, before: Seen, now: Seen) -> bool:
        return bool(now.albums - before.albums)


class SearchFor(Lesson):
    title = "Retrouver des photos"
    text = "En haut, tapez une année ou le nom d'un dossier, puis cliquez sur une des propositions. " \
           "Ce que vous avez choisi s'affiche en dessous ; sa croix le retire."
    where = "search"

    def done(self, before: Seen, now: Seen) -> bool:
        return bool(now.searched - before.searched)


class Undo(Lesson):
    title = "Revenir en arrière"
    text = "En haut, cliquez sur « Annuler ». La dernière chose faite est défaite : ici, l'album d'essai. " \
           "Rien n'est grave : presque tout s'annule, plusieurs fois de suite s'il le faut."
    where = "undo"

    def possible(self, now: Seen) -> bool:
        return now.can_undo

    def done(self, before: Seen, now: Seen) -> bool:
        return now.undone > before.undone


LESSONS: tuple[Lesson, ...] = (OpenFolder(), Check(), MakeAlbum(), SearchFor(), Undo())
END_TITLE = "Vous savez l'essentiel"
END_TEXT = "Cocher, puis agir avec les boutons du bas ; chercher en haut ; annuler. " \
           "Pour le reste, l'Aide est en bas à gauche, ou par la touche F1."

__all__ = ["END_TEXT", "END_TITLE", "LESSONS", "Lesson", "Seen"]
