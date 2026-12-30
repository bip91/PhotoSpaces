"""« Retouche » (docs/05, « Accès aux vues », docs/maquette/VueEnGrand.html,
screen 4): a display of the page (« Grille | En grand | Carte | Retouche »,
decided 2026-12-20): the big view on one photo, the current one, its tools
in the panel on the right. On the photo, the crop frame and, under it, the straightening
dial; in the panel, the framing (proportions, turns, mirror), light and
colours, the effects (one setting each: how much), the size, the history.

The original is never touched: each gesture changes the photo's recipe
(core/edits), one undo step. The history is this session's steps of the
photo (a click goes back to one, as a new step; greyed, those undone). All
the deciding is here, testable without QML; QML draws and passes on.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core.edits import (ADJUSTMENTS, EFFECTS, RESIZE_PRESETS, RETIRED, Adjust, Crop, Effect,
                                    Orient, Recipe, Resize, Straighten, measure_balance)
from photospaces.quick.text import number

SIZE_NAMES = {0: "Originale", 2048: "Grande", 1600: "Moyenne", 1024: "Pour courriel", 640: "Petite"}
# The crop's proportions: width / height, turned to the photo's way (« 4 × 3 » on
# an upright photo is 3 × 4); None: free; 0: as the original.
RATIOS = (("free", "Libre", None), ("original", "Comme l'original", 0.0), ("square", "Carré", 1.0),
          ("4x3", "4 × 3", 4 / 3), ("16x9", "16 × 9", 16 / 9))


def signed(value: float, unit: str = "") -> str:
    """« +12 », « −2,5° », « 0 »."""
    if value == 0:
        return "0" + unit
    text = f"{value:+.1f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:+d}"
    return text.replace(".", ",").replace("-", "−") + unit


class Retouch(QObject):
    changed = Signal()
    shownChanged = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self._ratio = "free"
        self._comparing = False
        # This session's steps, by photo: [(what, recipe)], and where we are in them.
        self._history: dict[Path, list[tuple[str, Recipe]]] = {}
        self._at: dict[Path, int] = {}
        self.on = False  # The display « Retouche » (the big view under it).
        self._back = "large"  # Where Échap goes back to.
        self._template = ""  # The big view's 1 · 2 · 4 before, given back.

    # -- shown: the big view, its panel on « Retouche » ---------------------------------

    @Property(bool, notify=changed)
    def shown(self) -> bool:
        return self.page.viewer.shown and self.on

    def path(self) -> Path | None:
        viewer = self.page.viewer
        element = viewer.presentation.current_element() if viewer.shown else None
        return element.path if element is not None else None

    @Property(str, notify=changed)
    def title(self) -> str:
        """The photo retouched: its file's name, in the panel's head."""
        path = self.path() if self.shown else None
        return path.name if path is not None else ""

    def recipe(self) -> Recipe:
        path = self.path()
        return self.library.edits.get(path) if path is not None else Recipe()

    def refresh(self) -> None:
        self.changed.emit()

    @Slot()
    def open(self) -> None:
        """« Retouche » (R): the current photo alone, its tools on the right;
        from the grid, it goes large first. Not from the map: no current photo."""
        page = self.page
        shown = page.displays.shown
        if shown.no_current:
            return
        if shown is not page.displays.retouch:
            self._back = shown.key
            self._template = page.viewer.template if page.viewer.shown else ""
        if not page.viewer.shown:
            current = page.grid.element(page.grid.current)
            if current is None or page.trash_mode:
                return
            page.open_large(current.element.path)
        page.viewer.setTemplate("one")
        self._set(True)

    def on_photos(self, paths: list[Path], title: str, one: bool) -> None:
        """« Retoucher » in the bar: this photo, among those it is shown with;
        or those checked, one after the other (the arrows). Échap goes back
        where one was."""
        page = self.page
        if not paths:
            return
        back = page.displays.shown.key
        if not one:
            page.viewer.open(paths, None, title)
        elif page.viewer.shown:
            page.viewer.presentation.choose(paths[0])
        else:
            page.open_large(paths[0])
        self.open()
        if back != "retouch":
            self._back = back

    def close(self) -> None:
        """Back to the big view (« En grand »), as it was; the viewer closed: off too."""
        self._set(False)
        if self.page.viewer.shown and self._template:
            self.page.viewer.setTemplate(self._template)

    @Slot()
    def leave(self) -> None:
        """Échap: back to the display it was opened from."""
        self.page.show_as(self._back)

    def _set(self, on: bool) -> None:
        if on == self.on:
            return
        self.on = on
        self._comparing = False
        self.changed.emit()
        self.shownChanged.emit()
        self.page.sheet.refresh()
        self.page.viewer.marks_changed()  # The frame: uncropped while retouching.

    def frame_recipe(self, path: Path, recipe: Recipe) -> tuple[Recipe, dict | None]:
        """What the frame of ``path`` shows while retouching: the photo uncropped
        and not straightened (QML turns it by ``degrees``), so the crop frame
        can be drawn and moved on it ({x, y, w, h} in parts of what the
        straightening keeps); before / after: the original. Else the photo as
        edited."""
        if not self.shown or path != self.path():
            return recipe, None
        if self._comparing:
            return Recipe(), None
        crop = recipe.get("crop") or Crop(0, 0, 1, 1)
        straight = recipe.get("straighten")
        # The photo whole and turned on the screen (« degrees »); the frame in the
        # part with no empty corner, as the recipe cuts it.
        return recipe.without("crop").without("straighten"), {
            "x": crop.x, "y": crop.y, "w": crop.w, "h": crop.h,
            "degrees": straight.degrees if straight is not None else 0.0}

    # -- what it shows ----------------------------------------------------------------------

    @Property("QVariantMap", notify=changed)
    def values(self):
        r = self.recipe()
        orient = r.get("orient") or Orient()
        adjust = r.get("adjust") or Adjust()
        effect = r.get("effect")
        resize = r.get("resize")
        return {"turns": orient.turns, "mirror": orient.mirror,
                "degrees": (r.get("straighten") or Straighten(0)).degrees,
                **{name: getattr(adjust, name) for name, _ in ADJUSTMENTS},
                "effect": effect.name if effect else "", "amount": effect.amount if effect else 0,
                "effectLabel": effect.label if effect else "",
                "size": resize.long_side if resize else 0,
                "balanced": r.get("balance") is not None,
                "cropped": r.get("crop") is not None,
                "ratio": self._ratio, "edited": bool(r)}

    @Property("QVariantList", constant=True)
    def adjustments(self):
        return [{"key": key, "label": label} for key, label in ADJUSTMENTS]

    @Property("QVariantList", constant=True)
    def ratios(self):
        return [{"key": key, "label": label} for key, label, _ in RATIOS]

    @Property("QVariantList", constant=True)
    def sizes(self):
        return [{"side": side, "label": SIZE_NAMES[side]} for side in (0, *RESIZE_PRESETS)]

    @Property("QVariantList", notify=changed)
    def effects(self):
        """« Aucun », then each effect, its thumbnail the photo with it at full strength."""
        path = self.path()
        if path is None or not self.shown:
            return []
        base = self.recipe().without("effect").without("resize")
        large = self.page.large_images
        found = [{"key": "", "label": "Aucun", "image": large.address(path, base)}]
        chosen = self.recipe().get("effect")
        found += [{"key": key, "label": label, "image": large.address(path, base.with_operation(Effect(key)))}
                  for key, (label, _) in EFFECTS.items()
                  if key not in RETIRED or (chosen is not None and chosen.name == key)]
        return found

    @Property(float, notify=changed)
    def proportions(self) -> float:
        """Width / height of the photo as the crop frame sees it (turned, straightened)."""
        return self._base_size()[0] / self._base_size()[1]

    def _base_size(self) -> tuple[int, int]:
        path = self.path()
        element = self.library.get(path) if path is not None else None
        size = (element.width or 4, element.height or 3) if element is not None else (4, 3)
        recipe = self.recipe()
        for kind in ("orient", "straighten"):
            op = recipe.get(kind)
            if op is not None:
                size = op.output_size(size)
        return size

    @Property(str, notify=changed)
    def othersText(self) -> str:
        n = self._others()
        if not n:
            return "La retouche porte sur cette photo."
        word = "autre cochée" if n == 1 else "autres cochées"
        return f"La retouche porte sur cette photo. Faire de même sur {'l' if n == 1 else 'les'} {number(n)} {word}…"

    def _others(self) -> int:
        path = self.path()
        return len([p for p in self.library.selection if p != path])

    @Property(bool, notify=changed)
    def comparing(self) -> bool:
        return self._comparing

    @Slot(bool)
    def setComparing(self, on: bool) -> None:
        """« Avant / après », held: the original."""
        if on != self._comparing:
            self._comparing = on
            self.page.viewer.marks_changed()
            self.changed.emit()

    # -- the history of the session ------------------------------------------------------

    def _steps(self, path: Path) -> list[tuple[str, Recipe]]:
        if path not in self._history:
            now = self.library.edits.get(path)
            self._history[path] = [("Original", Recipe())] + ([("À l'ouverture", now)] if now else [])
            self._at[path] = len(self._history[path]) - 1
        return self._history[path]

    @Property("QVariantList", notify=changed)
    def history(self):
        """[{label, current, undone}]: the steps of this session; the one the
        photo is at; greyed, those after it (undone, a click redoes them)."""
        path = self.path()
        if path is None or not self.shown:
            return []
        steps, now = self._steps(path), self.recipe()
        at = self._at[path]
        if steps[at][1] != now:  # Undone or redone elsewhere (« Annuler »): find where.
            at = next((i for i in range(len(steps) - 1, -1, -1) if steps[i][1] == now), -1)
            self._at[path] = max(at, 0) if at >= 0 else self._at[path]
        return [{"label": label, "current": i == at, "undone": at >= 0 and i > at}
                for i, (label, _) in enumerate(steps)]

    @Slot(int)
    def goTo(self, i: int) -> None:
        """A click on a step: the photo as it was then (a new undo step)."""
        path = self.path()
        if path is None:
            return
        steps = self._steps(path)
        if 0 <= i < len(steps):
            label, recipe = steps[i]
            if self.page.controller.edit([path], lambda _: recipe, f"Revenir à : {label}"):
                self._at[path] = i
            self.changed.emit()

    # -- what it writes: one undo step each ------------------------------------------------

    def _put(self, change, label: str) -> None:
        path = self.path()
        if path is None:
            return
        steps = self._steps(path)
        if self.page.controller.edit([path], change, label):
            at = self._at[path]
            del steps[at + 1:]  # A new step after an undone one: those undone go.
            steps.append((label, self.library.edits.get(path)))
            self._at[path] = len(steps) - 1
        self.changed.emit()

    @Slot(int)
    def turn(self, step: int) -> None:
        """↺ (-1), ↻ (+1): a quarter turn; the crop goes (it was on the other way)."""
        def change(r: Recipe) -> Recipe:
            o = r.get("orient") or Orient()
            return r.with_operation(Orient(o.turns + step, o.mirror)).without("crop")
        self._put(change, "Tourner à gauche" if step < 0 else "Tourner à droite")

    @Slot()
    def mirror(self) -> None:
        def change(r: Recipe) -> Recipe:
            o = r.get("orient") or Orient()
            crop = r.get("crop")
            r = r.with_operation(Orient(o.turns, not o.mirror))
            return r.with_operation(Crop(1 - crop.x - crop.w, crop.y, crop.w, crop.h)) if crop else r
        self._put(change, "Miroir")

    @Slot(float)
    def straighten(self, degrees: float) -> None:
        op = Straighten(degrees)
        self._put(lambda r: r.with_operation(op), f"Redresser {signed(op.degrees, '°')}" if op else "Redresser 0°")

    @Slot(float, float, float, float)
    def crop(self, x: float, y: float, w: float, h: float) -> None:
        op = Crop(x, y, w, h)
        self._put(lambda r: r.with_operation(op), "Recadrer")

    @Slot()
    def uncrop(self) -> None:
        """« Retirer le recadrage »: the photo whole again, the rest kept (one step)."""
        self._put(lambda r: r.without("crop"), "Sans recadrage")

    @Slot()
    def unstraighten(self) -> None:
        """« Retirer le redressement »: the photo level as taken, the rest kept (one step)."""
        self._put(lambda r: r.without("straighten"), "Sans redressement")

    @Slot(str)
    def setRatio(self, key: str) -> None:
        """Proportions: the largest frame of these, centred on the frame there was."""
        ratio = next((value for k, _, value in RATIOS if k == key), None)
        self._ratio = key
        if ratio is None:
            self.changed.emit()
            return
        w, h = self._base_size()
        if ratio == 0:
            ratio = w / h
        elif (w < h) != (ratio < 1):
            ratio = 1 / ratio  # The photo's way: upright, a 3 × 4.
        now = self.recipe().get("crop") or Crop(0, 0, 1, 1)
        cx, cy = now.x + now.w / 2, now.y + now.h / 2
        fw, fh = min(1.0, ratio * h / w), min(1.0, w / (ratio * h))  # In parts of the photo.
        x, y = min(max(cx - fw / 2, 0), 1 - fw), min(max(cy - fh / 2, 0), 1 - fh)
        self.crop(x, y, fw, fh)

    @Property(float, notify=changed)
    def ratioValue(self) -> float:
        """The proportions the crop frame keeps while drawn (width / height in the
        frame's pixels); 0: free."""
        ratio = next((value for k, _, value in RATIOS if k == self._ratio), None)
        if ratio is None:
            return 0.0
        w, h = self._base_size()
        if ratio == 0:
            return w / h
        return 1 / ratio if (w < h) != (ratio < 1) else ratio

    @Slot(str, int)
    def adjust(self, key: str, value: int) -> None:
        label = dict(ADJUSTMENTS)[key]

        def change(r: Recipe) -> Recipe:
            now = r.get("adjust") or Adjust()
            values = {name: getattr(now, name) for name, _ in ADJUSTMENTS}
            values[key] = value
            return r.with_operation(Adjust(**values))
        self._put(change, f"{label} {signed(int(value))}")

    @Slot()
    def auto(self) -> None:
        """« Corriger automatiquement » (Picasa's « J'ai de la chance »): the
        cast taken away, the tones stretched, measured on this photo now and
        kept as values in its recipe (one step; the sliders go on from there)."""
        path = self.path()
        if path is None:
            return
        found = measure_balance(path, self.recipe())
        if found is None:
            self.page.questions.tell("Corriger automatiquement", "Cette photo ne peut pas être lue maintenant.")
        elif not found:
            self.page.questions.tell("Corriger automatiquement",
                                     "Rien à corriger : les couleurs et les tons de cette photo sont déjà justes.")
        else:
            self._put(lambda r: r.with_operation(found), "Correction automatique")

    @Slot()
    def unbalance(self) -> None:
        """The automatic correction taken away, the rest kept."""
        self._put(lambda r: r.without("balance"), "Sans correction automatique")

    @Slot(str)
    def effect(self, key: str) -> None:
        """An effect chosen (at full strength), or none."""
        if not key:
            self._put(lambda r: r.without("effect"), "Aucun effet")
            return
        op = Effect(key)
        self._put(lambda r: r.with_operation(op), op.label)

    @Slot(int)
    def amount(self, value: int) -> None:
        now = self.recipe().get("effect")
        if now is None:
            return
        op = Effect(now.name, value)
        self._put(lambda r: r.with_operation(op), f"{op.label} {op.amount} %")

    @Slot(int)
    def size(self, side: int) -> None:
        self._put(lambda r: r.with_operation(Resize(side)) if side else r.without("resize"),
                  f"Taille : {SIZE_NAMES.get(side, side)}")

    @Slot()
    def original(self) -> None:
        """« Revenir à l'original »: the recipe emptied (one step; « Annuler » brings it back)."""
        self._put(lambda r: Recipe(), "Revenir à l'original")

    @Slot()
    def applyToChecked(self) -> None:
        """« Faire de même sur les autres cochées »: this photo's recipe, on them (one step)."""
        path = self.path()
        if path is None:
            return
        recipe = self.recipe()
        others = [p for p in self.library.selection if p != path]
        if others:
            n = self.page.controller.edit(others, lambda _: recipe,
                                          f"Même retouche sur {number(len(others))} photos")
            self.page.questions.tell("Retouche", f"La retouche a été reprise sur {number(n)} "
                                                 f"photo{'s' if n > 1 else ''}." if n else
                                     "Ces photos avaient déjà cette retouche.")
        self.changed.emit()
