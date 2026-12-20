"""Colours, font and style sheet, taken from the mockup (docs/maquette).

The look does not depend on the system theme: Fusion style, a full palette
and a style sheet for every kind of widget shown. Otherwise a dark GNOME or
Cinnamon theme would leave white text on our light backgrounds.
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

STYLE_SHEET = f"""
QMainWindow, QWidget#central {{ background: {BACKGROUND}; color: {TEXT}; }}
QWidget#topBar, QWidget#actionBar {{ background: {PANEL}; }}
QWidget#topBar {{ border-bottom: 1px solid {BORDER}; }}
QWidget#actionBar {{ border-top: 1px solid {BORDER}; }}
QWidget#sidebar {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
QLabel#appTitle {{ font-weight: 700; }}
QLabel#muted, QLabel#status {{ color: {MUTED}; }}
QLabel#warning {{ color: {WARNING_TEXT}; }}
QLabel#bigCount {{ font-weight: 700; }}

QPushButton {{
    min-height: 34px; padding: 0 14px; border-radius: 8px;
    border: 1px solid {BORDER_STRONG}; background: {PANEL}; color: {TEXT};
}}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:pressed {{ background: {ACCENT_LIGHT}; }}
QPushButton:disabled {{ color: #A5A39C; border-color: {BORDER}; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: 0; font-weight: 600; }}
QPushButton#primary:disabled {{ background: #9DB8F2; }}
QPushButton#trash {{ border-color: {TRASH}; color: {TRASH_DARK}; font-weight: 600; }}
QPushButton#trash:disabled {{ border-color: {BORDER}; color: #C9A898; }}
QPushButton#small {{ min-height: 30px; padding: 0 10px; }}
QToolButton#tool, QToolButton#toolTrash {{
    min-width: 76px; padding: 4px 6px; border: 1px solid transparent; border-radius: 8px;
    background: transparent; color: {TEXT};
}}
QToolButton#tool:hover, QToolButton#toolTrash:hover {{ border-color: {ACCENT}; background: {PANEL}; }}
QToolButton#tool:disabled {{ color: {MUTED}; }}
QToolButton#toolTrash {{ color: {TRASH_DARK}; font-weight: 600; }}
QToolButton#toolTrash:disabled {{ color: #C9A898; }}
QToolButton#tool::menu-indicator {{ image: none; width: 0; }}
QToolButton#repeat {{
    min-height: 34px; padding: 0 10px; border-radius: 8px;
    border: 1px solid {BORDER_STRONG}; background: {PANEL}; color: {TEXT};
}}
QToolButton#repeat:hover {{ border-color: {ACCENT}; }}
QToolButton#repeat:disabled {{ color: {MUTED}; }}
QToolButton#repeat::menu-button {{ width: 22px; border-left: 1px solid {BORDER}; }}
QPushButton#link {{ border: 0; background: transparent; color: {ACCENT}; padding: 0;
                    min-height: 0; text-decoration: underline; }}

QFrame#searchBox {{ border: 2px solid {ACCENT}; border-radius: 10px; background: {PANEL}; }}
QLineEdit#searchInput {{ border: 0; background: transparent; min-height: 30px; }}

QTreeWidget#views, QTreeWidget#viewsEnd {{ border: 0; background: transparent; outline: 0; }}
QTreeWidget#viewsEnd {{ border-top: 1px solid {BORDER}; padding-top: 4px; }}
QTreeWidget#views::item, QTreeWidget#viewsEnd::item {{ padding: 0 4px; border: 0; }}
QTreeWidget#views::item:selected, QTreeWidget#viewsEnd::item:selected {{
    background: {ACCENT_LIGHT}; color: {ACCENT_DARK}; }}
QTreeWidget#views::item:hover:!selected, QTreeWidget#viewsEnd::item:hover:!selected {{
    background: #F0EEE9; }}
QPushButton#quiet {{ min-width: 40px; padding: 0 8px; border-color: {BORDER}; color: {MUTED}; }}

QWidget#progressStrip {{ background: {ACCENT_LIGHT}; border-bottom: 1px solid {BORDER}; }}
QWidget#progressStrip QProgressBar {{ border: 0; border-radius: 4px; background: {PANEL}; }}
QWidget#progressStrip QProgressBar::chunk {{ border-radius: 4px; background: {ACCENT}; }}

QListView#grid {{ border: 0; background: {BACKGROUND}; outline: 0; }}

QTreeWidget#views, QTreeWidget#viewsEnd {{ show-decoration-selected: 1; }}
QTreeWidget#views::item:focus, QTreeWidget#viewsEnd::item:focus {{ outline: 0; }}
QTreeWidget#views::item:selected:!active, QTreeWidget#viewsEnd::item:selected:!active {{
    background: {ACCENT_LIGHT}; color: {ACCENT_DARK}; }}

