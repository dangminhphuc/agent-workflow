"""Prepare a tree before a command of the project runs in it: `## Worktree setup` of the declaration (D-225).

The engine makes trees that hold only what git holds: the worktree of a work, and the tree of the starting
point (`basetree`). A project whose dependencies live beside its code (`node_modules`, a `.venv`) runs nothing
there until they are installed, so the declaration says how, and the engine does it.
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List, Mapping, Optional, Set

from aw import basetree, runner
from aw.checks import Context
from aw.console import Refused
from aw.declaration import Command, split_command
from aw.git import Git
from aw.pointers import shown
from aw.state import write_atomic
from aw.text import digest

STAMP = ".aw/setup.json"
SECTION = "Worktree setup"


class Failed(Refused):
    """A tree could not be prepared: whatever ran in it next would say nothing about the code."""


def _commands(ctx: Context) -> List[Command]:
    """What the approved declaration of the work says to run; nothing from a part no one approved."""
    if ctx.declaration is None or SECTION in ctx.declaration.unapproved_parts:
        return []
    return ctx.declaration.declaration.setup()


def _prepare(ctx: Context, root: Path) -> None:
    assert ctx.declaration is not None
    for command in _commands(ctx):
        ran = runner.execute(root, command, split_command(command.argv_text), ctx.declaration.declaration.masking())
        if ran.ok:
            continue
        said = [line.strip() for line in ran.output.splitlines() if line.strip()]
        why = ran.problem or "thoát với mã %s%s" % (ran.exit_code, ": " + shown(said[-1]) if said else "")
        raise Failed("lệnh chuẩn bị `%s` (`## %s` của lời khai) hỏng: %s" % (command.argv_text, SECTION, why))

def _leaves_nothing(git: Git, before: Set[str]) -> None:
    """What the setup made must be ignored by git: anything else would be taken for code that no task owns."""
    left = sorted(set(git.dirty()) - before)
    if left:
        raise Failed(
            "lệnh chuẩn bị của lời khai (`## %s`) để lại %s mà git coi là mã của dự án; thêm nó vào `.gitignore` ở nhánh đích, "
            "hay dùng lệnh không sửa file đang theo dõi" % (SECTION, "`%s`" % shown(left[0]))
        )


def _key(ctx: Context) -> str:
    return digest("\n".join([ctx.base or "none"] + [c.argv_text for c in _commands(ctx)]))


def needed(ctx: Context) -> bool:
    """Whether the worktree of the work was never prepared for this starting point with these commands."""
    if not _commands(ctx):
        return False
    try:
        data = json.loads(ctx.git.root.joinpath(*STAMP.split("/")).read_text(encoding="utf-8"))
        return bool(data["format"] != 1 or data["key"] != _key(ctx))
    except (OSError, ValueError, KeyError, TypeError):
        return True


def ensure(ctx: Context) -> Optional[str]:
    """Prepare the worktree of the work, once; why it could not be, or None."""
    if not needed(ctx):
        return None
    before = set(ctx.git.dirty())
    try:
        _prepare(ctx, ctx.git.root)
        _leaves_nothing(ctx.git, before)
    except Failed as e:
        return str(e)
    path = ctx.git.root.joinpath(*STAMP.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps({"format": 1, "key": _key(ctx)}) + "\n")
    return None


@contextmanager
def checkout(ctx: Context, commit: str, extra: Optional[Mapping[str, bytes]] = None) -> Iterator[Path]:
    """`basetree.checkout`, prepared. Raises `Failed` when it cannot be; the tree is gone then."""
    with basetree.checkout(ctx.git, commit, extra) as tree:
        if _commands(ctx):
            _prepare(ctx, tree)
        yield tree
