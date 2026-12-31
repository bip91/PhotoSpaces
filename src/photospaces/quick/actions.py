"""The actions zone: actions as objects a button is given, running them,
the history and « Répéter », the action line, the menus of actions
(core.actions, docs/05).

A button no longer knows what it does: it is given an ``ActionItem``
(``actions.item("trash")``) and shows its word, icon and tooltip, whether it
is offered here (``shown``) and whether it can be done now (``enabled``, or
its ``reason`` in the tooltip). ``trigger()`` runs it on the checked photos,
``triggerOn(i)`` on one photo of the grid (its bar, its « … » menu).

The states follow the page's (``stateChanged``, ``viewChanged``): one
``ActionSuggester`` decides them all, as for the action line and the menus.
"""

from __future__ import annotations

import dataclasses
import json
import re
from collections import Counter
from pathlib import Path
from collections.abc import Collection

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from photospaces.core import CheckedSource, Kind, View, traits
from photospaces.core.naming import FaceMember
from photospaces.core.parameters import Refused
from photospaces.core.shown import PICTURING
from photospaces.presentation.links import FILE
from photospaces.core.commented import COMMENTABLE
from photospaces.core.subjects import about
from photospaces.core.suggest import Suggestion
from photospaces.presentation import actions as core
from photospaces.presentation import menus as core_menus
from photospaces.presentation.topics import OCCASION, WHAT, WHO, Topic
from photospaces.presentation.actions import (ACTIONS, ActionContext, ActionSpec, ActionSuggester,
                                      AskConfirm, AskName, Invocation, find, remember)
from photospaces.presentation.targets import (Checked, CheckedBehind, Current, One, OnScreen, Shown, ShownBehind,
                                      Subject, Target, Words)

from .bar import Bar
from .host import PageHost
from .text import number

BAR_BUTTON = 36  # A button of a photo's bar: its square.
BAR_MARGIN = 2  # At each end of the bar.
BAR_GAP = 24  # At least this much free between the trash and the other buttons.


@dataclasses.dataclass(frozen=True)
class LineSuggestion:
    """A line of « Que faire ? », with what it acts on (None: it needs nothing)."""

    suggestion: core.ActionSuggestion
    target: Target | None = None

    count = ""  # What it would show: a filter's.
    text = property(lambda self: self.suggestion.text)
    detail = property(lambda self: self.suggestion.detail)
    enabled = property(lambda self: self.suggestion.enabled)
    invocation = property(lambda self: self.suggestion.invocation)

    def choose(self, page) -> None:
        page.actions.run(self.invocation, self.target)


@dataclasses.dataclass(frozen=True)
class FilterLine:
    """« Montrer : Granville »: a filter asked for in « Que faire ? »; it becomes a tag
    of the search bar, which says what is shown. Changes no photo."""

    suggestion: Suggestion
    enabled = True

    @property
    def text(self) -> str:
        return f"Montrer : {self._said[1]}"

    @property
    def detail(self) -> str:
        return " · ".join(filter(None, (self._said[0], self.suggestion.detail)))

    @property
    def count(self) -> str:
        return number(self.suggestion.count) if self.suggestion.count is not None else ""

    @property
    def _said(self) -> tuple[str, str]:
        """« Lieu : Granville » → its kind, its value."""
        kind, _, value = self.suggestion.text.rpartition(" : ")
        return kind, value

    def choose(self, page) -> None:
        page.search.add(self.suggestion.criterion)


# « montrer Granville », « voir 2024 »: a filter is asked for.
SHOWING = re.compile(r"\s*(?:montrer|voir|filtrer)\s+(?=\S)", re.IGNORECASE)


