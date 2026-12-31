"""Actions written rather than looked for among buttons.

There will never be enough buttons: every action is an entry of ``ACTIONS``,
declared by a trait (``trait``, docs/05): it is offered only where an object
in play carries that trait (core/traits.py),
and the action line finds it from a few words, its own or those of its
argument (« album mam » → « Ajouter à « Pour Mamie » »). The same registry
fills the « Toutes les actions » menu; a new action appears in both by itself.

What the user ran is an ``Invocation`` (action + argument), kept in a short
history: the most recent come first in the list and as quick buttons.

An action is an offer, not the gesture: its words, its place, when it is offered.
The gesture is the core's, a verb of a trait (``ActionSpec.does``; core/catalogue lists
them, for what has no screen). What only shows or asks more has a ``run`` instead: it acts on a ``Target``
(presentation/targets: the checked photos, one photo, the view) through a ``Host``, the program's verbs as
the interface provides them. What an action needs from the person (a name, a
confirmation) is declared (``asks``) and asked by the interface before
``run``, which stays synchronous. No Qt here: a button, a menu, the action
line or a key only invoke an action by its id.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import NamedTuple, Protocol

from photospaces.engine.model import BoundVerb

from photospaces.core.happened import DATABLE, HAPPENED
from photospaces.core.editable import EDITABLE
from photospaces.core.commented import COMMENTABLE
from photospaces.core.edits import EFFECTS, RETIRED
from photospaces.core.depicted import DEPICTIVE
from photospaces.core.border import PHOTO_NAMED, PHOTO_ONLY, Border
from photospaces.core.located import LOCATABLE
from photospaces.core.member import MEMBER
from photospaces.core.rated import RATEABLE
from photospaces.core.search import _fold
from photospaces.core.events import say_day
from photospaces.core.classed import THING
from photospaces.core.subjects import EVENT, NAMED, PERSON, REMOVABLE, About
from .targets import Chosen, One, OnScreen, Shown, Subject, Target
from .topics import ALBUMS, ALSO, BY_LINK, COPIED, EFFECT, INVOLVED, KEPT, MOVED, OCCASION, STARS, WHAT, WHERE, WHO, WHOSE, Topic
from .viewers import VIEWERS
from photospaces.core.traits import APPLICATION


@dataclass(frozen=True)
class ActionContext:
    """What the actions depend on, at the moment of typing."""

    checked: int = 0
    # The checks reach the photos shown: not in the trash, where nothing is
    # checked. Without them, what acts on the checked photos is not offered.
    checks: bool = True
    albums: tuple[tuple[str, str], ...] = ()  # (id, name)
    folders_used: tuple[tuple[str, str], ...] = ()  # (its path, its name): copied to, the last first.
    sites: tuple[tuple[str, str], ...] = ()  # Those that take photos by a form (presentation/links).
    preferences: tuple[tuple[str, str], ...] = ()
    aside: bool = False  # The settings, the help are shown: no photo to act on.
    help: tuple[tuple[str, str], ...] = ()  # The chapters of the manual.
    clouds: tuple[tuple[str, str], ...] = ()  # (its key, its host): the Nextclouds linked.
    current_album: tuple[str, str] | None = None  # The album shown, if any.
    can_save_search: bool = False
    can_undo: bool = False
    trash_count: int = 0
    # What can be looked for on the photos: a recogniser's key, what it proposes
    # (« Personnes »), its verb (« Reconnaître les visages »).
    recognisers: tuple[tuple[str, str, str], ...] = ()
    # What is known, (id, name), the last said first (core/tags.TagKind.known).
    everyone: tuple[tuple[str, str], ...] = ()  # The people named.
    # Who the faces in play are, or are proposed to be, if one person; else whose faces are shown.
    current_person: tuple[str, str] | None = None
    person_to_confirm: bool = False  # Not said yet of one of them.
    things: tuple[tuple[str, str], ...] = ()  # Every category one can say (key, name).
    # Those near the one shown or proposed (tab « Étiquettes », « Objets »): its menu shows them first.
    things_near: tuple[tuple[str, str], ...] = ()
    under_things: bool = False  # Some are shown under a category, said or proposed: « C'est bien cela ».
    unseen: frozenset[str] = frozenset()  # The recognisers that have not seen all these photos.
    places: tuple[tuple[str, str], ...] = ()  # (id, « Cancale (Bretagne) »): the places known.
    # The names of the places proposed for the photos in play (by their outing), and of those they are said to be at.
    places_proposed: frozenset[str] = frozenset()
    places_said: frozenset[str] = frozenset()
    in_place: bool = False  # A place is shown: a new one is made in it.
    events: tuple[tuple[str, str], ...] = ()  # (id, « Anniversaire de Lucie »): the person's events.
    edited: bool = False  # Some photos in play have a recipe.
    current_event: tuple[str, str] | None = None  # The event (or category) shown, if any.
    events_proposed: frozenset[str] = frozenset()  # Names: proposed for the photos in play (outing, dates, holiday).
    # The traits of the objects in play (traits.in_play); None: all of them.
    traits: frozenset[str] | None = None
    # The comments some photos have, each different one once, read when asked for.
    comments: Callable[[Sequence], Sequence[str]] = lambda paths: ()
    # The object itself one is about to act on (an album, a person…): the one of the menu
    # opened, else the one shown. What acts on it goes by its own traits.
    subject: About | None = None
    # Why the files of some photos in play cannot be read now (« le disque de … n'est pas
    # branché »): what needs them waits (``ActionSpec.needs_file``).
    unplugged: str = ""
    online: str = ""  # The server some photos in play are on: nothing is changed there.
    # Recipes waiting to be written beside their photos (a disk « De temps en temps »
    # or « Quand je le demande »: core/sidecar.SidecarWriter.waiting).
    sidecars_waiting: int = 0


@dataclass(frozen=True)
class Invocation:
    action: str  # ActionSpec.id
    argument: str = ""  # An album id, or the name typed for a new album.
    label: str = ""

    def to_dict(self) -> dict:
        return {"action": self.action, "argument": self.argument, "label": self.label}

    @classmethod
    def from_dict(cls, data: dict) -> Invocation:
        return cls(data["action"], data.get("argument", ""), data.get("label", ""))


@dataclass(frozen=True)
class AskName:
    """The action needs a name, unless the invocation already carries one."""

    title: str
    label: Callable[[Target], str]
    yes: str
    # The names already known, offered while typing (the people named): one of
    # them is chosen, or a new one typed.
    known: Callable[[ActionContext], list[str]] | None = None
    value: Callable[[ActionContext, Target], str] = lambda c, t: ""  # What is written there at first: its name now.
    detail: Callable[[ActionContext, Target], str] = lambda c, t: ""
    lines: bool = False  # Several lines may be written.
    blank: bool = False  # Nothing written is an answer too (« d'après ses photos »).


@dataclass(frozen=True)
class AskConfirm:
    """The action asks before doing what cannot be undone, or loses work."""

    title: str
    text: Callable[[ActionContext], str]
    detail: str
    yes: str
    no: str
    when: Callable[[ActionContext], bool] = lambda c: True  # Else done at once.


class Host(Protocol):
    """The program's verbs, as the interface provides them (on the undo stack)."""

    def more_stars(self, paths: Sequence[Path]) -> None: ...  # One more, after 3 back to 0.
    def check_all(self) -> None: ...  # The photos of the view.
    def invert(self) -> None: ...
    def clear_checks(self) -> None: ...
    def trash(self, paths: Sequence[Path]) -> None: ...
    def restore(self, paths: Sequence[Path] | None) -> None: ...  # None: everything.
    def empty_trash(self) -> None: ...
    def show_large(self, target: Target) -> None: ...  # One: among its view.
    def retouch(self, target: Target) -> None: ...  # The tools, on it, or on each in turn.
    def correct(self, paths: Sequence[Path]) -> None: ...  # Each measured, then all in one step.
    def send(self, destination: str, paths: Sequence[Path], border: Border) -> None: ...  # « clipboard », « mail ».
    def send_files(self, kind: str, target: Target, where: str = "") -> None: ...  # « folder », « zip »: asks how.
    def send_online(self, target: Target, account: str = "") -> None: ...  # « »: links one first.
    def import_photos(self) -> None: ...  # From a card, a phone, a folder: asks which.
    def show_preferences(self, key: str = "") -> None: ...

    def show_help(self, key: str = "") -> None: ...

    def show_first_steps(self) -> None: ...
    def forget_account(self, account: str) -> None: ...
    def choose_mailer(self) -> None: ...  # Where the person writes her messages.
    def output(self, output: str, target: Target) -> None: ...  # « pdf », « print », « web ».
    def present(self, presentation: str, target: Target) -> None: ...  # « slideshow », « book ».
    def open_externally(self, path: Path) -> None: ...  # With the system's usual application.
    def show_folder(self, path: Path) -> None: ...
    def check_days(self, paths: Sequence[Path]) -> None: ...  # The photos of their days.
    def show_info(self, path: Path) -> None: ...
    def show_checked(self) -> None: ...
    def save_search(self) -> None: ...
    def look_at(self, recogniser: str, paths: Sequence[Path]) -> None: ...  # On these alone.
    def recognise(self, recogniser: str) -> None: ...  # On every photo (asks first for the models).
    def name_faces(self, keys: Sequence, person: str, new: bool = False) -> None: ...
    def not_person(self, keys: Sequence, person_id: str) -> None: ...  # « Pas Lucie ».
    def unidentify(self, keys: Sequence) -> None: ...  # « Non identifié ».
    def show_face_photo(self, key) -> None: ...  # The photo of a face, seen large.
    def set_camera_owner(self, keys: Sequence, person: str, new: bool = False) -> None: ...  # « »: not identified.
    def locate_new(self, paths: Sequence[Path], name: str) -> None: ...  # Asks how to rank it.
    def do(self, verb: BoundVerb, paths: Sequence[Path], *args) -> str: ...  # A gesture of the core: what it made.
    def do_on(self, verb: BoundVerb, ids: Sequence[str], *args) -> str: ...  # On these objects themselves.
    def show_photos_of(self, person_id: str) -> None: ...  # On « Photos », by the filter.
    def present_kept(self, collection_id: str, presentation: str) -> None: ...  # As its view was kept.
    def involve(self, event_id: str, person_id: str) -> None: ...  # Asks as what.
    def browse(self, what: str, place_id: str) -> None: ...  # « wikipedia », « map »: in the browser.
    def rank_online(self, place_id: str) -> None: ...  # Its place in the base, found online.
    def locate_online(self, paths: Sequence[Path], text: str) -> None: ...  # A name sent, after a warning.
    def put_in_new_event(self, paths: Sequence[Path], name: str) -> None: ...  # Asks of what kind.
    def show_map(self, target: Target) -> None: ...
    def set_camera_clock(self, keys: Sequence, text: str) -> None: ...  # « +1 h ».
    def rename_camera(self, keys: Sequence, name: str) -> None: ...
    def show_camera_photos(self, keys: Sequence) -> None: ...
    def confirm_thing(self, paths: Sequence[Path], key: str) -> None: ...  # « C'est : Bateau ».
    def say_new_thing(self, paths: Sequence[Path], name: str) -> None: ...  # Made in the category shown.
    def add_category(self, parent: str, name: str) -> None: ...
    def move(self, subject: str, parent: str) -> None: ...  # In its tree; empty: at the top.
    def show_photos_of_thing(self, category: str) -> None: ...  # On « Photos », by the filter.
    def refuse_thing(self, paths: Sequence[Path], key: str) -> None: ...  # « Pas : Bateau ».
    def choose_folder(self) -> None: ...
    def ask_outside_assistant(self) -> None: ...  # How much it may know (photospaces.mcp).
    def change_font_size(self, step: int) -> None: ...
    def undo(self) -> None: ...


