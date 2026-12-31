# The application gathered in one folder, on Linux and on Windows (docs/10-publier.md):
#   pyinstaller packaging/photospaces.spec
# Qt brings far more than we draw with: only the QML we import is kept, with what it needs.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT / "src"))
QML = ("QtQml", "QtQuick/Controls/Basic", "QtQuick/Controls/impl", "QtQuick/Dialogs", "QtQuick/Effects",
       "QtQuick/Layouts", "QtQuick/Shapes", "QtQuick/Templates", "QtQuick/Window", "QtQuick/Controls/Fusion",
       "QtLocation", "QtPositioning", "Qt/labs/folderlistmodel")
ALONE = ("QtQuick", "QtQuick/Controls")  # These folders' own files, not all that is below.
UNUSED = ("WebEngine", "Qt6Pdf", "Quick3D", "Designer", "Multimedia", "Charts", "DataVisualization", "Graphs",
          "VirtualKeyboard", "Quick3DRuntimeRender", "Qt63D", "Bluetooth", "Sensors", "RemoteObjects", "Scxml",
          "TextToSpeech", "WebSockets", "WebChannel", "WebView", "SpatialAudio", "SerialPort", "Nfc", "ffmpeg",
          "avcodec", "avformat", "avutil", "swscale", "swresample")


def kept(entry):
    to = entry[0].replace("\\", "/")
    if "cv2" in to or "opencv" in to:
        return True
    if "/qml/" in to:
        below = to.split("/qml/", 1)[1]
        return (any(below.startswith(m + "/") for m in QML) or any(below.rpartition("/")[0] == m for m in ALONE))
    if "/translations/" in to:
        return to.endswith("_fr.qm")
    return not ("PySide6" in to and any(word in to for word in UNUSED))


a = Analysis([str(ROOT / "packaging" / "start.py")], pathex=[str(ROOT / "src")],
             datas=[*collect_data_files("photospaces"),
                    *collect_data_files("holidays", includes=["**/fr/**/*.mo", "**/FR.mo"]),  # Their names in French.
                    (str(ROOT / "docs" / "manuel"), "photospaces/presentation/data/manuel")],
             hiddenimports=[*collect_submodules("photospaces"), "holidays.countries.france", "PySide6.QtSvg", "PySide6.QtLocation", "PySide6.QtPositioning",
                            *collect_submodules("keyring.backends")],
             excludes=["tkinter", "PySide6.QtWidgets", "PySide6.QtWebEngineCore", "pytest", "matplotlib"])
a.binaries = [e for e in a.binaries if kept(e)]
a.datas = [e for e in a.datas if kept(e)]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="photospaces", console=False, upx=False)
COLLECT(exe, a.binaries, a.datas, name="photospaces", upx=False)
