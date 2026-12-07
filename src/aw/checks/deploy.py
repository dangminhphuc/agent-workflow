"""The gate of `deploy` (spec SP4c2 §5.2): what stands between an approved report and the person's merge.

`holds` lists, in the order they are met, what is not so yet, each with who has to act: `work` (the agent),
`human`. The loop gives the first of them as the step; the registry gives them as findings of `CAP-deploy-01`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List, Optional

from aw import approvals, comments, review, target
from aw.checks import Context, Finding
from aw.formats.read import Doc
from aw.text import digest

DELIVERY_FILE = "delivery.md"
RESULT_FILE = "delivery-result.md"
ROLLBACK_TARGET = "delivery:rollback"
_CODE = "CAP-deploy-01"


@dataclass(frozen=True)
class Hold:
    kind: str  # "work" or "human"
    items: List[str]
    text: str


def delivery(ctx: Context) -> Optional[Doc]:
    parsed = ctx.parsed(DELIVERY_FILE)
    return parsed.doc if parsed.error is None else None


def rollback_text(doc: Doc) -> str:
    section = doc.sections.get("Rollback")
    return (section.body if section is not None else "").strip()


def unwritten(text: str) -> bool:
    return not text or text.startswith("TODO")


def release_word(doc: Doc) -> str:
    return doc.head.get("Release", "none").split(":", 1)[0].strip()


def rollback_digest(ctx: Context) -> Optional[str]:
    """What the person confirms: `Release` and `## Rollback`, as they are now."""
    doc = delivery(ctx)
    if doc is None:
        return None
    return digest(json.dumps([doc.head.get("Release", ""), rollback_text(doc)], ensure_ascii=False))


def confirmed(ctx: Context) -> Optional[approvals.Record]:
    wanted = rollback_digest(ctx)
    return None if wanted is None else approvals.valid(ctx.records, ROLLBACK_TARGET, wanted, ("confirm",))


def person(record: approvals.Record) -> str:
    by = record.by
    return "%s <%s>" % (by.get("name", ""), by.get("email", ""))


def _report_holds(ctx: Context) -> List[Hold]:
    number = review.approved(ctx)
    report = review.doc(ctx, number) if number is not None else None
    if number is None or report is None or report.head.get("Merge verdict") != "merge":
        return [Hold("work", ["review-report"], "báo cáo rà chưa được duyệt hay không nói `merge`: gọi `aw next` để quay về `verify`")]
    reviewed = report.head.get("Change version", "")
    head = ctx.git.head("HEAD")
    if head is None or ctx.git.change_version(head) != reviewed:
        return [Hold("work", ["change"], "phiên bản thay đổi đã khác bản đã rà (%s): mở lại `verify` để rà lại" % reviewed)]
    return []


def holds(ctx: Context) -> List[Hold]:
    """Everything not met yet before the person may merge; empty when the gate is open."""
    doc = delivery(ctx)
    if doc is None:
        return [Hold("work", ["delivery"], "chưa có `delivery.md` hợp lệ: agent soạn rồi `aw save delivery.md`")]
    out: List[Hold] = []
    if unwritten(rollback_text(doc)):
        out.append(Hold("work", ["delivery"], "`## Rollback` của `delivery.md` chưa viết: ghi “không phát hành” và lý do đề xuất"))
    word = release_word(doc)
    if word == "yes":
        out.append(Hold("human", ["Release"], "`Release: yes` chưa làm, thuộc SP6; đặt `Release` là `no: <lý do>` hay chờ SP6"))
    elif word != "no" or not doc.head.get("Release", "").split(":", 1)[-1].strip() or ":" not in doc.head.get("Release", ""):
        out.append(Hold("human", ["aw set head Release \"no: <lý do>\""], "người quyết có phát hành không: chưa đặt `Release`"))
    out += _report_holds(ctx)
    found = target.refresh(ctx, fetch=False)
    if target.behind(ctx, found):
        out.append(Hold("work", ["aw sync"], "nhánh đích `%s` đã đi tiếp: chạy `aw sync`" % target.name(ctx)))
    agent = comments.unclassified(ctx) + comments.unreplied(ctx)
    if agent:
        out.append(Hold("work", agent, "góp ý PR: agent điền `Author`, `Link`, `Location`, `Proposed`, và `Reply` cho góp ý `reply`; `aw save comments.md`"))
    asked = comments.undecided(ctx) + comments.open_fixes(ctx)
    if asked:
        items = ["aw set %s Decision fix|reply|\"skip: <lý do>\"" % c for c in comments.undecided(ctx)] + comments.open_fixes(ctx)
        out.append(Hold("human", items, "góp ý PR còn chờ người quyết, hay quyết `fix` mà chưa xong"))
    if word == "no" and not unwritten(rollback_text(doc)) and confirmed(ctx) is None:
        out.append(Hold("human", ["aw confirm rollback"], "người xác nhận “không phát hành” và `## Rollback` trước khi merge (`CAP-deploy-03`)"))
    return out


def gate_problems(ctx: Context) -> List[Finding]:
    """`CAP-deploy-01`: the merge is not for now."""
    return [Finding(_CODE, h.text) for h in holds(ctx)]


def deploy_03(ctx: Context) -> List[Finding]:
    """The person confirmed `Release` and `## Rollback` as they are now."""
    return [] if confirmed(ctx) is not None else [Finding("CAP-deploy-03", "chưa có xác nhận còn hiệu lực: `aw confirm rollback`")]


def deploy_04(ctx: Context) -> List[Finding]:
    """The result of the merge is on the records branch and says the merged version is the reviewed one."""
    from aw import records

    name = ctx.work.name
    if not records.pushed(ctx.git, name, RESULT_FILE, fetch=False):
        return [Finding("CAP-deploy-04", "kết quả merge chưa ghi lên `%s`" % records.RECORDS_BRANCH)]
    text = records.read(ctx.git, name, RESULT_FILE) or ""
    return [Finding("CAP-deploy-04", "phiên bản đã merge khác phiên bản đã rà")] if "- Mismatch:" in text else []


def deploy_02(ctx: Context) -> List[Finding]:
    """The person who merged is the one who confirmed (the record of the merge names them); nothing to say before the merge."""
    from aw import records

    text = records.read(ctx.git, ctx.work.name, RESULT_FILE)
    record = confirmed(ctx)
    if text is None or record is None:
        return []
    return [] if "- Merged by: %s\n" % person(record) in text else [Finding("CAP-deploy-02", "`Merged by` không phải người đã xác nhận")]
