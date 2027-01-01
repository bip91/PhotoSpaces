"""« À propos »: which version this is, whose work it stands on, where it keeps things. No Qt."""

from __future__ import annotations

from pathlib import Path

from photospaces import SITE, __version__
from photospaces.packaged import is_packaged

from .manual import Block, Chapter, Section

ABOUT = "about"
TITLE = "À propos"

# What comes with the application, and its licence.
WORKS = (
    ("Qt, PySide6", "L'interface", "LGPL 3"),
    ("Python", "Le langage", "PSF"),
    ("Pillow", "Lire et écrire les images", "MIT-CMU"),
    ("pillow-heif, libheif", "Les photos d'iPhone (HEIC)", "BSD, LGPL 3, GPL 2"),
    ("LibRaw, rawpy", "Les fichiers RAW", "LGPL 2.1, MIT"),
    ("OpenCV, NumPy", "Les visages, les objets, l'image d'une vidéo", "Apache 2, BSD"),
    ("YuNet, SFace, MobileNet V2 (OpenCV Zoo)", "Reconnaître ; téléchargés à la demande", "MIT, Apache 2"),
    ("WordNet (Princeton), WOLF", "Les catégories d'objets", "WordNet, CeCILL-C"),
    ("holidays, keyring", "Les jours fériés ; le trousseau", "MIT"),
    ("Inter, Caveat, Patrick Hand, Courier Prime, TeX Gyre Pagella", "Les lettres", "OFL 1.1, GUST"),
    ("OpenStreetMap", "La carte et les lieux, en ligne", "ODbL, © les contributeurs"),
)


def about(places: tuple[tuple[str, Path], ...] = ()) -> Chapter:
    """``places``: what is kept on this computer, and where."""
    def section(title: str, *blocks: Block) -> Section:
        return Section(TITLE, title, blocks)

    sections = [
        section("", Block("text", f"**PhotoSpaces, version {__version__}**{'' if is_packaged() else ', en préparation (lancée depuis son code)'}\n\n"
                                  "Une photothèque locale, simple et durable. Vos photos ne sont jamais modifiées, "
                                  "et rien ne part sans que vous le demandiez.")),
        section("Un logiciel libre", Block("text", "Vous pouvez l'utiliser, le copier, l'étudier, le modifier et le "
                                                   "donner, sous la licence GNU GPL, version 3 ou suivante. Il est fourni "
                                                   f"sans garantie.\n\nLe projet, son code, les nouvelles versions : [{SITE}]({SITE})")),
    ]
    if places:
        sections.append(section("Sur cet ordinateur", Block("table", rows=(
            ("Ce qui est gardé", "Où"), *((what, str(where)) for what, where in places)))))
    sections.append(section("Il s'appuie sur", Block("table", rows=(("Travail", "Pour", "Licence"), *WORKS))))
    return Chapter(ABOUT, TITLE, given=tuple(sections))


__all__ = ["ABOUT", "about"]
