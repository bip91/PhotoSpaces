"""The theme shown (presentation/themes), for the QML page: ``colours`` by role, ``look`` its
letters, shapes and matter. Changed at once: each is a map whose values the page follows."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QSettings, QUrl, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlPropertyMap

from photospaces.presentation.themes import DATA, THEMES, Theme, theme_of
from photospaces.quick.style import palette

SETTING = "display/theme"


class ThemeShown(QObject):
    changed = Signal()

    def __init__(self, settings: QSettings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._colours, self._look = QQmlPropertyMap.create(self), QQmlPropertyMap.create(self)
        self.now: Theme = theme_of(str(settings.value(SETTING, "")))
        self._show()

    @property
    def choices(self) -> list[tuple[str, str]]:
        return [(t.key, t.label) for t in THEMES]

    def choose(self, key: str) -> None:
        self.now = theme_of(key)
        self.settings.setValue(SETTING, self.now.key)
        self._show()
        self.changed.emit()

    def _show(self) -> None:
        theme = self.now
        for name, colour in theme.colours.items():
            self._colours.insert(name, colour)

        def matter(name: str) -> str:
            path = theme.matter(name)
            return QUrl.fromLocalFile(str(path)).toString() if path else ""
        for name, value in {
            "tells": theme.tells, "acts": theme.acts, "titleMore": theme.title_more, "titleBold": theme.title_bold,
            "titleItalic": theme.title_italic, "oldFigures": theme.old_figures, "round": float(theme.corners),
            "photoRound": theme.photo_corners, "margin": theme.margin,
            "marginEnds": theme.margin_ends or theme.margin, "tellsMore": theme.tells_more, "rules": theme.rules,
            "pieces": QUrl.fromLocalFile(str(DATA)).toString() + "/",
            "frameMatter": matter(theme.frame_matter), "pageMatter": matter(theme.page_matter),
            "bindingMatter": matter(theme.binding_matter), "bound": bool(theme.binding_matter), "fold": theme.fold,
            "choice": theme.choice, "track": theme.track, "hint": theme.hint, "hinge": theme.hinge,
            "unfolds": theme.unfolds, "mark": theme.mark,
            "around": theme.around, "turned": theme.turned, "pageCorners": theme.page_corners,
            "wash": theme.wash, "under": theme.under, "over": theme.over, "labelled": theme.labelled,
        }.items():
            self._look.insert(name, value)
        app = QGuiApplication.instance()
        if app is not None:
            app.setPalette(palette(theme))

    @Property(QObject, constant=True)
    def colours(self) -> QObject:
        return self._colours

    @Property(QObject, constant=True)
    def look(self) -> QObject:
        return self._look
