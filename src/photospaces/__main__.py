"""``python -m photospaces``, and what a package starts: the application, or, asked
by an outside assistant, its server (``--mcp`` first: photospaces.mcp); ``--check``: photospaces.checking."""

from __future__ import annotations

import sys


from photospaces.packaged import give_back_environment, trust_the_system


def main() -> int:
    give_back_environment()
    trust_the_system()
    if sys.argv[1:2] == ["--mcp"]:
        from photospaces.mcp.__main__ import main as serve
        return serve(sys.argv[2:])
    if sys.argv[1:] == ["--version"]:  # Asked of a new one before it takes this one's place (core/releases).
        import PySide6.QtQuick  # noqa: F401  It could open its window here.

        from photospaces import __version__
        print(__version__)
        return 0
    if sys.argv[1:] == ["--check"]:
        from photospaces.checking import check
        return check()
    from photospaces.quick.__main__ import main as show
    return show(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
