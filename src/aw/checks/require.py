"""The checks of `require` (spec SP4a §5.3; capabilities in `interface/stages/01-require.md`).

An answer to `Q-n` is the record that the person's `aw answer` makes: kind `set`, target `Q-n`,
digest of the part `Q-n` of `open-questions.md` with the answer in it, `extra` with `artifact:
open-questions`, `values: {"Q-n.Answer": …}` and `differs` (spec SP3a §5.7). It is in force when it
is the newest `set`/`reject` of that target by `at` and its digest is that of the part now.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Set

from aw import approvals, measure
from aw.checks import Context, Finding, approval_problem, need
from aw.formats import source_path
from aw.formats.read import HEAD, Doc, Item
from aw.formats.requirements import NONE, QUESTION_LEVELS, RISK_LEVELS
from aw.pointers import SOURCE, resolve, shown, split_list
from aw.store import WORK_ITEM_FILE

REQUIREMENTS_FILE = "requirements.md"
QUESTIONS_FILE = "open-questions.md"
ANSWER_KINDS = ("set", "reject")
_NUMBER = re.compile(r"[1-9][0-9]{0,5}")
_SAID = re.compile(r"(?:Q|DIR)-[1-9][0-9]{0,8}")
_REFUSE = re.compile(r"(?:từ chối|refuse)(?=$|[\s,;:.—–-])", re.IGNORECASE)
_BLANK = ("", NONE, "TODO")
_FOUR = ("Change", "Missed by", "Why", "Proposal")
_JOB_KINDS = {"refactor": ("preserve", "restructure"), "perf": ("preserve", "restructure", "performance")}


def _items(doc: Doc, prefix: str) -> List[Item]:
    return [i for i in doc.items if i.id.startswith(prefix + "-")]


def _blank(value: Optional[str]) -> bool:
    return value is None or value.strip() in _BLANK


def effective_risk(doc: Doc) -> Optional[str]:
    """The risk of the work: `Risk` once the person set it, else the one the agent proposed."""
    risk = doc.head.get("Risk")
    if risk in RISK_LEVELS:
        return risk
    proposed = doc.head.get("Proposed risk")
    return proposed if proposed in RISK_LEVELS else None


def _pointed(doc: Doc) -> Set[str]:
    """Every pointer of the `Sources` of every `REQ`."""
    return {p for item in _items(doc, "REQ") for p in split_list(item.fields.get("Sources", ""))}


def answer_record(ctx: Context, questions: Doc, item: Item) -> Optional[approvals.Record]:
    """The person's answer to `item` in force over the part as it is now; None when there is none."""
    return approvals.valid(ctx.records, item.id, questions.parts[item.id], ANSWER_KINDS)


def require_01(ctx: Context) -> List[Finding]:
    """Each `REQ` points at a paragraph, a question or a directive, every pointer resolves, and it has a criterion."""
    code = "CAP-require-01"
    doc, findings = need(ctx, REQUIREMENTS_FILE, code)
    if doc is None:
        return findings
    for item in _items(doc, "REQ"):
        where = (REQUIREMENTS_FILE, item.field_lines.get("Sources", item.line))
        entries = split_list(item.fields.get("Sources", ""))
        if all(not e or e == NONE for e in entries):
            findings.append(Finding(code, "`%s` không trỏ tới đoạn nguồn, câu hỏi hay chỉ đạo nào" % item.id, *where))
        for entry in entries:
            if not entry:
                findings.append(Finding(code, "`Sources` của `%s` có con trỏ rỗng (thừa dấu phẩy)" % item.id, *where))
            elif not (SOURCE.fullmatch(entry) or _SAID.fullmatch(entry)):
                findings.append(
                    Finding(
                        code,
                        "`%s` trỏ tới `%s`: chỉ được trỏ tới một đoạn (`src:<nguồn>.<đoạn>`), câu hỏi (`Q-n`) hay chỉ đạo (`DIR-n`)"
                        % (item.id, shown(entry)),
                        *where,
                    )
                )
            else:
                error = resolve(entry, ctx)
                if error is not None:
                    findings.append(Finding(code, "con trỏ `%s` của `%s` không giải được: %s" % (entry, item.id, error), *where))
        wanted = item.fields.get("Target")
        if wanted is not None and measure.target(wanted) is None:
            message = "`Target` của `%s` phải là `<metric> <= <số> <đơn vị>` hay `>=`" % item.id
            findings.append(Finding(code, message, REQUIREMENTS_FILE, item.field_lines.get("Target", item.line)))
        criteria = [line.strip() for line in item.subsections.get("Criteria", "").split("\n")]
        if all(line.lstrip("-* ").strip() in _BLANK for line in criteria):
            findings.append(Finding(code, "`%s` không có tiêu chí chấp nhận nào ở `### Criteria`" % item.id, REQUIREMENTS_FILE, item.line))
    return findings


