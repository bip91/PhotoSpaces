"""How this copy of the application was started, and is started again: from its
sources, or from a package (docs/10-publier.md: a folder gathered by PyInstaller, in
an AppImage or put there by the Windows installer)."""

from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

# What a package sets for its own libraries: other programs must not get them.
OURS = ("LD_LIBRARY_PATH", "QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "QML_IMPORT_PATH")


# Where the systems keep who is trusted online: Debian and Ubuntu, Fedora, openSUSE, Arch.
AUTHORITIES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
               "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")


def is_packaged() -> bool:
    return bool(getattr(sys, "frozen", False))


def appimage() -> Path | None:
    """The AppImage's own file (what runs is inside, at another place each time)."""
    said = os.environ.get("APPIMAGE") if is_packaged() else None
    return Path(said) if said else None


def command() -> list[str]:
    """What starts it again; followed by ``--mcp``, its server."""
    if is_packaged():
        return [str(appimage() or sys.executable)]
    return [sys.executable, "-m", "photospaces"]


def surroundings() -> dict[str, str]:
    """The variables ``command`` needs."""
    return {} if is_packaged() else {"PYTHONPATH": str(Path(__file__).resolve().parents[1])}


def give_back_environment() -> None:
    """Programs we start (the mail program, the browser) get their own libraries, not ours.
    To be called once ours is running: it has read them already."""
    if not is_packaged():
        return
    for name in OURS:
        before = os.environ.pop(f"{name}_ORIG", None)
        if before:
            os.environ[name] = before
        else:
            os.environ.pop(name, None)


@contextmanager
def own_modules():
    """While Qt starts, the desktop's modules for GTK and GIO are left aside: made for the
    system's libraries, they do not load with a package's, and say so each time."""
    asides = {"GTK_MODULES": None, "GTK3_MODULES": None, "GIO_MODULE_DIR": os.devnull}
    if not (is_packaged() and sys.platform.startswith("linux")):
        asides = {}
    before = {name: os.environ.get(name) for name in asides}
    _set(asides)
    try:
        yield
    finally:
        _set(before)


def _set(variables: dict[str, str | None]) -> None:
    for name, value in variables.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


def trust_the_system() -> None:
    """The OpenSSL of a package looks where its maker's system keeps the authorities: told
    where this one does. On Windows, Python asks the system itself."""
    if is_packaged() and sys.platform.startswith("linux") and "SSL_CERT_FILE" not in os.environ:
        found = next((place for place in AUTHORITIES if os.path.exists(place)), None)
        if found:
            os.environ["SSL_CERT_FILE"] = found


__all__ = ["appimage", "command", "give_back_environment", "is_packaged", "own_modules", "surroundings", "trust_the_system"]
