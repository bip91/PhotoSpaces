"""« PDF », « Imprimer », « Page Web » in the QML page (docs/05 A15, step
V5): presentation/outputs written from the book shown, or from the checked photos
or the view. Before anything is written, the output layer says what goes
out and what stays; the writing runs in a worker thread, its progress in
the band; at the end, the file is offered to open. Writes only into the
application's « Sorties » folder.
"""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import Property, QObject, QRunnable, QThreadPool, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from photospaces.core.commented import COMMENTABLE
from photospaces.presentation.layouts import PageTemplates
from photospaces.presentation.outputs import OUTPUTS, SHARING, Output, Stopped
from photospaces.quick.text import plural

WHAT = {"pdf": "le PDF", "print": "l'impression", "web": "la page Web"}


class _Signals(QObject):
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)


class _Job(QRunnable):
    """Writes (or prints) an output in a worker thread; the recipes were
    read on the main thread, the engine is never touched here."""

    def __init__(self, work, stop: threading.Event) -> None:
        super().__init__()
        self.work, self.stop = work, stop
        self.signals = _Signals()

    def run(self) -> None:
        def progress(done: int, total: int) -> bool:
            self.signals.progress.emit(done, total)
            return not self.stop.is_set()
        try:
            self.signals.done.emit(str(self.work(progress) or ""))
        except Stopped:
            self.signals.done.emit("")
        except Exception as error:  # A photo unreadable, the disk full: said, not hidden.
            self.signals.failed.emit(str(error))


