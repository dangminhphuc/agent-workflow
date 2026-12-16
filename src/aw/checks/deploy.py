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


def environment(doc: Doc) -> str:
    """Where the release goes; empty when `Environment` does not say."""
    found = doc.head.get("Environment", "").strip()
    return "" if found == "none" or unwritten(found) else found


def rollback_digest(ctx: Context) -> Optional[str]:
    """What the person confirms: `Release` and `## Rollback`, and for a release where it goes, as they are now."""
    doc = delivery(ctx)
    if doc is None:
        return None
    said = [doc.head.get("Release", ""), rollback_text(doc)]
    if release_word(doc) == "yes":  # not for `no`, so that a confirmation given before SP6a still holds
        said.append(environment(doc))
    return digest(json.dumps(said, ensure_ascii=False))


def _missing_commands(ctx: Context) -> List[str]:
    """The commands a release needs after the merge and the declaration of the work does not have. Asked before the
    merge: the declaration is read at the starting point, so a work cannot gain one later."""
    if ctx.declaration is None:
        return []
    declared = ctx.declaration.declaration
    found = (("release", declared.release_command()), ("signals", declared.signals_command()))
    return [name for name, command in found if command is None]


def _release_holds(ctx: Context, doc: Doc) -> List[Hold]:
    word = release_word(doc)
    if word == "yes":
        out: List[Hold] = []
        if not environment(doc):
            out.append(Hold("work", ["delivery"], "phát hành thì `delivery.md` ghi `Environment` (môi trường chạy): agent điền rồi `aw save delivery.md`"))
        missing = _missing_commands(ctx)
        if missing:
            said = ", ".join("`%s`" % n for n in missing)
            out.append(Hold("human", ["declaration"], "lời khai của việc này thiếu lệnh %s, cần cho `Release: yes`: khai trên nhánh đích, duyệt, rồi `aw sync` hay làm lại việc" % said))
        return out
    if word == "no" and ":" in doc.head.get("Release", "") and doc.head.get("Release", "").split(":", 1)[-1].strip():
        return []
    return [Hold("human", ["aw set head Release yes|\"no: <lý do>\""], "người quyết có phát hành không: chưa đặt `Release`")]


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
    out += _release_holds(ctx, doc)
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
    hopeless = word == "yes" and bool(_missing_commands(ctx))  # nothing to confirm while the release cannot be asked about
    if word in ("yes", "no") and not hopeless and not unwritten(rollback_text(doc)) and confirmed(ctx) is None:
        what = "đường lui của bản phát hành" if word == "yes" else "“không phát hành” và `## Rollback`"
        out.append(Hold("human", ["aw confirm rollback"], "người xác nhận %s trước khi merge (`CAP-deploy-03`)" % what))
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
    if "- Mismatch:" in text:
        return [Finding("CAP-deploy-04", "phiên bản đã merge khác phiên bản đã rà")]
    doc = delivery(ctx)
    if doc is None or release_word(doc) != "yes":
        return []
    from aw import operate

    if operate.released_at(ctx) is None and not operate.rolled_back(ctx):
        return [Finding("CAP-deploy-04", "chưa có kết quả phát hành đạt hay đã hoàn tác")]
    return []


def deploy_02(ctx: Context) -> List[Finding]:
    """The person who merged is the one who confirmed (the record of the merge names them); nothing to say before the merge."""
    from aw import records

    text = records.read(ctx.git, ctx.work.name, RESULT_FILE)
    record = confirmed(ctx)
    if text is None or record is None:
        return []
    return [] if "- Merged by: %s\n" % person(record) in text else [Finding("CAP-deploy-02", "`Merged by` không phải người đã xác nhận")]