class ActionItem(QObject):
    changed = Signal()

    def __init__(self, actions: Actions, spec: ActionSpec) -> None:
        super().__init__(actions)  # Owned here, never by QML's collector.
        self._actions = actions
        self.spec = spec
        self._shown = True
        self._reason = ""

    def set_state(self, shown: bool, reason: str) -> None:
        if (shown, reason) != (self._shown, self._reason):
            self._shown, self._reason = shown, reason
            self.changed.emit()

    @Property(str, constant=True)
    def key(self) -> str:
        return self.spec.id

    @Property(str, constant=True)
    def name(self) -> str:
        return self.spec.name

    @Property(str, constant=True)
    def word(self) -> str:
        return self.spec.word or self.spec.name

    @Property(str, constant=True)
    def icon(self) -> str:
        return self.spec.icon

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        return self._shown

    @Property(bool, notify=changed)
    def enabled(self) -> bool:
        return self._shown and not self._reason

    @Property(str, notify=changed)
    def reason(self) -> str:
        return self._reason

    @Property(str, notify=changed)
    def tip(self) -> str:
        tip = self.spec.tip or self.spec.name
        return f"{tip} : {self._reason}" if self._reason else tip

    @Slot()
    def trigger(self) -> None:
        """On the checked photos; refused when it cannot be done now."""
        self._actions.ensure()
        if self.enabled:
            self._actions.run(self._actions.invocation(self.spec))

    @Slot(int)
    def triggerOn(self, i: int) -> None:
        """On photo ``i`` of the grid, whatever the checks."""
        element = self._actions.page.grid.element(i)
        if element is not None:
            self.trigger_on_path(element.key, self._actions.words())  # A photo's path, or a face's key.

    def trigger_on_path(self, path, words: Words = Words()) -> None:
        """On one photo, wherever it is shown (the big view), whatever the checks."""
        self._actions.run(self._actions.invocation(self.spec), One((path,), words))


