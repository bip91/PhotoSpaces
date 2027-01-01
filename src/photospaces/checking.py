"""``photospaces --check``: is everything this copy needs in it, and does it work? Said
line by line, for who makes the packages (docs/10-publier.md). Nothing of the person's
is read or written."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from io import BytesIO
from pathlib import Path


def _pictures() -> str:
    import pillow_heif
    from PIL import Image
    pillow_heif.register_heif_opener()
    kinds = ("JPEG", "PNG", "WEBP", "TIFF", "HEIF")
    for kind in kinds:
        kept = BytesIO()
        Image.new("RGB", (64, 64), "red").save(kept, kind)
        Image.open(kept).load()
    return ", ".join(kinds)


def _raw() -> str:
    import rawpy
    return "LibRaw " + ".".join(map(str, rawpy.libraw_version))


def _recognition() -> str:
    import cv2
    import numpy as np

    from photospaces.core.recognition import Recognition
    if not Recognition.available():
        raise RuntimeError("not offered")
    cv2.resize(np.zeros((8, 8, 3), np.uint8), (4, 4))
    if not (hasattr(cv2, "FaceDetectorYN") and hasattr(cv2, "FaceRecognizerSF")):
        raise RuntimeError("no faces in this OpenCV")
    return f"OpenCV {cv2.__version__}"


def _data() -> str:
    from photospaces.core import categories, events
    from photospaces.core.happened import holidays_of  # As the application asks, in French.
    from photospaces.presentation.links import GIVEN
    from photospaces.presentation.manual import Manual
    if not (categories.DATA.exists() and events.DATA.exists() and GIVEN and "Fête nationale" in holidays_of([2026]).values()):
        raise RuntimeError("missing")
    if len(Manual().pages) < 5:
        raise RuntimeError("no manual")
    return "catégories, événements, liens, jours fériés, manuel"


def _secure() -> str:
    import ssl
    known = ssl.create_default_context().cert_store_stats()["x509_ca"]
    if not known:
        raise RuntimeError("no authority known: nothing online will open")
    return f"{ssl.OPENSSL_VERSION}, {known} autorités"


def _keychain() -> str:
    import keyring
    return type(keyring.get_keyring()).__module__


def _window() -> str:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    from PySide6.QtCore import QSettings, qVersion
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtLocation import QGeoServiceProvider

    from photospaces.core import Library, ThumbnailCache
    from photospaces.quick.__main__ import load
    from photospaces.quick.page import MainPage
    from photospaces.quick.providers import ThumbKeys
    from photospaces.quick.style import use_our_controls
    use_our_controls()
    app = QGuiApplication.instance() or QGuiApplication([])
    if "osm" not in QGeoServiceProvider.availableServiceProviders():
        raise RuntimeError("no map")
    with tempfile.TemporaryDirectory() as folder:
        apart, keys = Path(folder), ThumbKeys()
        page = MainPage(Library(), keys, QSettings(str(apart / "s.ini"), QSettings.Format.IniFormat), outputs=apart)
        engine = load(page, keys, ThumbnailCache(apart / "t"), False, None)
        shown = bool(engine.rootObjects())
        app.processEvents()
        page.stop()
        engine.thumb_maker.stop()
        del engine
    if not shown:
        raise RuntimeError("the window does not open")
    return f"Qt {qVersion()}"


def _themes() -> str:
    from PySide6.QtGui import QFontDatabase

    from photospaces.presentation.themes import THEMES
    from photospaces.quick import theme as quick_theme
    from photospaces.quick.style import load_bundled_fonts
    load_bundled_fonts()
    pieces = Path(quick_theme.__file__).parent / "pieces"
    for theme in THEMES:
        named = (theme.choice, theme.track, theme.hint, theme.hinge, theme.under, theme.over, theme.around, theme.page_corners)
        kept = [pieces / f"{piece}.qml" for piece in named if piece]
        kept += [theme.matter(m) for m in (theme.frame_matter, theme.page_matter, theme.binding_matter, theme.wash) if m]
        missing = [p.name for p in kept if not p.is_file()]
        missing += [f for f in (theme.tells, theme.acts) if f not in QFontDatabase.families()]
        if missing:
            raise RuntimeError(f"{theme.key}: {', '.join(missing)}")
    return ", ".join(theme.label for theme in THEMES)


CHECKS: dict[str, Callable[[], str]] = {
    "Images": _pictures, "RAW": _raw, "Reconnaissance": _recognition, "Données": _data,
    "Connexions": _secure, "Trousseau": _keychain, "Fenêtre et carte": _window,
    "Thèmes": _themes}


def check() -> int:
    """How many are missing."""
    wrong = 0
    for name, work in CHECKS.items():
        try:
            print(f"  ok   {name} : {work()}", flush=True)
        except Exception as error:
            wrong += 1
            print(f"  NON  {name} : {type(error).__name__}: {error}", flush=True)
    return wrong


__all__ = ["check"]
