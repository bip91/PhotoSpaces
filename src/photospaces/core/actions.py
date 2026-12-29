"""Actions written rather than looked for among buttons.

There will never be enough buttons: every action is an entry of ``ACTIONS``,
declared by a trait (``trait``, docs/05): it is offered only where an object
in play carries that trait (core/traits.py),
and the action line finds it from a few words, its own or those of its
argument (« album mam » → « Ajouter à « Pour Mamie » »). The same registry
fills the « Toutes les actions » menu; a new action appears in both by itself.

What the user ran is an ``Invocation`` (action + argument), kept in a short
history: the most recent come first in the list and as quick buttons.

Each action also does what it says: ``ActionSpec.run`` acts on a ``Target``
(core/targets: the checked photos, one photo, the view) through a ``Host``, the program's verbs as
the interface provides them. What an action needs from the person (a name, a
confirmation) is declared (``asks``) and asked by the interface before
``run``, which stays synchronous. No Qt here: a button, a menu, the action
line or a key only invoke an action by its id.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from .search import _fold
from .targets import Chosen, One, Shown, Subject, Target
from .traits import APPLICATION


@dataclass(frozen=True)
class ActionContext:
    """What the actions depend on, at the moment of typing."""

    checked: int = 0
    # The checks reach the photos shown: not in the trash, where nothing is
    # checked. Without them, what acts on the checked photos is not offered.
    checks: bool = True
    albums: tuple[tuple[str, str], ...] = ()  # (id, name)
    current_album: tuple[str, str] | None = None  # The album shown, if any.
    can_save_search: bool = False
    can_undo: bool = False
    trash_count: int = 0
    faces: bool = False  # Faces can be looked for (the models, OpenCV).
    people: tuple[tuple[str, str], ...] = ()  # (id, name): the people named, the most faces first.
    current_person: tuple[str, str] | None = None  # The person whose faces are shown, if any.
    # Tab « Étiquettes », « Objets »: the categories one can say (key, name), those near the
    # one shown or proposed first; the category shown, if any.
    things: tuple[tuple[str, str], ...] = ()
    current_thing: tuple[str, str] | None = None
    places: tuple[tuple[str, str], ...] = ()  # (id, « Cancale (Bretagne) »): the places known, most photos first.
    place_proposed: bool = False  # Some photos in play have a place proposed (by their outing).
    place_said: bool = False  # Some have a place, said or proposed (« Pas ici »).
    events: tuple[tuple[str, str], ...] = ()  # (id, « Anniversaire de Lucie »): the person's events, latest first.
    current_event: tuple[str, str] | None = None  # The event (or category) shown, if any.
    event_proposed: bool = False  # Some photos in play have an event proposed (outing, dates, holiday).
    # The traits of the objects in play (traits.in_play); None: all of them.
    traits: frozenset[str] | None = None
    # The name of an opened folder unplugged that some photos in play are in: what
    # needs their file waits for its disk (``ActionSpec.needs_file``).
    unplugged: str = ""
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


@dataclass(frozen=True)
class AskConfirm:
    """The action asks before doing what cannot be undone."""

    title: str
    text: Callable[[ActionContext], str]
    detail: str
    yes: str
    no: str


class Host(Protocol):
    """The program's verbs, as the interface provides them (on the undo stack)."""

    def set_stars(self, paths: Sequence[Path], stars: int) -> None: ...
    def more_stars(self, paths: Sequence[Path]) -> None: ...  # One more, after 3 back to 0.
    def add_to_album(self, album_id: str, paths: Sequence[Path]) -> None: ...
    def create_album(self, name: str, paths: Sequence[Path]) -> tuple[str, str]: ...  # (id, name)
    def remove_from_album(self, album_id: str, paths: Sequence[Path]) -> None: ...
    def check_all(self) -> None: ...  # The photos of the view.
    def invert(self) -> None: ...
    def clear_checks(self) -> None: ...
    def trash(self, paths: Sequence[Path]) -> None: ...
    def restore(self, paths: Sequence[Path] | None) -> None: ...  # None: everything.
    def empty_trash(self) -> None: ...
    def show_large(self, paths: Sequence[Path], one: bool) -> None: ...  # one: among its view.
    def output(self, output: str, target: Target) -> None: ...  # « pdf », « print », « web ».
    def present(self, presentation: str, target: Target) -> None: ...  # « slideshow », « book ».
    def open_externally(self, path: Path) -> None: ...  # With the system's usual application.
    def show_folder(self, path: Path) -> None: ...
    def check_days(self, paths: Sequence[Path]) -> None: ...  # The photos of their days.
    def show_info(self, path: Path) -> None: ...
    def show_checked(self) -> None: ...
    def save_search(self) -> None: ...
    def find_faces(self) -> None: ...  # Look for faces (asks first for the models).
    def name_faces(self, keys: Sequence, person: str, new: bool = False) -> None: ...
    def not_person(self, keys: Sequence, person_id: str) -> None: ...  # « Pas Lucie ».
    def unidentify(self, keys: Sequence) -> None: ...  # « Non identifié ».
    def show_face_photo(self, key) -> None: ...  # The photo of a face, seen large.
    def set_camera_owner(self, keys: Sequence, person: str, new: bool = False) -> None: ...  # « »: not identified.
    def locate(self, paths: Sequence[Path], place: str, new: bool = False) -> None: ...  # A place, or a new name.
    def unlocate(self, paths: Sequence[Path]) -> None: ...  # « Pas ici »: said, or proposed.
    def locate_proposed(self, paths: Sequence[Path]) -> None: ...  # « C'est bien ici ».
    def locate_online(self, paths: Sequence[Path], text: str) -> None: ...  # A name sent, after a warning.
    def add_to_event(self, paths: Sequence[Path], event: str, new: bool = False) -> None: ...  # Or a new name.
    def remove_from_event(self, paths: Sequence[Path], event_id: str) -> None: ...
    def show_map(self, target: Target) -> None: ...
    def confirm_events(self, paths: Sequence[Path]) -> None: ...  # « C'est bien cela ».
    def refuse_events(self, paths: Sequence[Path]) -> None: ...  # « Pas cet événement ».
    def set_camera_clock(self, keys: Sequence, text: str) -> None: ...  # « +1 h ».
    def rename_camera(self, keys: Sequence, name: str) -> None: ...
    def show_camera_photos(self, keys: Sequence) -> None: ...
    def confirm_thing(self, paths: Sequence[Path], key: str) -> None: ...  # « C'est : Bateau ».
    def refuse_thing(self, paths: Sequence[Path], key: str) -> None: ...  # « Pas : Bateau ».
    def choose_folder(self) -> None: ...
    def change_font_size(self, step: int) -> None: ...
    def undo(self) -> None: ...


