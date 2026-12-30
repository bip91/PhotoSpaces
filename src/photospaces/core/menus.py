"""The menus of the verbs, as objects: what they hold, not how they look.

A ``Menu`` is headed by its target and made of ``Section``s (a topic, its
lines); a line runs an action (``Act``) or opens another menu (``Open``). It
is made from the registry (``ActionSuggester.of_verb``), so no action is named
here. Any presentation draws it: the QML bar (quick/bar.py), later a page on
the Web or a phone. No Qt, no drawing here.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .actions import VERBS, ActionSpec, ActionSuggester, Invocation, Verb
from .targets import Target
from .topics import Topic


@dataclass(frozen=True)
class Act:
    """Runs an action on the menu's target; not possible now: ``invocation`` is None, ``reason`` says why."""

    text: str
    invocation: Invocation | None
    reason: str = ""
    icon: str = ""
    tint: str = ""


@dataclass(frozen=True)
class Open:
    """Opens another menu."""

    text: str
    menu: Callable[[], Menu]


@dataclass(frozen=True)
class Section:
    title: str  # Or none.
    lines: tuple[Act | Open, ...]


@dataclass(frozen=True)
class Menu:
    target: Target
    sections: tuple[Section, ...]
    title: str = ""  # What part of the verb it is, opened from its menu (« Où »).


class VerbMenu:
    """Makes the menu of a verb on a target: its topics one after the other."""

    def __init__(self, verb: Verb, suggester: ActionSuggester, target: Target) -> None:
        self.suggester = suggester
        self.target = target
        self.topics = suggester.of_verb(verb, target)

    def menu(self, worked_on: Topic | None = None) -> Menu:
        """``worked_on``: the topic of what the person is doing, if one."""
        return Menu(self.target, tuple(map(self.section, self.topics)))

    def section(self, topic: Topic | None) -> Section:
        lines: list[Act | Open] = []
        for spec in self.topics[topic]:
            lines += self._acts(spec)
            if self.suggester.has_more(spec):
                lines.append(Open(spec.choices.every, lambda s=spec: self._every(s)))
        return Section(topic.title if topic is not None else "", tuple(lines))

    def _acts(self, spec: ActionSpec, every: bool = False) -> list[Act]:
        return [Act(s.text, s.invocation, "" if s.enabled else s.detail, icon := spec.icon_of(argument),
                    spec.tint if icon else "")
                for s in self.suggester.lines(spec, self.target, every)
                for argument in [s.invocation.argument if s.invocation is not None else ""]]

    def _every(self, spec: ActionSpec) -> Menu:
        return Menu(self.target, (Section("", tuple(self._acts(spec, every=True))),), spec.choices.every)


class QuestionsMenu(VerbMenu):
    """Its topics are questions: the one worked on is open (or the only one),
    each other a line that opens it."""

    def menu(self, worked_on: Topic | None = None) -> Menu:
        if len(self.topics) == 1:
            return super().menu()
        opened = [self.section(worked_on)] if worked_on in self.topics else []
        others = tuple(Open(t.title, lambda t=t: self._question(t)) for t in self.topics if t != worked_on)
        return Menu(self.target, (*opened, Section("Aussi" if opened else "", others)))

    def _question(self, topic: Topic) -> Menu:
        return Menu(self.target, (Section("", self.section(topic).lines),), topic.title)


def topics_menu(topics: Iterable[Topic], suggester: ActionSuggester, target: Target) -> Menu:
    """What can be said on these topics, whatever the verb (the sheet of a photo)."""
    by_verb = [VerbMenu(verb, suggester, target) for verb in VERBS]
    return Menu(target, tuple(m.section(t) for t in topics for m in by_verb if t in m.topics))


__all__ = ["Act", "Menu", "Open", "QuestionsMenu", "Section", "VerbMenu", "topics_menu"]
