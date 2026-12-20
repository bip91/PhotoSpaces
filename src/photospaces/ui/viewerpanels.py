"""The panels of « Voir en grand », shown on demand at the right: « Infos »
(what the file says about itself) and « Retoucher » (a recipe, the original
is never modified). Both follow the current photo."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from photospaces.core import Element, Recipe, Resize, traits
from photospaces.core.edits import RESIZE_PRESETS
from photospaces.core.metadata import FileInfo

from .text import number, plural, short_date

PANEL_WIDTH = 340

PRESET_NAMES = {2048: "Grande", 1600: "Moyenne", 1024: "Pour courriel", 640: "Petite"}


# -- wording -------------------------------------------------------------------


def decimal(value: float, digits: int = 1) -> str:
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{value:.0f}"
    return text.replace(".", ",")


def file_size(size: int) -> str:
    if size < 1024 * 1024:
        return f"{number(max(1, round(size / 1024)))} Ko"
    return f"{decimal(size / 1024 / 1024)} Mo"


def dimensions(width: int, height: int) -> str:
    return f"{number(width)} × {number(height)}"


def date_time(moment: datetime) -> str:
    return f"{short_date(moment.date())} à {moment.hour} h {moment:%M}"


def exposure(seconds: float) -> str:
    if seconds >= 1:
        return f"{decimal(seconds)} s"
    return f"1/{round(1 / seconds)} s"


def coordinate(value: float, positive: str, negative: str) -> str:
    return f"{decimal(abs(value), 4)}° {positive if value >= 0 else negative}"


Rows = list[tuple[str, str]]


def _file_section(info: FileInfo, element: Element | None, recipe: Recipe) -> Rows | None:
    rows = [("Nom", info.path.name), ("Dossier", str(info.path.parent)),
            ("Taille", file_size(info.size_bytes))]
    if info.format:
        rows.append(("Format", info.format))
    if info.width and info.height:
        megapixels = info.width * info.height / 1_000_000
        rows.append(("Dimensions", f"{dimensions(info.width, info.height)} pixels "
                                   f"({decimal(megapixels)} mégapixel{'s' if megapixels >= 2 else ''})"))
    rows.append(("Modifié le", date_time(info.modified)))
    return rows


def _shot_section(info: FileInfo, element: Element | None, recipe: Recipe) -> Rows | None:
    if not info.format:
        return None
    shot = []
    if info.taken:
        shot.append(("Date", date_time(info.taken)))
    elif element is not None:
        shot.append(("Date", f"{date_time(element.date)} (date du fichier, "
                              "l'appareil n'en a pas noté)"))
    if info.camera:
        shot.append(("Appareil", info.camera))
    if info.lens:
        shot.append(("Objectif", info.lens))
    settings = []
    if info.f_number:
        settings.append(f"f/{decimal(info.f_number)}")
    if info.exposure:
        settings.append(exposure(info.exposure))
    if info.iso:
        settings.append(f"ISO {info.iso}")
    if info.focal_length:
        settings.append(f"{decimal(info.focal_length)} mm")
    if settings:
        shot.append(("Réglages", " · ".join(settings)))
    if info.flash is not None:
        shot.append(("Flash", "Oui" if info.flash else "Non"))
    if info.software:
        shot.append(("Logiciel", info.software))
    return shot or [("", "L'appareil n'a rien noté.")]


def _place_section(info: FileInfo, element: Element | None, recipe: Recipe) -> Rows | None:
    if not info.format:
        return None
    if info.latitude is None or info.longitude is None:
        return [("", "Aucun lieu enregistré.")]
    place = [("Position", f"{coordinate(info.latitude, 'N', 'S')}, "
                          f"{coordinate(info.longitude, 'E', 'O')}")]
    if info.altitude is not None:
        place.append(("Altitude", f"{decimal(info.altitude, 0)} m"))
    return place


def _edit_section(info: FileInfo, element: Element | None, recipe: Recipe) -> Rows | None:
    if not info.format:
        return None
    if recipe and info.width and info.height:
        width, height = recipe.output_size((info.width, info.height))
        return [("Taille", f"réduite à {dimensions(width, height)} pixels")]
    return [("", "Aucune : la photo est telle qu'à l'origine.")]


# The view each trait gives in the Infos panel, in this order (docs/05: a trait
# declares its views). A trait without a view here is only listed in
# « Propriétés ».
INFO_SECTIONS = {
    "Stored": ("Fichier", _file_section),
    "Datable": ("Prise de vue", _shot_section),
    "Locatable": ("Lieu", _place_section),
    "Editable": ("Retouche", _edit_section),
}


def describe(info: FileInfo, element: Element | None, recipe: Recipe,
             provenance: list[tuple[str, str]]) -> list[tuple[str, Rows]]:
    """Sections of (label, value), in French, for the Infos panel: one per
    trait of the element that has a view, then its traits and where they come
    from (``provenance``: traits.provenance)."""
    present = {trait for trait, _ in provenance}
    sections = []
    for trait, (title, section) in INFO_SECTIONS.items():
        rows = section(info, element, recipe) if trait in present else None
        if rows is not None:
            sections.append((title, rows))
    sections.append(("Propriétés", [(traits.label(trait), via) for trait, via in provenance]))
    return sections


# -- the panels --------------------------------------------------------------------


class _Panel(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("viewerPanel")
        self.setFixedWidth(PANEL_WIDTH)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("panelTitle")
        outer.addWidget(heading)
        self.subject = QLabel()
        self.subject.setObjectName("muted")
        self.subject.setWordWrap(True)
        outer.addWidget(self.subject)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        outer.addLayout(self.body, 1)


def _section_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("sectionTitle")
    return label


class InfoPanel(_Panel):
    """What the file says about itself, read on demand."""

    def __init__(self, viewer) -> None:
        super().__init__("Infos")
        self.viewer = viewer
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.content = QWidget()
        self.content.setObjectName("panelContent")
        self.rows = QVBoxLayout(self.content)
        self.rows.setContentsMargins(0, 0, 6, 0)
        self.rows.setSpacing(6)
        scroll.setWidget(self.content)
        self.body.addWidget(scroll, 1)
        self.labels: list[str] = []  # Text shown, for tests.

    def show_element(self, element: Element | None) -> None:
        while self.rows.count():
            item = self.rows.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
            elif item.layout() is not None:
                grid = item.layout()
                while grid.count():
                    grid.takeAt(0).widget().deleteLater()
        self.labels = []
        if element is None:
            self.subject.setText("Aucune photo.")
            return
        self.subject.setText(element.name)
        info = self.viewer.info(element.path)
        if info is None:
            self.rows.addWidget(QLabel("Ce fichier n'a pas pu être lu."))
            return
        library = self.viewer.controller.library
        recipe = library.edits.get(element.path)
        for title, rows in describe(info, element, recipe, traits.provenance(library, element)):
            self.rows.addSpacing(6)
            self.rows.addWidget(_section_title(title))
            grid = QGridLayout()
            grid.setHorizontalSpacing(10)
            grid.setVerticalSpacing(4)
            grid.setColumnStretch(1, 1)
            for i, (label, value) in enumerate(rows):
                name = QLabel(label)
                name.setObjectName("muted")
                name.setAlignment(Qt.AlignmentFlag.AlignTop)
                shown = QLabel(value)
                shown.setWordWrap(True)
                shown.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                if label:
                    grid.addWidget(name, i, 0)
                    grid.addWidget(shown, i, 1)
                else:
                    name.deleteLater()
                    grid.addWidget(shown, i, 0, 1, 2)
                self.labels.append(f"{label} : {value}" if label else value)
            self.rows.addLayout(grid)
        self.rows.addStretch()


class EditPanel(_Panel):
    """A first edit, as a recipe: the size of the photo. Applies to the
    current photo or to the checked ones; each click is one undo step."""

    THIS, CHECKED = 0, 1

    def __init__(self, viewer) -> None:
        super().__init__("Retoucher")
        self.viewer = viewer
        self.element: Element | None = None

        self.body.addWidget(_section_title("S'applique à"))
        self.target_group = QButtonGroup(self)
        self.this_button = QPushButton("Cette photo")
        self.checked_button = QPushButton()
        for i, button in enumerate((self.this_button, self.checked_button)):
            button.setCheckable(True)
            self.target_group.addButton(button, i)
            self.body.addWidget(button)
        self.this_button.setChecked(True)
        self.target_group.idClicked.connect(lambda _: self.refresh())

        self.body.addSpacing(8)
        self.body.addWidget(_section_title("Taille de la photo"))
        self.size_group = QButtonGroup(self)
        self.size_buttons: dict[int, QPushButton] = {}
        for side in (0, *RESIZE_PRESETS):  # 0: the original size.
            button = QPushButton()
            button.setCheckable(True)
            button.setObjectName("choice")
            self.size_group.addButton(button, side)
            self.size_buttons[side] = button
            self.body.addWidget(button)
        self.size_group.idClicked.connect(self._choose_size)

        self.body.addSpacing(8)
        self.reset = QPushButton("Revenir à l'original")
        self.reset.clicked.connect(self._reset)
        self.body.addWidget(self.reset)
        note = QLabel("L'original n'est jamais modifié : la retouche est enregistrée "
                      "à part, et se défait à tout moment.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        self.body.addWidget(note)
        self.body.addStretch()
        for button in self.findChildren(QPushButton):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    # -- what it acts on ------------------------------------------------------

    def checked_paths(self) -> list[Path]:
        lib = self.viewer.controller.library
        return [p for p in lib.selection if lib.get(p) is not None]

    def targets(self) -> list[Path]:
        """The photos the edit applies to: only those that take a recipe
        (trait ``Editable``; a video or a document is left alone)."""
        if self.target_group.checkedId() == self.CHECKED:
            paths = self.checked_paths()
        else:
            paths = [self.element.path] if self.element is not None else []
        return [p for p in paths if self.viewer.controller.library.edits.can_take(p)]

    def show_element(self, element: Element | None) -> None:
        self.element = element
        self.subject.setText(element.name if element is not None else "Aucune photo.")
        self.refresh()

    def refresh(self) -> None:
        checked = len(self.checked_paths())
        self.checked_button.setText(f"Les {plural(checked, 'photo')} {'cochées' if checked > 1 else 'cochée'}"
                                    if checked else "Les photos cochées (aucune)")
        self.checked_button.setEnabled(checked > 0)
        if checked == 0 and self.target_group.checkedId() == self.CHECKED:
            self.this_button.setChecked(True)
        on_checked = self.target_group.checkedId() == self.CHECKED

        element = self.element
        info = self.viewer.info(element.path) if element is not None else None
        size = (info.width, info.height) if info is not None and info.width else None
        recipe = self.viewer.controller.library.edits.get(element.path) if element else Recipe()
        resize = recipe.get(Resize.kind)
        current = resize.long_side if resize is not None else 0
        usable = bool(self.targets()) and (size is not None or on_checked)
        for side, button in self.size_buttons.items():
            if side == 0:
                text = "Originale"
                if size is not None:
                    text += f" — {dimensions(*size)}"
                button.setEnabled(usable)
                button.setToolTip("")
            else:
                text = PRESET_NAMES.get(side, f"{number(side)} pixels")
                smaller = size is not None and max(size) <= side
                if size is not None and not on_checked:
                    text += f" — {dimensions(*Resize(side).output_size(size))}"
                else:
                    text += f" — {number(side)} au plus"
                # A photo is never enlarged: for this photo alone, say so.
                button.setEnabled(usable and (on_checked or not smaller))
                button.setToolTip("La photo est déjà plus petite." if smaller and not on_checked else "")
            button.setText(text)
        # The current photo's size, even when acting on the checked ones.
        self.size_group.setExclusive(False)
        for side, button in self.size_buttons.items():
            button.setChecked(side == current and element is not None)
        self.size_group.setExclusive(True)
        self.reset.setEnabled(any(p in self.viewer.controller.library.edits for p in self.targets()))

    # -- verbs ------------------------------------------------------------------

    def _choose_size(self, side: int) -> None:
        targets = self.targets()
        if side == 0:
            self.viewer.controller.edit(targets, lambda r: r.without(Resize.kind),
                                        f"Taille d'origine ({plural(len(targets), 'photo')})")
        else:
            name = PRESET_NAMES.get(side, f"{side} pixels")
            self.viewer.controller.edit(targets, lambda r: r.with_operation(Resize(side)),
                                        f"Taille « {name} » ({plural(len(targets), 'photo')})")
        self.refresh()

    def _reset(self) -> None:
        targets = self.targets()
        self.viewer.controller.edit(targets, lambda r: Recipe(),
                                    f"Revenir à l'original ({plural(len(targets), 'photo')})")
        self.refresh()


def describe_file(info: FileInfo) -> list[tuple[str, Rows]]:
    """What the file says of itself, and nothing else (the sheet's « Propriétés
    du fichier »: the place, the edits, the stars are facts said elsewhere):
    the file, the shot, its GPS position if it has one."""
    sections = [("Fichier", _file_section(info, None, None))]
    if info.format:
        sections.append(("Prise de vue", _shot_section(info, None, None)))
        if info.latitude is not None and info.longitude is not None:
            sections.append(("Position GPS", _place_section(info, None, None)))
    return sections
