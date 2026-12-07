"""The target branch of a work and whether the work's branch holds its head (spec SP4c2 §5.3)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from aw.checks import Context
from aw.work import _last_fetch, target_refs


@dataclass(frozen=True)
class Fetched:
    """`head`: the commit to compare with (None: there is none); `error`: why the fetch did not work;
    `last_fetch`: when the repo last fetched, as text; `fetched`: this call fetched."""

    head: Optional[str]
    error: Optional[str] = None
    last_fetch: Optional[str] = None
    fetched: bool = False


def name(ctx: Context) -> Optional[str]:
    """`Target` of the work item, else what `aw start` recorded."""
    parsed = ctx.parsed("work-item.md")
    value = parsed.doc.head.get("Target") if parsed.doc is not None else None
    if not value or value == "TODO":
        value = ctx.state.other.get("target")
    return value if isinstance(value, str) and value else None


def ref(ctx: Context) -> Optional[str]:
    """The full ref to read the head of the target from: origin's when the repo has it, else the local branch."""
    target = name(ctx)
    if target is None:
        return None
    found = target_refs(ctx.git, target)
    if found and ctx.git.has_origin():  # a branch only here is not what the others see: it is not "the target" yet
        found = [r for r in found if r.startswith("refs/remotes/origin/")]
    return found[-1] if found else None


def _when(ctx: Context) -> Optional[str]:
    seconds = _last_fetch(ctx.git)
    if seconds is None:
        return None
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def refresh(ctx: Context, fetch: bool = True) -> Fetched:
    """Fetch the target from `origin` (when there is one and `fetch`), then read its head.

    A fetch that fails leaves the ref that is there; `error` says why. No `origin`: the local branch is read.
    """
    target = name(ctx)
    if target is None:
        return Fetched(None, "việc chưa ghi nhánh đích (`Target` ở `work-item.md`)")
    error: Optional[str] = None
    fetched = False
    if fetch and ctx.git.has_origin():
        error = ctx.git.fetch(target)
        fetched = error is None
    found = ref(ctx)
    head = ctx.git.head(found) if found is not None else None
    if head is None and error is None:
        error = "không thấy nhánh đích `%s` ở repo này" % target
    return Fetched(head, error, _when(ctx), fetched)


def behind(ctx: Context, found: Fetched) -> bool:
    """The branch of the work does not hold the head of the target."""
    if found.head is None:
        return False
    here = ctx.git.head("HEAD")
    return here is not None and not ctx.git.is_ancestor(found.head, here)