@dataclass(frozen=True)
class Verb:
    """One of the few words the bar shows, always in the same place."""

    key: str
    word: str
    behind: bool = True  # On faces, it acts on their photos; else on the faces themselves.


LOOK = Verb("look", "Regarder")
SHARE = Verb("share", "Partager")
TIDY = Verb("tidy", "Ranger")
SAY = Verb("say", "Qui, où, quoi", behind=False)
EDIT = Verb("edit", "Retoucher", behind=False)
TRASH = Verb("trash", "Corbeille")
VERBS = (LOOK, SHARE, TIDY, SAY, EDIT, TRASH)  # In the bar's order.

# The targets an action takes (presentation/targets).
CHOSEN = (Chosen, One)  # Designated by the person: whatever changes the photos.
ANY = (Chosen, One, Shown)  # The view too, nothing checked: only what changes nothing.


# What an action does: on a target, with its argument, through the host; it
# returns what to remember instead of the invocation, if anything.
Run = Callable[[Host, Target, str], "Invocation | None"]


KNOWN = 5  # So many names already known in a menu, the last used; the others by its field (asked 2026-12-30).


class Choice(NamedTuple):
    """One value an action can take."""

    argument: str
    name: str  # Under its topic, where the rest is said: « Nina ».
    label: str  # Alone, in the action line and the history: « Nommer : Nina ».


class Choices:
    """The values an action offers for its argument."""

    noun = ""  # What its menu's field looks for (« un lieu »); none: all are shown.

    def all(self, c: ActionContext) -> list[Choice]:
        raise NotImplementedError

    def shown(self, c: ActionContext) -> list[Choice]:
        """Those its menu shows at first."""
        return self.all(c)[:KNOWN]

    def label(self, c: ActionContext, argument: str) -> str | None:
        """How the value is said now; None if it is no longer one."""
        return next((v.label for v in self.all(c) if v.argument == argument), None)

    def icon(self, argument: str) -> str:
        return ""

    def heard(self, c: ActionContext, sentence) -> Choice | None:
        """The value a request names (presentation/requests.Sentence); its words are taken."""
        found = sentence.find(((v.name, v) for v in self.all(c)), once=True)
        return found[0].things[0] if found else None


class Known(Choices):
    """The objects already known, by their names: ``of(context)`` gives (id, name)."""

    def __init__(self, of: Callable[[ActionContext], Sequence[tuple[str, str]]], label: str, noun: str) -> None:
        self.of, self.words, self.noun = of, label, noun

    def all(self, c: ActionContext) -> list[Choice]:
        return [Choice(key, name, self.words.format(name)) for key, name in self.of(c)]


class OfShown(Choices):
    """The one object shown, if any (« Retirer de l'album « Été » »); ``name``: as its menu says it."""

    def __init__(self, of: Callable[[ActionContext], tuple[str, str] | None], label: str, name: str = "") -> None:
        self.of, self.words, self.short = of, label, name or label

    def all(self, c: ActionContext) -> list[Choice]:
        current = self.of(c)
        return [Choice(current[0], self.short.format(current[1]), self.words.format(current[1]))] if current else []


class Stars(Choices):
    def all(self, c: ActionContext) -> list[Choice]:
        return [Choice(str(n), _plural(n, "étoile"), f"Noter : {_plural(n, 'étoile')}") for n in (3, 2, 1)] + \
            [Choice("0", "Aucune étoile", "Retirer la note")]

    def icon(self, argument: str) -> str:
        return f"stars_{argument}"

    def heard(self, c: ActionContext, sentence) -> Choice | None:
        """« trois étoiles », « note maximum », « enlève les étoiles »."""
        n = {"une": "1", "un": "1", "deux": "2", "trois": "3"}
        if re.search(r"\b(?:enlev\w*|retir\w*|efface\w*|aucune|sans|zero)\b", sentence.folded):
            sentence.take(r"\b(?:etoiles?|notes?)\b")
            said = "0"
        elif (m := sentence.take(r"\b([0-3]|une?|deux|trois)\b(?: etoiles?)?")) is not None:
            said = n.get(m[1], m[1])
        elif sentence.take(r"\bmaxi\w*"):
            said = "3"
        else:
            return None
        return next(v for v in self.all(c) if v.argument == said)


class Kept(Choices):
    """The views kept of the album or rule: « Diaporama », « Livre »."""

    def all(self, c: ActionContext) -> list[Choice]:
        return [Choice(k, v.label, f"{v.label} de « {c.subject.name} »") for k, v in VIEWERS.items()
                if k in c.subject.views]


class AndOther(Known):
    """Those used (folders, accounts), then ``other``: one more."""

    def __init__(self, of, label: str, noun: str, other: Choice) -> None:
        super().__init__(of, label, noun)
        self.other = other

    def all(self, c: ActionContext) -> list[Choice]:
        return super().all(c) + [self.other]

    def shown(self, c: ActionContext) -> list[Choice]:
        return super().all(c)[:KNOWN] + [self.other]


class Places(Known):
    """Where a subject may go in its tree: the top of the tree too, if it is not there."""

    def all(self, c: ActionContext) -> list[Choice]:
        top = [] if c.subject.at_top else [Choice("", "En haut de la liste", self.words.format("En haut de la liste"))]
        return top + super().all(c)


class AlsoIn(Choices):
    """Where the person put a category as well: to take it out of there."""

    def all(self, c: ActionContext) -> list[Choice]:
        return [Choice(key, text, text) for key, name in c.subject.also
                for text in (f"Ne plus mettre dans « {name} »",)]


class Effects(Choices):
    def all(self, c: ActionContext) -> list[Choice]:
        return [Choice(key, name, f"Effet : {name}") for key, (name, _) in EFFECTS.items() if key not in RETIRED] + \
            ([Choice("", "Aucun effet", "Aucun effet")] if c.edited else [])


class Owners(Known):
    """Whose a camera is: a person, or nobody one knows."""

    NOBODY = Choice("", "Non identifié", "Non identifié")

    def all(self, c: ActionContext) -> list[Choice]:
        return super().all(c) + [self.NOBODY]

    def shown(self, c: ActionContext) -> list[Choice]:
        return super().shown(c)[:KNOWN] + [self.NOBODY]


class Recognisers(Choices):
    """What the application can recognise on the photos, by the verb of each."""

    def all(self, c: ActionContext) -> list[Choice]:
        return [Choice(key, name, f"{verb}…") for key, name, verb in c.recognisers]


class Categories(Known):
    """The menu shows those near what is shown, if there are, else the last said."""

    def shown(self, c: ActionContext) -> list[Choice]:
        if not c.things_near:
            return super().shown(c)
        return [Choice(key, name, self.words.format(name)) for key, name in c.things_near[:KNOWN]]


