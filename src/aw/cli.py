"""Spec SP4a §5.2: arguments and exit codes (0 done, 1 failed or refused, 2 wrong usage)."""

from __future__ import annotations

import argparse
import sys
from typing import List, NoReturn, Optional

from . import __version__
from .console import Console, TtyConsole

# commands of SP3b / SP3c that this slice does not have, with the slice that brings each
LATER_COMMANDS = {
    "task": "SP4b",
    "run": "SP4b",
    "import": "SP4b",
    "knowledge": "SP4b",
    "sync": "SP4c",
    "comment": "SP4c",
}


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(2, "aw: gọi lệnh sai (%s)\n" % message)


def _parser() -> argparse.ArgumentParser:
    p = _Parser(prog="aw", description="Engine của quy trình trong interface/.", add_help=False)
    p.add_argument("-h", "--help", action="help", help="in trợ giúp")
    p.add_argument("--version", action="store_true", help="in phiên bản của engine")
    return p


def main(argv: Optional[List[str]] = None, console: Optional[Console] = None) -> int:
    """`console` is where the person's commands talk to them; only a test in this process replaces it."""
    console = TtyConsole() if console is None else console
    args = list(sys.argv[1:] if argv is None else argv)
    # refused before parsing: whatever follows the command, the answer is the same
    if args and args[0] in LATER_COMMANDS:
        print("aw %s: chưa làm, thuộc lát %s" % (args[0], LATER_COMMANDS[args[0]]), file=sys.stderr)
        return 1
    parser = _parser()
    try:
        parsed = parser.parse_args(args)
        if not parsed.version:
            parser.error("thiếu lệnh")
    except SystemExit as e:  # argparse: --help (0) and wrong usage (2)
        return e.code if isinstance(e.code, int) else 2
    print(__version__)
    return 0