QScrollBar:vertical {{ background: transparent; width: 14px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 14px; margin: 2px; }}
QScrollBar::handle {{ background: {BORDER_STRONG}; border-radius: 5px; }}
QScrollBar::handle:vertical {{ min-height: 40px; }}
QScrollBar::handle:horizontal {{ min-width: 40px; }}
QScrollBar::handle:hover {{ background: {MUTED}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QMenu {{ background: {PANEL}; color: {TEXT}; border: 1px solid {BORDER_STRONG};
         border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 8px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {ACCENT_LIGHT}; color: {ACCENT_DARK}; }}
QMenu::item:disabled {{ color: #A5A39C; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 6px 8px; }}

QListWidget#suggestions {{ background: {PANEL}; border: 1px solid {BORDER_STRONG};
                           border-radius: 10px; padding: 4px; outline: 0; }}

QToolTip {{ background: {TEXT}; color: {PANEL}; border: 0; border-radius: 6px; padding: 6px 10px; }}

QMessageBox, QDialog {{ background: {PANEL}; color: {TEXT}; }}
QMessageBox QLabel {{ color: {TEXT}; }}
QMessageBox QPushButton {{ min-width: 120px; }}

QLineEdit {{ background: {PANEL}; color: {TEXT}; border: 1px solid {BORDER_STRONG};
             border-radius: 8px; padding: 4px 8px; selection-background-color: {ACCENT}; }}
QLineEdit:focus {{ border-color: {ACCENT}; }}
QPushButton#menuButton {{ min-height: 30px; padding: 0 28px 0 10px; }}
QPushButton#menuButton::menu-indicator {{ subcontrol-origin: padding;
                                           subcontrol-position: right center; right: 10px; }}

QDialog#bigView {{ background: {DARK_BG}; color: {DARK_TEXT}; }}
QDialog#bigView QLabel {{ color: {DARK_TEXT}; }}
QDialog#bigView QLabel#muted {{ color: {DARK_MUTED}; }}
QDialog#bigView QPushButton {{ background: transparent; color: {DARK_TEXT};
                               border: 1px solid {DARK_BORDER}; border-radius: 10px; }}
QDialog#bigView QPushButton:checked {{ background: {DARK_TEXT}; color: {DARK_BG}; font-weight: 700; }}
QDialog#bigView QPushButton#arrow {{ background: {DARK_BUTTON}; border: 0; min-width: 48px;
                                     min-height: 96px; font-size: 34px; }}
QDialog#bigView QPushButton#check {{ background: #3A3935; border: 0; font-weight: 700; min-height: 48px; }}
QDialog#bigView QPushButton#check:checked {{ background: {ACCENT}; color: white; }}
QDialog#bigView QPushButton#star {{ color: {STAR}; min-height: 48px; min-width: 56px; font-size: 24px; }}
QDialog#bigView QPushButton#slotTrash {{ min-height: 48px; font-weight: 600; }}
QDialog#bigView QFrame#viewerPanel {{ background: {DARK_BUTTON}; border-radius: 12px; }}
QDialog#bigView QFrame#viewerPanel QPushButton {{ min-height: 40px; padding: 0 12px; text-align: left; }}
QDialog#bigView QLabel#panelTitle {{ font-size: 19px; font-weight: 700; }}
QDialog#bigView QLabel#sectionTitle {{ font-weight: 700; color: {DARK_TEXT}; }}
QDialog#bigView QScrollArea, QDialog#bigView QWidget#panelContent {{ background: transparent; }}
QDialog#bigView QPushButton:disabled {{ color: #77756F; border-color: #3E3D39; }}
QDialog#bigView QWidget[compact="true"] QPushButton,
QDialog#bigView QWidget[compact="true"] QPushButton#check,
QDialog#bigView QWidget[compact="true"] QPushButton#slotTrash {{
    min-height: 32px; padding: 0 10px; border-radius: 8px; }}
QDialog#bigView QWidget[compact="true"] QPushButton#star {{
    min-height: 32px; min-width: 40px; font-size: 18px; border-radius: 8px; }}
"""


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


FONTS_DIR = Path(__file__).parent / "fonts"


def load_bundled_fonts() -> None:
    """Inter, the mockup's font, shipped with the application (SIL Open
    Font License, fonts/Inter-OFL.txt): the same letters on every system."""
    from PySide6.QtGui import QFontDatabase

    for path in sorted(FONTS_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))


def pick_font_family() -> str | None:
    from PySide6.QtGui import QFontDatabase

    installed = set(QFontDatabase.families())
    return next((f for f in PREFERRED_FONTS if f in installed), None)


def setup_application(app) -> None:
    """The same look on GNOME, Cinnamon, KDE and Windows, light or dark theme."""
    from PySide6.QtCore import Qt

    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setPalette(palette())
    load_bundled_fonts()
    family = pick_font_family()
    if family:
        font = app.font()
        font.setFamily(family)
        app.setFont(font)
    app.setStyleSheet(STYLE_SHEET)
