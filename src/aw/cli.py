"""Spec SP4a §5.2: arguments and exit codes (0 done, 1 failed or refused, 2 wrong usage)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, NoReturn, Optional

from aw_compiler.streams import utf8_output

from . import __version__, declaration, init, work
from .console import Console, Refused, TtyConsole
from .git import Git, GitError
from .secrets import scan_secrets
from .state import StateError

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
        if scan_secrets(message):  # argparse quotes the argument it refuses
            message = "tham số giống secret, không in lại"
        self.exit(2, "aw: gọi lệnh sai (%s)\n" % message)


def _parser() -> argparse.ArgumentParser:
    p = _Parser(prog="aw", description="Engine của quy trình trong interface/.", add_help=False)
    p.add_argument("-h", "--help", action="help", help="in trợ giúp")
    p.add_argument("--version", action="store_true", help="in phiên bản của engine")
    commands = p.add_subparsers(dest="command", metavar="<lệnh>")
    commands.add_parser("init", help="cài vào repo: nhánh aw/setup và aw/repo.md")
    sub = commands.add_parser("declaration", help="lời khai của repo").add_subparsers(dest="action", metavar="check")
    check = sub.add_parser("check", help="kiểm khuôn aw/repo.md")
    check.add_argument("--run", action="store_true", help="chạy thử lệnh test, e2e (chỉ người)")
    approve = commands.add_parser("approve", help="đóng dấu duyệt (chỉ người)")
    approve.add_argument("target", choices=["declaration"], help="thứ cần duyệt")
    start = commands.add_parser("start", help="tạo việc: nhánh aw/<tên> và worktree riêng")
    start.add_argument("name", help="<YYYY-MM-DD>-<tên ngắn a-z0-9->")
    start.add_argument("--target", required=True, metavar="<nhánh>", help="nhánh đích")
    source = commands.add_parser("source", help="nguồn của việc").add_subparsers(dest="action", metavar="add")
    add = source.add_parser("add", help="gõ lời của bạn thành một nguồn (chỉ người)")
    add.add_argument("name", help="tên việc")
    commands.add_parser("status", help="các việc của repo")
    return p


def _repo() -> Git:
    """The worktree the command is run in."""
    here = Git(Path.cwd())
    return Git(Path(here.run("rev-parse", "--show-toplevel").rstrip("\r\n")))


def _check_declaration(console: Console, git: Git, run: bool) -> int:
    found, problems = declaration.parse_declaration(declaration.read_worktree(git))
    if found is None:
        for problem in problems:
            console.write(str(problem))
        return 1
    console.write("%s đúng khuôn" % declaration.PATH)
    if run and not declaration.trial(console, git, found):
        return 1
    return 0


def _start(console: Console, git: Git, name: str, target: str) -> int:
    tree = work.start(git, name, target)
    base = work.current(Git(tree)).state().proposed_base
    console.write("đã tạo việc %s, nhánh `aw/%s`" % (name, name))
    console.write("worktree: %s" % tree)
    console.write("điểm xuất phát đề xuất: %s (nhánh đích `%s`)" % (base, target))
    for note in work.target_notes(git, target):
        console.write(note)
    console.write("làm tiếp trong worktree đó: `aw next`")
    return 0


def _status(console: Console, git: Git) -> int:
    found = work.status(git)
    if not found:
        console.write("không có việc nào")
    blocks = [
        "step: %s\nwork: %s\nstage: %s\nwaiting: %s" % (s.step or "-", s.name, s.stage or "-", s.waiting or "-")
        for s in found
    ]
    if blocks:
        console.write("\n\n".join(blocks))
    return 0


def _run(console: Console, parsed: argparse.Namespace) -> int:
    git = _repo()
    if parsed.command == "init":
        for line in init.run(git):
            console.write("- " + line)
        return 0
    if parsed.command == "declaration":
        return _check_declaration(console, git, parsed.run)
    if parsed.command == "start":
        return _start(console, git, parsed.name, parsed.target)
    if parsed.command == "source":
        item = work.current(git, parsed.name)
        number = work.add_person_source(item, console)
        console.write("đã ghi nguồn %d: %s/sources/%d.md" % (number, item.rel, number))
        return 0
    if parsed.command == "status":
        return _status(console, git)
    console.write(declaration.approve(console, git))
    return 0


def main(argv: Optional[List[str]] = None, console: Optional[Console] = None) -> int:
    """`console` is where the person's commands talk to them; only a test in this process replaces it."""
    utf8_output()  # here, not only at the entry point: `main` is also called on its own
    console = TtyConsole() if console is None else console
    args = list(sys.argv[1:] if argv is None else argv)
    # refused before parsing: whatever follows the command, the answer is the same
    if args and args[0] in LATER_COMMANDS:
        print("aw %s: chưa làm, thuộc lát %s" % (args[0], LATER_COMMANDS[args[0]]), file=sys.stderr)
        return 1
    parser = _parser()
    try:
        parsed = parser.parse_args(args)
        needs_action = parsed.command in ("declaration", "source")
        if not parsed.version and (parsed.command is None or (needs_action and not parsed.action)):
            parser.error("thiếu lệnh")
    except SystemExit as e:  # argparse: --help (0) and wrong usage (2)
        return e.code if isinstance(e.code, int) else 2
    if parsed.version:
        print(__version__)
        return 0
    try:
        return _run(console, parsed)
    except (Refused, GitError, StateError) as e:
        print("aw: %s" % e, file=sys.stderr)
        return 1
