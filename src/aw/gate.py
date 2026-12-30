"""`aw gate` (spec SP14): whether the work of this branch may be merged, for a check on a pull request.

It is what `aw next` would answer, with nothing run and nothing written, asked of what is committed and of nothing
else: the loop stands at `deploy` and waits for the merge only. So the check has no rule of its own to fall behind.
Before that it looks at what the loop trusts on the machine of the person: that the tree is clean, that the files of
the work are those `state.json` records, and that no committed mark of a person is gone (from the start of the
history, not from a cache).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from aw import approvals, kept_records, loop, review
from aw.checks import Context
from aw.store import WorkDir, tampered

_LISTED = 10  # of each kind of problem
_SAID = {"directive": "có lời của người mà agent chưa xếp loại", "paused": "người cho tạm dừng", "cancelled": "người đã huỷ"}


@dataclass(frozen=True)
class Gate:
    """`problems` empty: open. `stage`, `step`: where the loop stands, when it was asked."""

    work: str
    commit: str
    problems: List[str]
    stage: Optional[str] = None
    step: Optional[str] = None
    round: Optional[int] = None  # of the review that was approved
    people: Dict[str, int] = field(default_factory=dict)  # name -> marks

    @property
    def open(self) -> bool:
        return not self.problems


def _some(found: List[str]) -> str:
    more = " (và %d mục khác)" % (len(found) - _LISTED) if len(found) > _LISTED else ""
    return ", ".join("`%s`" % x for x in found[:_LISTED]) + more


def _records(work: WorkDir, head: str, commit: Optional[str]) -> List[str]:
    """What makes the committed records of the work unfit to be read."""
    if commit is not None and commit != head:
        return ["commit đang đứng là %s, không phải %s của PR: PR từ một fork, hay nhánh vừa có commit mới" % (head[:12], commit[:12])]
    out: List[str] = []
    dirty = work.git.dirty()
    if dirty:
        out.append("có file chưa commit, mà cổng chỉ xét thứ đã commit: %s" % _some(dirty))
    changed = tampered(work)
    if changed:
        out.append("file của việc khác bản `aw save` đã ghi: %s" % _some(changed))
    lost = kept_records.check(work.git, work.rel)[0]
    if lost:
        out.append("mất %d dấu duyệt đã commit: %s" % (len(lost), _some([m.label() for m in lost])))
    return out


def look(work: WorkDir, factory: loop.ContextFactory, commit: Optional[str] = None) -> Gate:
    """The gate of `work` at `HEAD`; `commit`: the head of the pull request, which `HEAD` must be."""
    head = work.git.head("HEAD") or ""
    problems = _records(work, head, commit)
    if problems:
        return Gate(work.name, head, problems)
    step = loop.peek(factory)
    ctx: Context = factory()
    said = [] if _passed(step) else _why(step)
    marks = Counter(str(r.by.get("name", "?")) for r in ctx.records if r.kind != approvals.RULE)
    return Gate(work.name, head, said, step.stage, step.kind, review.approved(ctx), dict(marks))


def _passed(step: loop.Step) -> bool:
    """Nothing is left before the merge; or the merge is behind, and what is left comes after it."""
    if step.kind in loop.SAID:
        return False
    return step.kind == "done" or (step.stage == "deploy" and step.items == ["merge"]) or step.stage == "operate"


def _why(step: loop.Step) -> List[str]:
    who = {"human": "chờ người", "stuck": "kẹt, chờ người", "session": "chờ phiên agent khác", **_SAID}.get(step.kind, "chờ agent")
    return ["việc đang ở `%s`, %s: %s" % (step.stage, who, step.text)] + ["- %s" % item for item in step.items[:_LISTED]]


def text(gate: Gate) -> str:
    if not gate.open:
        return "cổng đóng: %s ở %s\n%s" % (gate.work, gate.commit[:12], "\n".join(gate.problems))
    people = ", ".join("%s %d" % pair for pair in sorted(gate.people.items()))
    return "cổng mở: %s ở %s\nlượt rà %s đã duyệt đúng bản này; dấu của người: %s" % (
        gate.work, gate.commit[:12], gate.round if gate.round is not None else "-", people or "không có"
    )


def as_json(gate: Gate) -> Dict[str, Any]:
    return {
        "format": "aw-gate/1", "work": gate.work, "commit": gate.commit, "open": gate.open, "problems": gate.problems,
        "stage": gate.stage, "step": gate.step, "round": gate.round, "people": gate.people,
    }
