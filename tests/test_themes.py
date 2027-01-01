"""The themes: each whole, readable, and changed at once; none touches what the page does."""

import re
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

from photospaces.presentation.themes import THEMES, OldBook, Theme, theme_of
from photospaces.quick import icons, theme as quick_theme
from photospaces.quick.theme import SETTING, ThemeShown


PIECES = Path(quick_theme.__file__).parent / "pieces"


def light(colour: str) -> float:
    def linear(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (linear(int(colour[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.key)
def test_a_theme_is_whole(theme):
    assert theme.key and theme.label and theme.told
    assert set(theme.colours) == set(Theme.colours)  # No role forgotten nor misspelt.
    assert all(re.fullmatch("#([0-9A-F]{2})?[0-9A-F]{6}", c) for c in theme.colours.values())
    for piece in (theme.choice, theme.track, theme.hint, theme.hinge, theme.under, theme.over, theme.around,
                  theme.page_corners):
        assert not piece or (PIECES / f"{piece}.qml").is_file()
    assert not theme.mark or hasattr(icons, theme.mark)
    assert not theme.wash or theme.matter(theme.wash).is_file()
    for matter in (theme.frame_matter, theme.page_matter, theme.binding_matter):
        assert not matter or theme.matter(matter).is_file()


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.key)
def test_a_theme_is_read_by_old_eyes(theme):
    c = theme.colours
    for ground in ("background", "panel", "frame"):
        assert contrast(c["text"], c[ground]) >= 10
        for ink in ("muted", "accent", "trash_dark"):
            assert contrast(c[ink], c[ground]) >= 4.5, (ink, ground)
    assert contrast(c["accent_dark"], c["accent_light"]) >= 4.5
    assert contrast(c["text"], c["slip"]) >= 10
    assert contrast("#FFFFFF", c["accent"]) >= 4.5  # The word of a full button.


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.key)
def test_no_tint_behind_a_photo_one_judges(theme):
    stage = theme.colours["stage"]
    parts = [int(stage[i:i + 2], 16) for i in (1, 3, 5)]
    assert max(parts) - min(parts) <= 14


def test_the_old_book_at_first_and_for_an_unknown_one():
    assert isinstance(theme_of(""), OldBook) and isinstance(theme_of("later"), OldBook)
    assert len({t.key for t in THEMES}) == len(THEMES)


def test_changed_at_once_and_kept(tmp_path):
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    shown, told = ThemeShown(settings), []
    shown.changed.connect(lambda: told.append(shown.now.key))
    shown.choose("travel")
    assert told == ["travel"]
    assert shown.colours.value("frame") == theme_of("travel").colours["frame"]
    assert shown.look.value("hinge") == "Spiral"
    assert ThemeShown(settings).now.key == settings.value(SETTING) == "travel"
