"""The layers (docs/05): the engine, the core on it, the presentation on the
core, its expressions (quick: Qt) on top. Nothing depends on what is above."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

import photospaces

ROOT = Path(photospaces.__file__).parent
LAYERS = ("engine", "core", "presentation", "quick")  # From the bottom.


def imported(path: Path) -> set[str]:
    """Every module a file names in its imports, wherever they are (in a function, for typing only)."""
    package, found = ["photospaces", *path.relative_to(ROOT).parent.parts], set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = ".".join(package[:len(package) - node.level + 1]) if node.level else ""
            module = ".".join(filter(None, (base, node.module)))
            found |= {module, *(f"{module}.{a.name}" for a in node.names)}
    return found


@pytest.mark.parametrize("layer", LAYERS[:-1])
def test_a_layer_imports_nothing_above_it_nor_qt(layer):
    above = LAYERS[LAYERS.index(layer) + 1:]
    wrong = {(str(path.relative_to(ROOT)), name) for path in (ROOT / layer).rglob("*.py") for name in imported(path)
             if name.split(".")[0] == "PySide6" or name.split(".")[:1] == ["photospaces"] and name.split(".")[1:2]
             and name.split(".")[1] in above}
    assert not wrong


def test_all_but_the_expression_runs_without_qt():
    modules = [f"photospaces.{layer}.{path.stem}" for layer in LAYERS[:-1]
               for path in (ROOT / layer).glob("*.py") if path.stem != "__init__"]
    code = (f"import sys, importlib\nfor m in {modules!r}: importlib.import_module(m)\n"
            "assert not any(m.startswith('PySide6') for m in sys.modules)")
    subprocess.run([sys.executable, "-c", code], check=True)
