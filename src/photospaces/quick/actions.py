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

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from photospaces.core import CheckedSource, View, traits
from photospaces.core import actions as core
from photospaces.core.actions import (ACTIONS, ActionContext, ActionSpec, ActionSuggester,
                                      AskConfirm, AskName, Invocation, find, remember)
from photospaces.core.targets import Checked, Chosen, One, Shown, Subject, Target, Words

from .host import PageHost

BAR_BUTTON = 36  # A button of a photo's bar: its square.
BAR_MARGIN = 2  # At each end of the bar.
BAR_GAP = 24  # At least this much free between the trash and the other buttons.


class ActionItem(QObject):
    changed = Signal()

    def __init__(self, actions: Actions, spec: ActionSpec) -> None:
        super().__init__(actions)  # Owned here, never by QML's collector.
        self._actions = actions
        self.spec = spec
        self._shown = True
        self._reason = ""
        self._choices = 0

    def set_state(self, shown: bool, reason: str, choices: int) -> None:
        if (shown, reason, choices) != (self._shown, self._reason, self._choices):
            self._shown, self._reason, self._choices = shown, reason, choices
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

    @Property(bool, notify=changed)
    def choices(self) -> bool:
        """More than one choice here (« Noter » : 3, 2, 1 étoiles, aucune): a
        button opens them; with one (the album shown), it runs it."""
        return self._choices > 1

    @Slot(result="QVariantList")
    def menu(self):
        """Its choices, as a menu, on the checked photos."""
        return self._actions.choices_menu(self.spec)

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
            values = item.spec.values
            choices = len(values(suggester.context)) if values is not None and shown else 0
            item.set_state(shown, suggester.blocked(item.spec) if shown else "", choices)
        self.changed.emit()

    def suggester(self) -> ActionSuggester:
        page, library = self.page, self.page.library
        checked = page.view.source.checked(library, page.selection)  # Photos, faces, cameras.
        if page.trash_mode:  # The checks do not reach into the trash.
            checked = []
        return self._suggester(checked or page.grid.members, len(checked), not page.trash_mode)

    def photo_suggester(self, element) -> ActionSuggester:
        """For one photo's bar and « … » menu: that photo's traits alone."""
        return self._suggester([element], 0, False)

    def _suggester(self, in_play, checked: int, checks: bool) -> ActionSuggester:
        page, library = self.page, self.page.library
        current = page.collection_of(page.view)
        person = library.people.get(page.view.source.person_id) if page.view.source.person_id else None
        context = ActionContext(
            checked=checked,
            checks=checks,
            albums=tuple((a.id, a.name) for a in library.collections.albums()),
            current_album=(current.id, current.name) if current is not None and current.is_album
            else None,
            can_save_search=page.search.canSave,
            can_undo=page.controller.undo_stack.canUndo(),
            trash_count=library.trash_count(),
            sidecars_waiting=page.beside.waiting(),
            faces=page.controller.offered("faces"),
            people=self.people() if page.view.source.offers_people else (),
            current_person=(person.id, person.name) if person is not None and page.shows_faces else None,
            things=self._things(),
            current_thing=self._current_thing(),
            places=self._places(),
            events=self._events(),
            current_event=self._current_event(),
            **self._place_state(in_play if checked else ()),
            traits=traits.in_play(library, in_play, page.view.source),
            unplugged=self._unplugged(in_play),
        )
        return ActionSuggester(context, self.history)

    def _unplugged(self, in_play) -> str:
        """The name of an unplugged folder some of these are in, if any."""
        library = self.page.library
        if not library.anything_away:
            return ""
        for member in in_play:
            if member.is_element and library.is_unplugged(member):
                return library.disk_name(member)
        return ""

    def invocation(self, spec: ActionSpec) -> Invocation:
        """What a button invokes: the action, with its only choice if it has one
        (« Retirer de l'album » means from the album shown)."""
        if spec.values is not None:
            choices = spec.values(self.suggester().context)
            if len(choices) == 1:
                return Invocation(spec.id, *choices[0])
        return Invocation(spec.id, "", spec.name)

    # -- running ----------------------------------------------------------------------

    def people(self) -> tuple[tuple[str, str], ...]:
        """The people named, the most faces first (« Nommer » offers them)."""
        library = self.page.library
        counted = library.faces.counts(library) if hasattr(library, "faces") else {}
        people = sorted(library.people, key=lambda p: (-counted.get(p.id, 0), p.name.casefold()))
        return tuple((p.id, p.name) for p in people)

    def _place_state(self, checked) -> dict:
        """Whether the photos checked have a place proposed, or one at all."""
        checked = [e for e in checked if e.is_element]
        if not checked:
            return {}
        library = self.page.library
        proposed, located = library.places.proposals(library), library.places.located()
        has_proposal = any(e.id in proposed for e in checked)
        state = {"place_proposed": has_proposal, "place_said": has_proposal or any(e.id in located for e in checked)}
        if self.page.tab == "tags" and self.page.tag_kind == "events":  # Worked out only where offered.
            events = library.events.proposals(library)
            state["event_proposed"] = any(e.id in events for e in checked)
        return state

    def _events(self) -> tuple[tuple[str, str], ...]:
        """The person's events, the latest first (« Événement… » offers them)."""
        library = self.page.library
        events = library.events
        known = events.events()
        if not known:
            return ()
        latest: dict[str, float] = {}
        by_id = {e.id: e for e in library.elements_of(list(events.said()))}
        for element, nodes in events.said().items():
            e = by_id.get(element)
            if e is not None:
                for node in nodes:
                    latest[node] = max(latest.get(node, 0.0), e.sort_key[0])
        known = sorted(known, key=lambda e: (-latest.get(e.id, 0.0), e.name.casefold()))
        return tuple((e.id, events.title(e.id)) for e in known)

    def _current_event(self) -> tuple[str, str] | None:
        event = self.page.view.source.event
        if event is None:
            return None
        found = self.page.library.events.get(event)
        return (found.id, found.name) if found is not None else None

    def _places(self) -> tuple[tuple[str, str], ...]:
        """The places known, most photos first (« Localiser » offers them)."""
        places = self.page.library.places
        counted: dict[str, int] = {}
        for place in places.located().values():
            counted[place] = counted.get(place, 0) + 1
        known = sorted(places, key=lambda p: (-counted.get(p.id, 0), p.name.casefold()))
        return tuple((p.id, places.title(p.id)) for p in known)

    def _things(self) -> tuple[tuple[str, str], ...]:
        """Every category, those near what is shown first (``_near_things``)."""
        page = self.page
        if page.tab != "tags" or page.kind is not page.library.things:
            return ()
        categories = page.library.things.categories
        near = self._near_things()
        rest = sorted((c for c in categories if c.key not in near), key=lambda c: c.name.casefold())
        return tuple((k, categories.get(k).name) for k in near) + tuple((c.key, c.name) for c in rest)

    def _near_things(self) -> list[str]:
        """The categories « C'est ▾ » offers first: under the one shown, the
        finer ones, then it, then its parents; under « À confirmer », those
        proposed for the photos checked, and theirs."""
        page = self.page
        categories = page.library.things.categories
        source = page.view.source
        shown = source.thing
        if shown in categories:
            keys = [c.key for c in categories.children(shown)] + [shown] + list(categories.get(shown).parents)
        else:
            keys = []
            for element in page.grid.members:
                if element.path in page.selection:
                    key = source.proposed_of(element)
                    if key in categories:
                        keys += [key] + list(categories.get(key).parents)
        return list(dict.fromkeys(keys))[:12]

    def _current_thing(self) -> tuple[str, str] | None:
        source = self.page.view.source
        thing = source.thing
        if not self._things() or not thing:
            return None
        return thing, source.label

    @Slot(result="QVariantList")
    def thingMenu(self):
        """« C'est ▾ »: what each photo is shown under, the categories near,
        then « Autre catégorie… » (a name to type)."""
        spec = find("confirm_thing")
        near = set(self._near_things())
        items = [i for i, (arg, _) in zip(self.choices_menu(spec), spec.values(self.suggester().context))
                 if not arg or arg in near]
        menus = self.page.menus
        items.append(menus.item("Autre catégorie…", self._other_thing, bool(self._checked_paths())))
        return items

    def _other_thing(self) -> None:
        """A category by its name: the one so named, or the only one whose name holds it."""
        categories = self.page.library.things.categories
        questions = self.page.questions

        def chosen(text: str) -> None:
            from photospaces.core.folding import fold
            typed = fold(text.strip())
            if not typed:
                return
            exact = [c for c in categories if fold(c.name) == typed]
            found = exact or [c for c in categories if typed in fold(c.name)]
            if len(found) == 1:
                self.run(Invocation("confirm_thing", found[0].key, f"C'est : {found[0].name}"))
            elif not found:
                questions.tell("Autre catégorie", f"Aucune catégorie « {text.strip()} ».")
            else:
                questions.tell("Autre catégorie", f"Plusieurs catégories contiennent « {text.strip()} » :",
                               ", ".join(c.name for c in found[:12]))
        questions.name("C'est…", "Nom de la catégorie :", "", "Choisir", chosen)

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

    def target(self, spec: ActionSpec) -> Target:
        """What the bar gives ``spec`` to act on: what is checked; else the view,
        or the container shown, if it takes them. Settled now: a question asked
        or a view that changes meanwhile does not change it."""
        page = self.page
        view, words = page.view, self.words()
        # The checks do not reach into the trash.
        checked = () if page.trash_mode else tuple(self._checked_paths())
        if not checked or Chosen not in spec.targets:
            if Shown in spec.targets:
                collection = page.collection_of(view)
                return Shown(tuple(e.key for e in page.grid.members), words,
                             collection.name if collection is not None else view.label,
                             collection.id if collection is not None else None)
            if Subject in spec.targets:
                return Subject(id=view.source.key, name=view.label)
        return Checked(checked, words)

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
        ask, questions = core.question(spec, invocation), self.page.questions
        if isinstance(ask, AskName):
            known = None
            if ask.known is not None:  # The people named, wherever the faces are named from (the sheet).
                known = ask.known(dataclasses.replace(self.suggester().context, people=self.people()))
            questions.name(ask.title, ask.label(target), "", ask.yes,
                           lambda name: self._run(core.answered(invocation, name), target), known)
        elif isinstance(ask, AskConfirm):
            questions.confirm(ask.title, ask.text(self.suggester().context), ask.detail,
                              ask.yes, ask.no, lambda: self._run(invocation, target))
        else:
            self._run(invocation, target)

    def _run(self, invocation: Invocation, target: Target) -> None:
        kept = core.run(invocation, self.host, target)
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
        suggestions.show("action", self.suggester().suggest(text), self._choose)

    def _choose(self, suggestion) -> str:
        if not suggestion.enabled:
            return ""  # Greyed: its reason is written beside it.
        self.page.suggestions.hide()
        self.run(suggestion.invocation)
        return ""

    def _last(self):
        recent = self.suggester().recent(1)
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
        text = suggestion.text if suggestion.enabled else f"{suggestion.text}  ({suggestion.detail})"
        invocation = suggestion.invocation
        spec = core.find(suggestion.spec_id)
        icon = spec.icon_of(invocation.argument) if spec and invocation else ""
        return self.page.menus.item(
            text, (lambda: self.run(invocation, target)) if invocation else None,
            suggestion.enabled, indent, icon, spec.tint if icon else "")

    def choices_menu(self, spec: ActionSpec) -> list[dict]:
        self.page.menus.start()
        suggester = self.suggester()
        reason = suggester.blocked(spec)
        return [self.page.menus.item(label, lambda inv=Invocation(spec.id, arg, label): self.run(inv),
                                     not reason, icon=spec.icon_of(arg),
                                     tint=spec.tint if spec.value_icon else "")
                for arg, label in spec.values(suggester.context)]

    @Slot(result="QVariantList")
    def repeatMenu(self):
        menus = self.page.menus
        menus.start()
        return [menus.heading("Répéter, avec les photos cochées :")] + \
            [self._line(s) for s in self.suggester().recent(8)]

    @Slot(result="QVariantList")
    def allMenu(self):
        """« Autres » : every action, by theme."""
        menus = self.page.menus
        menus.start()
        items, group, in_albums = [], None, False
        for suggestion in self.suggester().all():
            spec = find(suggestion.spec_id)
            if spec.group != group:
                group, in_albums = spec.group, False
                items.append(menus.heading(group))
            if spec.values is not None and spec.id == "album_add":  # A long list: indented.
                if not in_albums:
                    items.append(menus.item(spec.name, None, False))
                    in_albums = True
                items.append(self._line(suggestion, indent=True))
            else:
                items.append(self._line(suggestion))
        return items

    @Slot(result="QVariantList")
    def nameMenu(self):
        """« Nommer ▾ »: the people named, the most faces first, then a new one."""
        menus = self.page.menus
        menus.start()
        some = bool(self._checked_paths())
        items = [menus.item("Nouvelle personne…",
                            lambda: self.run(Invocation("name_new", "", "Nouvelle personne")), some)]
        people = self.suggester().context.people
        if people:
            items.append(menus.heading("C'est…"))
            items += [menus.item(name, lambda i=person_id, n=name: self.run(
                Invocation("name_person", i, f"Nommer : {n}")), some) for person_id, name in people]
        return items

    @Slot(result="QVariantList")
    def albumMenu(self):
        return self.album_menu()

    def album_menu(self, target: Target | None = None, fresh: bool = True) -> list[dict]:
        """« Album ▾ »: on the checked photos, or on ``target`` (the sheet's photo)."""
        menus = self.page.menus
        if fresh:  # Else after another menu's items (the sheet's « Écrire sur les 6… »).
            menus.start()
        some = target is not None or bool(self._checked_paths())
        items = [menus.item("Nouvel album avec ces photos…",
                            lambda: self.run(Invocation("album_new", "", "Nouvel album"), target))]
        albums = self.page.library.collections.albums()
        if albums:
            items.append(menus.heading("Ajouter à un album"))
            items += [menus.item(f"Ajouter à « {a.name} »",
                                 lambda a=a: self.run(Invocation("album_add", a.id,
                                                                 f"Ajouter à « {a.name} »"), target),
                                 some)
                      for a in albums]
        return items

    @Slot(result="QVariantList")
    def eventMenu(self):
        return self.event_menu()

    def event_menu(self, target: Target | None = None, fresh: bool = True) -> list[dict]:
        """« Événement ▾ »: a new event, or one known (the latest first); on the
        checked photos, or on ``target`` (the sheet's photo)."""
        menus = self.page.menus
        if fresh:  # Else after another menu's items (the sheet's « Écrire sur les 6… »).
            menus.start()
        some = target is not None or bool(self._checked_paths())
        items = [menus.item("Nouvel événement avec ces photos…",
                            lambda: self.run(Invocation("event_new", "", "Nouvel événement"), target), some)]
        events = self._events()
        if events:
            items.append(menus.heading("Mettre dans"))
            items += [menus.item(f"« {title} »", lambda i=i, t=title: self.run(Invocation("event", i, t), target),
                                 some)
                      for i, title in events[:12]]
        return items

    @Slot(result="QVariantList")
    def placeMenu(self):
        return self.place_menu()

    def place_menu(self, target: Target | None = None, fresh: bool = True) -> list[dict]:
        """« Localiser ▾ »: a new place, or one known (the most photos first); on
        the checked photos, or on ``target`` (the sheet's photo)."""
        menus = self.page.menus
        if fresh:  # Else after another menu's items (the sheet's « Écrire sur les 6… »).
            menus.start()
        some = target is not None or bool(self._checked_paths())
        items = [menus.item("Nouveau lieu…",
                            lambda: self.run(Invocation("locate_new", "", "Nouveau lieu"), target), some),
                 menus.item("Chercher le lieu en ligne…",
                            lambda: self.run(Invocation("locate_online", "", "Chercher en ligne"), target), some)]
        places = self._places()
        if places:
            items.append(menus.heading("Localiser à"))
            items += [menus.item(title, lambda i=i, t=title: self.run(Invocation("locate", i, t), target), some)
                      for i, title in places[:12]]
        return items

    @Slot(result="QVariantList")
    def seeMenu(self):
        """« Voir ▾ »: the presentations, on the photos checked or else the view
        (seen large: the slideshow from the current photo)."""
        menus = self.page.menus
        menus.start()
        verbs = [v for v in (self.item(k) for k in ("slideshow", "book")) if v is not None and v.shown]

        def run(key, name):
            viewer = self.page.viewer
            if key == "slideshow" and viewer.shown and not self._checked_paths():
                viewer.slideshow()  # Seen large: from the current photo.
            else:
                self.run(Invocation(key, "", name))
        return [menus.item(v.name, lambda k=v.key, n=v.name: run(k, n), v.enabled) for v in verbs]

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
