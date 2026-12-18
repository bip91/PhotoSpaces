"""Actions written rather than looked for among buttons.

There will never be enough buttons: every action is an entry of ``ACTIONS``,
declared by a trait (``trait``, docs/05): it is offered only where an object
in play carries that trait (core/traits.py),
and the action line finds it from a few words, its own or those of its
argument (« album mam » → « Ajouter à « Pour Mamie » »). The same registry
fills the « Toutes les actions » menu; a new action appears in both by itself.

What the user ran is an ``Invocation`` (action + argument), kept in a short
history: the most recent come first in the list and as quick buttons.

No Qt here: the interface runs an invocation by its ``action`` id.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from .search import _fold
from .traits import APPLICATION


@dataclass(frozen=True)
class ActionContext:
    """What the actions depend on, at the moment of typing."""

    checked: int = 0
    trash_mode: bool = False
    albums: tuple[tuple[str, str], ...] = ()  # (id, name)
    current_album: tuple[str, str] | None = None  # The album shown, if any.
    can_save_search: bool = False
    can_undo: bool = False
    # The traits of the objects in play (traits.in_play); None: all of them.
    traits: frozenset[str] | None = None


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
class ActionSpec:
    id: str
    name: str  # As in the menu: « Ajouter à un album… »
    group: str  # Menu section: « Voir », « Ranger »…
    words: tuple[str, ...] = ()  # Other words that find it (folded).
    needs_checked: bool = True
    where: str = "photos"  # "photos" (not in the trash), "trash", "any"
    # Its choices: (argument, label) pairs; « Ajouter à « {name} » ».
    values: Callable[[ActionContext], list[tuple[str, str]]] | None = None
    # A free argument: what the typed words become (« Nouvel album « Été » »).
    free: Callable[[str], str] | None = None
    available: Callable[[ActionContext], bool] = lambda c: True
    trait: str = APPLICATION  # The trait that declares it.

    def vocabulary(self) -> tuple[str, ...]:
        return tuple(_tokens(self.name)) + self.words


def _albums(c: ActionContext) -> list[tuple[str, str]]:
    return [(album_id, f"Ajouter à « {name} »") for album_id, name in c.albums]


def _current_album(c: ActionContext) -> list[tuple[str, str]]:
    return [(c.current_album[0], f"Retirer de l'album « {c.current_album[1]} »")] \
        if c.current_album else []


ACTIONS: list[ActionSpec] = [
    ActionSpec("large", "Voir en grand", "Voir", ("afficher", "ouvrir", "agrandir", "regarder"),
               trait="Previewable"),
    ActionSpec("show_checked", "Voir les photos cochées", "Voir", ("afficher", "selection"),
               needs_checked=False, where="any", trait="Checklist"),
    ActionSpec("favorite", "Marquer comme préférées ★", "Ranger",
               ("prefere", "etoile", "favori", "favoris", "aime", "coeur"), trait="Rateable"),
    ActionSpec("unfavorite", "Retirer des préférées", "Ranger",
               ("prefere", "etoile", "favori", "favoris", "enlever"), trait="Rateable"),
    ActionSpec("album_add", "Ajouter à un album…", "Ranger", ("mettre", "ranger", "album"),
               values=_albums, available=lambda c: bool(c.albums), trait="Member"),
    ActionSpec("album_new", "Nouvel album avec ces photos…", "Ranger",
               ("nouveau", "creer", "album"), free=lambda name: f"Nouvel album « {name} »",
               trait="Member"),
    ActionSpec("album_remove", "Retirer de l'album", "Ranger", ("enlever", "sortir", "album"),
               values=_current_album, available=lambda c: c.current_album is not None,
               trait="Member"),
    ActionSpec("save_search", "Enregistrer la recherche…", "Ranger",
               ("regle", "garder", "memoriser", "sauver"), needs_checked=False, where="any",
               available=lambda c: c.can_save_search, trait="Collecting"),
    ActionSpec("check_all", "Tout cocher", "Cocher", ("selectionner", "tout"), needs_checked=False,
               trait="Checklist"),
    ActionSpec("invert", "Inverser les coches", "Cocher", ("cocher", "inverse"),
               needs_checked=False, trait="Checklist"),
    ActionSpec("clear", "Tout décocher", "Cocher", ("deselectionner", "aucune", "rien"),
               trait="Checklist"),
    ActionSpec("trash", "Mettre à la corbeille", "Corbeille",
               ("supprimer", "effacer", "jeter", "poubelle", "detruire"), trait="Trashable"),
    ActionSpec("restore", "Tout remettre en place", "Corbeille",
               ("restaurer", "recuperer", "corbeille"), needs_checked=False, where="trash", trait="Bin"),
    ActionSpec("empty_trash", "Vider la corbeille…", "Corbeille",
               ("supprimer", "detruire", "definitivement"), needs_checked=False, where="trash",
               trait="Bin"),
    ActionSpec("open_folder", "Ouvrir un dossier…", "Autres",
               ("ajouter", "importer", "dossier"), needs_checked=False, where="any", trait="Volumes"),
    ActionSpec("undo", "Annuler la dernière action", "Autres", ("defaire", "retour", "oups"),
               needs_checked=False, where="any", available=lambda c: c.can_undo),
    ActionSpec("bigger", "Agrandir le texte", "Affichage", ("plus", "gros", "police", "taille"),
               needs_checked=False, where="any"),
    ActionSpec("smaller", "Réduire le texte", "Affichage", ("moins", "petit", "police", "taille"),
               needs_checked=False, where="any"),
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

    def relevant(self, spec: ActionSpec) -> bool:
        """Shown at all here: the trash's actions in the trash, the others elsewhere."""
        c = self.context
        if c.traits is not None and spec.trait not in c.traits:
            return False
        if spec.where == "trash" and not c.trash_mode:
            return False
        if spec.where == "photos" and c.trash_mode:
            return False
        return spec.available(c)

    def _blocked(self, spec: ActionSpec) -> str:
        return "cochez d'abord des photos" if spec.needs_checked and not self.context.checked else ""

    def _suggestion(self, spec: ActionSpec, argument: str = "", label: str = "",
                    detail: str = "") -> ActionSuggestion:
        label = label or spec.name
        reason = self._blocked(spec)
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
