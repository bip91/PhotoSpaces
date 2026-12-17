"""Application entry point."""

from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    from PySide6.QtCore import QLocale, QSettings
    from PySide6.QtWidgets import QApplication

    from photospaces.core import CollectionStore, EditStore, Index, Library, ThumbnailCache
    from photospaces.core.collections import default_data_dir

    from . import style
    from .gcguard import MainThreadGarbageCollector
    from .window import DEFAULT_FONT_SIZE, MainWindow, apply_font_size

    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setOrganizationName("PhotoSpaces")
    app.setApplicationName("PhotoSpaces")
    app.setApplicationDisplayName("Photothèque")
    # Before any worker thread starts: see gcguard (crash fixed on 2026-12-13).
    collector = MainThreadGarbageCollector(app)  # noqa: F841
    QLocale.setDefault(QLocale(QLocale.Language.French, QLocale.Country.France))
    style.setup_application(app)  # Same look everywhere, whatever the system theme.
    settings = QSettings()
    apply_font_size(int(settings.value("font_size", DEFAULT_FONT_SIZE)))

    index = Index()
    data_dir = default_data_dir()
    library = Library(index=index, collections=CollectionStore(data_dir), edits=EditStore(data_dir))
    window = MainWindow(library, ThumbnailCache())
    geometry = settings.value("window/geometry")
    if geometry is not None:
        window.restoreGeometry(geometry)
    else:
        window.resize(1400, 900)
    window.show()
    window.restore_folders()
    # Folders given on the command line, e.g. « photospaces ~/Images ».
    for arg in argv[1:]:
        if Path(arg).is_dir():
            window.open_folder(Path(arg))
    try:
        return app.exec()
    finally:
        index.close()


if __name__ == "__main__":
    sys.exit(main())
