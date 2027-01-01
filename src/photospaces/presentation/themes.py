"""The themes (docs/05, « Les thèmes »): what the application looks made of. A ``Theme`` says its
colours, its letters, its matter, and how it holds a photo; never where a button is nor what a
click does: the manual is true in each of them (the box only adds the back of its photos). Any presentation draws them.

Each but ``Simple`` is an object one has handled, not a set of colours: each thing of the page is
what it would be there (how a photo is held, checked, what is only supposed, what holds the
sheet). ``OldBook``: bound in leather, sealed with wax. ``Souvenirs``: a box of old photos, notes
on their backs. ``Travel``: a sketchbook from the south, photos taped in. ``Contacts``: strips of
film on a light table, a red grease pencil. ``Studio``: a painted backdrop, a spotlight, tape
on the floor. A new one derives from ``Theme`` and says only what
changes.

Whatever the theme, what is behind a photo seen large or retouched (``stage``) has hardly any
tint: the eye judges the photo's own colours against it.

No Qt.
"""

from __future__ import annotations

from pathlib import Path

DATA = Path(__file__).parent / "data" / "themes"  # Their matters, made by tools/theme_matters.py.

INTER = "Inter"
PAGELLA = "TeX Gyre Pagella"  # A book's letters (after Palatino).
CAVEAT = "Caveat"  # A pen, quickly.
PATRICK = "Patrick Hand"  # A felt pen, carefully.
COURIER = "Courier Prime"  # A typewriter.


class Theme:
    key = ""
    label = ""
    told = ""  # In a line, for « Réglages ».

    # By role. « #AARRGGBB »: the first two, how much it covers.
    colours: dict[str, str] = {
        "background": "#F8F7F4",  # Under the photos.
        "panel": "#FFFFFF",
        "frame": "#EFEDE8",  # Around the photos and the sheet: the band, the column, the bar, in one piece.
        "border": "#E2E0DA", "border_strong": "#C9C6BE",
        "text": "#1C1C1A", "muted": "#5A5A55",
        "accent": "#2457C5", "accent_dark": "#1A3F8F", "accent_light": "#DCE6FA",
        "warning_text": "#8A4B12", "trash": "#B9542A", "trash_dark": "#8E3A17",
        "star": "#F5C451",
        "tile": "#E2E0DA",
        "print": "#FFFFFF", "print_edge": "#D5D1C7",  # The margin of a photo shown as a print, its edge.
        "hover": "#E4E1DA",  # Under the mouse.
        "track": "#DEDBD3",  # What a slider runs on, a progress fills, a choice stands out of.
        "handle_over": "#98958C",  # A scroll bar under the mouse, the edge of an empty box.
        "raised_dark": "#33332F",  # A word of help.
        "shadow": "#2E1C1C1A",  # Under what is over the page.
        "veil": "#4D1C1C1A",  # Over the page, while a window asks.
        "light": "#00FFFFFF",  # Falling from the top, on the matter (not under photos with round corners).
        "stage": "#ECEAE5",  # Behind the photos seen large.
        "choice": "#1A3F8F",  # The word of the one chosen;
        "choice_other": "#1C1C1A",  # of the others.
        "slip": "#FFFFFF",  # The paper of what is only supposed.
        "rule": "#1C1C1A",  # The lines under a title.
        "binding": "#00000000", "gilt": "#00000000",  # The spine on the left, the line along it.
        # The dark cards (the book, the slideshow): the same in every theme.
        "dark_bg": "#161615", "dark_text": "#F1EFEA", "dark_muted": "#BDBAB2",
        "dark_button": "#2A2A27", "dark_border": "#6A6862",
    }

    # A search's tags, by type of data (core/attributes): background, text.
    families: dict[str, tuple[str, str]] = {
        "text": ("#ECEAE4", "#3A3935"),
        "date": ("#FBEBDD", "#8A4B12"),
        "path": ("#E7F2E4", "#2F5130"),
        "filetype": ("#EFE7F7", "#5B3A80"),
        "collection": ("#E2EEF4", "#1F4E66"),
        "stars": ("#FBF3D6", "#76560A"),
        "exclude": ("#FBE4DC", "#8E3A17"),  # « Sauf … », brick red like the trash.
    }

    # The letters: what tells (a day, a place, a title), what acts (a button, a menu).
    tells = INTER
    acts = INTER
    tells_more = 0  # The letters that tell, in pixels above the others: a hand writes small.
    title_more = 2  # A title, in pixels above the text.
    title_bold = True
    title_italic = False
    old_figures = False  # 1, 2, 3 that go up and down, as in books.

    # The shapes.
    corners = 1.0  # How round: 1 as drawn, 0 square.
    photo_corners = True  # A photo's own.
    margin = 0  # A photo shown as a print: its margin, in pixels;
    margin_ends = 0  # more, above and below.
    rules = 0  # Lines under a day's title.

    # Its pieces, where a colour is not enough: what the same thing is in this object (the
    # presentation draws them, quick/pieces).
    choice = "RaisedChoice"  # The one chosen among a few, side by side.
    track = "PlainTrack"  # What those few are on: one object.
    hint = "Boxed"  # « Peut-être : … ».
    hinge = ""  # What holds the sheet to the page: it unfolds.
    unfolds = False  # It opens as a flap, a page turned.
    mark = ""  # A checked photo, instead of a round mark: « seal », « stamp », « clip », « tick » (an icon).
    around = ""  # And what is drawn around it, instead of a frame.
    turned = False  # Its corner is folded when something is written on its back: one turns it.
    under = ""  # What a photo lies on, what holds it.
    over = ""
    labelled = False  # A button: a label, a thin line inside its edge.

    # The matter: pictures of ``DATA``, laid side by side over the colour; "" none.
    frame_matter = ""
    page_matter = ""
    binding_matter = ""
    page_corners = ""  # A piece at its corners.
    wash = ""  # A stroke of colour under a day's title.
    fold = False  # The page darkens towards the binding.

    def family(self, name: str) -> tuple[str, str]:
        """How a tag is drawn: « view », the one chosen on the left, is the theme's own colour."""
        if name == "view":
            return self.colours["accent_light"], self.colours["accent_dark"]
        return self.families.get(name, self.families["text"])

    @property
    def title_room(self) -> int:
        """What a day's title takes more than the plainest one."""
        return self.title_more - Theme.title_more + 4 * self.rules

    def matter(self, name: str) -> Path | None:
        return DATA / name if name else None


