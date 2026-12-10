"""`operate` (spec SP4d3 §5.4, §5.6): `CAP-operate-01` (machine) and `CAP-operate-03` (person)."""

from __future__ import annotations

from typing import List

from aw import pointers
from aw.checks import Context, Finding
from aw.checks.deploy import Hold
from aw.formats.operate import DELIVERY_RESULT_SOURCE, DISMISS, NONE
from aw.formats.read import Item

FILE = "operational-feedback.md"
PREFIX = "OPS-"


def items(ctx: Context) -> List[Item]:
    parsed = ctx.parsed(FILE)
    if parsed.doc is None or parsed.error is not None:
        return []
    return [i for i in parsed.doc.items if i.id.startswith(PREFIX)]


def rollback_caused(item: Item) -> bool:
    return item.fields.get("Source", "").strip() == DELIVERY_RESULT_SOURCE


def operate_01(ctx: Context) -> List[Finding]:
    """Every item has a source the machine recorded: a stored signal, or the release result of a rollback."""
    parsed = ctx.parsed(FILE)
    if parsed.doc is None:
        return [] if parsed.missing else [Finding("CAP-operate-01", parsed.error or "không đọc được `%s`" % FILE, FILE)]
    out: List[Finding] = []
    from aw import operate as watching

    if watching.rolled_back(ctx) and not any(rollback_caused(i) for i in items(ctx)):
        out.append(Finding("CAP-operate-01", "bản phát hành đã bị hoàn tác ở `deploy`: ghi một mục `Source: %s`" % DELIVERY_RESULT_SOURCE, FILE))
    for item in items(ctx):
        source = item.fields.get("Source", "").strip()
        if source == DELIVERY_RESULT_SOURCE:
            continue
        why = pointers.resolve(source, ctx) if source.startswith("sig:") else "nguồn phải là con trỏ `sig:<lượt>.<id>` tới tín hiệu đã lưu, hay `%s`" % DELIVERY_RESULT_SOURCE
        if why is not None:
            out.append(Finding("CAP-operate-01", "%s: %s" % (item.id, why), FILE, item.line))
    return out


def undecided(ctx: Context) -> List[str]:
    return [i.id for i in items(ctx) if i.fields.get("Decision", NONE).strip() in ("", NONE)]


def operate_03(ctx: Context) -> List[Finding]:
    """Every item has the person's decision; a rollback-caused item is always new work."""
    out = [Finding("CAP-operate-03", "%s chưa có quyết định của người" % n, FILE) for n in undecided(ctx)]
    for item in items(ctx):
        if rollback_caused(item) and item.fields.get("Decision", "").split(":", 1)[0].strip() == DISMISS:
            out.append(Finding("CAP-operate-03", "%s là lỗi đã gây hoàn tác: luôn thành việc mới, không bỏ được" % item.id, FILE, item.line))
    return out


def holds(ctx: Context) -> List[Hold]:
    """What waits on the person: items without a decision."""
    waiting = undecided(ctx)
    if not waiting:
        return []
    asked = ["aw set %s Decision new-work|\"dismiss: <lý do>\"" % n for n in waiting]
    return [Hold("human", asked, "mục của `operate` còn chờ người quyết: %s" % ", ".join(waiting))]
