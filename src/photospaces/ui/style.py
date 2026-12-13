"""Colours and style sheet, taken from the mockup (docs/maquette)."""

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
DARK_BG = "#161615"
DARK_TEXT = "#F1EFEA"
DARK_MUTED = "#BDBAB2"
DARK_BUTTON = "#2A2A27"
DARK_BORDER = "#6A6862"

# One colour per search family: background, text.
FAMILY_COLOURS = {
    "name": ("#ECEAE4", "#3A3935"),
    "date": ("#FBEBDD", "#8A4B12"),
    "folder": ("#E7F2E4", "#2F5130"),
    "kind": ("#EFE7F7", "#5B3A80"),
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
QPushButton#link {{ border: 0; background: transparent; color: {ACCENT}; padding: 0;
                    min-height: 0; text-decoration: underline; }}

QFrame#searchBox {{ border: 2px solid {ACCENT}; border-radius: 10px; background: {PANEL}; }}
QLineEdit#searchInput {{ border: 0; background: transparent; min-height: 30px; }}

QTreeWidget#views {{ border: 0; background: transparent; outline: 0; }}
QTreeWidget#views::item {{ min-height: 34px; padding: 0 6px; border-radius: 8px; }}
QTreeWidget#views::item:selected {{ background: {ACCENT_LIGHT}; color: {ACCENT_DARK}; }}
QTreeWidget#views::item:hover:!selected {{ background: #F0EEE9; }}

QWidget#progressStrip {{ background: {ACCENT_LIGHT}; border-bottom: 1px solid {BORDER}; }}
QWidget#progressStrip QProgressBar {{ border: 0; border-radius: 4px; background: {PANEL}; }}
QWidget#progressStrip QProgressBar::chunk {{ border-radius: 4px; background: {ACCENT}; }}

QListView#grid {{ border: 0; background: {BACKGROUND}; outline: 0; }}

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
QDialog#bigView QPushButton#star:checked {{ background: #4A3F1E; }}
QDialog#bigView QPushButton#slotTrash {{ min-height: 48px; font-weight: 600; }}
QDialog#bigView QWidget[compact="true"] QPushButton,
QDialog#bigView QWidget[compact="true"] QPushButton#check,
QDialog#bigView QWidget[compact="true"] QPushButton#slotTrash {{
    min-height: 32px; padding: 0 10px; border-radius: 8px; }}
QDialog#bigView QWidget[compact="true"] QPushButton#star {{
    min-height: 32px; min-width: 40px; font-size: 18px; border-radius: 8px; }}
"""
