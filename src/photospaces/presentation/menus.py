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

from .actions import VERBS, ActionSuggester, ActionSuggestion, Invocation, Verb, find
from .targets import Subject, Target
from .topics import Topic

FOUND = 8  # So many names found shown for a topic; more letters find fewer.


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
class Find:
    """A field at the head of a menu: what is typed takes the place of its
    lines by what it finds, or makes new."""

    prompt: str
    found: Callable[[str], tuple[Section, ...]]


@dataclass(frozen=True)
class Menu:
    target: Target
    sections: tuple[Section, ...]
    title: str = ""  # What part of the verb it is, opened from its menu (« Où »).
    find: Find | None = None


class VerbMenu:
    """Makes the menu of a verb on a target: its topics one after the other."""

    def __init__(self, verb: Verb, suggester: ActionSuggester, target: Target) -> None:
        self.suggester = suggester
        self.target = target
        self.topics = suggester.of_verb(verb, target)

    def menu(self, worked_on: Topic | None = None) -> Menu:
        """``worked_on``: the topic of what the person is doing, if one."""
        return Menu(self.target, tuple(map(self.section, self.topics)), find=self.find(self.topics))

    def section(self, topic: Topic | None) -> Section:
        lines = [act for spec in self.topics[topic] for act in self._acts(self.suggester.lines(spec, self.target))]
        return Section(topic.title if topic is not None else "", tuple(lines))

    def find(self, topics: Iterable[Topic | None]) -> Find | None:
        """The field that looks for what these topics know, if they have more than their lines."""
        topics = [t for t in topics if any(map(self.suggester.finds, self.topics[t]))]
        specs = [s for t in topics for s in self.topics[t] if self.suggester.finds(s)]
        nouns = list(dict.fromkeys(s.choices.noun for s in specs if s.choices is not None))
        if not nouns:
            return None
        if len(nouns) == 1:
            prompt = f"{'Chercher ou ajouter' if any(s.field_of for s in specs) else 'Chercher'} {nouns[0]}…"
        else:
            prompt = f"Chercher {', '.join(nouns[:2])}…"
        return Find(prompt, lambda text: self._found(topics, text))

    def _found(self, topics: list[Topic | None], text: str) -> tuple[Section, ...]:
        """What is known, topic by topic, then what would be new."""
        several, sections, new = len(topics) > 1, [], []
        for topic in topics:
            known = []
            for spec in filter(self.suggester.finds, self.topics[topic]):
                (new if spec.field_of else known).extend(self._acts(self.suggester.found(spec, text)))
            if known:
                sections.append(Section(topic.title if several and topic else "", tuple(known[:FOUND])))
        if new:
            sections.append(Section("Ajouter", tuple(new)))
        return tuple(sections) or (Section("", (Act("Rien de ce nom", None),)),)

    @staticmethod
    def _acts(suggestions: Iterable[ActionSuggestion]) -> list[Act]:
        found = []
        for s in suggestions:
            spec = find(s.spec_id)
            icon = spec.icon_of(s.invocation.argument) if spec is not None and s.invocation is not None else ""
            found.append(Act(s.text, s.invocation, "" if s.enabled else s.detail, icon, spec.tint if icon else ""))
        return found


class QuestionsMenu(VerbMenu):
    """Its topics are questions: the one worked on is open (or the only one), each
    other a line that opens it, among those of no topic."""

    def menu(self, worked_on: Topic | None = None) -> Menu:
        if len(self.topics) == 1:
            return super().menu()
        worked_on = worked_on if worked_on in self.topics else None
        opened = [self.section(worked_on)] if worked_on is not None else []
        others = []
        for topic in self.topics:
            if topic is None:
                others += self.section(None).lines
            elif topic is not worked_on:
                others.append(Open(topic.title, lambda t=topic: self._question(t)))
        return Menu(self.target, (*opened, Section("Aussi" if worked_on is not None else "", tuple(others))),
                    find=self.find([worked_on] if opened else self.topics))

    def _question(self, topic: Topic) -> Menu:
        return Menu(self.target, (Section("", self.section(topic).lines),), topic.title, self.find([topic]))


class SubjectMenu(VerbMenu):
    """What one does to an object itself (an album, a person): the « … » of its line."""

    def __init__(self, suggester: ActionSuggester, target: Subject) -> None:
        self.suggester = suggester
        self.target = target
        self.topics = suggester.of_subject(target)

    def menu(self, worked_on: Topic | None = None) -> Menu:
        here = [t for t in self.topics if t is None or not t.apart]
        apart = tuple(Open(t.title, lambda t=t: self._apart(t)) for t in self.topics if t not in here)
        sections = tuple(map(self.section, here))
        return Menu(self.target, sections + ((Section("", apart),) if apart else ()), find=self.find(here))

    def _apart(self, topic: Topic) -> Menu:
        return Menu(self.target, (Section("", self.section(topic).lines),), topic.title, self.find([topic]))


class TopicsMenu(VerbMenu):
    """These topics, of whatever verbs."""

    def __init__(self, topics: Iterable[Topic], suggester: ActionSuggester, target: Target) -> None:
        self.suggester = suggester
        self.target = target
        by_verb = [suggester.of_verb(verb, target) for verb in VERBS]
        self.topics = {t: found[t] for t in topics for found in by_verb if t in found}


def topics_menu(topics: Iterable[Topic], suggester: ActionSuggester, target: Target) -> Menu:
    """What can be said on these topics, whatever the verb (the sheet of a photo)."""
    return TopicsMenu(topics, suggester, target).menu()


__all__ = ["Act", "Find", "Menu", "Open", "QuestionsMenu", "Section", "SubjectMenu", "VerbMenu", "topics_menu"]
