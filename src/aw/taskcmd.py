"""The commands of tasks (spec SP4b2 §5.2, §5.3): `aw task start`, `done`, `record`."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from aw import approvals, evidence, loop, runner
from aw.checks import Context
from aw.checks.breakdown import MANUAL, TASKS_FILE, UNKNOWN_PROOF, proof_line, proof_of
from aw.commands import _typed, build, factory, refuse_held
from aw.console import Console, Refused, require_human
from aw.formats.read import Item
from aw.state import State
from aw.store import WorkDir, save_json, save_state
from aw.tasks import DONE, OPEN, OUTSIDE_SUBJECT, STAGE, WAITING, current, entries, items, outside, status

_OWN = "docs/aw/"
_PART_LINES = 20


def _ready(work: WorkDir) -> Context:
    stage = loop.current_stage(factory(work))
    if stage != STAGE:
        raise Refused("lệnh của task chỉ dùng ở stage `implement`; việc đang ở `%s`" % stage)
    return build(work)


def _saved(result: Any, what: str) -> None:
    if not result.ok:
        raise Refused("%s:\n%s" % (what, "\n".join(result.messages())))


def _set(work: WorkDir, tid: str, fields: Dict[str, Any], message: str) -> None:
    def change(state: State) -> None:
        entries(state)[tid] = {**entries(state).get(tid, {}), **fields}

    _saved(save_state(work, change, message), "không ghi được trạng thái task")


def describe(item: Item) -> str:
    return "%s — %s\n  Code: %s\n  Proof: %s" % (item.id, item.title, item.fields.get("Code", ""), item.fields.get("Proof", ""))


def start(work: WorkDir, tid: Optional[str]) -> str:
    """`aw task start [TSK-n]`: the next task, or a done one opened again (all those before it being done)."""
    refuse_held(work)
    ctx = _ready(work)
    plan = items(ctx)
    if not plan:
        raise Refused("chưa đọc được kế hoạch task (%s)" % ctx.parsed(TASKS_FILE).error)
    open_one = current(ctx)
    if open_one is not None:
        raise Refused("`%s` còn mở: `aw task done` (hay `aw task record %s` nếu cách chứng minh là kiểm tay) rồi mới mở task khác" % (open_one, open_one))
    order = [i.id for i in plan]
    if tid is None:
        todo = [t for t in order if status(ctx, t) != DONE]
        if not todo:
            raise Refused("mọi task đã xong; `aw next`")
        tid = todo[0]
    elif tid not in order:
        raise Refused("không có `%s` trong kế hoạch" % tid)
    else:
        before = order[: order.index(tid)]
        if any(status(ctx, t) != DONE for t in before):
            raise Refused("`%s` chưa mở được: task đứng trước nó chưa xong" % tid)
        if status(ctx, tid) != DONE and [t for t in order if status(ctx, t) != DONE][0] != tid:
            raise Refused("task kế phải là `%s`" % [t for t in order if status(ctx, t) != DONE][0])
    item = plan[order.index(tid)]
    broken = evidence.ensure_base(ctx)  # before the first line of code: the run at the starting commit (SP3b §5.10)
    _set(work, tid, {"status": OPEN, "last": None}, "aw: mở %s" % tid)
    said = "đã mở %s; làm trong phần mã của nó rồi `aw task done`" % describe(item)
    return said + ("\nchú ý: %s" % broken if broken else "")


def _dirty_code(ctx: Context) -> List[str]:
    return [p for p in ctx.git.dirty() if not p.startswith(_OWN)]


def _record_task(ctx: Context, work: WorkDir, tid: str, found: Dict[str, Any], fields: Dict[str, Any], message: str) -> None:
    saved = evidence.load(ctx, "task") or {}
    runs = dict(saved.get("tasks", {}))
    runs[tid] = {**runs.get(tid, {}), **found}

    def change(state: State) -> None:
        entries(state)[tid] = {**entries(state).get(tid, {}), **fields}

    result = save_json(work, evidence.TASK_FILE, {"format": evidence.FORMAT, "work": work.name, "tasks": runs}, message, change=change)
    _saved(result, "không ghi được bằng chứng task")


def _commit(ctx: Context, subject: str, paths: Sequence[str]) -> str:
    if not paths:
        head = ctx.git.head("HEAD")
        assert head is not None
        return head
    return ctx.git.commit(list(paths), subject)


def done(work: WorkDir) -> str:
    """`aw task done`: commit the code, check it is inside the task or declared, run the proof."""
    refuse_held(work)
    hand = [p for p in work.git.dirty() if p.startswith(_OWN)]
    if hand:
        raise Refused("file của quy trình sửa tay, chưa commit: %s; lưu bằng `aw save`" % ", ".join(hand[:5]))
    ctx = _ready(work)
    tid = current(ctx)
    files = _dirty_code(ctx)
    runner_commands(ctx)  # refused while the declaration is not approved
    if tid is None:
        if not files:
            raise Refused("không có task nào đang mở và không có file nào thay đổi")
        stray = outside(ctx, "none", files)
        if stray:
            raise Refused("file đổi khi không có task mở phải khai ở `Outside plan` (cột Task: none) rồi mới commit: %s" % ", ".join(stray))
        commit = _commit(ctx, OUTSIDE_SUBJECT, files)
        return "đã commit %d file ngoài task (%s)" % (len(files), commit[:12])
    item = next(i for i in items(ctx) if i.id == tid)
    if status(ctx, tid) == WAITING:
        raise Refused("`%s` đã commit, chờ người ghi bản kiểm tay: `aw task record %s`" % (tid, tid))
    stray = outside(ctx, tid, files)
    if stray:
        _set(work, tid, {"last": "undeclared"}, "aw: %s thiếu khai file ngoài phần mã" % tid)
        raise Refused(
            "file ngoài phần `Code` của %s chưa khai ở `Outside plan` (File, Task=%s, Reason): %s; khai rồi `aw save change.md`"
            % (tid, tid, ", ".join(stray))
        )
    proof = proof_of(item)
    line = None if proof == MANUAL else proof_line(ctx, proof)
    commit = _commit(ctx, "aw: %s — %s" % (tid, item.title), files)
    if line is None and proof != MANUAL:  # the code is kept; `breakdown` holds the plan until the line is right
        _set(work, tid, {"commit": commit, "last": UNKNOWN_PROOF}, "aw: %s có Proof không thuộc danh sách lệnh" % tid)
        raise Refused(
            "mã đã commit (%s), nhưng `Proof` của %s không thuộc danh sách lệnh `implement` trong lời khai: gọi `aw next`, "
            "engine đưa về `breakdown` để sửa dòng đó" % (commit[:12], tid)
        )
    fresh = build(work)
    version = fresh.git.change_version(commit)
    if line is None:
        _record_task(fresh, work, tid, {"commit": commit, "change_version": version}, {"status": WAITING, "commit": commit, "last": None}, "aw: %s chờ kiểm tay" % tid)
        return "đã commit %s (%s); cách chứng minh là kiểm tay: người chạy `aw task record %s`" % (tid, commit[:12], tid)
    command, argv = line
    assert fresh.declaration is not None
    ran = runner.execute(fresh.git.root, command, argv, fresh.declaration.declaration.masking(), git=fresh.git)
    runner.log(work, STAGE, ran)
    fresh = build(work)
    found = {"commit": commit, "change_version": version, "proof": ran.to_dict()}
    if ran.ok:
        _record_task(fresh, work, tid, found, {"status": DONE, "commit": commit, "change_version": version, "last": None}, "aw: %s xong" % tid)
        return "%s đạt cách chứng minh (%s)" % (tid, commit[:12])
    tries = int(entries(fresh.state).get(tid, {}).get("tries", 0)) + 1  # one more run of the proof: one more try
    _record_task(fresh, work, tid, found, {"status": OPEN, "commit": commit, "last": "proof", "tries": tries}, "aw: %s chưa đạt cách chứng minh" % tid)
    why = ran.problem or "mã thoát %s" % ran.exit_code
    bad = [n for n, s in (ran.tests or {}).items() if s in ("failure", "error")]
    raise Refused(
        "cách chứng minh của %s không đạt (%s)%s\n%s" % (tid, why, "; test hỏng: " + ", ".join(bad[:5]) if bad else "", ran.output.rstrip())
    )


def runner_commands(ctx: Context) -> List[Any]:
    if ctx.declaration is None:
        raise Refused(ctx.problems.get("declaration") or "chưa đọc được lời khai")
    return list(ctx.declaration.approved_or_raise().commands(STAGE))


def _lines(console: Console, label: str) -> str:
    console.write("%s; mỗi lần một dòng, dòng trống để kết." % label)
    lines: List[str] = []
    while True:
        line = console.ask("> ")
        if not line.strip():
            break
        lines.append(_typed(line, label))
        if len(lines) > _PART_LINES:
            raise Refused("%s dài quá %d dòng; chưa ghi gì" % (label, _PART_LINES))
    if not lines:
        raise Refused("%s rỗng; chưa ghi gì" % label)
    return "\n".join(lines)


def record(console: Console, work: WorkDir, tid: str) -> str:
    """`aw task record TSK-n`: the person who checked by hand says what they checked, saw, and why no test."""
    require_human(console)
    by = approvals.who(console, work.git)
    ctx = _ready(work)
    if status(ctx, tid) != WAITING:
        raise Refused("`%s` không chờ bản kiểm tay (task chờ: %s)" % (tid, current(ctx) or "không có"))
    item = next(i for i in items(ctx) if i.id == tid)
    console.write(describe(item))
    checked = _lines(console, "Bạn đã kiểm gì")
    saw = _lines(console, "Bạn thấy gì")
    why = _lines(console, "Vì sao không viết được test")
    fresh = build(work)
    head = fresh.git.head("HEAD")
    assert head is not None
    manual = {
        "by": by,
        "kind": "person",
        "checked": checked,
        "saw": saw,
        "why_no_test": why,
        "at": runner.now(),
        "change_version": fresh.git.change_version(head),
    }
    _record_task(fresh, work, tid, {"manual": manual}, {"status": DONE, "last": None}, "aw: người ghi kiểm tay %s" % tid)
    return "đã ghi bản kiểm tay của %s; agent gọi `aw next`" % tid
