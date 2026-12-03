"""The checks of `verify` (spec SP4c1 §5.9). They read the report of the current round; what an agent
judges is checked for its shape and pointers here, never for being right."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from aw.checks import Context, Finding, approval_problem, implement
from aw.checks.design import is_high
from aw.declaration import pattern_regex
from aw.formats import declaration as declared_format
from aw.formats.read import Doc
from aw.markdown import Table, lex_blocks
from aw.pointers import resolve, shown, split_list
from aw.text import nfc

_VERDICTS = ("met", "partial", "not-met", "pending")
_RESULTS = ("pass", "not-applicable", "finding")
_NONE = ("", "none")
_REQUIREMENTS = "requirements.md"
_QUESTIONS = "open-questions.md"
_IMPACT = "Performance impact"


def _report(ctx: Context, code: str) -> Tuple[Optional[Tuple[int, Doc]], List[Finding]]:
    from aw import review
    number = review.current(ctx)
    if number is None:
        return None, [Finding(code, "chưa mở lượt rà: agent gọi `aw next`")]
    parsed = ctx.parsed(review.path(number))
    if parsed.doc is None or parsed.error is not None:
        return None, [Finding(code, parsed.error or "chưa đọc được báo cáo", review.path(number))]
    return (number, parsed.doc), []


def _merging(ctx: Context, code: str) -> Tuple[Optional[Tuple[int, Doc]], List[Finding]]:
    """The report when it says `merge`; (None, []) when it does not."""
    found, problems = _report(ctx, code)
    if found is not None and found[1].head.get("Merge verdict") != "merge":
        return None, []
    return found, problems


def _entry(ctx: Context, n: int) -> Dict[str, object]:
    from aw import review
    found = review.rounds(ctx).get(str(n))
    return found if isinstance(found, dict) else {}


def _under_review(ctx: Context, n: int) -> Context:
    commit = _entry(ctx, n).get("commit")
    return ctx.at(str(commit)) if commit else ctx


def _requirements(ctx: Context) -> List[str]:
    doc = ctx.parsed(_REQUIREMENTS).doc
    return [i.id for i in doc.items if i.id.startswith("REQ-")] if doc is not None else []


def _waiting_questions(ctx: Context) -> Dict[str, str]:
    """Q-n -> level, of the questions without an answer."""
    doc = ctx.parsed(_QUESTIONS).doc
    return {
        i.id: i.fields.get("Level", "")
        for i in (doc.items if doc is not None else [])
        if i.fields.get("Answer", "none") in _NONE
    }


def _refs(cell: str) -> List[str]:
    return [r for r in split_list(cell) if r not in _NONE]


def _unresolved(ctx: Context, refs: List[str]) -> List[str]:
    return [e for e in (resolve(r, ctx) for r in refs) if e is not None]


# --- the report ------------------------------------------------------------------------------------


def inv_007(ctx: Context) -> List[Finding]:
    """Every requirement has one valid verdict."""
    from aw import review
    code = "INV-007"
    found, problems = _report(ctx, code)
    if found is None:
        return problems
    number, report = found
    rows = report.tables.get("Verdicts", [])
    out = []
    for req in _requirements(ctx):
        mine = [r for r in rows if r.get("Requirement") == req]
        if len(mine) != 1 or mine[0].get("Verdict") not in _VERDICTS:
            message = "`%s` cần đúng một dòng `Verdicts` với phán quyết `met`, `partial`, `not-met` hay `pending`" % req
            out.append(Finding(code, message, review.path(number)))
    return out


def verify_01(ctx: Context) -> List[Finding]:
    """A `met` points at what resolves in the change under review and at a test that passed (or a manual
    record); a `pending` names a question that waits."""
    from aw import evidence, review
    code = "CAP-verify-01"
    found, problems = _report(ctx, code)
    if found is None:
        return problems
    number, report = found
    where = review.path(number)
    at = _under_review(ctx, number)
    run = (evidence.load(ctx, "test") or {}).get("change") or {}
    passed = [n for n, s in (run.get("tests") or {}).items() if s == "passed"]
    manual = implement._manual_served(ctx)
    waiting = _waiting_questions(ctx)
    out: List[Finding] = []
    for row in report.tables.get("Verdicts", []):
        req = shown(row.get("Requirement", ""))
        verdict = row.get("Verdict")
        if verdict == "pending":
            questions = _refs(row.get("Questions", ""))
            wrong = [q for q in questions if q not in waiting]
            if not questions or wrong:
                said = ", ".join(shown(q) for q in wrong) or "không nêu câu nào"
                out.append(Finding(code, "`%s` `pending` phải nêu câu hỏi mở đang chờ (%s)" % (req, said), where))
            continue
        if verdict != "met":
            continue
        refs = _refs(row.get("Pointers", ""))
        errors = _unresolved(at, refs)
        if not refs or errors:
            why = errors[0] if errors else "không có con trỏ"
            out.append(Finding(code, "`%s` `met`: con trỏ không giải được hay thiếu (%s)" % (req, why), where))
        names = [r.partition("::")[2] for r in refs if r.startswith("test:")]
        if row.get("Requirement") not in manual and not any(p.endswith("::" + n) for n in names for p in passed if n):
            out.append(Finding(code, "`%s` `met` cần một `test:` đạt ở lượt test cuối, hay task có bản ghi kiểm tay" % req, where))
    return out


def verify_02(ctx: Context) -> List[Finding]:
    """The report is of the version under review, its findings are complete, and its merge verdict follows."""
    from aw import evidence, review
    code = "CAP-verify-02"
    found, problems = _report(ctx, code)
    if found is None:
        return problems
    number, report = found
    where = review.path(number)
    out: List[Finding] = []

    def say(message: str) -> None:
        out.append(Finding(code, message, where))

    version = evidence.current_version(ctx)
    entry = _entry(ctx, number)
    if report.head.get("Change version") != version or entry.get("change_version") != version:
        say("báo cáo không phải của phiên bản thay đổi hiện tại: agent gọi `aw next`")
    if report.head.get("Base") != (ctx.base or "none"):
        say("`Base` không phải điểm xuất phát của việc")
    finds = review.finds(report)
    for item in finds:
        if item.fields.get("Location", "") in _NONE or not item.body.strip():
            say("`%s` cần đủ `Level`, `Location` và mô tả" % item.id)
    rows = report.tables.get("Verdicts", [])
    waiting = _waiting_questions(ctx)
    if report.head.get("Merge verdict") != "merge":
        stuck = any(r.get("Verdict") == "pending" and any(q in waiting for q in _refs(r.get("Questions", ""))) for r in rows)
        fixed = any(i.fields.get("Level") == "block" or i.fields.get("Choice") == "fix" for i in finds)
        if not stuck and not fixed:
            say("`do-not-merge` phải chỉ ra đường đi tiếp: một phát hiện `block`, hay `pending` vì câu hỏi đang chờ")
        return out
    for item in finds:
        if item.fields.get("Level") == "block":
            say("`merge` không được khi còn phát hiện `block` `%s`" % item.id)
    for row in rows:
        questions = _refs(row.get("Questions", ""))
        pending_only = (
            row.get("Verdict") == "pending"
            and questions
            and all(waiting.get(q) in ("non-blocking", "review-blocking") for q in questions)
        )
        if row.get("Verdict") != "met" and not pending_only:
            say("`merge` cần `%s` là `met` (hay `pending` vì câu `non-blocking`)" % shown(row.get("Requirement", "")))
    for check in (implement.implement_02, implement.implement_05, implement.implement_06):
        for failed in check(ctx):
            say("`merge` cần test và quét cuối đạt: %s" % failed.message)
    return out


def report_checks(ctx: Context) -> List[Finding]:
    """`CAP-verify-02` and the shape of what the agent judges for `01`, `11`, `12` (spec §5.9): only a code a
    machine judges has its own entry in the registry."""
    out = [f for check in (verify_02, verify_01, verify_11, verify_12) for f in check(ctx)]
    return list(dict.fromkeys(out))


# --- what the machine ran ---------------------------------------------------------------------------


def _machine(ctx: Context, code: str, prefix: str) -> Tuple[Optional[Tuple[int, Doc]], Dict[str, str], List[Finding]]:
    """For a report that says `merge`: it, the blocking codes with `prefix`, and why nothing can be said."""
    from aw import machine_runs

    found, problems = _merging(ctx, code)
    if found is None:
        return None, {}, problems
    if not machine_runs.ready(ctx, found[0]):
        return None, {}, [Finding(code, "chưa có kết quả máy chạy cho bản này: agent gọi `aw next`")]
    blocked = machine_runs.blocking(ctx, found[0])
    return found, {k: v for k, v in blocked.items() if k.startswith(prefix)}, []


def _not_passed(code: str, blocked: Dict[str, str], n: int) -> List[Finding]:
    from aw import review
    return [
        Finding(code, "`%s` không đạt: %s; ghi phát hiện `block`" % (shown(k), v), review.path(n))
        for k, v in sorted(blocked.items())
    ]


def verify_04(ctx: Context) -> List[Finding]:
    found, blocked, problems = _machine(ctx, "CAP-verify-04", "e2e:")
    return problems if found is None else _not_passed("CAP-verify-04", blocked, found[0])


def verify_05(ctx: Context) -> List[Finding]:
    """Targets are met; with no target anywhere, the report says why performance is not touched."""
    from aw import review
    code = "CAP-verify-05"
    found, blocked, problems = _machine(ctx, code, "measure:")
    if found is None:
        return problems
    number, report = found
    out = _not_passed(code, blocked, number)
    doc = ctx.parsed(_REQUIREMENTS).doc
    if doc is not None and any("Target" in i.fields for i in doc.items):
        return out
    section = report.sections.get(_IMPACT)
    text = section.body.strip() if section is not None else ""
    words = text.split()
    refs = [w.strip(".,;()`") for w in words if w.strip(".,;()`").startswith("code:")]
    reason = [w for w in words[1:] if w.strip(".,;()`—-") and not w.strip(".,;()`").startswith("code:")]
    if not words or words[0].strip(".,;:`").lower() != "none" or not reason or not refs or _unresolved(_under_review(ctx, number), refs):
        message = (
            "không yêu cầu nào có `Target`: `## %s` phải ghi `none`, lý do và một con trỏ `code:` giải được, "
            "hoặc có phát hiện `block` đòi thêm mục tiêu" % _IMPACT
        )
        out.append(Finding(code, message, review.path(number)))
    return out


def verify_14(ctx: Context) -> List[Finding]:
    from aw import exceptions

    code = "CAP-verify-14"
    if not is_high(ctx):
        return []
    found, blocked, problems = _machine(ctx, code, "dast:")
    if found is None:
        return problems
    asked = {e["item"] for e in exceptions.listed(ctx)}
    return _not_passed(code, {k: v for k, v in blocked.items() if k not in asked}, found[0])


# --- what the agent looked at -----------------------------------------------------------------------


def _changed_production(ctx: Context) -> bool:
    head = ctx.git.head("HEAD")
    if head is None or ctx.declaration is None:
        return False
    wanted = [pattern_regex(p) for p in ctx.declaration.declaration.production()]
    return any(w.fullmatch(nfc(p)) for _, p in ctx.git.changed(ctx.base, head) for w in wanted)


def categories(ctx: Context) -> List[str]:
    """The categories of the security catalogue the declaration lists, else the default ones."""
    section = ctx.declaration.declaration.job.sections.get("Security catalogue") if ctx.declaration is not None else None
    if section is not None:
        for block in lex_blocks(section.body)[0]:
            if isinstance(block, Table) and block.header == declared_format.CATALOGUE_COLUMNS:
                return [row[0].strip().strip("`") for row in block.rows]
    return [name for name, _ in declared_format.SECURITY_CATALOGUE]


def verify_11(ctx: Context) -> List[Finding]:
    """`bugfix`: each behaviour change points at where it was already defined. `chore`: each upgraded
    library has its release notes read, or a blocking finding, or an exception asked."""
    from aw import review, reviewer

    code = "CAP-verify-11"
    job = ctx.job_type()
    if job not in ("bugfix", "chore"):
        return []
    found, problems = _report(ctx, code)
    if found is None:
        return problems
    number, report = found
    where = review.path(number)
    out: List[Finding] = []
    if job == "bugfix":
        at = _under_review(ctx, number)
        for row in report.tables.get("Behaviour changes", []):
            refs = _refs(row.get("Pointers", ""))
            if not refs or _unresolved(at, refs):
                message = "thay đổi hành vi `%s` thiếu con trỏ giải được tới chỗ đã định nghĩa nó"
                out.append(Finding(code, message % shown(row.get("Change", "")), where))
        return out
    head = ctx.git.head("HEAD")
    before = implement._tree_deps(ctx, ctx.base)[0]
    after = implement._tree_deps(ctx, head)[0]
    verdicts = reviewer.verdicts(ctx, number) or {}
    read = any(
        str(p).startswith("src:")
        for c in verdicts.get("capabilities", [])
        if c.get("id") == code and c.get("verdict") == "pass"
        for p in c.get("pointers", [])
    )
    asked = {i.fields.get("Item", "").strip().strip("`") for i in report.items if i.id.startswith("EXC-")}
    for name in sorted(n for n in after if n in before and before[n] != after[n]):
        blocked = any(i.fields.get("Level") == "block" and name in i.title + i.body for i in review.finds(report))
        if not read and not blocked and "notes:%s" % name not in asked:
            message = "thư viện `%s` đổi phiên bản: cần ghi chú phát hành đã đọc (`src:`), phát hiện `block`, hay `EXC notes:%s`"
            out.append(Finding(code, message % (name, name), where))
    return out


def verify_12(ctx: Context) -> List[Finding]:
    from aw import review
    code = "CAP-verify-12"
    found, problems = _report(ctx, code)
    if found is None:
        return problems
    number, report = found
    where = review.path(number)
    out: List[Finding] = []

    def say(message: str) -> None:
        out.append(Finding(code, message, where))

    if not _changed_production(ctx):
        return out
    at = _under_review(ctx, number)
    points = report.tables.get("Security points", [])
    if not points:
        say("thay đổi đụng mã production: `## Security points` phải ghi các điểm đã xem")
    for row in points:
        refs = _refs(row.get("Pointers", ""))
        if not refs or _unresolved(at, refs):
            say("điểm `%s` ở `## Security points` thiếu con trỏ giải được" % shown(row.get("Kind", "")))
    if not is_high(ctx):
        return out
    rows = report.tables.get("Security catalogue", [])
    for name in categories(ctx):
        mine = [r for r in rows if r.get("Category") == name]
        if len(mine) != 1:
            say("`## Security catalogue` cần đúng một dòng cho hạng mục `%s`" % shown(name))
            continue
        result, said = mine[0].get("Result"), mine[0].get("Pointers or reason", "")
        if result not in _RESULTS:
            say("hạng mục `%s`: `Result` là `pass`, `not-applicable` hay `finding`" % shown(name))
        elif result == "not-applicable":
            if said in _NONE:
                say("hạng mục `%s`: `not-applicable` cần lý do" % shown(name))
        elif not _refs(said) or _unresolved(at, _refs(said)):
            say("hạng mục `%s` thiếu con trỏ giải được" % shown(name))
    return out


def verify_13(ctx: Context) -> List[Finding]:
    from aw import review
    code = "CAP-verify-13"
    found, problems = _report(ctx, code)
    if found is None:
        return problems
    number, report = found
    listed: Set[str] = set()
    for item in review.finds(report):
        if item.fields.get("By") == "machine":
            listed.update(x.strip().strip("`") for x in item.fields.get("Items", "").split(","))
    missing = [i for made in review.machine_findings(ctx) for i in made.items if i not in listed]
    return [
        Finding(code, "mục `%s` máy tìm thấy chưa ở phát hiện `By: machine` nào" % shown(i), review.path(number))
        for i in missing
    ]


def verify_18(ctx: Context) -> List[Finding]:
    from aw import keep, review
    code = "CAP-verify-18"
    found, problems = _report(ctx, code)
    if found is None:
        return problems
    number, report = found
    wanted = keep.from_entry(_entry(ctx, number).get("kept"))
    return [Finding(code, p.message, review.path(number)) for p in keep.check(report, wanted, review.path(number))]


# --- the person -------------------------------------------------------------------------------------


def _exceptions(ctx: Context, code: str) -> List[Finding]:
    from aw import review, exceptions

    found, problems = _report(ctx, code)
    if found is None:
        return problems
    number, report = found
    counted = {e["id"]: e for e in exceptions.listed(ctx)}
    now = exceptions.blocking(ctx)
    out = []
    for item in (i for i in report.items if i.id.startswith("EXC-")):
        name = shown(item.fields.get("Item", "").strip().strip("`"))
        entry = counted.get(item.id)
        why = None
        if entry is None:
            why = "`%s`: ở `verify` chỉ mục `dast:…`, `notes:<phụ thuộc>` được đề nghị ngoại lệ (`%s`)" % (item.id, name)
        elif not entry["reason"].strip() or entry["reason"].strip() == "none":
            why = "`%s` không có lý do" % item.id
        elif entry["item"] not in now or exceptions.state_of(ctx, entry, now[entry["item"]]) != "confirmed":
            why = "`%s` (`%s`) chưa có dấu của người cho đúng nội dung này" % (item.id, name)
        if why is not None:
            out.append(Finding(code, why, review.path(number)))
    return out


def verify_16(ctx: Context) -> List[Finding]:
    return _exceptions(ctx, "CAP-verify-16")


def verify_17(ctx: Context) -> List[Finding]:
    return _exceptions(ctx, "CAP-verify-17")


def verify_06(ctx: Context) -> List[Finding]:
    from aw import review
    code = "CAP-verify-06"
    found, problems = _merging(ctx, code)
    if found is None:
        return problems
    if review.sensitive_files(ctx) and not review.recorded(ctx, found[0], review.READERS):
        return [Finding(code, "mã nhạy cảm bị đụng chưa có người đọc: người chạy `aw read-sensitive`")]
    return []


def verify_07(ctx: Context) -> List[Finding]:
    from aw import review
    code = "CAP-verify-07"
    found, problems = _merging(ctx, code)
    if found is None:
        return problems
    if not review.recorded(ctx, found[0], review.ACCEPTANCE):
        return [Finding(code, "chưa có lời chấp nhận cho bản này: người chạy `aw accept`")]
    return []


def verify_08(ctx: Context) -> List[Finding]:
    problem = approval_problem(ctx, "review-report")
    return [] if problem is None else [Finding("CAP-verify-08", problem)]


def verify_15(ctx: Context) -> List[Finding]:
    code = "CAP-verify-15"
    found, problems = _merging(ctx, code)
    if found is None:
        return problems
    return [Finding(code, "`%s` chưa được duyệt riêng: người chạy `aw approve touched`" % t) for t in implement.unmarked(ctx)]


def inv_002(ctx: Context) -> List[Finding]:
    from aw import review
    code = "INV-002"
    found, problems = _merging(ctx, code)
    if found is None:
        return problems
    return [Finding(code, "câu `review-blocking` `%s` chưa được trả lời: người chạy `aw answer %s`" % (q, q)) for q in review.review_blocking(ctx)]
