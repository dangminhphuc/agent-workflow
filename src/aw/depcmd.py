"""The person and a new dependency that points to no decision (spec SP4b2 §5.8; CAP-implement-10, 11)."""

from __future__ import annotations

import re
from typing import Tuple

from aw import approvals
from aw.checks import Context, implement
from aw.console import Console, Refused, require_human
from aw.store import WorkDir, save_record

DEP = re.compile(r"dep:[a-z0-9]+(?:-[a-z0-9]+)*")


def _target(work: WorkDir, target: str) -> Tuple[Context, str, str, str]:
    from aw.commands import build

    ctx = build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    name = target[len("dep:") :]
    found = implement.deps_needing_people(ctx).get(name)
    if found is None:
        raise Refused("`%s` không phải phụ thuộc mới đang chờ người (không có dòng ở `New dependencies`, hay đã trỏ một quyết định)" % target)
    return ctx, name, found[0], found[1]


def _show(console: Console, name: str, version: str, reason: str) -> None:
    from aw.packages import shown_text

    console.write("phụ thuộc mới `%s` (phiên bản ghi ở file khai: %s)\nlý do của agent: %s" % (name, shown_text(version) or "không ghi", shown_text(reason)))


def confirm(console: Console, work: WorkDir, target: str) -> str:
    """`aw confirm dep:<tên>`: the person agrees to the dependency, its version in the file and the reason."""
    require_human(console)
    approvals.identity(work.git)
    ctx, name, version, reason = _target(work, target)
    if implement.dep_state(ctx, name, version, reason) == "confirmed":
        return "`%s` đã được xác nhận cho đúng tên, phiên bản và lý do này; không có gì để xác nhận" % target
    _show(console, name, version, reason)
    console.write("\nXác nhận phụ thuộc `%s`" % name)
    by = approvals.confirm(console, work.git)
    from aw.commands import build

    fresh = build(work)
    if implement.deps_needing_people(fresh).get(name) != (version, reason):
        raise Refused("phụ thuộc hay lý do đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh")
    found = approvals.record(
        "confirm", target, implement.dep_digest(work.name, name, version, reason), by, after=approvals.newest_at(fresh.records, target)
    )
    saved = save_record(work, found, "aw: người xác nhận %s" % target)
    if not saved.ok:
        raise Refused("không ghi được dấu:\n%s" % "\n".join(saved.messages()))
    return "đã xác nhận `%s`; agent gọi `aw next`" % target


def reject(console: Console, work: WorkDir, target: str, reason: str) -> str:
    """`aw reject dep:<tên> <lý do>`: the agent drops or replaces the dependency, or writes the reason again."""
    from aw.commands import _typed, build

    require_human(console)
    approvals.identity(work.git)
    why = _typed(reason, "lý do")
    ctx, name, version, agent_reason = _target(work, target)
    _show(console, name, version, agent_reason)
    console.write("\nTừ chối `%s`, lý do: %s" % (target, why))
    by = approvals.confirm(console, work.git)
    fresh = build(work)
    if implement.deps_needing_people(fresh).get(name) != (version, agent_reason):
        raise Refused("phụ thuộc hay lý do đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh")
    found = approvals.record(
        "reject", target, implement.dep_digest(work.name, name, version, agent_reason), by, note=why, after=approvals.newest_at(fresh.records, target)
    )
    saved = save_record(work, found, "aw: người từ chối %s" % target)
    if not saved.ok:
        raise Refused("không ghi được dấu:\n%s" % "\n".join(saved.messages()))
    return "đã từ chối `%s`; agent bỏ hay thay phụ thuộc, hay viết lại lý do (`aw next`)" % target