class Simple(Theme):
    key, label = "simple", "Simple"
    told = "Une table claire, le matin : les photos, et rien d'autre."
    colours = Theme.colours | {
        "background": "#FDFCFA", "frame": "#F1EFEA", "light": "#B8DCEAF6",
        "border": "#E8E6E0", "tile": "#E9E7E1", "stage": "#F0EFEC",
    }
    title_more = 4


class OldBook(Theme):
    key, label = "old-book", "Livre ancien"
    told = "Le cuir, le papier d'autrefois, l'encre brune : un livre de famille."
    colours = Theme.colours | {
        "background": "#FAF2DF", "panel": "#FFFAEC", "frame": "#E6D6B6",
        "border": "#DBC9A4", "border_strong": "#B89F72",
        "text": "#2C1F14", "muted": "#5E4932",
        "accent": "#7B2D26", "accent_dark": "#5C1F1A", "accent_light": "#EBCFB4",
        "warning_text": "#7A4210", "trash": "#8A4A1C", "trash_dark": "#6B3410", "star": "#D9A534",
        "tile": "#E0CFA9", "print": "#FFFCF2", "print_edge": "#BFA77C",
        "hover": "#DCC9A2", "track": "#D2BD93", "handle_over": "#94794C", "raised_dark": "#3B2A1C",
        "shadow": "#4D3B2410", "veil": "#593B2410", "stage": "#EAE6DD", "rule": "#2C1F14", "slip": "#F3E4C0", "choice": "#F6E3B4",
        "choice_other": "#2C1F14",
        "binding": "#742C25", "gilt": "#D9B45A",
    }
    tells = acts = PAGELLA
    title_more = 6
    title_bold = False
    title_italic = True
    old_figures = True
    corners = 0.25
    photo_corners = False
    margin = 5
    choice = "TitleLabel"
    track = "CutOut"
    hint = "Slip"
    hinge = "SewnHinge"
    unfolds = True
    mark = "seal"
    labelled = True
    rules = 2
    frame_matter = "old-paper.png"
    page_matter = "old-paper.png"
    binding_matter = "leather.png"
    fold = True


class Souvenirs(Theme):
    key, label = "souvenirs", "Boîte à souvenirs"
    told = "Une boîte de vieilles photos : on les retourne, c'est écrit au dos."
    colours = Theme.colours | {
        "background": "#F7F3EA", "panel": "#FBF7EC", "frame": "#CDD8CF",
        "border": "#DDD6C5", "border_strong": "#A9AD9C",
        "text": "#1D231B", "muted": "#465149",
        "accent": "#1F5A55", "accent_dark": "#15433F", "accent_light": "#CFE0D6",
        "trash": "#9A4620", "trash_dark": "#73310F", "star": "#DDA63A",
        "tile": "#E2DCCD", "print": "#FFFDF6", "print_edge": "#D9D2C0",
        "hover": "#B3C3B8", "track": "#AFBFB4", "handle_over": "#7F9186", "raised_dark": "#2B332D",
        "shadow": "#38202A22", "stage": "#ECEAE4", "rule": "#1F5A55", "choice": "#23291F", "slip": "#FFFEF9",
    }
    tells = CAVEAT
    tells_more = 5
    title_more = 14
    corners = 0.5
    photo_corners = False
    margin = 7
    choice = "Divider"
    track = "Cards"
    hint = "Folded"
    unfolds = True
    mark = "clip"
    under = "Deckled"
    turned = True
    frame_matter = "card.png"
    page_matter = "tissue.png"


