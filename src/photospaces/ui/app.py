"""Application entry point."""

from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    from PySide6.QtCore import QLocale, QSettings
    from PySide6.QtWidgets import QApplication, QMessageBox

    from photospaces.core import Index, Library, ThumbnailCache
    from photospaces.core.collections import default_data_dir
    from photospaces.core.thumbnails import default_cache_dir
    from photospaces.engine import NewerUniverseError, default_backup_policy, open_universe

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

    data_dir = default_data_dir()
    try:
        engine = open_universe(data_dir, default_cache_dir())
    except NewerUniverseError:
        QMessageBox.critical(None, "Photothèque",
                             "Cette photothèque a été enregistrée par une version plus récente "
                             "du logiciel. Installez cette version pour l'ouvrir.")
        return 1
    backup_policy = default_backup_policy(data_dir)
    _backup(engine, backup_policy)
    index = Index()
    library = Library(index=index, engine=engine, poc_data=data_dir)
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
        _backup(engine, backup_policy)
        engine.close()


def _backup(engine, policy) -> None:
    """A failed backup must not stop the application, nor go unnoticed."""
    from PySide6.QtWidgets import QMessageBox

    from photospaces.engine import BackupError, maybe_backup

    from photospaces.engine import backup_now, mounts, prune

    try:
        if any(fs is None and path.is_dir() for path, _, fs in mounts(engine)):
            # Volumes of the POC, about to go onto their disk's (core/library): a copy first.
            backup_now(engine, policy.folder)
            prune(policy.folder, policy.keep)
        else:
            maybe_backup(engine, policy)
    except (BackupError, OSError) as error:
        QMessageBox.warning(None, "Photothèque",
                            f"La sauvegarde de la photothèque n'a pas pu être faite :\n{error}")


if __name__ == "__main__":
    sys.exit(main())
