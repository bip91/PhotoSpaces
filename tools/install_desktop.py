"""PhotoSpaces, from its sources, in the desktop's menu: its icon and its entry in the
person's own folders (core/menuentry; also « Réglages », « Démarrage »). ``--remove`` takes
them away."""

import sys
from pathlib import Path

from photospaces import packaged, quick
from photospaces.core.menuentry import menu_entry

HERE = Path(quick.__file__).parent

if __name__ == "__main__":
    entry = menu_entry(packaged.command(), HERE / "photospaces.desktop", HERE / "icons" / "photospaces.svg")
    if "--remove" in sys.argv:
        entry.remove()
        print("Retiré.")
    else:
        entry.add()
        print("Installé.")
