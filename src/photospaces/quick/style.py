"""Fonts, controls and palette, the same on every system.

The look does not depend on the system's theme: our own (presentation/themes), our fonts.
Otherwise a dark GNOME or Cinnamon theme would leave white text on our light
backgrounds.
"""

import os
from pathlib import Path

PREFERRED_FONTS = ("Inter", "Noto Sans", "Open Sans", "Cantarell", "Segoe UI", "Ubuntu",
                   "DejaVu Sans")


def palette(theme):
    """Every colour role, so that nothing comes from the system theme."""
    from PySide6.QtGui import QColor, QPalette

    c = theme.colours
    p = QPalette()
    R = QPalette.ColorRole
    for role, colour in (
        (R.Window, c["background"]), (R.WindowText, c["text"]), (R.Base, c["panel"]),
        (R.AlternateBase, c["frame"]), (R.Text, c["text"]), (R.PlaceholderText, c["muted"]),
        (R.Button, c["panel"]), (R.ButtonText, c["text"]), (R.BrightText, "#FFFFFF"),
        (R.Highlight, c["accent"]), (R.HighlightedText, "#FFFFFF"),
        (R.ToolTipBase, c["text"]), (R.ToolTipText, c["panel"]),
        (R.Link, c["accent"]), (R.LinkVisited, c["accent_dark"]),
        (R.Light, "#FFFFFF"), (R.Midlight, c["border"]), (R.Mid, c["border_strong"]),
        (R.Dark, c["muted"]), (R.Shadow, "#00000040"),
    ):
        p.setColor(role, QColor(colour))
    disabled = QPalette.ColorGroup.Disabled
    for role in (R.WindowText, R.Text, R.ButtonText):
        p.setColor(disabled, role, QColor("#A5A39C"))
    return p


# Our own drawing of Qt's controls (controls/PhotoSpacesControls), the same on every system; what
# it does not draw is Qt's « Basic ».
CONTROLS_DIR = Path(__file__).parent / "controls"


def use_our_controls() -> None:
    """Before any page is loaded; the QML engine also needs ``CONTROLS_DIR`` to import from."""
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "PhotoSpacesControls")
    os.environ.setdefault("QT_QUICK_CONTROLS_FALLBACK_STYLE", "Basic")


FONTS_DIR = Path(__file__).parent.parent / "presentation" / "data" / "fonts"


def load_bundled_fonts() -> None:
    """The themes' letters (SIL Open Font License; Pagella: GUST Font License), shipped with the
    application (presentation/data/fonts): the same letters on every system."""
    from PySide6.QtGui import QFontDatabase

    for path in sorted(FONTS_DIR.glob("*.[ot]tf")):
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