def require_03(ctx: Context) -> List[Finding]:
    """Each question has an assumption and exactly one of the three levels."""
    code = "CAP-require-03"
    doc, findings = need(ctx, QUESTIONS_FILE, code)
    if doc is None:
        return findings
    for item in _items(doc, "Q"):
        if item.fields.get("Level") not in QUESTION_LEVELS:
            levels = ", ".join("`%s`" % v for v in QUESTION_LEVELS)
            findings.append(Finding(code, "`%s` phải có `Level` đúng một trong %s" % (item.id, levels), QUESTIONS_FILE, item.line))
        if _blank(item.fields.get("Assumption")):
            findings.append(Finding(code, "`%s` không ghi giả định đang tạm dùng" % item.id, QUESTIONS_FILE, item.line))
    return findings


def require_03_answered(ctx: Context) -> List[Finding]:
    """Every `blocking` question has the person's answer."""
    code = "CAP-require-03"
    doc, findings = need(ctx, QUESTIONS_FILE, code)
    if doc is None:
        return findings
    for item in _items(doc, "Q"):
        if item.fields.get("Level") == "blocking" and _blank(item.fields.get("Answer")):
            findings.append(
                Finding(code, "câu `blocking` `%s` chưa có câu trả lời: người chạy `aw answer %s`" % (item.id, item.id), QUESTIONS_FILE, item.line)
            )
    return findings


def human_fields(ctx: Context, doc: Doc, rel: str, code: str, names: Sequence[str]) -> List[Finding]:
    """The † fields `names` hold what the person recorded (or their default without a record), and no
    item holding a recorded value is gone."""
    values = approvals.human_values(ctx.records, doc)
    findings: List[Finding] = []
    owners: Dict[str, Dict[str, str]] = {HEAD: doc.head, **{i.id: i.fields for i in doc.items}}
    specs = [(HEAD, f) for f in doc.spec.head] + [(s.prefix, f) for s in doc.spec.items for f in s.fields]
    for owner, fields in owners.items():
        for scope, spec in specs:
            if not spec.human or spec.name not in names or spec.name not in fields:
                continue
            if (scope == HEAD) != (owner == HEAD) or (scope != HEAD and not owner.startswith(scope + "-")):
                continue
            expected = values.get("%s.%s" % (owner, spec.name), spec.default)
            if fields[spec.name] != expected:
                findings.append(
                    Finding(code, "`%s` của `%s` khác giá trị người đã ghi bằng lệnh `aw`" % (spec.name, owner), rel)
                )
    defaults = {spec.name: spec.default for _, spec in specs if spec.human}
    for key, value in sorted(values.items()):
        owner, _, name = key.rpartition(".")
        if name in names and owner not in owners and value != defaults.get(name):
            findings.append(Finding(code, "`%s` giữ `%s` do người ghi mà đã bị xoá; khôi phục nó" % (owner, name), rel))
    return findings


def require_04_alerts(ctx: Context) -> List[Finding]:
    """Each `ALERT` names a paragraph that is there, for the person to read it."""
    code = "CAP-require-04"
    doc, findings = need(ctx, REQUIREMENTS_FILE, code)
    if doc is None:
        return findings
    for item in _items(doc, "ALERT"):
        pointer = item.fields.get("Paragraph", "")
        error = resolve(pointer, ctx) if SOURCE.fullmatch(pointer) else "phải là con trỏ đoạn `src:<nguồn>.<đoạn>`"
        if error is not None:
            findings.append(Finding(code, "`%s` trỏ tới đoạn không có: %s" % (item.id, error), REQUIREMENTS_FILE, item.line))
    return findings


