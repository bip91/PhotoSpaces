"""What a file says of itself, in words (the sheet's « Propriétés du
fichier »): the file, the shot, its GPS position. Facts said elsewhere (the
place, the edits, the stars) are not here."""

from __future__ import annotations

from datetime import datetime

from photospaces.core import Element, Recipe
from photospaces.core.metadata import FileInfo

from .text import number, short_date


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