@dataclass(frozen=True)
class ActionSpec:
    id: str
    name: str  # As in the menu: « Ajouter à un album… »
    words: tuple[str, ...] = ()  # Other words that find it (folded).
    verb: Verb | None = None  # Whose menu holds it; None: elsewhere (docs/07).
    topic: Topic | None = None  # What it is about, in that menu (presentation/topics).
    # Its line there, if not its name: under its topic, on this target; empty: only by typing.
    line: str | Callable[[ActionContext, Target], str] | None = None
    # The targets it takes; (): it acts on no member, whatever the target.
    targets: tuple[type[Target], ...] = CHOSEN
    but: tuple[type[Target], ...] = ()  # Nor these, though of a kind it takes.
    choices: Choices | None = None  # The values of its argument, if it has some.
    # A free argument: what the typed words become (« Nouvel album « Été » »).
    free: Callable[[str], str] | None = None
    # The action whose menu field its words are typed in, under what is known (« Cancale »,
    # else « Nouveau lieu « Cancale » »): it has no line of its own there.
    field_of: str = ""
    available: Callable[[ActionContext], bool] = lambda c: True
    trait: str = APPLICATION  # The trait that declares it.
    # The gesture it offers (core: a verb of a trait), and what it always gives it
    # (« à gauche »); else its argument is what the person chose or typed.
    does: BoundVerb | None = None
    given: tuple = ()
    # What does not end in a gesture (to show, to ask more, to put out), or starts it otherwise.
    run: Run | None = None
    asks: AskName | AskConfirm | None = None
    remembered: bool = True  # In the history, for « Répéter ».
    # Why it cannot be done now, though offered (greyed, with its reason).
    blocked: Callable[[ActionContext], str] = lambda c: ""
    # It reads or moves the photos' files: not while their disk is unplugged.
    needs_file: bool = False
    # How one asks for it in a sentence (a pattern, on folded text; ``name``: what is free
    # in it), for the requests (presentation/requests); empty: only by its words.
    said: str = ""
    # How a button shows it: its word under the icon, its icon, its tooltip.
    word: str = ""
    icon: str = ""
    tip: str = ""
    # Where it is offered: « line » (« Que faire ? », « Autres », the history)
    # and « photo » (the « … » menu of one photo).
    menus: tuple[str, ...] = ("line",)
    # Its place in a photo's own bar, if it has one: « left » or « right »,
    # then ``bar_order``; shown where the photo carries its trait. There, its
    # icon if not ``icon``, or made from the photo's state (``{"stars": 2}``),
    # and its own colour, a name of the charter (« star »), if it has one.
    bar: str = ""
    bar_order: int = 0
    bar_icon: str | Callable[[dict], str] = ""
    tint: str = ""
    # When the photo is too narrow for it, it leaves the bar for « … »: there
    # this action stands for it, if it has one (the stars: « Noter… »).
    instead: str = ""

    def act(self, host: Host, target: Target, argument: str) -> Invocation | None:
        """What it does; returns what to remember instead of the invocation, if anything."""
        if self.run is not None:
            return self.run(host, target, argument)
        if self.does is not None:
            target.do(host, self.does, self.given_to(argument))
        return None

    def given_to(self, argument: str) -> tuple:
        """What its gesture gets besides the photos."""
        if self.given or (self.choices is None and self.free is None):
            return self.given
        return (self.does.takes[0].read(argument) if self.does.takes else argument,)

    @property
    def of_subject(self) -> bool:
        """It acts on an object itself, not on photos."""
        return Subject in self.targets

    @property
    def may_be_blank(self) -> bool:
        return isinstance(self.asks, AskName) and self.asks.blank

    def takes(self, target: Target) -> bool:
        return not self.targets or (isinstance(target, self.targets) and not isinstance(target, self.but))

    def line_on(self, context: ActionContext, target: Target) -> str:
        """Its line in its verb's menu."""
        if self.line is None:
            return self.name
        return self.line if isinstance(self.line, str) else self.line(context, target)

    @property
    def repeats(self) -> bool:
        """Worth doing again on other photos: it was done to those designated."""
        return self.remembered and Chosen in self.targets

    @property
    def needs_checked(self) -> bool:
        """From the bar it needs checks: it takes several members, but not the view."""
        return Chosen in self.targets and Shown not in self.targets

    def icon_of(self, argument: str) -> str:
        return self.choices.icon(argument) if self.choices is not None else ""

    def icon_in_bar(self, state: dict) -> str:
        if callable(self.bar_icon):
            return self.bar_icon(state)
        return self.bar_icon or self.icon

    def vocabulary(self) -> tuple[str, ...]:
        return tuple(_tokens(self.name)) + self.words


def _said(text: str, names: frozenset[str]) -> str:
    """« C'est bien ici : Cancale », when there is one name for all."""
    return f"{text} : {next(iter(names))}" if len(names) == 1 else text


def _new_album(host: Host, target: Target, name: str) -> Invocation:
    album = host.do(MEMBER.add_to_new, target.paths, name)
    # Again later means « add to this album », not a second album.
    return Invocation("album_add", album, f"Ajouter à « {name.strip()} »")


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("s" if n > 1 else "")


def _look_for(recogniser: str, what: str, trait: str, topic: Topic) -> ActionSpec:
    """« Chercher les objets sur cette photo »: a recogniser, on those it has not seen."""
    return ActionSpec(f"look_{recogniser}", f"Chercher les {what} sur ces photos", ("reconnaitre", "reconnaissance"),
                      available=lambda c: recogniser in c.unseen, trait=trait, remembered=False,
                      verb=SAY, topic=topic,
                      line=lambda c, t: f"Chercher les {what} sur {'ces photos' if len(t.paths) > 1 else 'cette photo'}",
                      run=lambda h, t, a: h.look_at(recogniser, t.paths))


def _same(comments: Sequence[str]) -> str:
    return comments[0] if len(comments) == 1 else ""


def _replacing(c: ActionContext, t: Target) -> str:
    """Said before words are lost: those of several photos, that differ."""
    n = len(c.comments(t.paths))
    return f"{n} commentaires différents y sont déjà : celui-ci prendra leur place." if n > 1 else \
        "Laissez vide pour n'en avoir aucun."


def _on_itself(id: str, name: str, words: tuple[str, ...], trait: str, offered=lambda c: True, **more) -> ActionSpec:
    """A verb of an album, a person, a place…: in the « … » of its line, and by typing where it is shown."""
    return ActionSpec(id, name, words, trait=trait, targets=(Subject,), remembered=False,
                      available=lambda c: c.subject is not None and offered(c), **more)


def _the(c: ActionContext) -> str:
    """« l'album « Été » »."""
    return f"{c.subject.what} « {c.subject.name} »"


def _period(period) -> str:
    if period is None:
        return ""
    start, end = map(say_day, period)
    return start if start == end else f"{start} – {end}"


OF_SUBJECTS: list[ActionSpec] = [
    _on_itself("show_kept", "Montrer comme gardé", ("diaporama", "livre", "projection"), "Presented",
               lambda c: bool(c.subject.views), choices=Kept(), topic=KEPT,
               run=lambda h, t, a: h.present_kept(t.id, a)),
    _on_itself("person_photos", "Voir ses photos", ("photos", "voir", "personne"), "Person",
               run=lambda h, t, a: h.show_photos_of(t.id)),
    _on_itself("place_wikipedia", "Voir sur Wikipédia", ("wikipedia", "encyclopedie", "lieu"), "Place",
               run=lambda h, t, a: h.browse("wikipedia", t.id)),
    _on_itself("place_map", "Voir sur la carte", ("carte", "plan", "lieu"), "Place",
               blocked=lambda c: "" if c.subject.on_a_map else "on ne sait pas encore où il se trouve",
               run=lambda h, t, a: h.browse("map", t.id)),
    _on_itself("place_rank", "Chercher en ligne pour le ranger…", ("lieu", "ranger", "internet"), "Place",
               line=lambda c, t: "Chercher de nouveau en ligne…" if c.subject.ranked
               else "Chercher en ligne pour le ranger…",
               run=lambda h, t, a: h.rank_online(t.id)),
    _on_itself("thing_photos", "Voir ses photos", ("photos", "voir", "categorie"), "Thing",
               lambda c: bool(c.subject.photos), run=lambda h, t, a: h.show_photos_of_thing(t.id)),
    _on_itself("thing_add", "Nouvelle catégorie dessous…", ("nouvelle", "categorie", "ajouter", "creer"), "Thing",
               free=lambda name: f"Nouvelle catégorie « {name} »",
               run=lambda h, t, a: h.add_category(t.id, a),
               asks=AskName("Nouvelle catégorie", lambda t: f"Nom de la catégorie, sous « {t.name} » :", "Créer")),
    _on_itself("thing_not_in", "Ne plus mettre aussi dans…", ("retirer", "categorie", "enlever"), "Thing",
               lambda c: bool(c.subject.also), does=THING.not_also_in, choices=AlsoIn()),
    _on_itself("move", "Déplacer vers…", ("deplacer", "ranger", "mettre"), "Movable",
               run=lambda h, t, a: h.move(t.id, a), topic=MOVED,
               choices=Places(lambda c: c.subject.places, "Déplacer vers : {}", "dans la liste")),
    _on_itself("thing_also", "Aussi dans…", ("aussi", "ranger", "categorie"), "Thing",
               does=THING.also_in, topic=ALSO,
               choices=Known(lambda c: c.subject.also_places, "Aussi dans : {}", "une catégorie")),
    _on_itself("born", "Date de naissance…", ("naissance", "ne", "nee", "anniversaire", "age"), "Person",
               does=PERSON.set_born, free=lambda day: f"Date de naissance : {day}",
               asks=AskName("Date de naissance", lambda t: f"Date de naissance de {t.name}\n"
                                                           "(14/06/1975, ou 14 juin 1975) :", "Enregistrer",
                            value=lambda c, t: say_day(c.subject.born) if c.subject.born else "")),
    _on_itself("event_dates", "Dates…", ("dates", "jour", "jours", "periode", "evenement"), "Event",
               does=EVENT.set_dates, free=lambda text: f"Dates : {text}",
               asks=AskName("Dates de l'événement",
                            lambda t: f"« {t.name} » : le jour (14/07/2024), ou du premier au dernier jour "
                                      "(14/07/2024 – 20/07/2024).\nVide : d'après ses photos.", "Enregistrer",
                            value=lambda c, t: _period(c.subject.period), blank=True)),
    _on_itself("rename", "Renommer…", ("nom", "appeler", "changer"), "Named",
               does=NAMED.rename, free=lambda name: f"Renommer : « {name} »",
               asks=AskName("Renommer", lambda t: f"Nouveau nom de « {t.name} » :", "Renommer",
                            value=lambda c, t: c.subject.name)),
    _on_itself("delete", "Supprimer…", ("supprimer", "effacer", "enlever", "retirer"), "Removable",
               does=REMOVABLE.delete,
               asks=AskConfirm("Supprimer",
                               lambda c: f"Supprimer {_the(c)}"
                                         + (f", dit sur {_plural(c.subject.photos, 'photo')} ?" if c.subject.photos else " ?"),
                               "Aucune photo n'est touchée, et « Annuler » le remet.", "Supprimer", "Garder",
                               when=lambda c: c.subject.photos != 0)),  # A mistake, on no photo: at once.
    _on_itself("event_person", "Ajouter une personne…", ("personne", "qui", "concerne", "evenement"), "Event",
               choices=Known(lambda c: c.everyone, "Concerne : {}", "une personne"), topic=INVOLVED,
               run=lambda h, t, a: h.involve(t.id, a)),
]