def require_04(ctx: Context) -> List[Finding]:
    """The person answered every `blocking` question (answers in force), resolved every `ALERT`, set
    the risk if at all with their own command, and approved `requirements` as it is now."""
    code = "CAP-require-04"
    findings: List[Finding] = []
    questions, found = need(ctx, QUESTIONS_FILE, code)
    findings += found
    if questions is not None:
        for item in _items(questions, "Q"):
            if item.fields.get("Level") == "blocking" and answer_record(ctx, questions, item) is None:
                findings.append(
                    Finding(code, "câu `blocking` `%s` không có câu trả lời của người còn hiệu lực" % item.id, QUESTIONS_FILE, item.line)
                )
        findings += human_fields(ctx, questions, QUESTIONS_FILE, code, ("Answer",))
    doc, found = need(ctx, REQUIREMENTS_FILE, code)
    findings += found
    if doc is not None:
        for item in _items(doc, "ALERT"):
            if _blank(item.fields.get("Resolution")):
                findings.append(
                    Finding(code, "người chưa xử lý lời báo `%s` (`Resolution`)" % item.id, REQUIREMENTS_FILE, item.line)
                )
        findings += human_fields(ctx, doc, REQUIREMENTS_FILE, code, ("Risk", "Resolution"))
    problem = approval_problem(ctx, "requirements")
    if problem is not None:
        findings.append(Finding(code, problem + ": người chạy `aw approve requirements`", REQUIREMENTS_FILE))
    return findings


def require_06(ctx: Context) -> List[Finding]:
    """Each paragraph of every source of the work item is pointed at by a `REQ` or out of scope with a reason."""
    code = "CAP-require-06"
    doc, findings = need(ctx, REQUIREMENTS_FILE, code)
    item, found = need(ctx, WORK_ITEM_FILE, code)
    findings += found
    if doc is None or item is None:
        return findings
    covered = _pointed(doc)
    for row in doc.tables.get("Out of scope", []):
        pointer, reason = row.get("Paragraph", ""), row.get("Reason", "")
        error = resolve(pointer, ctx) if SOURCE.fullmatch(pointer) else "phải là con trỏ đoạn `src:<nguồn>.<đoạn>`"
        if error is not None:
            findings.append(Finding(code, "dòng `Out of scope` `%s`: %s" % (shown(pointer), error), REQUIREMENTS_FILE))
        elif _blank(reason):
            findings.append(Finding(code, "đoạn %s ngoài phạm vi mà không có lý do" % pointer, REQUIREMENTS_FILE))
        else:
            covered.add(pointer)
    replaced = {row.get("Replaces", "") for row in item.tables.get("Sources", [])}  # CAP-plan-09: history, not checked
    for row in item.tables.get("Sources", []):
        number = row.get("Source", "")
        if not _NUMBER.fullmatch(number):
            continue  # CAP-plan-04 reports it
        if number in replaced:
            continue
        source, found = need(ctx, source_path(int(number)), code)
        findings += found
        for paragraph in source.items if source is not None else []:
            pointer = "src:%s.%s" % (number, paragraph.id[1:])
            if pointer not in covered:
                findings.append(
                    Finding(code, "đoạn %s không có yêu cầu nào trỏ tới và không nằm ở `Out of scope` kèm lý do" % pointer, REQUIREMENTS_FILE)
                )
    return findings


def require_07(ctx: Context) -> List[Finding]:
    """The proposed risk with its reason, and the risk of the work, each `high` or `normal`."""
    code = "CAP-require-07"
    doc, findings = need(ctx, REQUIREMENTS_FILE, code)
    if doc is None:
        return findings
    if doc.head.get("Proposed risk") not in RISK_LEVELS:
        findings.append(Finding(code, "`Proposed risk` phải đúng là `high` hoặc `normal`", REQUIREMENTS_FILE, doc.head_lines.get("Proposed risk")))
    if _blank(doc.head.get("Risk reason")):
        findings.append(Finding(code, "`Risk reason` phải ghi lý do của mức đề xuất", REQUIREMENTS_FILE, doc.head_lines.get("Risk reason")))
    if doc.head.get("Risk") not in RISK_LEVELS + (NONE,):
        findings.append(
            Finding(code, "`Risk` phải là `high`, `normal`, hoặc `none` (bằng mức đề xuất)", REQUIREMENTS_FILE, doc.head_lines.get("Risk"))
        )
    return findings


