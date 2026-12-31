"""The column of views: its lines (presentation/column, presentation/kinds), the branches
opened or closed, choosing a view, and the « … » of a line."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from photospaces.core import AllSource, FolderSource, View
from photospaces.presentation.actions import Invocation
from photospaces.presentation.column import column
from photospaces.core.sidecar import POLICIES
from photospaces.quick.text import number


def column_line(kind: str, label: str = "", **values) -> dict:
    line = {"kind": kind, "key": "", "label": label, "depth": 0, "count": "", "icon": "",
            "tooltip": "", "emphasis": False, "children": False, "open": False, "hint": "", "menu": False,
            "menuTip": "", "note": "", "add": ""}
    line.update(values)
    line.setdefault("line", line["key"])  # Which line: a category under two parents is two lines.
    return line


class Column(QObject):
    changed = Signal()

    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page
        self._expanded: set[str] = set()
        self._collapsed: set[str] = set()
        self._lines: list[dict] = []
        self._end: list[dict] = []
        self.entries: dict = {}

    def rebuild(self) -> None:
        lines, end, entries = [], [], {}

        def add(target, entry, depth, above=""):
            line = entry.key if entry.key not in entries else f"{above}>{entry.key}"
            entries[line] = entry
            entries.setdefault(entry.key, entry)
            open_ = bool(entry.children) and (
                line in self._expanded
                or (entry.expanded and line not in self._collapsed))
            target.append(column_line(
                "entry", entry.label, key=entry.key, line=line, depth=depth,
                count=number(entry.count) if entry.count is not None else "",
                icon=entry.icon or "", tooltip=entry.tooltip, emphasis=entry.emphasis,
                children=bool(entry.children), open=open_, menu=entry.menu, note=entry.note,
                menuTip=self._menu_tip(entry) if entry.menu else ""))
            if open_:
                for child in entry.children:
                    add(target, child, depth + 1, line)

        page = self.page
        if page.tab != "tags":
            sections = column(page.library)
        else:  # Each kind its own column (presentation/kinds).
            sections = page.kind.column()
        for section, section_entries in sections:
            target = end if section.key == "end" else lines
            if section.label and (section_entries or section.empty_hint):
                target.append(column_line("section", section.label, add=section.add, tooltip=section.add_tip))
                if not section_entries and section.empty_hint:
                    hint = section.empty_hint.replace("« ", "« ").replace(" »", " »")
                    target.append(column_line("hint", hint, tooltip=section.hint_tooltip))
            for entry in section_entries:
                add(target, entry, 0)
        work = page.recognising if page.tab == "tags" else None
        if work is not None and work.offered:  # Not a container: a verb (quick/recognising.py).
            end.append(column_line("entry", f"{work.recogniser.what}…" if work.running
                             else f"{work.recogniser.verb}…", key="recognise", icon="faces",
                             tooltip="Regarder les photos qui ne l'ont pas encore été"))
        end.append(column_line("entry", "Réglages", key="preferences", icon="gear", tooltip="Taille du texte, dossiers, messagerie, comptes…"))
        end.append(column_line("entry", "Aide", key="help", icon="help", tooltip="Le manuel, et la version du logiciel (F1)"))
        self._lines, self._end, self.entries = lines, end, entries
        self.changed.emit()

    def chosen_changed(self) -> None:
        """Another view: only which line is chosen changes, not the counts
        (rebuilding read the trash and every collection: perf review)."""
        if self.entries:
            self.changed.emit()
        else:
            self.rebuild()

    @Property("QVariantList", notify=changed)
    def lines(self):
        return self._lines

    @Property("QVariantList", notify=changed)
    def end(self):
        return self._end

    @Property(str, notify=changed)
    def currentKey(self) -> str:
        return self.page.view.source.key

    def chosen(self):
        return self.entries.get(self.page.view.source.key)

    # -- a line's own « … » menu, and right click -------------------------------------------

    @staticmethod
    def _menu_tip(entry) -> str:
        if isinstance(entry.source, FolderSource):
            return "Relire le dossier, écrire les retouches à côté des photos, retirer de la liste…"
        return f"Ce qu'on peut faire de « {entry.label} »"

    @Slot(str, result="QVariantList")
    def lineMenu(self, line: str):
        """What one does to what the line stands for: an opened folder, or an object of the
        universe (its verbs are the registry's: presentation/actions)."""
        entry = self.entries.get(line)
        if entry is None or not entry.menu:
            return []
        if isinstance(entry.source, FolderSource):
            return self._folder_menu(entry.source.folder)
        return self.page.actions.subject_menu(entry.source.subject)

    # -- the kind of tag (tab « Étiquettes ») ------------------------------------------

    @Property(str, notify=changed)
    def tagKind(self) -> str:
        return self.page.kind.label

    @Slot(result="QVariantList")
    def tagKindMenu(self):
        """The kinds of tag, a list (there may be many); those to come greyed."""
        menus = self.page.menus
        menus.start()
        return [menus.item(("✓ " if k.key == self.page.tag_kind else "") + k.label
                           + ("" if k.ready else "  (bientôt)"),
                           lambda key=k.key: self.page.set_tag_kind(key), k.ready)
                for k in self.page.kinds.values()]

    @Slot(str)
    def choose(self, key: str) -> None:
        if key == "preferences":
            self.page.preferences.open()
            return
        if key == "help":
            self.page.help.openHere()
            return
        if key == "recognise":
            if self.page.recognising is not None:
                self.page.recognising.start()
            return
        entry = self.entries.get(key)
        if entry is None:
            return
        line = next((l for l in self._lines if l["line"] == key), None)
        if self._one_gesture and line is not None and line["children"]:
            # The tree of categories (docs/05, A16): a click shows the photos and
            # opens the branch; a click on the line shown, open, closes it.
            if line["open"] and entry.key == self.page.view.source.key:
                self._expanded.discard(key)
            else:
                self._expanded.add(key)
            if entry.key != self.page.view.source.key:
                self.page.set_view(View(entry.source))
            self.rebuild()
            return
        self.page.set_view(View(entry.source))

    @property
    def _one_gesture(self) -> bool:
        return self.page.tab == "tags" and self.page.kind.opens_by_click

    @Slot(str)
    def toggleOpen(self, key: str) -> None:
        line = next((l for l in self._lines if l["line"] == key), None)
        if line is None:
            return
        if line["open"]:
            self._expanded.discard(key)
            self._collapsed.add(key)
        else:
            self._collapsed.discard(key)
            self._expanded.add(key)
        self.rebuild()

    def reveal(self, subject: str) -> None:
        """The branches that hold its line open: made or put there, it is seen at once."""
        self.rebuild()

        def way(entry) -> list[str] | None:
            if entry.source.subject == subject:
                return []
            for child in entry.children:
                below = way(child)
                if below is not None:
                    return [entry.key, *below]
            return None

        for entry in list(self.entries.values()):
            found = way(entry)
            if found is not None:
                self._expanded.update(found)
                self._collapsed.difference_update(found)
                self.rebuild()
                return

    def _folder_menu(self, folder: Path) -> list[dict]:
        """An opened folder's « … » (and right click): read it again; when the
        retouches are written beside the photos of its disk (an XMP file each,
        which other programs read); out of the list."""
        page, menus = self.page, self.page.menus
        menus.start()
        library = page.library
        root = library.root_of(folder)
        if root is None:
            return []
        disk = library.engine.get(library.volume_of(root)).attributes.get("name", "") or root.name
        writer = page.beside.writer
        allowed = writer is not None and writer.allowed(root / "x")
        items = [menus.item("Relire le dossier", lambda: page.controller.reindex(root),
                            root not in library.unplugged)]
        if library.accesses[root].tells:
            items.append(menus.item(library.accesses[root].take_up, lambda: page.taking_up.look(root),
                                    root not in library.unplugged))
        if library.accesses[root].read_only:
            return [*items, menus.item("Retirer de la liste…", lambda: self.close_folder(root))]
        items.append(menus.heading(f"Retouches à côté des photos · « {disk} »"))
        if not allowed:
            items.append(menus.heading("Rien n'est écrit à côté de ces photos pendant cet essai"))
        now = library.writing_of_root(root)
        items += [menus.item(text, (lambda key=key: page.controller.set_writing(root, key)) if allowed else None,
                             icon="check" if key == now else "", indent=key != now)
                  for key, text in POLICIES.items()]
        waiting = page.beside.waiting()
        if waiting:
            items.append(menus.item(f"Écrire maintenant ({waiting})",
                                    lambda: page.actions.run(Invocation("write_sidecars"))))
        items.append(menus.item("Retirer de la liste…", lambda: self.close_folder(root)))
        return items

    def close_folder(self, root: Path) -> None:
        page = self.page

        def close() -> None:
            page.controller.close_folder(root)
            page.folders.save()
            page.set_view(View(AllSource()))
        page.questions.confirm("Retirer le dossier", f"Retirer « {root.name} » de la liste ?",
                               "Le dossier et ses photos restent sur le disque, intacts. "
                               "Vous pourrez l'ouvrir de nouveau plus tard.", "Retirer", "Garder",
                               close)

    @Slot(str)
    def sectionAdd(self, verb: str) -> None:
        """A section's « + »: « Ajouter des photos… »."""
        if verb == "open_folder":
            self.page.folders.add()