@dataclass(frozen=True)
class Verb:
    """One of the few words the bar shows, always in the same place."""

    key: str
    word: str


LOOK = Verb("look", "Regarder")
SHARE = Verb("share", "Partager")
TIDY = Verb("tidy", "Ranger")
SAY = Verb("say", "Qui, où, quoi")
EDIT = Verb("edit", "Retoucher")
TRASH = Verb("trash", "Corbeille")
VERBS = (LOOK, SHARE, TIDY, SAY, EDIT, TRASH)  # In the bar's order.

# The targets an action takes (core/targets).
CHOSEN = (Chosen, One)  # Designated by the person: whatever changes the photos.
ANY = (Chosen, One, Shown)  # The view too, nothing checked: only what changes nothing.


# What an action does: on a target, with its argument, through the host; it
# returns what to remember instead of the invocation, if anything.
Run = Callable[[Host, Target, str], "Invocation | None"]


@dataclass(frozen=True)
class ActionSpec:
    id: str
    name: str  # As in the menu: « Ajouter à un album… »
    group: str  # Menu section: « Voir », « Ranger »…
    words: tuple[str, ...] = ()  # Other words that find it (folded).
    verb: Verb | None = None  # Whose menu holds it; None: elsewhere (docs/07).
    # The targets it takes; (): it acts on no member, whatever the target.
    targets: tuple[type[Target], ...] = CHOSEN
    # Its choices: (argument, label) pairs; « Ajouter à « {name} » ».
    values: Callable[[ActionContext], list[tuple[str, str]]] | None = None
    # A free argument: what the typed words become (« Nouvel album « Été » »).
    free: Callable[[str], str] | None = None
    available: Callable[[ActionContext], bool] = lambda c: True
    trait: str = APPLICATION  # The trait that declares it.
    run: Run = lambda host, target, argument: None
    asks: AskName | AskConfirm | None = None
    remembered: bool = True  # In the history, for « Répéter ».
    # Why it cannot be done now, though offered (greyed, with its reason).
    blocked: Callable[[ActionContext], str] = lambda c: ""
    # It reads or moves the photos' files: not while their disk is unplugged.
    needs_file: bool = False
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
    # The icon of each of its values in a menu (the stars of a rating), if any.
    value_icon: Callable[[str], str] | None = None

    def takes(self, target: Target) -> bool:
        return not self.targets or isinstance(target, self.targets)

    @property
    def needs_checked(self) -> bool:
        """From the bar it needs checks: it takes several members, but not the view."""
        return Chosen in self.targets and Shown not in self.targets

    def icon_of(self, argument: str) -> str:
        return self.value_icon(argument) if self.value_icon is not None else ""

    def icon_in_bar(self, state: dict) -> str:
        if callable(self.bar_icon):
            return self.bar_icon(state)
        return self.bar_icon or self.icon

    def vocabulary(self) -> tuple[str, ...]:
        return tuple(_tokens(self.name)) + self.words


