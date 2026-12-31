"""Colours and font, taken from the mockup (docs/maquette).

The look does not depend on the system theme: a full palette and our font.
Otherwise a dark GNOME or Cinnamon theme would leave white text on our light
backgrounds.
"""

from pathlib import Path

BACKGROUND = "#F6F5F2"
PANEL = "#FFFFFF"
SIDEBAR = "#FBFAF8"
BORDER = "#E2E0DA"
BORDER_STRONG = "#C9C6BE"
TEXT = "#1C1C1A"
MUTED = "#5F5F5A"
ACCENT = "#2457C5"
ACCENT_DARK = "#1A3F8F"
ACCENT_LIGHT = "#E6EDFB"
WARNING_TEXT = "#8A4B12"
TRASH = "#B9542A"
TRASH_DARK = "#8E3A17"
STAR = "#F5C451"
TILE = "#E2E0DA"
STAGE = "#ECEAE5"  # Behind the photos seen large (docs/maquette/VueEnGrand.html).
DARK_BG = "#161615"
DARK_TEXT = "#F1EFEA"
DARK_MUTED = "#BDBAB2"
DARK_BUTTON = "#2A2A27"
DARK_BORDER = "#6A6862"

# One colour per search family: background, text.
FAMILY_COLOURS = {
    # By data type (core/attributes.py).
    "text": ("#ECEAE4", "#3A3935"),
    "date": ("#FBEBDD", "#8A4B12"),
    "path": ("#E7F2E4", "#2F5130"),
    "filetype": ("#EFE7F7", "#5B3A80"),
    "collection": ("#E2EEF4", "#1F4E66"),
    "stars": ("#FBF3D6", "#76560A"),
    "view": (ACCENT_LIGHT, ACCENT_DARK),
    "exclude": ("#FBE4DC", "#8E3A17"),  # « Sauf … », brick red like the trash.  # The view chosen in the left column.
}

PREFERRED_FONTS = ("Inter", "Noto Sans", "Open Sans", "Cantarell", "Segoe UI", "Ubuntu",
                   "DejaVu Sans")


def palette():
    """Every colour role, so that nothing comes from the system theme."""
    from PySide6.QtGui import QColor, QPalette

    p = QPalette()
    R = QPalette.ColorRole
    for role, colour in (
        (R.Window, BACKGROUND), (R.WindowText, TEXT), (R.Base, PANEL),
        (R.AlternateBase, SIDEBAR), (R.Text, TEXT), (R.PlaceholderText, MUTED),
        (R.Button, PANEL), (R.ButtonText, TEXT), (R.BrightText, "#FFFFFF"),
        (R.Highlight, ACCENT), (R.HighlightedText, "#FFFFFF"),
        (R.ToolTipBase, TEXT), (R.ToolTipText, PANEL),
        (R.Link, ACCENT), (R.LinkVisited, ACCENT_DARK),
        (R.Light, "#FFFFFF"), (R.Midlight, BORDER), (R.Mid, BORDER_STRONG),
        (R.Dark, MUTED), (R.Shadow, "#00000040"),
    ):
        p.setColor(role, QColor(colour))
    disabled = QPalette.ColorGroup.Disabled
    for role in (R.WindowText, R.Text, R.ButtonText):
        p.setColor(disabled, role, QColor("#A5A39C"))
    return p


FONTS_DIR = Path(__file__).parent.parent / "presentation" / "data" / "fonts"


def load_bundled_fonts() -> None:
    """Inter, the mockup's font, shipped with the application (SIL Open
    Font License, presentation/data/fonts/Inter-OFL.txt): the same letters on every system."""
    from PySide6.QtGui import QFontDatabase

    for path in sorted(FONTS_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))


def pick_font_family() -> str | None:
    from PySide6.QtGui import QFontDatabase

    installed = set(QFontDatabase.families())
    return next((f for f in PREFERRED_FONTS if f in installed), None)


def speak_french(app) -> None:
    """Qt's own texts too (its windows to choose a folder, to print; its buttons): they
    stay in English unless told."""
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    QLocale.setDefault(QLocale(QLocale.Language.French, QLocale.Country.France))
    place = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    for name in ("qtbase_fr", "qtdeclarative_fr"):
        texts = QTranslator(app)
        if texts.load(name, place):
            app.installTranslator(texts)


def setup_application(app) -> None:
    """The same look on GNOME, Cinnamon, KDE and Windows, light or dark theme."""
    from PySide6.QtCore import Qt

    speak_french(app)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setPalette(palette())
    load_bundled_fonts()
    family = pick_font_family()
    if family:
        font = app.font()
        font.setFamily(family)
        app.setFont(font)


def apply_font_size(size: int) -> None:
    """The application's text size, in pixels (« Taille du texte »)."""
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance()
    if app is None:
        return
    font = app.font()
    font.setPixelSize(size)
    app.setFont(font)
