import subprocess
import sys


def test_core_imports_without_qt():
    """core/ must stay free of any Qt dependency."""
    code = (
        "import sys, photospaces.core; "
        "assert not any(m.startswith('PySide6') for m in sys.modules)"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