ACTIONS: list[ActionSpec] = [
    ActionSpec("large", "Voir en grand", ("afficher", "ouvrir", "agrandir", "regarder"),
               trait="Previewable",
               verb=LOOK, but=(OnScreen,), line="En grand", targets=ANY,
               said=r"\ben grand\b|\bagrandi\w*\b(?!.*\btexte)",
               run=lambda h, t, a: h.show_large(t),
               word="En grand", icon="large", tip="Voir les photos cochées en grand", bar="right",
               bar_icon="expand", bar_order=2),
    ActionSpec("slideshow", "Diaporama", ("defiler", "projection", "montrer", "plein", "ecran"),
               trait="Previewable",
               verb=LOOK, line=lambda c, t: "Diaporama, à partir de cette photo" if t.one else "Diaporama", targets=ANY,
               said=r"\bdiaporamas?\b|\bdefiler\b|\bprojet\w+\b|\bplein ecran\b",
               run=lambda h, t, a: h.present("slideshow", t),
               tip="Montrer en plein écran, une photo après l'autre : les photos cochées, "
                   "ou toutes celles de la vue"),
    ActionSpec("book", "Livre", ("livre", "pages", "mise", "page", "imprimer", "feuilleter"),
               trait="Previewable",
               verb=LOOK, but=(OnScreen,), targets=ANY,
               said=r"\b(?:un|en|le) livre\b|\bfeuillet\w+\b",
               run=lambda h, t, a: h.present("book", t),
               tip="Mettre en pages, deux par deux, avec les légendes : les photos cochées, "
                   "ou toutes celles de la vue"),
    ActionSpec("map", "Carte", ("carte", "plan", "lieux", "ou", "geographie"),
               trait="Locatable", remembered=False,
               verb=LOOK, line="Sur la carte", targets=ANY,
               said=r"\b(?:sur|la|une) carte\b",
               run=lambda h, t, a: h.show_map(t),
               word="Carte", icon="place",
               tip="Voir sur une carte où ont été prises les photos cochées, ou toutes celles de la vue"),
    ActionSpec("show_checked", "Voir les photos cochées", ("afficher", "selection"),
               trait="Checkable",
               targets=(),
               run=lambda h, t, a: h.show_checked()),
    ActionSpec("retouch", "Recadrer, redresser, régler…",
               ("retoucher", "retouche", "recadrer", "redresser", "lumiere", "ombres", "contraste", "couleur", "corriger"),
               trait="Editable", remembered=False,
               verb=EDIT,
               run=lambda h, t, a: h.retouch(t),
               tip="Les outils de retouche ; l'original n'est jamais modifié"),
    # Outputs (presentation/outputs): through the output layer, into « Sorties ». They read the
    # files, but are not ``needs_file``: photos whose disk is away, the output itself
    # asks for it, or goes out without them (quick/outputs, decided 2026-12-28).
    ActionSpec("correct", "Corriger automatiquement",
               ("auto", "ameliorer", "couleurs", "lumiere", "balance", "chance"),
               trait="Editable", needs_file=True,
               verb=EDIT,
               said=r"\bcorrig\w+\b|\bamelior\w+\b|\barrang\w+\b|\b(?:trop |toutes? )?(?:sombres?|claires?|jaunes?)\b",
               run=lambda h, t, a: h.correct(t.paths),
               tip="Chaque photo mesurée pour elle-même : la dominante retirée, les tons étirés"),
    ActionSpec("lighten", "Éclaircir les ombres",
               ("ombres", "sombre", "eclaircir", "lumiere", "contre-jour", "fill light"), trait="Editable",
               verb=EDIT,
               said=r"\beclairci\w*\b(?: les ombres)?",
               does=EDITABLE.lighten,
               tip="Ce qui est sombre seulement ; encore un clic : un peu plus. À ajuster avec « Ombres », dans la retouche"),
    ActionSpec("turn_left", "Tourner à gauche", ("pivoter", "rotation", "redresser"), trait="Editable",
               verb=EDIT,
               said=r"\b(?:tourne\w*|pivote\w*|remet\w*)\b(?=.*\bgauche\b)",
               does=EDITABLE.turn, given=(-1,)),
    ActionSpec("turn_right", "Tourner à droite", ("pivoter", "rotation", "redresser"), trait="Editable",
               verb=EDIT,
               said=r"\b(?:tourne\w*|pivote\w*)\b(?!.*\bgauche\b)|\bremet\w*\b(?=.* a droite\b)",
               does=EDITABLE.turn, given=(1,)),
    ActionSpec("mirror", "Miroir", ("retourner", "inverser", "symetrie"), trait="Editable",  # Rare: by typing.
               does=EDITABLE.mirror),
    ActionSpec("effect", "Effet…", ("filtre", "noir", "blanc", "ancien", "style"), trait="Editable",
               choices=Effects(),
               verb=EDIT, topic=EFFECT,
               said=r"\b(?:met\w*|pass\w*|effet)\b(?=.*\b(?:noir|effet|filtre)\b)|\ben (?=noir et blanc\b)",
               does=EDITABLE.effect),
    ActionSpec("original", "Revenir à l'original", ("annuler", "retirer", "effacer", "retouche", "defaire"),
               available=lambda c: c.edited, trait="Editable", remembered=False,
               verb=EDIT,
               said=r"\brevien\w* a l'originale?s?\b|\bremet\w* l'originale?s?\b|\bretir\w* (?:les? |la )?retouches?\b",
               does=EDITABLE.restore,
               tip="Les photos comme elles ont été prises ; « Annuler » rend la retouche"),
    ActionSpec("save_version", "Enregistrer comme version",
               ("version", "enregistrer", "copie", "exporter", "jpeg", "retouchée", "lzn"),
               available=lambda c: c.edited,
               trait="Editable", needs_file=True,  # In « Que faire ? », « Autres », the retouching's head.
               verb=EDIT,
               run=lambda h, t, a: h.save_versions(t.paths),
               tip="La photo telle que retouchée, en une image à part ; l'original n'est pas modifié"),
    ActionSpec("mail", "Joindre à un courriel", ("courriel", "mail", "email", "message", "envoyer", "partager"),
               trait="Previewable", menus=("line", "photo"),
               verb=SHARE,
               said=r"\b(?:par |dans |a |en )?(?:un |mon )?(?:courriels?|e-?mails?|mails?)\b",
               run=lambda h, t, a: h.send("mail", t.paths, PHOTO_NAMED),
               tip="Un nouveau message s'ouvre dans votre messagerie, les photos déjà jointes, "
                   "comme vous les voyez ; rien ne part sans vous"),
    ActionSpec("mailer", "Changer de messagerie…", ("messagerie", "courriel", "mail", "gmail", "outlook", "thunderbird"),
               targets=(), remembered=False,
               run=lambda h, t, a: h.choose_mailer()),
    ActionSpec("copy", "Copier", ("copier", "coller", "presse", "papiers", "courriel", "mail", "joindre"),
               trait="Previewable", menus=("line", "photo"), remembered=False,
               verb=SHARE,
               line="Copier, pour coller ailleurs",
               run=lambda h, t, a: h.send("clipboard", t.paths, PHOTO_NAMED),
               tip="Les photos comme vous les voyez, à coller dans un message, un dossier, un texte (Ctrl+C) ; "
                   "ni le lieu, ni la date, ni les personnes ne partent avec elles"),
    ActionSpec("copy_nameless", "Copier sans les noms de fichiers", ("copier", "coller", "anonyme", "nom", "noms"),
               trait="Previewable", remembered=False,
               verb=SHARE,
               run=lambda h, t, a: h.send("clipboard", t.paths, PHOTO_ONLY),
               tip="Pareil, et les fichiers s'appellent « Photo 01.jpg », « Photo 02.jpg »…"),
    ActionSpec("copy_to", "Copier dans un dossier…", ("copier", "dossier", "cle", "usb", "disque", "exporter", "envoyer"),
               trait="Previewable", remembered=False,
               verb=SHARE, topic=COPIED, targets=ANY,
               choices=AndOther(lambda c: c.folders_used, "Copier dans « {} »", "une destination",
                                Choice("", "Dans un dossier, sur une clé…", "Copier dans un dossier, sur une clé…")),
               run=lambda h, t, a: h.send_files("folder", t, a),
               tip="Les photos comme vous les voyez, dans un nouveau dossier ; rien d'autre ne part avec elles"),
    ActionSpec("zip", "Faire un seul fichier (zip)…", ("zip", "fichier", "joindre", "archive", "exporter", "envoyer"),
               trait="Previewable", remembered=False,
               verb=SHARE, topic=COPIED, targets=ANY, line="Dans un seul fichier (zip)…",
               run=lambda h, t, a: h.send_files("zip", t),
               tip="Toutes les photos en un fichier, facile à joindre ou à déposer"),
    ActionSpec("cloud", "Envoyer par un lien…", ("lien", "nextcloud", "zaclys", "cloud", "internet", "envoyer", "publier", "swisstransfer", "album"),
               trait="Previewable", remembered=False,
               verb=SHARE, topic=BY_LINK, targets=ANY,
               choices=AndOther(lambda c: (*c.clouds, *c.sites), "Envoyer par {}", "un compte",
                                Choice("", "Relier un Nextcloud…", "Envoyer par un lien : relier un Nextcloud…")),
               run=lambda h, t, a: h.send_online(t, a),
               tip="Les photos déposées chez un hébergeur, et un lien pour les voir, jusqu'à une date"),
    ActionSpec("cloud_forget", "Oublier un Nextcloud…", ("nextcloud", "compte", "oublier", "cloud"),
               targets=(), remembered=False,
               choices=Known(lambda c: c.clouds, "Oublier {}", "un compte"),
               run=lambda h, t, a: h.forget_account(a)),
    ActionSpec("print", "Imprimer…", ("imprimante", "papier", "tirage"),
               trait="Previewable",
               verb=SHARE, targets=ANY,
               said=r"\bimprim\w+\b|\bpapier\b|\btirages?\b",
               run=lambda h, t, a: h.output("print", t),
               tip="Les photos cochées, ou celles de la vue, mises en pages et imprimées"),
    ActionSpec("pdf", "Faire un PDF…", ("pdf", "fichier", "envoyer", "livre", "exporter"),
               trait="Previewable",
               verb=SHARE, targets=ANY,
               said=r"\bpdf\b",
               run=lambda h, t, a: h.output("pdf", t),
               tip="Les photos cochées, ou celles de la vue, mises en pages dans un fichier PDF"),
    ActionSpec("web", "Faire une page Web…", ("web", "internet", "site", "html", "navigateur"),
               trait="Previewable",
               verb=SHARE, targets=ANY,
               said=r"\bpages? web\b|\bsite\b",
               run=lambda h, t, a: h.output("web", t),
               tip="Les photos cochées, ou celles de la vue, avec leurs légendes, en une page "
                   "qui s'ouvre dans tout navigateur"),
    ActionSpec("album_add", "Ajouter à un album…", ("mettre", "ranger", "album"),
               choices=Known(lambda c: c.albums, "Ajouter à « {} »", "un album"), trait="Member",
               verb=TIDY, topic=ALBUMS,
               said=r"\b(?:met\w*|ajoute\w*|range\w*|class\w+)\b(?=.*\b(?:album|dans|avec|a)\b)",
               does=MEMBER.add),
    ActionSpec("album_new", "Nouvel album avec ces photos…",
               ("nouveau", "creer", "album"), free=lambda name: f"Nouvel album « {name} »",
               trait="Member",
               verb=TIDY, topic=ALBUMS, field_of="album_add",
               said=r"\b(?:nouvel|cree\w*|creer|fai(?:s|re|tes)|prepare\w*)\b(?:(?!\bavec\b)[^,])*?\balbum\b(?:\s*:)?(?:\s+(?:qui s'appelle|nomme|appele|intitule))?(?:\s+(?!avec\b|des? |pour les |d')(?P<name>.+?)(?=\s+avec (?:les|des|ces|celles|toutes)\b|$))?",
               run=_new_album, remembered=False,
               asks=AskName("Nouvel album",
                            lambda t: f"Nom de l'album ({_plural(len(t.paths), 'photo')}) :",
                            "Créer l'album")),
    ActionSpec("album_remove", "Retirer de l'album", ("enlever", "sortir", "album"),
               choices=OfShown(lambda c: c.current_album, "Retirer de l'album « {} »", "Retirer de « {} »"), available=lambda c: c.current_album is not None,
               trait="Member",
               verb=TIDY, topic=ALBUMS,
               does=MEMBER.take_out,
               word="Retirer", icon="album_remove", menus=("line", "photo"),
               tip="Retirer de cet album : les photos restent partout ailleurs, intactes"),
    ActionSpec("rate", "Noter…",
               ("note", "etoile", "etoiles", "prefere", "favori", "favoris", "aime", "coeur"),
               trait="Rateable", choices=Stars(), verb=TIDY, topic=STARS,
               said=r"\b(?:donne\w*|met\w*|attribue\w*|enleve\w*|retire\w*|efface\w*)\b(?=.*\b(?:etoiles?|note)\b)|\bnote[rz]?\b(?=.*\b(?:[0-3]|une?|deux|trois|maxi\w*)\b)",
               does=RATEABLE.rate,
               tint="star",
               word="Noter", icon="favorite", tip="Donner de 0 à 3 étoiles aux photos cochées"),
    # The stars of a photo's bar show its rating (none: one star in dashes);
    # a click gives one more, after three back to none.
    ActionSpec("more_stars", "Une étoile de plus", menus=(), trait="Rateable", bar="right",
               bar_order=1,
               bar_icon=lambda state: f"stars_{state.get('stars', 0)}", tint="star", instead="rate",
               verb=TIDY, targets=(One,),
               run=lambda h, t, a: h.more_stars(t.paths), icon="favorite",
               tip="Un clic : une étoile de plus ; après trois, plus d'étoile"),
    ActionSpec("save_search", "Enregistrer la recherche…",
               ("regle", "garder", "memoriser", "sauver"),
               available=lambda c: c.can_save_search, trait="Collecting",
               targets=(),
               run=lambda h, t, a: h.save_search()),
    # What a recogniser proposes, looked for on demand on every photo (quick/recognising).
    ActionSpec("recognise", "Reconnaître…", ("reconnaissance", "chercher", "detecter", "analyser"),
               choices=Recognisers(), available=lambda c: bool(c.recognisers), remembered=False,
               targets=(),
               run=lambda h, t, a: h.recognise(a),
               tip="Regarder toutes les photos, pour proposer qui et quoi s'y trouve"),
    # The faces checked, on the page « Étiquettes » (trait Face, docs/05 A16).
    ActionSpec("confirm_person", "C'est bien cette personne", ("oui", "confirmer", "cest"),
               choices=OfShown(lambda c: c.current_person, "C'est {}"),
               available=lambda c: c.current_person is not None and c.person_to_confirm,
               trait="Face", remembered=False,
               verb=SAY, topic=WHO,
               run=lambda h, t, a: h.name_faces(t.paths, a),
               word="Confirmer", icon="check", tip="Les visages cochés sont bien cette personne"),
    ActionSpec("not_person", "Pas cette personne", ("non", "pas", "erreur", "retirer"),
               choices=OfShown(lambda c: c.current_person, "Pas {}"), available=lambda c: c.current_person is not None,
               trait="Face", remembered=False,
               verb=SAY, topic=WHO,
               run=lambda h, t, a: h.not_person(t.paths, a),
               word="Pas elle", icon="album_remove",
               tip="Les visages cochés ne sont pas cette personne : ils ne lui seront plus proposés"),
    ActionSpec("name_person", "Nommer…", ("nommer", "qui", "personne", "cest", "identifier"),
               choices=Known(lambda c: c.everyone, "Nommer : {}", "une personne"), trait="Face", remembered=False,
               verb=SAY, topic=WHO,
               run=lambda h, t, a: h.name_faces(t.paths, a),
               word="Nommer", icon="person", tip="Dire qui est sur les visages cochés"),
    ActionSpec("name_new", "Nouvelle personne…", ("nommer", "nouvelle", "personne", "qui", "cest"),
               free=lambda name: f"Nouvelle personne « {name} »", trait="Face", remembered=False,
               verb=SAY, topic=WHO, field_of="name_person",
               run=lambda h, t, a: h.name_faces(t.paths, a, new=True),
               asks=AskName("Nommer",
                            lambda t: f"Qui est-ce ({_plural(len(t.paths), 'visage')}) ? "
                                      "Une personne déjà nommée, ou une nouvelle :", "Nommer",
                            known=lambda c: sorted((name for _, name in c.everyone), key=str.casefold))),
    ActionSpec("unidentify", "Non identifié", ("inconnu", "ignorer", "ecarter", "personne"),
               trait="Face", remembered=False,
               verb=SAY, topic=WHO,
               run=lambda h, t, a: h.unidentify(t.paths),
               word="Non identifié", icon="faces",
               tip="Personne à nommer : ces visages vont dans « Non identifiés », on pourra les nommer plus tard"),
    # Who is on the photos checked, and what they show, without a face or a proposal.
    ActionSpec("person_on", "Nommer…", ("qui", "personne", "avec", "dessus", "cest", "identifier"),
               choices=Known(lambda c: c.everyone, "Nommer : {}", "une personne"), trait="Depictive", remembered=False,
               verb=SAY, topic=WHO,
               said=r"\bc'(?:est|etait)\b|\bnomme\w*\b|\bs'appelle\b",
               does=DEPICTIVE.identify),
    ActionSpec("person_on_new", "Nouvelle personne…", ("nommer", "qui", "dessus", "cest"),
               free=lambda name: f"Nouvelle personne « {name} »", trait="Depictive", remembered=False,
               verb=SAY, topic=WHO, field_of="person_on",
               does=DEPICTIVE.identify_new,
               asks=AskName("Qui est dessus",
                            lambda t: f"Qui est sur {'ces ' + _plural(len(t.paths), 'photo') if len(t.paths) > 1 else 'cette photo'} ?",
                            "Enregistrer", known=lambda c: sorted((name for _, name in c.everyone), key=str.casefold))),
    _look_for("faces", "visages", "Depictive", WHO),
    # Where the photos checked were taken (core/places): a place known, or a new one.
    ActionSpec("locate_proposed", "C'est bien ici", ("oui", "confirmer", "lieu", "ici"),
               available=lambda c: bool(c.places_proposed), trait="Locatable", remembered=False,
               verb=SAY, topic=WHERE, line=lambda c, t: _said("C'est bien ici", c.places_proposed),
               does=LOCATABLE.confirm,
               word="C'est ici", icon="check", tip="Les photos cochées ont bien été prises au lieu proposé"),
    ActionSpec("unlocate", "Pas ici", ("lieu", "retirer", "erreur", "pas", "non"),
               available=lambda c: bool(c.places_said | c.places_proposed), trait="Locatable", remembered=False,
               verb=SAY, topic=WHERE, line=lambda c, t: _said("Pas ici", c.places_said | c.places_proposed),
               does=LOCATABLE.deny,
               word="Pas ici", icon="album_remove",
               tip="Les photos cochées n'ont pas été prises là : le lieu est retiré, ou plus jamais proposé"),
    ActionSpec("locate", "Localiser…", ("localiser", "lieu", "ou", "endroit", "ville", "pays"),
               choices=Known(lambda c: c.places, "Localiser : {}", "un lieu"), trait="Locatable", remembered=False,
               verb=SAY, topic=WHERE,
               said=r"\blocalise\w*\b|\b(?:ces photos|cette photo|celles?[- ](?:ci|la)|elles?|la|on|c'est|c'etait)\b(?=.*\b(?:prises?|est|sont|etait|etaient|c'est)\b.*\b(?:a|au|aux|en|chez)\b)",
               does=LOCATABLE.locate,
               word="Localiser", icon="place", tip="Dire où les photos cochées ont été prises"),
    ActionSpec("locate_new", "Nouveau lieu…", ("localiser", "lieu", "nouveau", "ou", "endroit"),
               free=lambda name: f"Nouveau lieu « {name} »", trait="Locatable", remembered=False,
               verb=SAY, topic=WHERE, field_of="locate",
               run=lambda h, t, a: h.locate_new(t.paths, a),
               asks=AskName("Localiser", lambda t: f"Où ont été prises ces {_plural(len(t.paths), 'photo')} ?\n"
                                                   "Le nom du lieu (« Cancale », « chez Mamie ») :", "Localiser"),
               word="Nouveau lieu", icon="place"),
    ActionSpec("locate_online", "Chercher le lieu en ligne…",
               ("localiser", "lieu", "chercher", "en ligne", "internet", "carte", "ou"),
               free=lambda name: f"Chercher « {name} » en ligne", trait="Locatable", remembered=False,
               verb=SAY, topic=WHERE, field_of="locate",
               run=lambda h, t, a: h.locate_online(t.paths, a),
               asks=AskName("Chercher le lieu en ligne",
                            lambda t: "Le nom du lieu (« Cancale », « Mont-Saint-Michel ») :\n"
                                      "seul ce nom sera envoyé, après votre accord.", "Chercher"),
               word="En ligne", icon="place", tip="Trouver le lieu sur une carte en ligne, et où il se trouve"),
    # What the photos checked were taken during (core/events): an event known, or a new one.
    ActionSpec("event_proposed", "C'est bien cela", ("oui", "confirmer", "evenement", "cela"),
               available=lambda c: bool(c.events_proposed), trait="Datable", remembered=False,
               verb=SAY, topic=OCCASION, line=lambda c, t: _said("C'est bien cela", c.events_proposed),
               does=DATABLE.confirm,
               word="C'est cela", icon="check", tip="Les photos cochées sont bien de l'événement proposé"),
    ActionSpec("event_refuse", "Pas cet événement", ("non", "pas", "erreur", "evenement"),
               available=lambda c: bool(c.events_proposed), trait="Datable", remembered=False,
               verb=SAY, topic=OCCASION, line=lambda c, t: _said("Pas cela", c.events_proposed),
               does=DATABLE.deny,
               word="Pas cela", icon="album_remove",
               tip="Les photos cochées ne sont pas de l'événement proposé : il ne leur sera plus proposé"),
    ActionSpec("event_remove", "Retirer de l'événement", ("evenement", "retirer", "enlever", "erreur"),
               choices=OfShown(lambda c: c.current_event, "Retirer de « {} »"),
               available=lambda c: c.current_event is not None, trait="Datable", remembered=False,
               verb=SAY, topic=OCCASION,
               does=HAPPENED.remove,
               word="Retirer", icon="album_remove",
               tip="Les photos cochées ne sont pas de cet événement : elles en sont retirées"),
    ActionSpec("event", "Événement…", ("evenement", "occasion", "fete", "anniversaire", "vacances"),
               choices=Known(lambda c: c.events, "Événement : {}", "un événement"), trait="Datable", remembered=False,
               verb=SAY, topic=OCCASION,
               said=r"\b(?:met\w*|ajoute\w*|range\w*|class\w+)\b(?=.*\bevenement\b)|\bc'(?:est|etait) (?=(?:le|la|les|au|aux|a la)\b|l'|a l')|\bc'(?:est|etait)\b",
               does=DATABLE.put_in,
               word="Événement", icon="calendar", tip="Mettre les photos cochées dans un événement"),
    ActionSpec("event_new", "Nouvel événement…",
               ("evenement", "nouveau", "occasion", "fete", "anniversaire", "mariage", "vacances"),
               free=lambda name: f"Nouvel événement « {name} »", trait="Datable", remembered=False,
               verb=SAY, topic=OCCASION, field_of="event",
               run=lambda h, t, a: h.put_in_new_event(t.paths, a),
               asks=AskName("Nouvel événement",
                            lambda t: f"Quel moment montrent ces {_plural(len(t.paths), 'photo')} ?\n"
                                      "Son nom (« Anniversaire de Lucie 2024 », « Vacances en Bretagne ») :",
                            "Créer"),
               word="Nouvel événement", icon="calendar"),
    # The cameras checked, « Autres données » (trait Clocked, core/records).
    ActionSpec("camera_owner", "Propriétaire…", ("proprietaire", "a qui", "appareil", "photographe"),
               choices=Owners(lambda c: c.everyone, "De {}", "une personne"), trait="Clocked", remembered=False,
               verb=SAY, topic=WHOSE,
               run=lambda h, t, a: h.set_camera_owner(t.paths, a),
               word="À qui", icon="person", tip="Dire à qui sont les appareils cochés"),
    ActionSpec("camera_owner_new", "Propriétaire : nouvelle personne…",
               ("proprietaire", "nouvelle", "personne", "appareil"),
               free=lambda name: f"Propriétaire : « {name} »", trait="Clocked", remembered=False,
               verb=SAY, topic=WHOSE, field_of="camera_owner",
               run=lambda h, t, a: h.set_camera_owner(t.paths, a, new=True),
               asks=AskName("Propriétaire", lambda t: "Nom de la personne :", "Choisir")),
    ActionSpec("camera_clock", "Corriger l'horloge…", ("horloge", "heure", "decalage", "fuseau", "date"),
               free=lambda text: f"Horloge : {text}", trait="Clocked", remembered=False,
               verb=SAY, topic=WHOSE,
               run=lambda h, t, a: h.set_camera_clock(t.paths, a),
               asks=AskName("Corriger l'horloge",
                            lambda t: "De combien l'horloge avance-t-elle (+) ou retarde-t-elle (−) ?\n"
                                      "Par exemple « +1 h », « −30 min » ; « 0 » : à l'heure.", "Corriger"),
               word="Horloge", icon="clock", tip="Corriger l'heure des photos prises par les appareils cochés"),
    ActionSpec("camera_rename", "Renommer l'appareil…", ("renommer", "nom", "appareil"),
               free=lambda name: f"Renommer : « {name} »", available=lambda c: c.checked <= 1, trait="Clocked", remembered=False,
               verb=SAY, topic=WHOSE,
               run=lambda h, t, a: h.rename_camera(t.paths, a),
               asks=AskName("Renommer l'appareil", lambda t: "Nom de l'appareil :", "Renommer")),
    ActionSpec("camera_photos", "Voir ses photos", ("photos", "voir", "appareil"), trait="Clocked",
               menus=("line", "photo"), remembered=False,
               verb=LOOK,
               run=lambda h, t, a: h.show_camera_photos(t.paths),
               word="Ses photos", icon="album", tip="Les photos prises par les appareils cochés, sur l'onglet Photos"),
    # The photos checked, on the page « Étiquettes », kind « Objets » (core/things).
    ActionSpec("confirm_thing", "C'est bien cela", ("oui", "confirmer", "cest", "objet"),
               available=lambda c: c.under_things, trait="Picturing", remembered=False,
               verb=SAY, topic=WHAT,
               run=lambda h, t, a: h.confirm_thing(t.paths, a),
               word="C'est cela", icon="check", tip="Les photos cochées montrent bien ce qui est proposé"),
    ActionSpec("refuse_thing", "Ce n'est pas cela", ("non", "pas", "erreur", "objet"),
               available=lambda c: c.under_things, trait="Picturing", remembered=False,
               verb=SAY, topic=WHAT, line="Pas cela",
               run=lambda h, t, a: h.refuse_thing(t.paths, a),
               word="Pas cela", icon="album_remove",
               tip="Les photos cochées ne montrent pas ce qui est proposé : plus proposé sur elles"),
    ActionSpec("say_thing", "C'est…", ("cest", "objet", "categorie", "animal", "voir"),
               choices=Categories(lambda c: c.things, "C'est : {}", "une catégorie"), available=lambda c: bool(c.things),
               trait="Picturing", remembered=False,
               verb=SAY, topic=WHAT,
               run=lambda h, t, a: h.confirm_thing(t.paths, a)),
    ActionSpec("new_thing", "Nouvelle catégorie…", ("nouvelle", "categorie", "objet", "creer"),
               free=lambda name: f"Nouvelle catégorie « {name} »", trait="Picturing", remembered=False,
               verb=SAY, topic=WHAT, field_of="say_thing",
               run=lambda h, t, a: h.say_new_thing(t.paths, a),
               asks=AskName("Nouvelle catégorie", lambda t: "Ce que montrent ces photos (« Mésange bleue ») :", "Créer")),
    _look_for("objects", "objets", "Picturing", WHAT),
    ActionSpec("comment", "Commenter…", ("commentaire", "ecrire", "raconter", "histoire", "note", "texte", "legende"),
               free=lambda text: f"Commentaire : {text}", trait="Commentable", remembered=False,
               verb=SAY, line="Commentaire…",
               does=COMMENTABLE.comment,
               asks=AskName("Commentaire",
                            lambda t: f"Ce que vous voulez retenir de {'ces ' + _plural(len(t.paths), 'photo') if len(t.paths) > 1 else 'cette photo'} :",
                            "Enregistrer", value=lambda c, t: _same(c.comments(t.paths)), detail=_replacing,
                            blank=True, lines=True),
               tip="Écrire quelques mots, une histoire, sur les photos cochées"),
    ActionSpec("face_photo", "Voir la photo", ("photo", "grand", "voir"), trait="Face",
               menus=("line", "photo"), bar="right", bar_icon="expand", bar_order=2, remembered=False,
               verb=LOOK,
               run=lambda h, t, a: h.show_face_photo(t.paths[0]),
               word="Voir la photo", icon="large", tip="La photo de ce visage, en grand"),
    ActionSpec("check_all", "Tout cocher", ("selectionner", "tout"),
               trait="Checkable",
               targets=(Shown,),
               said=r"\b(?:tout|coche\w*) (?:cocher|tout)\b|\bcoche-les toutes\b",
               run=lambda h, t, a: h.check_all(),
               word="Tout cocher", icon="check_all", tip="Cocher toutes les photos affichées"),
    ActionSpec("invert", "Inverser les coches", ("cocher", "inverse"),
               trait="Checkable",
               targets=(Shown,),
               run=lambda h, t, a: h.invert(),
               word="Inverser", icon="invert", tip="Cocher celles qui ne le sont pas, décocher les autres"),
    ActionSpec("clear", "Tout décocher", ("deselectionner", "aucune", "rien"),
               trait="Checkable",
               targets=(Chosen,), remembered=False,
               said=r"\bdecoche\w*\b",
               run=lambda h, t, a: h.clear_checks(),
               word="Tout décocher", icon="uncheck_all", tip="Ne plus rien cocher, nulle part"),
    ActionSpec("trash", "Mettre à la corbeille",
               ("supprimer", "effacer", "jeter", "poubelle", "detruire"), trait="Trashable", needs_file=True,
               verb=TRASH,
               run=lambda h, t, a: h.trash(t.paths),
               blocked=lambda c: f"des photos sont sur {c.online} : la photothèque n'y change rien" if c.online else "",
               word="Corbeille", icon="trash", tip="Mettre les photos cochées à la corbeille (récupérables)",
               bar="left"),
    ActionSpec("restore", "Remettre en place", ("restaurer", "recuperer"),
               menus=("photo",), trait="Restorable", needs_file=True,
               verb=TRASH, targets=(One,),
               run=lambda h, t, a: h.restore(t.paths), icon="restore_arrow",
               tip="Remettre à sa place", bar="left"),
    ActionSpec("restore_all", "Tout remettre en place",
               ("restaurer", "recuperer", "corbeille"), trait="Bin",
               verb=TRASH, targets=(Subject,),
               run=lambda h, t, a: h.restore(None),
               word="Tout remettre", icon="restore_arrow",
               tip="Remettre en place tout ce qui est dans la corbeille",
               blocked=lambda c: "" if c.trash_count else "la corbeille est vide"),
    ActionSpec("empty_trash", "Vider la corbeille…",
               ("supprimer", "detruire", "definitivement"),
               trait="Bin",
               verb=TRASH, targets=(Subject,),
               run=lambda h, t, a: h.empty_trash(),
               blocked=lambda c: "" if c.trash_count else "la corbeille est vide",
               asks=AskConfirm("Vider la corbeille",
                               lambda c: f"Détruire définitivement {_plural(c.trash_count, 'élément')} ?",
                               "Après cela, on ne peut plus les récupérer.",
                               "Vider la corbeille", "Ne pas vider"),
               word="Vider…", icon="trash", tip="Vider la corbeille : détruit définitivement, après confirmation"),
    ActionSpec("write_sidecars", "Écrire les retouches à côté des photos",
               ("xmp", "ecrire", "retouches", "fichier", "darktable", "sauver", "enregistrer"),
               targets=(),
               run=lambda h, t, a: h.write_sidecars_now(), remembered=False,
               blocked=lambda c: "" if c.sidecars_waiting else "aucune retouche n'attend d'être écrite",
               tip="Écrire maintenant, à côté des photos, les retouches qui attendent "
                   "(disques « De temps en temps » ou « Quand je le demande »)"),
    ActionSpec("open_folder", "Ouvrir un dossier…",
               ("ajouter", "importer", "dossier", "nextcloud", "en ligne"), trait="Volumes",
               targets=(),
               run=lambda h, t, a: h.choose_folder()),
    ActionSpec("import_photos", "Importer des photos…",
               ("carte", "memoire", "sd", "telephone", "iphone", "android", "appareil", "copier", "ajouter", "cle"),
               trait="Volumes", targets=(),
               run=lambda h, t, a: h.import_photos(),
               tip="Copier sur cet ordinateur les nouvelles photos d'une carte, d'un téléphone, d'un dossier"),
    ActionSpec("preferences", "Réglages…", ("reglages", "preferences", "configuration", "options", "parametres"),
               targets=(), remembered=False,
               choices=AndOther(lambda c: c.preferences, "Réglages : {}", "un réglage",
                                Choice("", "Réglages…", "Réglages…")),
               run=lambda h, t, a: h.show_preferences(a)),
    ActionSpec("help", "Aide…", ("aide", "manuel", "comment", "mode d'emploi", "a propos", "version", "licence"),
               targets=(), remembered=False,
               choices=AndOther(lambda c: c.help, "Aide : {}", "un chapitre", Choice("", "Aide…", "Aide…")),
               run=lambda h, t, a: h.show_help(a)),
    ActionSpec("first_steps", "Premiers gestes, pas à pas", ("apprendre", "didacticiel", "tutoriel", "guide", "debuter", "aide"),
               targets=(), remembered=False,
               run=lambda h, t, a: h.show_first_steps(),
               tip="Cocher, ranger, chercher, annuler : sur vos propres photos"),
    ActionSpec("outside_assistant", "Assistant extérieur…",
               ("mcp", "assistant", "claude", "ia", "intelligence", "artificielle", "acces"),
               targets=(), remembered=False,
               run=lambda h, t, a: h.ask_outside_assistant(),
               tip="Permettre ou non à un assistant, comme Claude, d'interroger la photothèque (MCP), sans rien changer"),
    ActionSpec("undo", "Annuler la dernière action", ("defaire", "retour", "oups"),
               available=lambda c: c.can_undo,
               targets=(),
               said=r"\bannule\w*\b|\bdefai\w*\b|\boups\b|\b(?:reviens?|retour) en arriere\b",
               run=lambda h, t, a: h.undo(), remembered=False),
    ActionSpec("bigger", "Agrandir le texte", ("plus", "gros", "police", "taille"),
               targets=(),
               said=r"\btexte\b(?=.*\b(?:plus (?:gros|grand)|trop petit)\b)|\b(?:agrandi\w*|gross\w*)\b(?=.*\b(?:texte|lettres|ecriture)\b)",
               run=lambda h, t, a: h.change_font_size(1)),
    ActionSpec("smaller", "Réduire le texte", ("moins", "petit", "police", "taille"),
               targets=(),
               said=r"\btexte\b(?=.*\b(?:plus petit|trop (?:gros|grand))\b)|\b(?:reduis?|reduire|diminue\w*)\b(?=.*\b(?:texte|lettres|ecriture)\b)",
               run=lambda h, t, a: h.change_font_size(-1)),
    # The « … » menu of one photo.
    ActionSpec("open_with", "Ouvrir avec l'application habituelle",
               menus=("photo",), needs_file=True, verb=LOOK, targets=(One,),
               run=lambda h, t, a: h.open_externally(t.paths[0])),
    ActionSpec("show_folder", "Montrer le dossier",
               menus=("photo",), needs_file=True, verb=LOOK, targets=(One,),
               run=lambda h, t, a: h.show_folder(t.paths[0])),
    ActionSpec("check_day", "Cocher toute la journée",
               menus=("photo",), trait="Checkable", targets=(One,),
               run=lambda h, t, a: h.check_days(t.paths)),
    ActionSpec("info", "Informations…",
               menus=("photo",), targets=(One,),
               run=lambda h, t, a: h.show_info(t.paths[0])),
    *OF_SUBJECTS,
]

