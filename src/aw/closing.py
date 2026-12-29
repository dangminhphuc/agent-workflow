"""What is left to the person once a work is done (D-243). The engine stops at the merge, or at the end of the
watch after it: the checkout they work in and the worktree of the work are theirs, so it only says what to type."""

from __future__ import annotations

from pathlib import Path
from typing import List

from aw import target
from aw.checks import Context
from aw.git import GitError
from aw.work import BRANCH_PREFIX

OVER = "Agent không còn bước nào ở việc này; báo người là đã xong."
REST = "Còn lại cho người, làm lúc nào cũng được:"
NEW = "Việc mới: người mở ở checkout chính."


def left(ctx: Context) -> List[str]:
    """A line for each thing still to do, with its command; none when all is done. It reads what is here, without a
    fetch, and is worth no failure: a repo git cannot tell about has nothing said of it."""
    try:
        main, branch = ctx.git.worktrees()[0]
        if main.resolve() == ctx.git.root.resolve():
            return []
        out: List[str] = []
        goal, there = target.name(ctx), target.ref(ctx)
        newest = ctx.git.head(there) if there is not None else None
        if goal is not None and newest is not None and (main / ".git").exists():  # a bare repo has no checkout to bring up to date
            held = ctx.git.head("refs/heads/" + goal)
            if held is None or not ctx.git.is_ancestor(newest, held):
                first = "" if branch == goal else "`git switch %s` rồi " % goal
                out.append("checkout chính (`%s`) chưa có thay đổi vừa merge: ở đó chạy %s`git pull`" % (main, first))
        out.append(
            "worktree của việc không cần nữa: đóng phiên đang mở ở đó, rồi ở checkout chính chạy `%s` "
            "(nhánh `%s%s` cùng hồ sơ của việc vẫn còn)" % (removal(ctx.git.root), BRANCH_PREFIX, ctx.work.name)
        )
        return out
    except (GitError, OSError, IndexError):
        return []


def removal(tree: Path) -> str:
    """The command that takes the worktree of a finished work away. Git refuses while a file in it is not committed."""
    return "git worktree remove " + ('"%s"' % tree if " " in str(tree) else str(tree))


def said(ctx: Context) -> str:
    """What `aw next` and `aw show` add to "done", for the agent to pass on and the person to read."""
    rest = left(ctx)
    return "\n".join([OVER, *([REST] + ["- " + line for line in rest] if rest else []), NEW])