def _albums(c: ActionContext) -> list[tuple[str, str]]:
    return [(album_id, f"Ajouter à « {name} »") for album_id, name in c.albums]


def _current_album(c: ActionContext) -> list[tuple[str, str]]:
    return [(c.current_album[0], f"Retirer de l'album « {c.current_album[1]} »")] \
        if c.current_album else []


def _people(c: ActionContext) -> list[tuple[str, str]]:
    return [(person_id, f"Nommer : {name}") for person_id, name in c.people]


def _person_shown(word: str):
    def values(c: ActionContext) -> list[tuple[str, str]]:
        return [(c.current_person[0], word.format(c.current_person[1]))] if c.current_person else []
    return values


def _events(c: ActionContext) -> list[tuple[str, str]]:
    return [(event_id, f"Événement : {title}") for event_id, title in c.events]


def _places(c: ActionContext) -> list[tuple[str, str]]:
    return [(place_id, f"Localiser : {title}") for place_id, title in c.places]


def _owners(c: ActionContext) -> list[tuple[str, str]]:
    return [(person_id, f"De {name}") for person_id, name in c.people] + [("", "Non identifié")]


def _things_to_say(c: ActionContext) -> list[tuple[str, str]]:
    """« C'est : … »: what each photo is shown under, then the categories,
    those near the one shown first (``ActionContext.things``)."""
    return [("", "C'est bien cela")] + [(k, f"C'est : {name}") for k, name in c.things]


def _things_to_refuse(c: ActionContext) -> list[tuple[str, str]]:
    """« Pas cela »: not what each photo is shown under."""
    return [("", "Pas cela")]


def _new_album(host: Host, target: Target, name: str) -> Invocation:
    album_id, album_name = host.create_album(name, target.paths)
    # Again later means « add to this album », not a second album.
    return Invocation("album_add", album_id, f"Ajouter à « {album_name} »")


def _ratings(c: ActionContext) -> list[tuple[str, str]]:
    return [(str(n), f"Noter : {_plural(n, 'étoile')}") for n in (3, 2, 1)] + \
        [("0", "Retirer la note")]


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("s" if n > 1 else "")


