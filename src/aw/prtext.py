"""The title and the words of the pull request of a work (spec SP25 §5.6), put together by the engine out of what the
person approved. The agent writes nothing for it: all of this already stands in `docs/aw/<work>/` of the branch."""

from __future__ import annotations

from typing import List

from aw import machine_runs, review
from aw.checks import Context
from aw.checks import deploy as deploy_checks
from aw.formats.read import Item
from aw.pending import VERDICT

TITLE_LIMIT = 200  # characters
BODY_LIMIT = 20000
_REQUIREMENTS = "requirements.md"


def _requirements(ctx: Context) -> List[Item]:
    doc = ctx.parsed(_REQUIREMENTS).doc
    return [item for item in doc.items if item.id.startswith("REQ-")] if doc is not None else []


def title(ctx: Context) -> str:
    """The first requirement, and how many others there are; the name of the work when none can be read."""
    found = _requirements(ctx)
    if not found:
        return ctx.work.name
    more = " (+%d yêu cầu)" % (len(found) - 1) if len(found) > 1 else ""
    room = TITLE_LIMIT - len(more)
    first = " ".join(found[0].title.split())
    return (first if len(first) <= room else first[: room - 1] + "…") + more


def _wanted(ctx: Context) -> List[str]:
    number = review.approved(ctx)
    report = review.doc(ctx, number) if number is not None else None
    rows = report.tables.get("Verdicts", []) if report is not None else []
    verdicts = {row.get("Requirement", ""): row.get("Verdict", "") for row in rows}
    out: List[str] = []
    for item in _requirements(ctx):
        said = VERDICT.get(verdicts.get(item.id, ""), "chưa có phán quyết")
        out.append("- **%s — %s**: %s" % (item.id, " ".join(item.title.split()), said.replace("! ", "")))
        out += ["  " + line.rstrip() for line in item.subsections.get("Criteria", "").splitlines() if line.strip()]
    return out


def _ran(ctx: Context) -> List[str]:
    number = review.approved(ctx)
    report = review.doc(ctx, number) if number is not None else None
    out = []
    for row in report.tables.get("Machine results", []) if report is not None else []:
        result = "đạt" if row.get("Result") == machine_runs.PASS else row.get("Result", "")
        detail = row.get("Detail", "").strip()
        out.append("- %s: %s%s" % (row.get("Kind", ""), result, " (%s)" % detail if detail not in ("", "none") else ""))
    return out or ["Báo cáo rà không có dòng nào của máy."]


def _by_yourself(ctx: Context) -> List[str]:
    declaration = ctx.declaration.declaration if ctx.declaration is not None else None
    found = [c for stage in ("implement", "verify") for c in declaration.commands(stage)] if declaration is not None else []
    runs = [c.argv_text[:-2].rstrip() if c.argv_text.endswith(" *") else c.argv_text for c in found if c.kind in ("test", "e2e")]
    return ["```", *dict.fromkeys(runs), "```"] if runs else ["Lời khai của repo không có lệnh test."]


def _release(ctx: Context) -> List[str]:
    doc = deploy_checks.delivery(ctx)
    if doc is None:
        return ["Chưa có `delivery.md`."]
    if deploy_checks.release_word(doc) == "yes":
        said = "Có phát hành, ở: %s" % (deploy_checks.environment(doc) or "chưa ghi")
    else:
        said = "Không phát hành: %s" % (doc.head.get("Release", "").partition(":")[2].strip() or "không ghi lý do")
    return [said, "", "Đường lui:", "", *deploy_checks.rollback_text(doc).splitlines()]


def _section(name: str, lines: List[str]) -> str:
    return "## %s\n\n%s\n" % (name, "\n".join(lines))


def body(ctx: Context) -> str:
    """Five sections. Too long: the requirements give way from their end, then whatever is last."""
    wanted = _wanted(ctx) or ["Không đọc được yêu cầu nào."]
    number = review.approved(ctx)
    report = "Báo cáo rà: `%s/%s`" % (ctx.work.rel, review.path(number)) if number is not None else "Hồ sơ: `%s`" % ctx.work.rel
    rest = "\n".join(
        (
            _section("Máy đã chạy", _ran(ctx)),
            _section("Tự kiểm", _by_yourself(ctx)),
            _section("Phát hành", _release(ctx)),
            _section("Đọc thêm", [report]),
        )
    )
    whole = _section("Yêu cầu", wanted) + "\n" + rest
    if len(whole) <= BODY_LIMIT:
        return whole
    kept = list(wanted)
    while kept:
        kept.pop()
        left = "… và %d dòng nữa ở `%s/%s`" % (len(wanted) - len(kept), ctx.work.rel, _REQUIREMENTS)
        whole = _section("Yêu cầu", [*kept, left]) + "\n" + rest
        if len(whole) <= BODY_LIMIT:
            return whole
    end = "\n… lời dài quá nên bị cắt; đọc tiếp ở `%s`\n" % ctx.work.rel
    return whole[: whole.rfind("\n", 0, BODY_LIMIT - len(end))] + "\n" + end