_STOP_WORDS = {"a", "au", "aux", "avec", "ce", "ces", "d", "dans", "de", "des", "du", "en",
               "l", "la", "le", "les", "sur", "un", "une"}


def _words(text: str) -> list[str]:
    return [t for t in re.split(r"[^\w]+", _fold(text)) if t]


def _tokens(text: str) -> list[str]:
    """What counts in a sentence: « C'est Nina » is a word, not « c » and « est », and her name."""
    return [t for t in _words(re.sub(r"\b([cC])['’]est\b", r"\1est", text)) if t not in _STOP_WORDS]


def find(action_id: str) -> ActionSpec | None:
    return next((a for a in ACTIONS if a.id == action_id), None)


@dataclass(frozen=True)
class ActionSuggestion:
    invocation: Invocation | None  # None: not possible now (see ``reason``).
    text: str
    detail: str = ""  # « récent », « cochez d'abord des photos »…
    spec_id: str = ""

    @property
    def enabled(self) -> bool:
        return self.invocation is not None


class ActionSuggester:
    def __init__(self, context: ActionContext, history: list[Invocation] = ()) -> None:
        self.context = context
        self.history = list(history)

    def relevant(self, spec: ActionSpec, menu: str = "line") -> bool:
        """Offered here: an object in play carries its trait. On the checked
        photos (``menu`` « line »), only where there are checks; on one photo
        (« photo », « bar »), that photo is the target."""
        c = self.context
        if menu == "bar":
            if not spec.bar:
                return False
        elif menu not in spec.menus:
            return False
        if c.aside and spec.targets:
            return False
        carried = c.subject.traits if spec.of_subject and c.subject is not None else c.traits
        if carried is not None and spec.trait not in carried:
            return False
        if menu == "line" and spec.needs_checked and not c.checks:
            return False
        return spec.available(c)

    def for_bar(self) -> tuple[list[ActionSpec], list[ActionSpec]]:
        """A photo's own bar (its traits are the context's): left, right."""
        found = sorted((spec for spec in ACTIONS if self.relevant(spec, "bar")),
                       key=lambda spec: spec.bar_order)
        return [s for s in found if s.bar == "left"], [s for s in found if s.bar == "right"]

    def blocked(self, spec: ActionSpec) -> str:
        """Why ``spec`` cannot be done on the checked photos now ("" if it can)."""
        if spec.needs_checked and not self.context.checked:
            return "cochez d'abord des photos"
        if spec.needs_file and self.context.unplugged:
            return self.context.unplugged
        return spec.blocked(self.context)

    def suggested(self, spec: ActionSpec, argument: str = "", label: str = "",
                    detail: str = "") -> ActionSuggestion:
        label = label or spec.name
        reason = self.blocked(spec)
        invocation = None if reason else Invocation(spec.id, argument, label)
        return ActionSuggestion(invocation, label, reason or detail, spec.id)

    def recent(self, limit: int = 5, repeating: bool = False) -> list[ActionSuggestion]:
        """The history still valid now, most recent first, names brought up to date;
        ``repeating``: only what « Répéter » does again."""
        found, seen = [], set()
        for inv in self.history:
            spec = find(inv.action)
            if spec is None or not self.relevant(spec) or (inv.action, inv.argument) in seen \
                    or (repeating and not spec.repeats):
                continue
            label = spec.name
            if spec.choices is not None:
                label = spec.choices.label(self.context, inv.argument)
                if label is None:
                    continue  # The album is gone.
            elif spec.free is not None and inv.argument:
                label = spec.free(inv.argument)
            seen.add((inv.action, inv.argument))
            found.append(self.suggested(spec, inv.argument, label, "récent"))
            if len(found) == limit:
                break
        return found

    def for_photo(self, left_bar: Sequence[ActionSpec] = ()) -> list[ActionSuggestion]:
        """The « … » menu of one photo: its own verbs, choices expanded; the
        checks do not matter, the photo is the target. ``left_bar``: verbs
        with no room on its bar, first (or what stands for them: ``instead``)."""
        found = []
        specs = [find(s.instead) or s for s in left_bar]
        specs += [s for s in ACTIONS if self.relevant(s, "photo") and s not in specs]
        for spec in specs:
            choices = spec.choices.all(self.context) if spec.choices is not None else [Choice("", "", spec.name)]
            found += [ActionSuggestion(Invocation(spec.id, v.argument, v.label), v.label, "", spec.id)
                      for v in choices]
        return found

    def all(self) -> list[ActionSuggestion]:
        """Every action relevant here, as in the menu (choices expanded)."""
        found = []
        for spec in ACTIONS:
            if not self.relevant(spec):
                continue
            if spec.choices is not None:
                found += [self.suggested(spec, v.argument, v.label) for v in spec.choices.all(self.context)]
            else:
                found.append(self.suggested(spec))
        return found

    # -- the menus of the verbs ----------------------------------------------------------

    def offers(self, verb: Verb, kind: type[Target]) -> bool:
        """Something of ``verb`` can be offered here, on that kind of target."""
        return self.context.checks and any(
            spec.verb is verb and kind in spec.targets and self.relevant(spec) for spec in ACTIONS)

    def of_verb(self, verb: Verb, target: Target) -> dict[Topic | None, list[ActionSpec]]:
        """The actions of ``verb`` on ``target``, by topic, in the registry's order."""
        return self._by_topic((spec for spec in ACTIONS if spec.verb is verb), target)

    def of_subject(self, target: Subject) -> dict[Topic | None, list[ActionSpec]]:
        """What one does to an object itself, by topic."""
        return self._by_topic((spec for spec in ACTIONS if spec.of_subject), target)

    def _by_topic(self, specs: Iterable[ActionSpec], target: Target) -> dict[Topic | None, list[ActionSpec]]:
        found: dict[Topic | None, list[ActionSpec]] = {}
        for spec in specs:
            if spec.takes(target) and self.relevant(spec) and (self.finds(spec) or self.lines(spec, target)):
                found.setdefault(spec.topic, []).append(spec)
        return found

    def lines(self, spec: ActionSpec, target: Target) -> list[ActionSuggestion]:
        """Its lines in a menu: one, or one for each value shown first."""
        if spec.field_of:
            return []
        if spec.choices is None:
            text = spec.line_on(self.context, target)
            return [replace(self.suggested(spec), text=text)] if text else []
        return [self._value(spec, v) for v in spec.choices.shown(self.context)]

    def _value(self, spec: ActionSpec, value: Choice) -> ActionSuggestion:
        return replace(self.suggested(spec, value.argument, value.label), text=value.name)

    @staticmethod
    def finds(spec: ActionSpec) -> bool:
        """Its values are looked for in a field (or new ones typed there: ``field_of``)."""
        return bool(spec.field_of or (spec.choices is not None and spec.choices.noun))

    def found(self, spec: ActionSpec, text: str) -> list[ActionSuggestion]:
        """What ``text``, typed in its menu's field, finds: the values known, those that
        begin so first; for a new one, what it makes of it, unless it is known."""
        text = text.strip()
        typed = _words(text)  # A name being typed, every letter counts: « d », « la ».
        if not typed:
            return []
        if spec.choices is None:
            known = find(spec.field_of).choices.all(self.context)
            return [] if any(_fold(v.name) == _fold(text) for v in known) else \
                [self.suggested(spec, text, spec.free(text))]
        values = [v for v in spec.choices.all(self.context)
                  if all(any(w.startswith(t) for w in _words(v.name)) for t in typed)]
        return [self._value(spec, v) for v in sorted(values, key=lambda v: not _fold(v.name).startswith(_fold(text)))]

    def suggest(self, text: str) -> list[ActionSuggestion]:
        typed = _tokens(text)
        if not typed:
            recent = self.recent()
            shown = {(s.spec_id, s.invocation.argument) for s in recent if s.invocation}
            rest = [s for s in self.all()
                    if (s.spec_id, s.invocation.argument if s.invocation else "") not in shown]
            return _enabled_first(recent + rest)
        scored: list[tuple[int, int, ActionSuggestion]] = []
        for order, spec in enumerate(ACTIONS):
            if not self.relevant(spec):
                continue
            vocabulary = spec.vocabulary()
            matched = [t for t in typed if any(w.startswith(t) for w in vocabulary)]
            rest = [t for t in typed if t not in matched]
            if spec.choices is not None:
                for argument, name, label in spec.choices.all(self.context):
                    value_words = _tokens(f"{label} {name}")
                    if all(any(w.startswith(t) for w in value_words) for t in rest) \
                            and (matched or rest):
                        scored.append((len(matched) + 2 * len(rest), order,
                                       self.suggested(spec, argument, label)))
            elif spec.free is not None:
                if typed[0] not in matched:  # « retirer … album » is not « nouvel album ».
                    continue
                name = _free_text(text, vocabulary)
                if name:
                    scored.append((len(matched), order,
                                   self.suggested(spec, name, spec.free(name))))
                else:
                    scored.append((len(matched), order, self.suggested(spec)))
            elif matched and not rest:
                scored.append((len(matched), order, self.suggested(spec)))
        scored.sort(key=lambda s: (-s[0], s[1]))
        return _enabled_first([s for _, _, s in scored])


