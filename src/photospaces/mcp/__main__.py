"""``python -m photospaces.mcp``: started by the assistant, not by the person."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from photospaces.core import universes
from photospaces.core.collections import default_data_dir

from .server import Server
from .session import Session


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m photospaces.mcp")
    parser.add_argument("--universe", metavar="NOM", help="another universe than the person's own (core/universes)")
    parser.add_argument("--data", type=Path, metavar="DOSSIER", help="the universe's data folder itself")
    args = parser.parse_args(argv)
    if args.universe:
        try:
            universes.choose(args.universe)
        except universes.UniverseNameError as error:
            parser.error(str(error))
    out, sys.stdout = sys.stdout, sys.stderr  # Nothing but messages goes out, whatever a library prints.
    sys.stdin.reconfigure(encoding="utf-8")
    out.reconfigure(encoding="utf-8", newline="\n")
    Server(Session(args.data or default_data_dir())).serve(sys.stdin, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
