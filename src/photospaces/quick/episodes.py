"""What the person says on an episode's cell (docs/maquette/Resume.html,
core/episodes): its « … » menu, « Nommer cet épisode… », « Couper… »,
« Rattacher au précédent / au suivant ». Each makes or extends an event,
one undo step, which then decides the episodes."""

from __future__ import annotations

from PySide6.QtCore import QObject, Slot

from photospaces.quick.gridmodes import EpisodesMode
from photospaces.quick.text import plural


def _hours(moment) -> str:
    return f"{moment.hour} h" if moment.minute == 0 else f"{moment.hour} h {moment.minute:02d}"


class EpisodeMenu(QObject):
    def __init__(self, page, episodes: EpisodesMode, drill, parent=None) -> None:
        super().__init__(parent)
        self.page = page  # Its menus, questions and controller.
        self.episodes = episodes  # The grid's mode: its cells, their names.
        self.drill = drill  # quick/drill.Drill: « Voir les photos ».

    def _neighbour(self, i: int, step: int) -> int | None:
        """The episode before or after cell ``i`` (the everyday and « Sans date » are none)."""
        cells, k = self.episodes.cells, i + step
        while 0 <= k < len(cells):
            if cells[k].gestures:
                return k
            k += step
        return None

    def _named(self, k: int) -> str:
        name = self.episodes.name(k)
        period = self.episodes.cells[k].condition().text
        return f"{name}, {period}" if name else period

    @Slot(int, result="QVariantList")
    def menu(self, i: int):
        """« … » on cell ``i``: the gestures, for an episode; to see it, for any."""
        page = self.page
        menus = page.menus
        menus.start()
        if not 0 <= i < len(self.episodes.cells):
            return []
        cell = self.episodes.cells[i]
        items = []
        if cell.gestures:
            before, after = self._neighbour(i, -1), self._neighbour(i, 1)
            items += [
                menus.item("Renommer cet épisode…" if cell.event else "Nommer cet épisode…", lambda: self.name(i)),
                menus.item("Couper…", lambda: self.cut(i), len(cell.runs) > 1),
                menus.item(f"Rattacher au précédent ({self._named(before)})" if before is not None
                           else "Rattacher au précédent", lambda: self.join(before, i), before is not None),
                menus.item(f"Rattacher au suivant ({self._named(after)})" if after is not None
                           else "Rattacher au suivant", lambda: self.join(i, after), after is not None),
            ]
        if cell.condition() is not None:
            items.append(menus.item("Voir les photos", lambda: self.drill.down(i)))
        return items

    # -- the gestures ---------------------------------------------------------------------

    def name(self, i: int) -> None:
        page, cell = self.page, self.episodes.cells[i]
        said = self.episodes.name(i) if cell.event else ""

        def named(ok: bool, text: str) -> None:
            if ok and text.strip():
                page.controller.name_episode(cell, text.strip())
        page.questions.question("name", "Nommer cet épisode",
                                f"{cell.condition().text}, {plural(len(cell.elements), 'photo')} : "
                                "son nom en fait un événement.", "", "Nommer", "Ne rien faire", said, named)

    def join(self, first: int | None, second: int | None) -> None:
        page = self.page
        if first is None or second is None:
            return
        a, b = self.episodes.cells[first], self.episodes.cells[second]
        if a.event or b.event:
            page.controller.join_episodes(a, b)
            return

        def named(ok: bool, text: str) -> None:
            if ok and text.strip():
                page.controller.join_episodes(a, b, text.strip())
        page.questions.question("name", "Rattacher", "Les deux ne font plus qu'un épisode : son nom ?",
                                "", "Rattacher", "Ne rien faire", self.episodes.name(first), named)

    def cut(self, i: int) -> None:
        """Where (before which run), then the two names."""
        page, cell = self.page, self.episodes.cells[i]
        runs = cell.runs
        choices = [f"Avant le {_day(r.start)}, {_hours(r.start)} – {_hours(r.end)} "
                   f"({plural(len(r.elements), 'photo')})" for r in runs[1:]]
        old = self.episodes.name(i) if cell.event else ""

        def where(k: int) -> None:
            at = k + 1

            def first(ok: bool, before: str) -> None:
                if not (ok and before.strip()):
                    return

                def second(ok: bool, after: str) -> None:
                    if ok and after.strip():
                        page.controller.cut_episode(cell, at, before.strip(), after.strip())
                page.questions.question("name", "Couper", "Le nom de la seconde partie :", "", "Couper",
                                        "Ne rien faire", "", second)
            page.questions.question("name", "Couper", "Le nom de la première partie :", "", "Suivant",
                                    "Ne rien faire", old, first)
        page.questions.choose("Couper l'épisode", f"{cell.condition().text} : couper où ?", choices, "Choisir", where)


def _day(moment) -> str:
    from photospaces.core.search import DAYS_FR, MONTHS_FR
    return f"{DAYS_FR[moment.weekday()]} {moment.day} {MONTHS_FR[moment.month - 1]}"