def require_10(ctx: Context) -> List[Finding]:
    """A `high` work has abuse cases, each assumed refused and pointed at by a `REQ`, or says why it has none."""
    code = "CAP-require-10"
    doc, findings = need(ctx, REQUIREMENTS_FILE, code)
    questions, found = need(ctx, QUESTIONS_FILE, code)
    findings += found
    if questions is not None:
        for q in _items(questions, "Q"):
            if q.fields.get("Abuse case") not in ("yes", "no"):
                findings.append(Finding(code, "`Abuse case` của `%s` phải đúng là `yes` hoặc `no`" % q.id, QUESTIONS_FILE, q.line))
    if doc is None or questions is None or effective_risk(doc) != "high":
        return findings
    abuse = [q for q in _items(questions, "Q") if q.fields.get("Abuse case") == "yes"]
    reason = doc.sections["No abuse cases"].body if "No abuse cases" in doc.sections else ""
    if not abuse and _blank(reason):
        return findings + [
            Finding(
                code,
                "việc `high` cần ít nhất một câu hỏi `Abuse case: yes`, hoặc lý do ở `## No abuse cases`",
                REQUIREMENTS_FILE,
            )
        ]
    if abuse and not _blank(reason):
        findings.append(Finding(code, "đã có câu lạm dụng thì `## No abuse cases` phải là `none`", REQUIREMENTS_FILE))
    pointed = _pointed(doc)
    for q in abuse:
        if not _REFUSE.match(q.fields.get("Assumption", "").strip()):
            findings.append(Finding(code, "câu lạm dụng `%s` phải giả định `từ chối` (`refuse`)" % q.id, QUESTIONS_FILE, q.line))
        if q.id not in pointed:
            findings.append(Finding(code, "câu lạm dụng `%s` không có yêu cầu nào trỏ tới" % q.id, QUESTIONS_FILE, q.line))
    return findings


def require_11(ctx: Context) -> List[Finding]:
    """Only the person set or removed `Durable`: it holds their recorded value."""
    code = "CAP-require-11"
    doc, findings = need(ctx, REQUIREMENTS_FILE, code)
    if doc is None:
        return findings
    return findings + human_fields(ctx, doc, REQUIREMENTS_FILE, code, ("Durable",))


def require_12(ctx: Context) -> List[Finding]:
    """A `bugfix` says whether an earlier change caused the defect; `yes` comes with the four points."""
    code = "CAP-require-12"
    job = ctx.job_type()
    if job is None:
        return need(ctx, WORK_ITEM_FILE, code)[1] or [Finding(code, "không đọc được loại việc", WORK_ITEM_FILE)]
    if job != "bugfix":
        return []
    doc, findings = need(ctx, REQUIREMENTS_FILE, code)
    if doc is None:
        return findings
    section = doc.sections.get("Escaped defect")
    if section is None:
        return [Finding(code, "việc `bugfix` cần `## Escaped defect` với `Caused by earlier change`", REQUIREMENTS_FILE)]
    caused = section.fields.get("Caused by earlier change", "")
    word, _, rest = caused.partition(" ")
    if word == "unknown" and not rest.strip(" —–-:;,."):
        findings.append(Finding(code, "`Caused by earlier change: unknown` phải kèm lý do", REQUIREMENTS_FILE, section.line))
    if caused not in ("yes", "no") and word != "unknown":
        findings.append(Finding(code, "`Caused by earlier change` phải là `yes`, `no`, hoặc `unknown` kèm lý do", REQUIREMENTS_FILE, section.line))
    if caused == "yes":
        for name in _FOUR:
            if _blank(section.fields.get(name)):
                findings.append(Finding(code, "lỗi do thay đổi trước gây ra: thiếu `%s` trong ghi chép lỗi lọt" % name, REQUIREMENTS_FILE, section.line))
    return findings


def inv_009(ctx: Context) -> List[Finding]:
    """`refactor`, `perf`: each `REQ` has a kind, `performance` only for `perf` (a warning at `require`)."""
    code = "INV-009"
    job = ctx.job_type()
    if job not in _JOB_KINDS:
        return []
    doc, findings = need(ctx, REQUIREMENTS_FILE, code)
    if doc is None:
        return findings
    for item in _items(doc, "REQ"):
        kind = item.fields.get("Kind")
        if kind not in _JOB_KINDS[str(job)]:
            allowed = ", ".join("`%s`" % k for k in _JOB_KINDS[str(job)])
            findings.append(Finding(code, "`%s` của việc `%s` cần `Kind` là một trong %s" % (item.id, job, allowed), REQUIREMENTS_FILE, item.line))
        elif kind == "performance" and measure.target(item.fields.get("Target", "")) is None:
            message = "`%s` có `Kind: performance` cần `Target` đúng khuôn (mục tiêu bằng số)" % item.id
            findings.append(Finding(code, message, REQUIREMENTS_FILE, item.line))
    return findings