class Travel(Theme):
    key, label = "travel", "Carnet de voyage"
    told = "Un carnet du Sud, au soleil : des photos collées, des mots au feutre."
    colours = Theme.colours | {
        "background": "#FFF8EA", "panel": "#FFFBF1", "frame": "#F2CA8D",
        "border": "#EBD9B6", "border_strong": "#CFA768",
        "text": "#33200F", "muted": "#64452A",
        "accent": "#97360F", "accent_dark": "#74270A", "accent_light": "#F6C578",
        "warning_text": "#7D3F0A", "trash": "#8F3A18", "trash_dark": "#6E290D", "star": "#F0A821",
        "tile": "#EEDDBC", "print": "#FFFFFF", "print_edge": "#E6D5B3",
        "hover": "#EABF7B", "track": "#E6BC78", "handle_over": "#A97A3C", "raised_dark": "#3E2815",
        "shadow": "#3D5A3210", "veil": "#4D5A3210", "light": "#A6FFF0B8", "stage": "#F0EDE6",
        "rule": "#CC7A22", "choice": "#33200F", "choice_other": "#33200F", "slip": "#FFFFFF",
    }
    tells = PATRICK
    tells_more = 2
    title_more = 9
    title_bold = False
    corners = 0.8
    photo_corners = False
    margin = 7
    choice = "TapeStrip"
    track = "Penned"
    hint = "Pencilled"
    hinge = "Spiral"
    unfolds = True
    mark = "stamp"
    over = "Taped"
    frame_matter = "kraft.png"
    page_matter = "dots.png"
    page_corners = "Bound"
    wash = "wash.png"


class Contacts(Theme):
    key, label = "contacts", "Planche-contact"
    told = "Des bandes de film sur la table lumineuse, et un crayon gras rouge."
    colours = Theme.colours | {
        "background": "#F6F9F9", "panel": "#FBFCFB", "frame": "#CBD1D3",
        "border": "#D5DADB", "border_strong": "#9CA5A8",
        "text": "#15191B", "muted": "#434B4F",
        "accent": "#A91D17", "accent_dark": "#8A1712", "accent_light": "#F3D5D0",
        "trash": "#8C4415", "trash_dark": "#6B320D", "star": "#F2B632",
        "tile": "#2A2B2C", "print": "#1B1A19", "print_edge": "#1B1A19",
        "hover": "#BBC3C6", "track": "#B6BEC1", "handle_over": "#788387", "raised_dark": "#202426",
        "shadow": "#40151A1C", "light": "#BFFFFFFF", "stage": "#E9ECEC", "rule": "#15191B",
        "choice": "#FFFFFF", "choice_other": "#F2F4F4", "slip": "#FFFFFF",
    }
    tells = COURIER
    title_more = 4
    corners = 0.3
    photo_corners = False
    margin_ends = 15
    choice = "Embossed"
    track = "PlasticTape"
    hint = "Sticker"
    mark = "tick"
    around = "Greased"
    under = "Film"
    frame_matter = "metal.png"


class Studio(Theme):
    key, label = "studio", "Studio"
    told = "Une toile peinte, un projecteur, du ruban orange au sol : le plateau est prêt."
    colours = Theme.colours | {
        "background": "#FCFAF6", "panel": "#FFFFFF", "frame": "#B9CBDD",
        "border": "#DCE0E4", "border_strong": "#91A2B3",
        "text": "#131A22", "muted": "#3B4754",
        "accent": "#0D4A80", "accent_dark": "#093761", "accent_light": "#FFDC9C",
        "warning_text": "#7A4210", "trash": "#9A3F17", "trash_dark": "#77290A", "star": "#F5A623",
        "tile": "#DFE3E7", "hover": "#A5BACE", "track": "#A0B5C9", "handle_over": "#647A90",
        "raised_dark": "#1B232C", "shadow": "#40142030", "veil": "#59101A26",
        "light": "#CCFFE6B8", "stage": "#ECEBE8", "rule": "#F0801F",
        "choice": "#FFFFFF", "choice_other": "#131A22", "gilt": "#F0801F",
    }
    title_more = 5
    corners = 0.5
    photo_corners = False
    choice = "Gaffer"
    hint = "CameraTape"
    around = "FloorTape"
    frame_matter = "canvas.png"


THEMES: tuple[Theme, ...] = (OldBook(), Souvenirs(), Travel(), Contacts(), Studio(), Simple())  # In their order; the first one at first.


def theme_of(key: str) -> Theme:
    """The one kept; the first when it is not known (an older, a newer version)."""
    return next((t for t in THEMES if t.key == key), THEMES[0])


__all__ = ["DATA", "THEMES", "Contacts", "OldBook", "Simple", "Souvenirs", "Studio", "Theme", "Travel", "theme_of"]
