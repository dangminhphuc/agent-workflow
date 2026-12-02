"""Tasks of `implement` (spec SP4b2 §5.2, §5.3): the order of work, the commit of the code of a task, the
proof run by the machine, the manual record by a person. The state of a task is in `state.json` (INV-003),
what the machine saw in `evidence/task.json`; the plan file never holds either."""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence

from aw.checks import Context
from aw.checks.breakdown import TASKS_FILE, _patterns
from aw.declaration import pattern_regex
from aw.formats.read import Item
from aw.state import State
from aw.text import nfc

STAGE = "implement"
TODO, OPEN, WAITING, DONE = "todo", "open", "waiting", "done"
OUTSIDE_SUBJECT = "aw: ngoài task"
TASK_COMMIT = re.compile(r"aw: (TSK-[1-9][0-9]*) — ")


def entries(state: State) -> Dict[str, Dict[str, Any]]:
    """The notes `state.json` keeps about tasks: id -> {status, last, commit, change_version}."""
    found = state.other.setdefault("tasks", {})
    return found  # type: ignore[no-any-return]


def items(ctx: Context) -> List[Item]:
    parsed = ctx.parsed(TASKS_FILE)
    if parsed.doc is None or parsed.error is not None:
        return []
    return [i for i in parsed.doc.items if i.id.startswith("TSK-")]


def status(ctx: Context, tid: str) -> str:
    return str(ctx.state.other.get("tasks", {}).get(tid, {}).get("status", TODO))


def current(ctx: Context) -> Optional[str]:
    """The task being worked on: open, or committed and waiting for its manual record."""
    for item in items(ctx):
        if status(ctx, item.id) in (OPEN, WAITING):
            return item.id
    return None


def inside(item: Item, path: str) -> bool:
    return any(pattern_regex(p).fullmatch(nfc(path)) for p in _patterns(item))


def rows(ctx: Context, table: str) -> List[Dict[str, str]]:
    """The rows of a table of `change.md`; none when there is no readable file (the checks that need it say so)."""
    parsed = ctx.parsed("change.md")
    if parsed.doc is None or parsed.error is not None:
        return []
    return list(parsed.doc.tables.get(table, []))


def declared_outside(ctx: Context, tid: str, path: str) -> bool:
    """A row of `Outside plan` for `path` made while `tid` was open (`none`: while no task was)."""
    return any(r["File"].strip("`") == path and r["Task"].strip("`") == tid for r in rows(ctx, "Outside plan"))


def outside(ctx: Context, tid: str, paths: Sequence[str]) -> List[str]:
    item = next((i for i in items(ctx) if i.id == tid), None)
    return [p for p in paths if not (item is not None and inside(item, p)) and not declared_outside(ctx, tid, p)]


def reset(state: State, changed: Iterable[str]) -> None:
    """Put these tasks back to `todo` (the plan changed under them)."""
    found = entries(state)
    for tid in changed:
        found.pop(tid, None)