class OutputsView(QObject):
    changed = Signal()

    def __init__(self, page, folder: Path | None = None) -> None:
        super().__init__(page)
        self.page = page
        self.library = page.library
        self.layouts = PageTemplates(page.library.layouts)
        self._folder = folder
        self._job: _Job | None = None
        self._stop = threading.Event()
        self._state = ""  # « PDF : page 3 sur 12 », while it writes.
        self.last: Path | None = None  # The last output written (tests).
        self._after_scan = None  # An output asked again once the disks plugged in are read.
        page.controller.content_changed.connect(self._scanned)

    @property
    def folder(self) -> Path:
        """The application's « Sorties »: never next to the photos."""
        if self._folder is None:
            from photospaces.core.collections import default_data_dir
            self._folder = default_data_dir() / "Sorties"
        return self._folder

    # -- what to write ---------------------------------------------------------------

    def start(self, key: str, paths: list[Path], title: str, collection_id: str | None = None,
              template: str | None = None, grouping=..., pages: dict | None = None) -> None:
        """``key``: « pdf », « print », « web ». From the book shown: its
        template, its chapters, its captions; otherwise the album's book if
        it was kept, else the last ones chosen."""
        self.page.fetching.then(paths, lambda: self._start(key, paths, title, collection_id, template, grouping, pages))

    def _start(self, key: str, paths: list[Path], title: str, collection_id, template, grouping, pages) -> None:
        again = (lambda: self.start(key, paths, title, collection_id, template, grouping, pages))
        if self._job is not None:
            self.page.questions.tell(OUTPUTS[key].label, "Une sortie est déjà en cours.",
                                     "Attendez qu'elle finisse, ou arrêtez-la.")
            return
        elements = [e for e in (self.library.get(p) for p in paths) if e is not None]
        collection = self.library.collections.get(collection_id) if collection_id else None
        kept = collection.view("book") if collection is not None else None
        if template is None:  # The album's kept book, else the last page chosen.
            source = kept or {"template": self.page.settings.value("book/template", "book-two"),
                              "layout": self.page.settings.value("book/layout")}
            template = self.layouts.template(str(source.get("template") or ""))
            if template is None and isinstance(source.get("layout"), dict):
                from photospaces.presentation.viewers import PageLayout
                template = PageLayout.from_dict(source["layout"]).template("mine", "Ma page")
            template = template or "book-two"
        if grouping is ...:  # Not given (None: no chapters).
            from photospaces.core.attributes import grouping_of
            grouping = grouping_of(kept["grouping"]) if kept and kept.get("grouping") else (
                None if kept else self.page.grid.grouping)
        library = self.library

        def away(element) -> str:  # The medium a photo is on, if it is not here.
            return library.disk_name(element) if library.is_unplugged(element) else ""
        output: Output = OUTPUTS[key](elements, template, grouping=grouping, layer=SHARING, title=title,
                                      away=away)
        if pages is None and kept:  # The pages of their own of the album's kept book.
            pages = self.layouts.of_pages(kept.get("pages") or {})
        output.page_templates = dict(pages or {})
        output.captions = COMMENTABLE.captions(
            self.library, collection.id if collection is not None and collection.is_album else None)
        self._ask(key, output, title, again)

    def _ask(self, key: str, output: Output, title: str, again=None) -> None:
        """The output layer, shown before anything goes out; first, the photos
        whose medium is not here: plug it in for all, or go out without them."""
        if output.absent:
            self._absent(key, output, title, again)
            return
        self._layer(key, output, title)

    def _absent(self, key: str, output: Output, title: str, again) -> None:
        page, cls = self.page, OUTPUTS[key]
        disks = list(dict.fromkeys(disk for _, disk in output.absent))
        named = " et ".join(f"« {d} »" for d in disks)
        verb = "n'est pas branché" if len(disks) == 1 else "ne sont pas branchés"
        choices = [f"J'ai branché {named} : tout sortir"]
        if output.elements:
            choices.append(f"Sortir sans elles : {plural(len(output.elements), 'photo')}")

        def then(choice: int) -> None:
            if choice == 0:
                self._plugged(again)
            else:
                self._layer(key, output, title)
        page.questions.choose(cls.label, f"{plural(len(output.absent), 'photo')} de « {title} » "
                              f"{'est' if len(output.absent) == 1 else 'sont'} sur {named}, qui {verb}.",
                              choices, "Continuer", then)

    def _plugged(self, again) -> None:
        """The person says the medium is there: looked for, read, then asked again."""
        controller = self.page.controller
        controller.look_for_disks()
        if controller.scanning:
            self._after_scan = again  # Its photos become readable once it is read.
        else:
            again()

    def _scanned(self) -> None:
        if self._after_scan is not None and not self.page.controller.scanning:
            again, self._after_scan = self._after_scan, None
            again()

    def _layer(self, key: str, output: Output, title: str) -> None:
        page, cls = self.page, OUTPUTS[key]
        if not output.elements:
            page.questions.tell(cls.label, "Aucune de ces photos ne peut sortir.",
                                "\n".join(f"{e.name} : {why}" for e, why in output.left_out[:8]))
            return
        pages = len(output.pages())
        size = plural(len(output.elements), "photo") + (
            f" sur {plural(pages, 'page')}" if key != "web" else "")
        left = ""
        by_reason: dict[str, list] = {}
        for element, why in output.left_out:
            by_reason.setdefault(why, []).append(element)
        for why, some in by_reason.items():  # Each reason with its files.
            shown = ", ".join(e.name for e in some[:4]) + ("…" if len(some) > 4 else "")
            left += f"\n\nRestent de côté : {plural(len(some), 'fichier')} ({shown}) : {why}."
        where = "" if key == "print" else f"\n\nIl sera écrit dans « {self.folder} »."
        yes = {"pdf": "Écrire le PDF", "print": "Choisir l'imprimante…", "web": "Écrire la page"}[key]
        page.questions.confirm(cls.label, f"« {title} » : {size}.", output.layer.says() + left + where,
                               yes, "Ne rien faire", lambda: self._go(key, output, title))

    def _go(self, key: str, output: Output, title: str) -> None:
        recipes = {e.path: self.library.edits.get(e.path) for e in output.elements}  # Main thread.
        recipe_of = recipes.__getitem__
        if key == "print":
            work = self._printer(output, recipe_of)
            if work is None:
                return  # The person closed the printer's dialog.
        else:
            def work(progress):
                return output.write(self.folder, title, recipe_of, progress)
        self._stop.clear()
        self._job = _Job(work, self._stop)
        self._job.setAutoDelete(False)
        what = WHAT[key]
        self._job.signals.progress.connect(lambda done, total: self._progress(key, done, total))
        self._job.signals.done.connect(lambda path: self._done(key, path))
        self._job.signals.failed.connect(lambda error: self._failed(what, error))
        self._progress(key, 0, len(output.pages()) if key != "web" else len(output.elements))
        QThreadPool.globalInstance().start(self._job)

    def _printer(self, output: Output, recipe_of):
        """The system's printer dialog (main thread); the pages are then
        painted in the worker thread (QPainter on a QPrinter may be)."""
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter

        printer = self.page.printer if getattr(self.page, "printer", None) else QPrinter(
            QPrinter.PrinterMode.HighResolution)
        if not getattr(self.page, "printer", None):
            printer.setDocName(output.title)
            if QPrintDialog(printer).exec() != QPrintDialog.DialogCode.Accepted:
                return None
        return lambda progress: print_pages(printer, output, recipe_of, progress)

    # -- while it writes -----------------------------------------------------------------

    def _progress(self, key: str, done: int, total: int) -> None:
        unit = "photo" if key == "web" else "page"
        self._state = f"{OUTPUTS[key].label} : {unit} {min(done + 1, total)} sur {total}…"
        self.page.progress.set(self._state, done, total)
        self.changed.emit()

    def _finish(self) -> None:
        self._job = None
        self._state = ""
        self.page.progress.set("", 0, 0)
        self.changed.emit()

    def _done(self, key: str, path: str) -> None:
        self._finish()
        if not path:
            if key == "print" and not self._stop.is_set():
                self.page.questions.tell("Imprimer", "Les pages sont parties vers l'imprimante.")
            return
        self.last = Path(path)
        opened = self.last / "index.html" if key == "web" else self.last
        self.page.questions.confirm(
            OUTPUTS[key].label, f"C'est prêt : « {self.last.name} ».",
            f"Dans « {self.last.parent} ».", "Ouvrir", "Fermer",
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(opened))))

    def _failed(self, what: str, error: str) -> None:
        self._finish()
        self.page.questions.tell("Sortie", f"Écrire {what} n'a pas abouti.", error)

    @Property(str, notify=changed)
    def state(self) -> str:
        return self._state

    @Property(bool, notify=changed)
    def busy(self) -> bool:
        return self._job is not None

    @Slot()
    def stop(self) -> None:
        """Stop the writing: nothing is left behind."""
        self._stop.set()

    def wait(self) -> None:
        """Tests and closing: let the writing end."""
        QThreadPool.globalInstance().waitForDone()


def print_pages(printer, output: Output, recipe_of, progress) -> None:
    """Each page drawn, laid on the paper whole, centred."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter

    painter = QPainter()
    if not painter.begin(printer):
        raise OSError("L'imprimante ne répond pas.")
    try:
        pages = output.pages()
        for k, page in enumerate(pages):
            if k:
                printer.newPage()
            sheet = output.render_page(page, recipe_of)
            data = sheet.tobytes()  # Kept alive while the image is painted.
            image = QImage(data, sheet.width, sheet.height, 3 * sheet.width,
                           QImage.Format.Format_RGB888)
            area = QRectF(painter.viewport())
            scale = min(area.width() / image.width(), area.height() / image.height())
            w, h = image.width() * scale, image.height() * scale
            painter.drawImage(QRectF((area.width() - w) / 2, (area.height() - h) / 2, w, h), image)
            if progress(k + 1, len(pages)) is False:
                raise Stopped
    finally:
        painter.end()
