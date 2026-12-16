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

    # an item the person rolled back for is already the item of that rollback (SP6a §4.6)
    covered = any(rollback_caused(i) or i.fields.get("Rollback", NONE).strip() == "yes" for i in items(ctx))
    if watching.rolled_back(ctx) and not covered:
        out.append(Finding("CAP-operate-01", "bản phát hành đã bị hoàn tác ở `deploy`: ghi một mục `Source: %s`" % DELIVERY_RESULT_SOURCE, FILE))
    from aw import release

    reported = {r.get("at") for r in release.reports(ctx) if r.get("status") == "rolled-back"}
    for item in items(ctx):
        at = item.fields.get("Rolled back at", NONE).strip()
        if at not in ("", NONE) and at not in reported:
            out.append(Finding("CAP-operate-01", "%s: `Rolled back at` chỉ máy ghi từ báo cáo phát hành; để `none`" % item.id, FILE, item.line))
        source = item.fields.get("Source", "").strip()
        if source == DELIVERY_RESULT_SOURCE:
            if not watching.rolled_back(ctx):
                out.append(Finding("CAP-operate-01", "%s: nguồn `%s` chỉ dùng khi bản phát hành đã bị hoàn tác ở `deploy`" % (item.id, DELIVERY_RESULT_SOURCE), FILE, item.line))
            continue
        why = pointers.resolve(source, ctx) if source.startswith("sig:") else "nguồn phải là con trỏ `sig:<lượt>.<id>` tới tín hiệu đã lưu, hay `%s`" % DELIVERY_RESULT_SOURCE
        if why is not None:
            out.append(Finding("CAP-operate-01", "%s: %s" % (item.id, why), FILE, item.line))
    return out


def _bound(ctx: Context, item: Item, name: str) -> bool:
    """The newest word of the person on `<item>.<name>` was said about the item as it is now."""
    from aw import approvals, operate as watching

    target, key = "operational-feedback:%s" % item.id, "%s.%s" % (item.id, name)
    said = [r for r in approvals.by_time(ctx.records) if r.kind == "set" and r.target == target and isinstance(r.extra.get("values"), dict) and key in r.extra["values"]]
    return bool(said) and said[-1].extra.get("content") == watching.content_digest(item)


def undecided(ctx: Context) -> List[str]:
    """Items waiting for the person: no decision, or one said about an item that has changed since."""
    out: List[str] = []
    for item in items(ctx):
        decision = item.fields.get("Decision", NONE).strip()
        rollback = item.fields.get("Rollback", NONE).strip()
        if decision in ("", NONE) or not _bound(ctx, item, "Decision") or (rollback not in ("", NONE) and not _bound(ctx, item, "Rollback")):
            out.append(item.id)
    return out


def operate_03(ctx: Context) -> List[Finding]:
    """Every item has the person's decision; a rollback-caused item is always new work."""
    out = [Finding("CAP-operate-03", "%s chưa có quyết định của người" % n, FILE) for n in undecided(ctx)]
    for item in items(ctx):
        dismissed = item.fields.get("Decision", "").split(":", 1)[0].strip() == DISMISS
        if dismissed and rollback_caused(item):
            out.append(Finding("CAP-operate-03", "%s là lỗi đã gây hoàn tác: luôn thành việc mới, không bỏ được" % item.id, FILE, item.line))
        elif dismissed and item.fields.get("Rollback", NONE).strip() == "yes":
            out.append(Finding("CAP-operate-03", "%s: người đã quyết hoàn tác thì mục luôn thành việc mới, không bỏ được" % item.id, FILE, item.line))
    return out


def holds(ctx: Context) -> List[Hold]:
    """What waits on the person: items without a decision."""
    waiting = undecided(ctx)
    if not waiting:
        return []
    asked = ["aw set %s Decision new-work|\"dismiss: <lý do>\"" % n for n in waiting]
    return [Hold("human", asked, "mục của `operate` còn chờ người quyết: %s" % ", ".join(waiting))]
