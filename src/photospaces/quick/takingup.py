"""What the person said of her photos where they are (core/marks: on a server, in Picasa), offered
once, when their folder is opened: favourites, comments, albums, faces, retouches together; then each of her
tags, which she says what it is. Later, by the folder's « … ». Nothing changes there."""

from __future__ import annotations

from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject

from photospaces.core.border import SAID_BEFORE
from photospaces.core.marks import Marks, News, becomes
from photospaces.quick.batch import Batch
from photospaces.quick.text import number, plural

TITLE = "Ce que vous avez déjà fait"
ASIDE = "Rien : la laisser de côté"


def told(news: News) -> str:
    """« 12 favoris, 1 commentaire, 2 albums et 3 étiquettes »."""
    said = [plural(len(found), word) for found, word in (
        (news.retouches, "retouche"), (news.faces, "personne"), (news.favorites, "favori"), (news.comments, "commentaire"), (news.albums, "album"),
        (news.tags, "étiquette")) if found]
    return " et ".join(filter(None, (", ".join(said[:-1]), said[-1])))


class TakingUp(QObject):
    def __init__(self, page) -> None:
        super().__init__(page)
        self.page, self.library = page, page.library
        self._reading = Batch(self, threads=1)
        self._making = Batch(self)  # Retouches: each reads its photo.
        self._waiting: dict[Path, bool] = {}  # The folders to ask about; True: the person asked.
        page.controller.scanned.connect(self._scanned)

    @property
    def running(self) -> bool:
        return self._making.running

    def _key(self, access) -> str:
        return f"marks/offered/{access.volume}/{access.address}"

    def _scanned(self, root: Path) -> None:
        access = self.library.accesses[root]
        if access.tells and self.library.engine.meta(self._key(access)) is None:
            self.look(root, asked=False)

    def look(self, root: Path, asked: bool = True) -> None:
        self._waiting[root] = asked or self._waiting.get(root, False)
        self._next()

    def _next(self) -> None:
        if self._reading.running or not self._waiting:
            return
        root = next(iter(self._waiting))
        asked = self._waiting.pop(root)
        access = self.library.accesses.get(root)
        if access is None:  # Out of the list meanwhile.
            self._next()
            return
        if asked:
            self.page.notice.say(f"Lecture de ce que dit {access.teller}…")
        self._reading.start({"": access.marks}, lambda done, total: None, partial(self._read, access, asked))

    def _read(self, access, asked: bool, found: dict) -> None:
        if self.library.accesses.get(access.root) is access:
            self._offer(access, asked, found[""])
        self._next()

    def _offer(self, access, asked: bool, marks: Marks | Exception) -> None:
        questions, host = self.page.questions, access.teller
        if isinstance(marks, Exception):  # Not asked for: another time.
            if asked:
                questions.tell(TITLE, f"{host} ne l'a pas dit.", str(marks))
            return
        news = News(self.library, marks)
        self.library.engine.set_meta(self._key(access), "1")
        if not news:
            if asked:
                questions.tell(TITLE, f"{host} ne dit rien de plus que ce qui est déjà ici.")
            return
        detail = [f"Rien ne change dans {host}, et ce que vous avez dit ici est gardé."]
        if news.retouches:
            detail.append("Les photos elles-mêmes ne changent pas. Les corrections automatiques sont les nôtres : "
                          "proches, pas identiques.")
        if news.left:
            detail.append(f"Sur {plural(news.left, 'photo')}, une partie de la retouche n'est pas connue ici : "
                          "elle est laissée de côté.")
        if news.favorites:
            detail.append("Un favori reçoit trois étoiles.")
        if news.albums:
            detail.append("Un album qui existe déjà ici, du même nom, est complété.")
        if news.tags:
            detail.append("Pour chaque étiquette, vous direz ce que c'est.")
        questions.offer(TITLE, f"{host} garde aussi, de ces photos : {told(news)}. Reprendre tout cela ?", " ".join(detail),
                        "Reprendre", "Non", partial(self._make, SAID_BEFORE.answered(SAID_BEFORE.asks([news])).pass_in(news), host))

    def _make(self, news: News, host: str) -> None:
        if news.retouches:
            self._making.start(news.retouches, lambda done, total: self.page.progress.set(
                f"Retouches de {host} : {number(done)} photos sur {number(total)}", done, total),
                partial(self._made, news, host))
        else:
            self._take(news, host)

    def _made(self, news: News, host: str, made: dict) -> None:
        self.page.progress.set("", 0, 0)
        news.recipes = {path: recipe for path, recipe in made.items() if not isinstance(recipe, Exception)}
        if unread := len(made) - len(news.recipes):
            self.page.notice.say(f"{plural(unread, 'photo')} n'{'ont' if unread > 1 else 'a'} pas pu être lue"
                                 f"{'s' if unread > 1 else ''} : pas de retouche reprise.")
        self._take(news, host)

    def stop(self) -> None:
        """« Arrêter »: nothing is taken up; the folder's « … » offers it again."""
        if self.running:
            self._making.stop()
            self.page.progress.set("", 0, 0)

    def _take(self, news: News, host: str) -> None:
        self.page.controller.take_up(news, host)
        self._ask(list(news.tags.items()))

    def _ask(self, tags: list[tuple[str, list[str]]]) -> None:
        """One tag after the other; « Ne rien faire » leaves the others for another time."""
        if not tags:
            return
        (name, objects), *others = tags
        kinds = becomes(self.library, name)

        def chosen(i: int) -> None:
            if i < len(kinds):
                verb, them, args = kinds[i].gesture(self.library, name, objects)
                if them:
                    self.page.controller.do_on(verb, them, *args)
            self._ask(others)
        self.page.questions.choose(
            f"Étiquette « {name} »", f"Elle est sur {plural(len(objects), 'photo')}. Qu'est-ce que c'est ?"
            + (f" (encore {len(others)} après)" if others else ""),
            [*(k.label for k in kinds), ASIDE], "Continuer", chosen)

    def close(self) -> None:
        self._waiting.clear()
        self._reading.close()
        self._making.close()


__all__ = ["TakingUp", "told"]