ACTIONS: list[ActionSpec] = [
    ActionSpec("large", "Voir en grand", "Voir", ("afficher", "ouvrir", "agrandir", "regarder"),
               trait="Previewable",
               verb=LOOK,
               run=lambda h, t, a: h.show_large(t.paths, t.one),
               word="En grand", icon="large", tip="Voir les photos cochées en grand", bar="right",
               bar_icon="expand", bar_order=2),
    ActionSpec("slideshow", "Diaporama", "Voir", ("defiler", "projection", "montrer", "plein", "ecran"),
               trait="Previewable",
               verb=LOOK, targets=ANY,
               run=lambda h, t, a: h.present("slideshow", t),
               tip="Montrer en plein écran, une photo après l'autre : les photos cochées, "
                   "ou toutes celles de la vue"),
    ActionSpec("book", "Livre", "Voir", ("livre", "pages", "mise", "page", "imprimer", "feuilleter"),
               trait="Previewable",
               verb=LOOK, targets=ANY,
               run=lambda h, t, a: h.present("book", t),
               tip="Mettre en pages, deux par deux, avec les légendes : les photos cochées, "
                   "ou toutes celles de la vue"),
    ActionSpec("map", "Carte", "Voir", ("carte", "plan", "lieux", "ou", "geographie"),
               trait="Locatable", remembered=False,
               verb=LOOK, targets=ANY,
               run=lambda h, t, a: h.show_map(t),
               word="Carte", icon="place",
               tip="Voir sur une carte où ont été prises les photos cochées, ou toutes celles de la vue"),
    ActionSpec("show_checked", "Voir les photos cochées", "Voir", ("afficher", "selection"),
               trait="Checkable",
               targets=(),
               run=lambda h, t, a: h.show_checked()),
    # Outputs (core/outputs): through the output layer, into « Sorties ». They read the
    # files, but are not ``needs_file``: photos whose disk is away, the output itself
    # asks for it, or goes out without them (quick/outputs, decided 2026-12-28).
    ActionSpec("save_version", "Enregistrer comme version", "Partager",
               ("version", "enregistrer", "copie", "exporter", "jpeg", "retouchée", "lzn"),
               trait="Editable", needs_file=True,  # In « Que faire ? », « Autres », the retouching's head.
               verb=EDIT,
               run=lambda h, t, a: h.save_versions(t.paths),
               tip="La photo telle que retouchée, en une image à part ; l'original n'est pas modifié"),
    ActionSpec("pdf", "Faire un PDF…", "Partager", ("pdf", "fichier", "envoyer", "livre", "exporter"),
               trait="Previewable",
               verb=SHARE, targets=ANY,
               run=lambda h, t, a: h.output("pdf", t),
               tip="Les photos cochées, ou celles de la vue, mises en pages dans un fichier PDF"),
    ActionSpec("print", "Imprimer…", "Partager", ("imprimante", "papier", "tirage"),
               trait="Previewable",
               verb=SHARE, targets=ANY,
               run=lambda h, t, a: h.output("print", t),
               tip="Les photos cochées, ou celles de la vue, mises en pages et imprimées"),
    ActionSpec("web", "Faire une page Web…", "Partager", ("web", "internet", "site", "html", "navigateur"),
               trait="Previewable",
               verb=SHARE, targets=ANY,
               run=lambda h, t, a: h.output("web", t),
               tip="Les photos cochées, ou celles de la vue, avec leurs légendes, en une page "
                   "qui s'ouvre dans tout navigateur"),
    ActionSpec("rate", "Noter…", "Ranger",
               ("note", "etoile", "etoiles", "prefere", "favori", "favoris", "aime", "coeur"),
               trait="Rateable", values=_ratings, verb=TIDY,
               run=lambda h, t, a: h.set_stars(t.paths, int(a)),
               value_icon=lambda a: f"stars_{a}", tint="star",
               word="Noter", icon="favorite", tip="Donner de 0 à 3 étoiles aux photos cochées"),
    # The stars of a photo's bar show its rating (none: one star in dashes);
    # a click gives one more, after three back to none.
    ActionSpec("more_stars", "Une étoile de plus", "Ranger", menus=(), trait="Rateable", bar="right",
               bar_order=1,
               bar_icon=lambda state: f"stars_{state.get('stars', 0)}", tint="star", instead="rate",
               verb=TIDY, targets=(One,),
               run=lambda h, t, a: h.more_stars(t.paths), icon="favorite",
               tip="Un clic : une étoile de plus ; après trois, plus d'étoile"),
    ActionSpec("album_add", "Ajouter à un album…", "Ranger", ("mettre", "ranger", "album"),
               values=_albums, available=lambda c: bool(c.albums), trait="Member",
               verb=TIDY,
               run=lambda h, t, a: h.add_to_album(a, t.paths)),
    ActionSpec("album_new", "Nouvel album avec ces photos…", "Ranger",
               ("nouveau", "creer", "album"), free=lambda name: f"Nouvel album « {name} »",
               trait="Member",
               verb=TIDY,
               run=_new_album, remembered=False,
               asks=AskName("Nouvel album",
                            lambda t: f"Nom de l'album ({_plural(len(t.paths), 'photo')}) :",
                            "Créer l'album")),
    ActionSpec("album_remove", "Retirer de l'album", "Ranger", ("enlever", "sortir", "album"),
               values=_current_album, available=lambda c: c.current_album is not None,
               trait="Member",
               verb=TIDY,
               run=lambda h, t, a: h.remove_from_album(a, t.paths),
               word="Retirer", icon="album_remove", menus=("line", "photo"),
               tip="Retirer de cet album : les photos restent partout ailleurs, intactes"),
    ActionSpec("save_search", "Enregistrer la recherche…", "Ranger",
               ("regle", "garder", "memoriser", "sauver"),
               available=lambda c: c.can_save_search, trait="Collecting",
               targets=(),
               run=lambda h, t, a: h.save_search()),
    # Faces (lot 4): looked for on demand, named on a card (quick/faces.py).
    ActionSpec("find_faces", "Reconnaître les visages…", "Ranger",
               ("visage", "visages", "personne", "personnes", "reconnaissance", "qui", "nommer"),
               available=lambda c: c.faces, remembered=False,
               targets=(),
               run=lambda h, t, a: h.find_faces(),
               tip="Chercher les visages sur toutes les photos, pour nommer les personnes"),
    # The faces checked, on the page « Étiquettes » (trait Face, docs/05 A16).
    ActionSpec("name_person", "Nommer…", "Nommer", ("nommer", "qui", "personne", "c'est", "identifier"),
               values=_people, available=lambda c: bool(c.people), trait="Face", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.name_faces(t.paths, a),
               word="Nommer", icon="person", tip="Dire qui est sur les visages cochés"),
    ActionSpec("name_new", "Nouvelle personne…", "Nommer", ("nommer", "nouvelle", "personne", "qui"),
               free=lambda name: f"Nouvelle personne « {name} »", trait="Face", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.name_faces(t.paths, a, new=True),
               asks=AskName("Nommer",
                            lambda t: f"Qui est-ce ({_plural(len(t.paths), 'visage')}) ? "
                                      "Une personne déjà nommée, ou une nouvelle :", "Nommer",
                            known=lambda c: [name for _, name in c.people])),
    ActionSpec("confirm_person", "C'est bien cette personne", "Nommer", ("oui", "confirmer", "c'est"),
               values=_person_shown("C'est {}"), available=lambda c: c.current_person is not None,
               trait="Face", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.name_faces(t.paths, a),
               word="Confirmer", icon="check", tip="Les visages cochés sont bien cette personne"),
    ActionSpec("not_person", "Pas cette personne", "Nommer", ("non", "pas", "erreur", "retirer"),
               values=_person_shown("Pas {}"), available=lambda c: c.current_person is not None,
               trait="Face", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.not_person(t.paths, a),
               word="Pas elle", icon="album_remove",
               tip="Les visages cochés ne sont pas cette personne : ils ne lui seront plus proposés"),
    ActionSpec("unidentify", "Non identifié", "Nommer", ("inconnu", "ignorer", "ecarter", "personne"),
               trait="Face", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.unidentify(t.paths),
               word="Non identifié", icon="faces",
               tip="Personne à nommer : ces visages vont dans « Non identifiés », on pourra les nommer plus tard"),
    # Where the photos checked were taken (core/places): a place known, or a new one.
    ActionSpec("locate", "Localiser…", "Ranger", ("localiser", "lieu", "ou", "endroit", "ville", "pays"),
               values=_places, available=lambda c: bool(c.places), trait="Locatable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.locate(t.paths, a),
               word="Localiser", icon="place", tip="Dire où les photos cochées ont été prises"),
    ActionSpec("locate_new", "Nouveau lieu…", "Ranger", ("localiser", "lieu", "nouveau", "ou", "endroit"),
               free=lambda name: f"Localiser : « {name} »", trait="Locatable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.locate(t.paths, a, new=True),
               asks=AskName("Localiser", lambda t: f"Où ont été prises ces {_plural(len(t.paths), 'photo')} ?\n"
                                                   "Le nom du lieu (« Cancale », « chez Mamie ») :", "Localiser"),
               word="Nouveau lieu", icon="place"),
    ActionSpec("locate_online", "Chercher le lieu en ligne…", "Ranger",
               ("localiser", "lieu", "chercher", "en ligne", "internet", "carte", "ou"),
               free=lambda name: f"Chercher « {name} » en ligne", trait="Locatable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.locate_online(t.paths, a),
               asks=AskName("Chercher le lieu en ligne",
                            lambda t: "Le nom du lieu (« Cancale », « Mont-Saint-Michel ») :\n"
                                      "seul ce nom sera envoyé, après votre accord.", "Chercher"),
               word="En ligne", icon="place", tip="Trouver le lieu sur une carte en ligne, et où il se trouve"),
    ActionSpec("locate_proposed", "C'est bien ici", "Ranger", ("oui", "confirmer", "lieu", "ici"),
               available=lambda c: c.place_proposed, trait="Locatable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.locate_proposed(t.paths),
               word="C'est ici", icon="check", tip="Les photos cochées ont bien été prises au lieu proposé"),
    ActionSpec("unlocate", "Pas ici", "Ranger", ("lieu", "retirer", "erreur", "pas", "non"),
               available=lambda c: c.place_said, trait="Locatable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.unlocate(t.paths),
               word="Pas ici", icon="album_remove",
               tip="Les photos cochées n'ont pas été prises là : le lieu est retiré, ou plus jamais proposé"),
    # What the photos checked were taken during (core/events): an event known, or a new one.
    ActionSpec("event", "Événement…", "Ranger", ("evenement", "occasion", "fete", "anniversaire", "vacances"),
               values=_events, available=lambda c: bool(c.events), trait="Datable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.add_to_event(t.paths, a),
               word="Événement", icon="calendar", tip="Mettre les photos cochées dans un événement"),
    ActionSpec("event_new", "Nouvel événement…", "Ranger",
               ("evenement", "nouveau", "occasion", "fete", "anniversaire", "mariage", "vacances"),
               free=lambda name: f"Nouvel événement : « {name} »", trait="Datable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.add_to_event(t.paths, a, new=True),
               asks=AskName("Nouvel événement",
                            lambda t: f"Quel moment montrent ces {_plural(len(t.paths), 'photo')} ?\n"
                                      "Son nom (« Anniversaire de Lucie 2024 », « Vacances en Bretagne ») :",
                            "Créer"),
               word="Nouvel événement", icon="calendar"),
    ActionSpec("event_remove", "Retirer de l'événement", "Ranger", ("evenement", "retirer", "enlever", "erreur"),
               values=lambda c: [(c.current_event[0], f"Retirer de « {c.current_event[1]} »")]
               if c.current_event else [],
               available=lambda c: c.current_event is not None, trait="Datable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.remove_from_event(t.paths, a),
               word="Retirer", icon="album_remove",
               tip="Les photos cochées ne sont pas de cet événement : elles en sont retirées"),
    ActionSpec("event_proposed", "C'est bien cela", "Ranger", ("oui", "confirmer", "evenement", "cela"),
               available=lambda c: c.event_proposed, trait="Datable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.confirm_events(t.paths),
               word="C'est cela", icon="check", tip="Les photos cochées sont bien de l'événement proposé"),
    ActionSpec("event_refuse", "Pas cet événement", "Ranger", ("non", "pas", "erreur", "evenement"),
               available=lambda c: c.event_proposed, trait="Datable", remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.refuse_events(t.paths),
               word="Pas cela", icon="album_remove",
               tip="Les photos cochées ne sont pas de l'événement proposé : il ne leur sera plus proposé"),
    # The cameras checked, « Autres données » (trait Clocked, core/records).
    ActionSpec("camera_owner", "Propriétaire…", "Ranger", ("proprietaire", "a qui", "appareil", "photographe"),
               values=_owners, trait="Clocked", remembered=False,
               run=lambda h, t, a: h.set_camera_owner(t.paths, a),
               word="À qui", icon="person", tip="Dire à qui sont les appareils cochés"),
    ActionSpec("camera_owner_new", "Propriétaire : nouvelle personne…", "Ranger",
               ("proprietaire", "nouvelle", "personne", "appareil"),
               free=lambda name: f"Propriétaire : « {name} »", trait="Clocked", remembered=False,
               run=lambda h, t, a: h.set_camera_owner(t.paths, a, new=True),
               asks=AskName("Propriétaire", lambda t: "Nom de la personne :", "Choisir")),
    ActionSpec("camera_clock", "Corriger l'horloge…", "Ranger", ("horloge", "heure", "decalage", "fuseau", "date"),
               free=lambda text: f"Horloge : {text}", trait="Clocked", remembered=False,
               run=lambda h, t, a: h.set_camera_clock(t.paths, a),
               asks=AskName("Corriger l'horloge",
                            lambda t: "De combien l'horloge avance-t-elle (+) ou retarde-t-elle (−) ?\n"
                                      "Par exemple « +1 h », « −30 min » ; « 0 » : à l'heure.", "Corriger"),
               word="Horloge", icon="clock", tip="Corriger l'heure des photos prises par les appareils cochés"),
    ActionSpec("camera_rename", "Renommer l'appareil…", "Ranger", ("renommer", "nom", "appareil"),
               free=lambda name: f"Renommer : « {name} »", trait="Clocked", remembered=False,
               run=lambda h, t, a: h.rename_camera(t.paths, a),
               asks=AskName("Renommer l'appareil", lambda t: "Nom de l'appareil :", "Renommer")),
    ActionSpec("camera_photos", "Voir ses photos", "Voir", ("photos", "voir", "appareil"), trait="Clocked",
               menus=("line", "photo"), remembered=False,
               verb=LOOK,
               run=lambda h, t, a: h.show_camera_photos(t.paths),
               word="Ses photos", icon="album", tip="Les photos prises par les appareils cochés, sur l'onglet Photos"),
    # The photos checked, on the page « Étiquettes », kind « Objets » (core/things).
    ActionSpec("confirm_thing", "C'est bien cela", "Nommer", ("oui", "confirmer", "c'est", "objet"),
               values=_things_to_say, available=lambda c: bool(c.things), remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.confirm_thing(t.paths, a),
               word="C'est", icon="check", tip="Les photos cochées montrent bien ce qui est proposé"),
    ActionSpec("refuse_thing", "Ce n'est pas cela", "Nommer", ("non", "pas", "erreur", "objet"),
               values=_things_to_refuse, available=lambda c: bool(c.things), remembered=False,
               verb=SAY,
               run=lambda h, t, a: h.refuse_thing(t.paths, a),
               word="Pas cela", icon="album_remove",
               tip="Les photos cochées ne montrent pas ce qui est proposé : plus proposé sur elles"),
    ActionSpec("face_photo", "Voir la photo", "Voir", ("photo", "grand", "voir"), trait="Face",
               menus=("line", "photo"), bar="right", bar_icon="expand", bar_order=2, remembered=False,
               verb=LOOK,
               run=lambda h, t, a: h.show_face_photo(t.paths[0]),
               word="Voir la photo", icon="large", tip="La photo de ce visage, en grand"),
    ActionSpec("check_all", "Tout cocher", "Cocher", ("selectionner", "tout"),
               trait="Checkable",
               targets=(Shown,),
               run=lambda h, t, a: h.check_all(),
               word="Tout cocher", icon="check_all", tip="Cocher toutes les photos affichées"),
    ActionSpec("invert", "Inverser les coches", "Cocher", ("cocher", "inverse"),
               trait="Checkable",
               targets=(Shown,),
               run=lambda h, t, a: h.invert(),
               word="Inverser", icon="invert", tip="Cocher celles qui ne le sont pas, décocher les autres"),
    ActionSpec("clear", "Tout décocher", "Cocher", ("deselectionner", "aucune", "rien"),
               trait="Checkable",
               targets=(Chosen,),
               run=lambda h, t, a: h.clear_checks(),
               word="Tout décocher", icon="uncheck_all", tip="Ne plus rien cocher, nulle part"),
    ActionSpec("trash", "Mettre à la corbeille", "Corbeille",
               ("supprimer", "effacer", "jeter", "poubelle", "detruire"), trait="Trashable", needs_file=True,
               verb=TRASH,
               run=lambda h, t, a: h.trash(t.paths),
               word="Corbeille", icon="trash", tip="Mettre les photos cochées à la corbeille (récupérables)",
               bar="left"),
    ActionSpec("restore", "Remettre en place", "Corbeille", ("restaurer", "recuperer"),
               menus=("photo",), trait="Restorable", needs_file=True,
               verb=TRASH, targets=(One,),
               run=lambda h, t, a: h.restore(t.paths), icon="restore_arrow",
               tip="Remettre à sa place", bar="left"),
    ActionSpec("restore_all", "Tout remettre en place", "Corbeille",
               ("restaurer", "recuperer", "corbeille"), trait="Bin",
               verb=TRASH, targets=(Subject,),
               run=lambda h, t, a: h.restore(None),
               word="Tout remettre", icon="restore_arrow",
               tip="Remettre en place tout ce qui est dans la corbeille",
               blocked=lambda c: "" if c.trash_count else "la corbeille est vide"),
    ActionSpec("empty_trash", "Vider la corbeille…", "Corbeille",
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
    ActionSpec("write_sidecars", "Écrire les retouches à côté des photos", "Autres",
               ("xmp", "ecrire", "retouches", "fichier", "darktable", "sauver", "enregistrer"),
               targets=(),
               run=lambda h, t, a: h.write_sidecars_now(), remembered=False,
               blocked=lambda c: "" if c.sidecars_waiting else "aucune retouche n'attend d'être écrite",
               tip="Écrire maintenant, à côté des photos, les retouches qui attendent "
                   "(disques « De temps en temps » ou « Quand je le demande »)"),
    ActionSpec("open_folder", "Ouvrir un dossier…", "Autres",
               ("ajouter", "importer", "dossier"), trait="Volumes",
               targets=(),
               run=lambda h, t, a: h.choose_folder()),
    ActionSpec("undo", "Annuler la dernière action", "Autres", ("defaire", "retour", "oups"),
               available=lambda c: c.can_undo,
               targets=(),
               run=lambda h, t, a: h.undo(), remembered=False),
    ActionSpec("bigger", "Agrandir le texte", "Affichage", ("plus", "gros", "police", "taille"),
               targets=(),
               run=lambda h, t, a: h.change_font_size(1)),
    ActionSpec("smaller", "Réduire le texte", "Affichage", ("moins", "petit", "police", "taille"),
               targets=(),
               run=lambda h, t, a: h.change_font_size(-1)),
    # The « … » menu of one photo.
    ActionSpec("open_with", "Ouvrir avec l'application habituelle", "Autres",
               menus=("photo",), needs_file=True, verb=LOOK, targets=(One,),
               run=lambda h, t, a: h.open_externally(t.paths[0])),
    ActionSpec("show_folder", "Montrer le dossier", "Autres",
               menus=("photo",), needs_file=True, verb=LOOK, targets=(One,),
               run=lambda h, t, a: h.show_folder(t.paths[0])),
    ActionSpec("check_day", "Cocher toute la journée", "Cocher",
               menus=("photo",), trait="Checkable", targets=(One,),
               run=lambda h, t, a: h.check_days(t.paths)),
    ActionSpec("info", "Informations…", "Autres",
               menus=("photo",), targets=(One,),
               run=lambda h, t, a: h.show_info(t.paths[0])),
]

_STOP_WORDS = {"a", "au", "aux", "avec", "ce", "ces", "d", "dans", "de", "des", "du", "en",
               "l", "la", "le", "les", "sur", "un", "une"}


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^\w]+", _fold(text)) if t and t not in _STOP_WORDS]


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
        if c.traits is not None and spec.trait not in c.traits:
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
            return f"le disque de « {self.context.unplugged} » n'est pas branché"
        return spec.blocked(self.context)

    def _suggestion(self, spec: ActionSpec, argument: str = "", label: str = "",
                    detail: str = "") -> ActionSuggestion:
        label = label or spec.name
        reason = self.blocked(spec)
        invocation = None if reason else Invocation(spec.id, argument, label)
        return ActionSuggestion(invocation, label, reason or detail, spec.id)

    def recent(self, limit: int = 5) -> list[ActionSuggestion]:
        """The history still valid now, most recent first, names brought up to date."""
        found, seen = [], set()
        for inv in self.history:
            spec = find(inv.action)
            if spec is None or not self.relevant(spec) or (inv.action, inv.argument) in seen:
                continue
            label = spec.name
            if spec.values is not None:
                label = dict(spec.values(self.context)).get(inv.argument)
                if label is None:
                    continue  # The album is gone.
            elif spec.free is not None and inv.argument:
                label = spec.free(inv.argument)
            seen.add((inv.action, inv.argument))
            found.append(self._suggestion(spec, inv.argument, label, "récent"))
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
            choices = spec.values(self.context) if spec.values is not None else [("", spec.name)]
            found += [ActionSuggestion(Invocation(spec.id, arg, label), label, "", spec.id)
                      for arg, label in choices]
        return found

    def all(self) -> list[ActionSuggestion]:
        """Every action relevant here, as in the menu (choices expanded)."""
        found = []
        for spec in ACTIONS:
            if not self.relevant(spec):
                continue
            if spec.values is not None:
                found += [self._suggestion(spec, arg, label) for arg, label in spec.values(self.context)]
            else:
                found.append(self._suggestion(spec))
        return found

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
            if spec.values is not None:
                for argument, label in spec.values(self.context):
                    value_words = _tokens(label)
                    if all(any(w.startswith(t) for w in value_words) for t in rest) \
                            and (matched or rest):
                        scored.append((len(matched) + 2 * len(rest), order,
                                       self._suggestion(spec, argument, label)))
            elif spec.free is not None:
                if typed[0] not in matched:  # « retirer … album » is not « nouvel album ».
                    continue
                name = _free_text(text, vocabulary)
                if name:
                    scored.append((len(matched), order,
                                   self._suggestion(spec, name, spec.free(name))))
                else:
                    scored.append((len(matched), order, self._suggestion(spec)))
            elif matched and not rest:
                scored.append((len(matched), order, self._suggestion(spec)))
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


def question(spec: ActionSpec, invocation: Invocation) -> AskName | AskConfirm | None:
    """What to ask the person before running ``invocation``, if anything."""
    if isinstance(spec.asks, AskName) and invocation.argument:
        return None
    return spec.asks


def run(invocation: Invocation, host: Host, target: Target) -> Invocation | None:
    """Do it, if it takes this target; return what the history keeps (None: nothing)."""
    spec = find(invocation.action)
    if spec is None or not spec.takes(target):
        return None
    kept = spec.run(host, target, invocation.argument)
    if kept is not None:
        return kept
    return invocation if spec.remembered else None


def answered(invocation: Invocation, name: str) -> Invocation:
    """The invocation with the name the person gave."""
    spec = find(invocation.action)
    label = spec.free(name) if spec is not None and spec.free is not None else invocation.label
    return replace(invocation, argument=name, label=label)
