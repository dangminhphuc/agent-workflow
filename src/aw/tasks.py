"""Tasks of `implement` (spec SP4b2 §5.2, §5.3): the order of work, the commit of the code of a task, the
proof run by the machine, the manual record by a person. The state of a task is in `state.json` (INV-003),
what the machine saw in `evidence/task.json`; the plan file never holds either."""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence

from aw.checks import Context
from aw.checks.breakdown import TASKS_FILE, _patterns
from aw.checks.design import DESIGN_FILE
from aw.checks.require import REQUIREMENTS_FILE
from aw.declaration import pattern_regex
from aw.formats.read import Item
from aw.state import State
from aw.text import nfc, set_digest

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


def _linked(ctx: Context, item: Item) -> Dict[str, str]:
    """The digest of each block of the requirements and the design that the task serves or is based on."""
    refs = [r.strip().strip("`") for key in ("Serves", "Based on") for r in str(item.fields.get(key, "")).split(",")]
    found: Dict[str, str] = {}
    for rel in (REQUIREMENTS_FILE, DESIGN_FILE):
        doc = ctx.parsed(rel).doc
        if doc is None:
            continue
        for ref in refs:
            block = doc.item(ref) if ref else None
            if block is not None:
                found["l:" + ref] = set_digest({"title": block.title, "body": block.body, **{"f:" + k: str(v) for k, v in block.fields.items()}})
    return found


def plan_digests(ctx: Context) -> Dict[str, str]:
    """task id -> the digest of the task as the plan has it now (its title and fields) and of the blocks of the
    requirements and the design it serves or rests on (spec SP4b2 §5.3: a block it rests on changed, it is not proved)."""
    return {
        i.id: set_digest({"title": i.title, "body": i.body, **{"f:" + k: str(v) for k, v in i.fields.items()}, **_linked(ctx, i)})
        for i in items(ctx)
    }


def stale(ctx: Context) -> List[str]:
    """Tasks whose entry in the plan changed (or went) since the engine last saw the plan; none before the
    first look. These go back to `todo`: the proof they have was for another task (spec SP4b2 §5.3)."""
    seen = ctx.state.other.get("tasks_seen")
    if not isinstance(seen, dict) or not isinstance(seen.get("items"), dict):
        return []
    now = plan_digests(ctx)
    kept = entries(ctx.state)
    return sorted(tid for tid in kept if tid in seen["items"] and seen["items"][tid] != now.get(tid) or tid not in now)


def seen_plan(ctx: Context) -> bool:
    """Whether the plan as it is now is the one the engine last saw."""
    seen = ctx.state.other.get("tasks_seen")
    return isinstance(seen, dict) and seen.get("plan") == ctx.work.version("task-plan")


def observe(state: State, ctx: Context) -> None:
    """Record the plan as seen and put the stale tasks back to `todo`."""
    reset(state, stale(ctx))
    state.other["tasks_seen"] = {"plan": ctx.work.version("task-plan"), "items": plan_digests(ctx)}