class Actions(QObject):
    """Every action as an ``ActionItem``, kept up to date with the page."""

    changed = Signal()  # What « Répéter » offers.

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.settings = page.settings
        self.host = PageHost(page)
        self.history = self._load_history()
        self.bar_zone = Bar(self.page)
        self._items = {spec.id: ActionItem(self, spec) for spec in ACTIONS}
        # A gesture sends several signals (the view, the checks, the column): the
        # actions are worked out again once, at the next turn of the event loop, or
        # when read before (measured 2026-12-20: five times a gesture, 40 ms).
        self._stale = False
        self._soon = QTimer(self)
        self._soon.setSingleShot(True)
        self._soon.setInterval(0)
        self._soon.timeout.connect(self.ensure)
        page.stateChanged.connect(self.refresh)  # Also after every viewChanged: once is enough.

    @Slot(str, result=QObject)
    def item(self, key: str) -> ActionItem | None:
        self.ensure()  # Read by Python (a test, a gesture): up to date.
        return self._items.get(key)

    def refresh(self) -> None:
        """Worked out again soon (``ensure``)."""
        self._stale = True
        self._soon.start()

    def ensure(self) -> None:
        """Up to date now, if anything changed since."""
        if not self._stale:
            return
        self._stale = False
        self._soon.stop()
        suggester = self.suggester()
        for item in self._items.values():
            shown = suggester.relevant(item.spec) or suggester.relevant(item.spec, "photo")
            item.set_state(shown, suggester.blocked(item.spec) if shown else "")
        self.bar_zone.update(suggester, self._of_photos(suggester))
        self.changed.emit()

    def on_screen(self):
        """The photo the bar acts on while nothing is checked: seen large, the
        one on the screen (docs/06, rule 3); else None."""
        viewer = self.page.viewer
        return viewer.presentation.current_element() if viewer.shown else None

    def _of_photos(self, suggester: ActionSuggester) -> ActionSuggester:
        """On the faces' page, what can be done with their photos."""
        if not self.page.shows_faces:
            return suggester
        photo = traits.kind_traits(self.page.library, Kind.PHOTO) | {traits.APPLICATION}
        return ActionSuggester(dataclasses.replace(suggester.context, traits=photo), self.history)

    def suggester(self, photos: bool = False, topics: Collection[Topic] | None = None) -> ActionSuggester:
        """What can be done on what the bar acts on (``bar_target``); ``topics``: see ``_suggester``."""
        found = self._bar_suggester(topics)
        return self._of_photos(found) if photos else found

    def _bar_suggester(self, topics: Collection[Topic] | None = None) -> ActionSuggester:
        page, library = self.page, self.page.library
        checked = page.view.source.checked(library, page.selection)  # Photos, faces, cameras.
        if page.trash_mode:  # The checks do not reach into the trash.
            checked = []
        elif not checked and (seen := self.on_screen()) is not None:
            return self._suggester([seen], 1, True, topics)
        return self._suggester(checked or page.grid.members, len(checked), not page.trash_mode,
                               topics)

    def suggester_of(self, elements) -> ActionSuggester:
        """For these photos, as if the person had designated them (a request)."""
        return self._suggester(elements, len(elements), True)

    def photo_suggester(self, element) -> ActionSuggester:
        """For one photo's bar and « … » menu: that photo's traits alone."""
        return self._suggester([element], 0, False)

    def _suggester(self, in_play, checked: int, checks: bool,
                   topics: Collection[Topic] | None = None) -> ActionSuggester:
        """``topics``: those a menu is about to ask, what is proposed for them is worked
        out; by default the one the page works on (at each gesture)."""
        page, library = self.page, self.page.library
        current = page.collection_of(page.view)
        context = ActionContext(
            checked=checked,
            checks=checks,
            folders_used=tuple((f, Path(f).name or f) for f in page.sending.folders),
            sites=tuple((s.key, s.name) for s in page.links.shown(FILE)),
            preferences=tuple((p.key, p.label) for p in page.preferences.preferences),
            aside=page.aside,
            help=tuple((c.key, c.title) for c in page.help.manual.chapters),
            clouds=tuple((c.key, c.host) for c in page.accounts.clouds),
            albums=tuple((a.id, a.name) for a in library.collections.latest_albums()),
            current_album=(current.id, current.name) if current is not None and current.is_album
            else None,
            can_save_search=page.search.canSave,
            can_undo=page.controller.undo_stack.canUndo(),
            trash_count=library.trash_count(),
            sidecars_waiting=page.beside.waiting(),
            recognisers=tuple((r.key, r.recogniser.label, r.recogniser.verb)
                              for r in page.recognisers.values() if r.offered),
            everyone=library.people.known(library),
            things=library.things.known(library),
            places=library.places.known(library),
            in_place=page.view.source.place is not None,
            events=library.events.known(library),
            current_event=self._current_event(),
            **self._who([m for m in in_play if isinstance(m, FaceMember)] if checked else ()),
            **self._said(in_play if checked else (), {page.topic} if topics is None else set(topics)),
            traits=traits.in_play(library, in_play, page.view.source),
            comments=lambda paths: COMMENTABLE.said(library, library.ids_of(paths)),
            subject=about(library, page.view.source.subject),
            unplugged=self._unplugged(in_play),
            online=self._online(in_play),
        )
        return ActionSuggester(context, self.history)

    def _unplugged(self, in_play) -> str:
        """Why some of these cannot be read now, if any."""
        library = self.page.library
        if not library.anything_away:
            return ""
        for member in in_play:
            if member.is_element and library.is_unplugged(member):
                return library.accesses[member.root].why_away(member.path)
        return ""

    def _online(self, in_play) -> str:
        """The server some of these are on, if any."""
        far = {root: a for root, a in self.page.library.accesses.items() if a.read_only}
        found = next((e for e in in_play if e.is_element and e.root in far), None) if far else None
        return far[found.root].disk_name(found.path) if found is not None else ""

    def invocation(self, spec: ActionSpec) -> Invocation:
        """What a button invokes: the action, with its only choice if it has one
        (« Retirer de l'album » means from the album shown)."""
        if spec.choices is not None:
            choices = spec.choices.all(self.suggester().context)
            if len(choices) == 1:
                return Invocation(spec.id, choices[0].argument, choices[0].label)
        return Invocation(spec.id, "", spec.name)

    # -- running ----------------------------------------------------------------------

    def _who(self, faces) -> dict:
        """Who these faces are, or are proposed to be: one person; else the one whose faces are shown."""
        page = self.page
        who = {(m.person.id, m.person.name) if m.person is not None
               else (m.proposal.subject, m.proposal.name) if m.proposal is not None else None for m in faces}
        shown = self.page.library.people.get(page.view.source.person_id) \
            if page.view.source.person_id and page.shows_faces else None
        found = next(iter(who)) if len(who) == 1 else None
        if found is None and shown is not None:
            found = (shown.id, shown.name)
        return {"current_person": found,
                "person_to_confirm": not faces or any(m.person is None or (m.person.id, m.person.name) != found
                                                      for m in faces)}

    def _said(self, designated, topics: set[Topic | None]) -> dict:
        """What the kinds of tags have to say of these photos, or in the view shown:
        each kind answers (core/tags.TagKind), here is only which are asked."""
        page, library = self.page, self.page.library
        ids = {e.id for e in designated if e.is_element}
        source, found = page.view.source, {}
        if ids:
            found = {"places_proposed": library.places.names_proposed(library, ids),
                     "places_said": library.places.names_said(ids),
                     "edited": not ids.isdisjoint(library.edits.recipes())}
        if ids and OCCASION in topics:  # Worked out only where offered.
            found["events_proposed"] = library.events.names_proposed(library, ids)
        if ids and WHAT in topics:
            under = [k for k in map(source.proposed_of, designated) if k]
            likely = under or [k for k, _ in Counter(
                p.subject for made in PICTURING.sighted(library, ids).values() for p in made).most_common(3)]
            found["things_near"] = library.things.near(source.thing, likely)
            found["under_things"] = bool(under)
        if ids and topics & {WHO, WHAT}:
            photos = [e for e in designated if e.is_element]
            found["unseen"] = frozenset(
                r.key for r in page.recognisers.values() if r.offered and r.unseen(photos))
        return found

    def _current_event(self) -> tuple[str, str] | None:
        event = self.page.view.source.event
        if event is None:
            return None
        found = self.page.library.events.get(event)
        return (found.id, found.name) if found is not None else None

    def _checked_paths(self) -> list:
        """What the checks hold, for an action: photos' paths, or faces' keys."""
        page, library = self.page, self.page.library
        if page.view.source.members:  # Faces, cameras: their keys.
            return [m.key for m in page.view.source.checked(library, page.selection)]
        if page.tab == "tags":  # The tab's own checks, in the order shown.
            return [e.path for e in page.grid.members if e.path in page.selection]
        return [e.path for e in View(CheckedSource()).elements(library)]

    def words(self) -> Words:
        """What the members of the view shown are called."""
        source = self.page.view.source
        return Words(*source.kind_words, source.feminine)

    def bar_target(self, photos: bool = False) -> Target:
        """What the bar acts on now: what is checked; seen large, the photo on
        the screen; else the view. ``photos``: on the faces' page, their photos."""
        page = self.page
        view, words, behind = page.view, self.words(), photos and page.shows_faces
        # The checks do not reach into the trash.
        checked = () if page.trash_mode else tuple(self._checked_paths())
        if checked and behind:
            faces = view.source.checked(page.library, page.selection)
            return CheckedBehind(tuple(e.path for e in view.source.photos_of(faces)), behind=words)
        if checked:
            return Checked(checked, words)
        seen = self.on_screen()
        if seen is not None:
            return OnScreen((seen.path,), among=len(page.viewer.presentation.page().elements))
        if behind:
            return ShownBehind(tuple(page.view_photos()), name=view.label, behind=words)
        collection = page.collection_of(view)
        return Shown(tuple(e.key for e in page.grid.members), words,
                     collection.name if collection is not None else view.label,
                     collection.id if collection is not None else None)

    def target(self, spec: ActionSpec) -> Target:
        """What the bar gives ``spec``: what it acts on now, if the action takes
        it; else the view or the container shown, if it takes one. Settled now:
        a question asked or a view that changes meanwhile does not change it."""
        target = self.bar_target()
        if spec.takes(target):
            return target
        page = self.page
        if Shown in spec.targets:  # « Tout cocher », whatever is checked.
            return Shown(tuple(e.key for e in page.grid.members), self.words(), page.view.label)
        if spec.of_subject:
            shown = about(page.library, page.view.source.subject)
            return Subject(id=shown.id, name=shown.name) if shown is not None else Subject(name=page.view.label)
        return Checked((), self.words())

    def run(self, invocation: Invocation, target: Target | None = None) -> None:
        """Run what the action line, a menu or a button chose: on
        ``target``, or on what the bar acts on (``self.target``); ask first
        what the action declares."""
        spec = find(invocation.action)
        if spec is None:
            return
        if target is None:
            target = self.target(spec)
        if not spec.takes(target):
            return
        target = self._carriers(spec, target)
        context, questions = self._context(target), self.page.questions
        ask = core.question(spec, invocation, context)
        if isinstance(ask, AskName):
            known = None
            if ask.known is not None:  # The people named, wherever the faces are named from (the sheet).
                known = ask.known(context)
            questions.name(ask.title, ask.label(target), ask.value(context, target), ask.yes,
                           lambda name: self._run(core.answered(invocation, name), target), known, ask.blank,
                           ask.detail(context, target), ask.lines)
        elif isinstance(ask, AskConfirm):
            questions.confirm(ask.title, ask.text(context), ask.detail,
                              ask.yes, ask.no, lambda: self._run(invocation, target))
        else:
            self._run(invocation, target)

    def _context(self, target: Target) -> ActionContext:
        """What an action on ``target`` depends on: an object itself is that one, whatever is shown."""
        context = self.suggester().context
        if isinstance(target, Subject) and target.id:
            return dataclasses.replace(context, subject=about(self.page.library, target.id))
        return context

    def subject_menu(self, object_id: str) -> list[dict]:
        """What one does to an album, a person, a place…: the « … » of its line in the column."""
        found = about(self.page.library, object_id)
        if found is None:
            return []
        target = Subject(id=found.id, name=found.name)
        suggester = ActionSuggester(self._context(target), self.history)
        return self.page.menus.draw(core_menus.SubjectMenu(suggester, target).menu(), self.run)

    def _carriers(self, spec: ActionSpec, target: Target) -> Target:
        """Among the target, what carries the action's trait: a document checked with
        photos is not named, nor dated. (A trait no type of element has is not one to sort by.)"""
        library = self.page.library
        kinds = traits.carriers(library, spec.trait)
        if not kinds or len(kinds) == len(Kind):
            return target
        return target.only(lambda key: (e := library.get(key)) is None or e.kind in kinds)

    def _run(self, invocation: Invocation, target: Target) -> None:
        spec = find(invocation.action)
        if spec.does is not None:
            try:
                spec.given_to(invocation.argument)
            except ValueError as wrong:  # Said in her words (core/parameters): a date not understood.
                text, _, more = str(wrong).partition("\n")
                self.page.questions.tell(spec.name.rstrip("…"), text, more)
                return
        try:
            kept = core.run(invocation, self.host, target)
        except Refused as why:
            self.page.questions.tell(spec.name.rstrip("…"), str(why))
            return
        if kept is not None:
            self.history = remember(self.history, kept)
            self.settings.setValue("actions/history",
                                   json.dumps([i.to_dict() for i in self.history]))
        self.page.stateChanged.emit()

    def _load_history(self) -> list[Invocation]:
        try:
            items = json.loads(self.settings.value("actions/history", "[]") or "[]")
            return [Invocation.from_dict(item) for item in items]
        except (ValueError, KeyError, TypeError):
            return []

    # -- the action line and « Répéter » -------------------------------------------------

    @Slot(str, bool)
    def typed(self, text: str, force: bool) -> None:
        suggestions = self.page.suggestions
        if not (text.strip() or force):
            suggestions.hide()
            return
        if self.page.assistant.asked(text):  # « ! »: a request in one's own words.
            suggestions.show("action", self.page.assistant.lines(text),
                             lambda s: self._choose(s) if s.enabled else text)
            return
        found = [self.on_target(s) for s in self.line_suggester().suggest(text)]
        suggestions.show("action", self._with_filters(text, found), self._choose)

    def _with_filters(self, text: str, found: list[LineSuggestion]) -> list:
        """The filters ``text`` names, among the actions: first when asked by their verb, or
        when nothing is designated (Enter on a name alone then changes no photo);
        else after what can be done."""
        value = SHOWING.sub("", text, count=1)
        asked = value != text
        filters = [FilterLine(s) for s in self.page.search.suggester().values_named(value, asked)]
        if asked or not isinstance(self.bar_target(), Checked):
            return filters + found
        possible = [s for s in found if s.enabled]
        return possible + filters + [s for s in found if not s.enabled]

    def _current(self):
        """The grid's current photo or face, while nothing is checked nor seen
        large: the action line acts on it, and says so."""
        page = self.page
        if self.on_screen() is not None or page.checks.count or not page.grid.checking:
            return None
        return page.grid.element(page.grid.current)

    def line_suggester(self) -> ActionSuggester:
        current = self._current()
        return self.suggester() if current is None else self._suggester([current], 1, True)

    def _line_target(self, spec: ActionSpec) -> Target:
        """The bar's target; what needs one designated: the current one."""
        target, current = self.target(spec), self._current()
        if current is not None and not target.paths and One in spec.targets:
            return Current((current.key,), self.words())
        return target

    def on_target(self, suggestion):
        """A line of the action line, settled on its target, which it says."""
        spec = find(suggestion.spec_id)
        if not suggestion.enabled or not spec.targets:
            return LineSuggestion(suggestion)
        target = self._line_target(spec)
        if spec.needs_checked and not target.paths:  # « Tout décocher », nothing checked.
            return LineSuggestion(dataclasses.replace(suggestion, invocation=None, detail="rien n'est coché"))
        said = target.within
        detail = f"{suggestion.detail} · {said}" if suggestion.detail else said
        return LineSuggestion(dataclasses.replace(suggestion, detail=detail), target)

    def _choose(self, suggestion) -> str:
        if not suggestion.enabled:
            return ""  # Greyed: its reason is written beside it.
        self.page.suggestions.hide()
        suggestion.choose(self.page)
        return ""

    def _last(self):
        recent = self.suggester().recent(1, repeating=True)
        return recent[0] if recent else None

    @Property(str, notify=changed)
    def repeatText(self) -> str:
        last = self._last()
        return f"Répéter : {last.text}" if last else "Répéter"

    @Property(str, notify=changed)
    def repeatTip(self) -> str:
        last = self._last()
        if last is None:
            return ("Rien à répéter pour l'instant : chaque action faite ici "
                    "pourra être refaite sur d'autres photos cochées.")
        return f"{last.text}, avec les photos cochées maintenant" if last.enabled \
            else f"{last.text} : {last.detail}"

    @Property(bool, notify=changed)
    def canRepeat(self) -> bool:
        last = self._last()
        return last is not None and last.enabled

    @Slot()
    def repeat(self) -> None:
        last = self._last()
        if last is not None and last.enabled:
            self.run(last.invocation)

    # -- menus of actions ------------------------------------------------------------------

    def _line(self, suggestion, indent: bool = False, target: Target | None = None) -> dict:
        """A line of a menu that runs it, on ``target`` or on what the bar acts on."""
        text = suggestion.text if suggestion.enabled else f"{suggestion.text}  ({suggestion.detail})"
        invocation = suggestion.invocation
        spec = core.find(suggestion.spec_id)
        icon = spec.icon_of(invocation.argument) if spec and invocation else ""
        return self.page.menus.item(
            text, (lambda: self.run(invocation, target)) if invocation else None,
            suggestion.enabled, indent, icon, spec.tint if icon else "")

    @Slot(result="QVariantList")
    def repeatMenu(self):
        menus = self.page.menus
        menus.start()
        return [menus.heading("Répéter, avec les photos cochées :")] + \
            [self._line(s) for s in self.suggester().recent(8, repeating=True)]

    def topics_menu(self, topics, target: Target | None = None, members=None) -> list[dict]:
        """What one can say on these topics (presentation/topics), of the photos checked, or of
        ``target`` alone (the sheet's; ``members``: what it holds, if not photos): the same lines
        as the bar's menus."""
        if target is None:
            target, suggester = self.bar_target(), self.suggester(topics=topics)
        else:
            members = members or [e for e in map(self.page.library.get, target.paths) if e is not None]
            suggester = self._suggester(members, len(members), True, topics)
        return self.page.menus.draw(core_menus.topics_menu(topics, suggester, target), self.run)

    @Slot(int, result="QVariantList")
    def photoMenu(self, i: int):
        """« … » of photo ``i`` of the grid: the actions offered on a photo."""
        return self.menu_of(self.page.grid.element(i), self.page.grid.tile_width(i))

    def menu_of(self, element, width: int, without: frozenset[str] = frozenset()) -> list[dict]:
        """« … » of one photo, ``width`` pixels wide: what its bar has no
        room for first, then the actions offered on a photo."""
        self.page.menus.start()
        if element is None:
            return []
        target = One((element.path,), Words() if element.is_element else self.words())
        suggester = self.photo_suggester(element)
        _, left_out = self._fitted(suggester, self.page.library.stars(element.path), width, without)
        return [self._line(s, target=target) for s in suggester.for_photo(left_out)]

    @Slot(int, int, int, result="QVariantList")
    def bar(self, i: int, stars: int, width: int):
        """The bar of photo ``i`` of the grid (see ``bar_of``). ``stars``: so
        QML asks again when they change."""
        return self.bar_of(self.page.grid.element(i), stars, width)

    def bar_of(self, element, stars: int, width: int,
               without: frozenset[str] = frozenset()) -> list[dict]:
        """A photo's bar, ``width`` pixels wide: its own verbs, by its traits
        (in the trash: put back, see), but those in ``without`` (the verb of
        the presentation it is in: no « Voir en grand » in the big view),
        each {key, icon, width, tint, tip, side, showsState}; then « … » if
        its menu has something."""
        if element is None:
            return []
        suggester = self.photo_suggester(element)
        buttons, left_out = self._fitted(suggester, stars, width, without)
        if left_out or suggester.for_photo():
            buttons.append(self._button("", "dots", "", "Autres actions sur cette photo", "right"))
        return buttons

    @staticmethod
    def _button(key: str, icon: str, tint: str, tip: str, side: str, shows_state=False) -> dict:
        return {"key": key, "icon": icon, "tint": tint, "tip": tip, "side": side,
                "width": BAR_BUTTON, "showsState": shows_state}

    def _fitted(self, suggester, stars: int, width: int,
                without: frozenset[str] = frozenset()) -> tuple[list[dict], list[ActionSpec]]:
        """The verbs of a photo's bar that fit in ``width``, and those left
        for « … »: the trash, the gap that keeps it apart, and « … » always;
        on the right, the last ones leave first (see large, then the stars)."""
        left, right = ([s for s in side if s.id not in without] for side in suggester.for_bar())
        state = {"stars": stars}

        def buttons(specs, side):
            return [self._button(s.id, s.icon_in_bar(state), s.tint, s.tip or s.name, side,
                                 callable(s.bar_icon)) for s in specs]
        shown, left_out = list(right), []
        room = width - 2 * BAR_MARGIN - BAR_GAP - BAR_BUTTON  # Less the gap and « … ».
        room -= sum(b["width"] for b in buttons(left, "left"))
        while shown and sum(b["width"] for b in buttons(shown, "right")) > room:
            left_out.insert(0, shown.pop())
        return buttons(left, "left") + buttons(shown, "right"), left_out
