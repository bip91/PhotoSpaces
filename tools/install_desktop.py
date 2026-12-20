"""Put PhotoSpaces in the desktop's menus and bar: its icon and a
« photospaces.desktop » in the user's own folders (~/.local/share), nothing
else. Run again after moving the project; ``--remove`` takes them away."""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ICON = HERE / "src" / "photospaces" / "quick" / "icons" / "photospaces.svg"
SHARE = Path.home() / ".local" / "share"
ICON_TO = SHARE / "icons" / "hicolor" / "scalable" / "apps" / "photospaces.svg"
DESKTOP_TO = SHARE / "applications" / "photospaces.desktop"

ENTRY = """[Desktop Entry]
Type=Application
Name=Photothèque
GenericName=Photothèque
Comment=Vos photos, rangées et retrouvées, sans rien modifier
Exec={python} -m photospaces.quick %F
Icon=photospaces
Terminal=false
Categories=Graphics;Photography;Viewer;
StartupWMClass=photospaces
"""

if __name__ == "__main__":
    if "--remove" in sys.argv:
        ICON_TO.unlink(missing_ok=True)
        DESKTOP_TO.unlink(missing_ok=True)
        print("Retiré.")
    else:
        ICON_TO.parent.mkdir(parents=True, exist_ok=True)
        DESKTOP_TO.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ICON, ICON_TO)
        python = HERE / ".venv" / "bin" / "python"
        DESKTOP_TO.write_text(ENTRY.format(python=python if python.exists() else sys.executable))
        print("Installé :", DESKTOP_TO, ICON_TO)