def _free_text(text: str, vocabulary: tuple[str, ...]) -> str:
    """« nouvel album Été 2019 » → « Été 2019 »: what follows the action's
    words, as typed."""
    for word in re.finditer(r"\S+", text):
        folded = _tokens(word[0])
        if folded and not all(any(w.startswith(t) for w in vocabulary) for t in folded):
            return text[word.start():].strip()
    return ""


def _enabled_first(found: list[ActionSuggestion]) -> list[ActionSuggestion]:
    return [s for s in found if s.enabled] + [s for s in found if not s.enabled]


def remember(history: list[Invocation], invocation: Invocation, limit: int = 12) -> list[Invocation]:
    """The history with ``invocation`` first, once."""
    key = (invocation.action, invocation.argument)
    return [invocation] + [i for i in history if (i.action, i.argument) != key][:limit - 1]


def question(spec: ActionSpec, invocation: Invocation,
             context: ActionContext = ActionContext()) -> AskName | AskConfirm | None:
    """What to ask the person before running ``invocation``, if anything."""
    if isinstance(spec.asks, AskName) and invocation.argument:
        return None
    if isinstance(spec.asks, AskConfirm) and not spec.asks.when(context):
        return None
    return spec.asks


def run(invocation: Invocation, host: Host, target: Target) -> Invocation | None:
    """Do it, if it takes this target; return what the history keeps (None: nothing)."""
    spec = find(invocation.action)
    if spec is None or not spec.takes(target):
        return None
    if spec.free is not None and not invocation.argument.strip() and not spec.may_be_blank:
        return None  # Asked its name, nothing was written.
    kept = spec.act(host, target, invocation.argument)
    if kept is not None:
        return kept
    return invocation if spec.remembered else None


def answered(invocation: Invocation, name: str) -> Invocation:
    """The invocation with the name the person gave."""
    spec = find(invocation.action)
    label = spec.free(name) if spec is not None and spec.free is not None else invocation.label
    return replace(invocation, argument=name, label=label)
