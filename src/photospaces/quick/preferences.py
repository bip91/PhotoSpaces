"""« Réglages »: the settings shown in the shape of the main page (docs/maquette/Reglages.html):
their categories in the column, a search above, cards in the middle, « Que faire ? » below."""

from __future__ import annotations

from collections.abc import Callable
from itertools import groupby
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QUndoCommand

from photospaces.presentation.preferences import Form, Options, Preferences
from photospaces.quick.column import column_line
from photospaces.quick.settingslist import ALL


class _Set(QUndoCommand):
    """A setting changed: undone like anything else."""

    def __init__(self, view: PreferencesView, title: str, do: Callable[[], None], back: Callable[[], None]) -> None:
        super().__init__(f"Réglage : {title}")
        self.view, self.do, self.back = view, do, back

    def redo(self) -> None:
        self.do()
        self.view.refresh()

    def undo(self) -> None:
        self.back()
        self.view.refresh()


class PreferencesView(QObject):
    changed = Signal()
    shownChanged = Signal()
    formChanged = Signal()  # Something to fill in (FormDialog.qml).
    chooseFolder = Signal()  # The system's dialog; back by ``toFolder``.

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self.preferences = Preferences([kind(page) for kind in ALL])
        self._category = self.preferences.categories[0]
        self._text = ""
        self._shown = False
        self._form: Form | None = None
        self._cards: list[dict] = []
        self._controls: list[tuple[str, object]] = []  # What each id does: (the row's title, the control).
        self._folder: Callable[[Path], None] = lambda folder: None
        self._among = False
        page.questions.answered.connect(self.refresh)
        for moved in (page.stateChanged, page.undoChanged, page.display.fontSizeChanged):
            moved.connect(self.refresh)

    # -- open, closed ---------------------------------------------------------------------

    shown = Property(bool, lambda self: self._shown, notify=shownChanged)

    @Slot()
    @Slot(str)
    def open(self, key: str = "") -> None:
        """At the preference ``key``, or as it was left."""
        found = self.preferences.get(key)
        if found is not None:
            self._category = found.category
        self._text = ""
        self._show(True)

    @Slot()
    def close(self) -> None:
        self._show(False)

    def _show(self, shown: bool) -> None:
        self._shown = shown
        self.shownChanged.emit()
        self.page.suggestions.hide()
        self.page.actions.refresh()
        self.refresh()

    # -- the column, as the page's own (ViewLine.qml) ---------------------------------------

    @Property("QVariantList", notify=changed)
    def lines(self):
        lines = []
        for section, categories in groupby(self.preferences.categories, key=lambda c: c.section):
            lines.append(column_line("section", section))
            lines += [column_line("entry", c.label, key=c.key) for c in categories]
        return lines

    currentKey = Property(str, lambda self: "" if self._text else self._category.key, notify=changed)

    @Slot(str)
    def choose(self, key: str) -> None:
        self._category = next(c for c in self.preferences.categories if c.key == key)
        self._text = ""
        self.refresh()

    # -- the search ---------------------------------------------------------------------------

    text = Property(str, lambda self: self._text, notify=changed)

    @Slot(str)
    def search(self, text: str) -> None:
        self._text = text if text.strip() else ""
        self.refresh()

    # -- the cards ----------------------------------------------------------------------------

    @Property(str, notify=changed)
    def title(self) -> str:
        if not self._text:
            return self._category.label
        return "Réglages trouvés" if self._cards else "Aucun réglage ne correspond"

    cards = Property("QVariantList", lambda self: self._cards, notify=changed)

    @Slot()
    def refresh(self) -> None:
        if not self._shown:
            return
        found = self.preferences.search(self._text) if self._text else self.preferences.of(self._category)
        self._controls = []
        self._cards = [{"title": f"{p.category.label} · {p.label}" if self._text else p.label,
                        "rows": [self._row(r) for r in p.rows()]} for p in found]
        self._cards = [c for c in self._cards if c["rows"]]
        self.changed.emit()

    def _row(self, row) -> dict:
        controls = []
        for control in row.controls:
            shown = {"id": len(self._controls)}
            self._controls.append((row.title, control))
            if isinstance(control, Options):
                shown |= {"kind": "options", "current": control.current,
                          "choices": [{"key": key, "label": label} for key, label in control.choices]}
            else:
                shown |= {"kind": "button", "label": control.label, "danger": control.danger, "enabled": control.enabled}
            controls.append(shown)
        return {"title": row.title, "value": row.value, "detail": row.detail, "controls": controls}

    @Slot(int)
    def press(self, i: int) -> None:
        self._controls[i][1].do()
        self.refresh()

    @Slot(int, str)
    def pick(self, i: int, key: str) -> None:
        title, control = self._controls[i]
        if key == control.current:
            return
        if control.undoes:
            control.pick(key)
            self.refresh()
        else:
            self.undoable(title, lambda: control.pick(key), lambda: control.pick(control.current))

    def undoable(self, title: str, do: Callable[[], None], back: Callable[[], None]) -> None:
        """Done now, and one step to undo."""
        self.page.controller.undo_stack.push(_Set(self, title, do, back))

    # -- a few things to fill in ------------------------------------------------------------------

    def fill(self, form: Form) -> None:
        self._form = form
        self.formChanged.emit()

    @Property("QVariantMap", notify=formChanged)
    def form(self):
        form = self._form
        return {} if form is None else {"title": form.title, "yes": form.yes, "fields": [
            {"key": f.key, "label": f.label, "value": f.value, "hint": f.hint,
             "choices": [{"key": key, "label": label} for key, label in f.choices]} for f in form.fields]}

    @Slot("QVariantMap", result=str)
    def submit(self, values: dict) -> str:
        """What is wrong, said in the form; « »: kept."""
        wrong = self._form.done(values)
        self.refresh()
        return wrong

    # -- a folder to choose ---------------------------------------------------------------------

    def choose_folder(self, then: Callable[[Path], None], among_photos: bool = False) -> None:
        """``among_photos``: one of hers will do (to read, or for the photos she brings in)."""
        self._folder, self._among = then, among_photos
        self.chooseFolder.emit()

    @Slot(QUrl)
    def toFolder(self, url: QUrl) -> None:
        folder = Path(url.toLocalFile()) if self._among and url.isLocalFile() else \
            self.page.sending.accepted(url, "Réglages")
        if folder is not None:
            self._folder(folder)
            self.refresh()


__all__ = ["PreferencesView"]
