"""The checks of `breakdown` and the invariants of a plan (spec SP4b1 §5.4, §5.5, §5.7;
`interface/stages/03-breakdown.md`, `interface/invariants.md`)."""

from __future__ import annotations

import re
from typing import List, Optional, Set, Tuple

from aw import approvals, review
from aw.checks import Context, Finding, approval_problem, need
from aw.checks.design import DESIGN_FILE, is_high
from aw.checks.require import REQUIREMENTS_FILE
from aw.declaration import pattern_regex
from aw.formats.declaration import LIMITS
from aw.formats.read import Item
from aw.formats.requirements import NONE
from aw.git import GitError
from aw.pointers import resolve, shown, split_list
from aw.text import digest, nfc, normalise_str

TASKS_FILE = "task-plan.md"
_LIMIT = "Max files per task"
_OWN = "docs/aw/"
_TAIL = re.compile(r"(?:/\*\*|/)+$")
_BLANK = ("", NONE, "TODO")
_MANUAL = "manual"
_ANY_MORE = " *"
_NOT_COUNTED = ("open-questions", "review-report")  # INV-005 does not count these inputs
_REQ = re.compile(r"REQ-[1-9][0-9]{0,8}")
_FIND = re.compile(r"FIND-[1-9][0-9]{0,8}")
_DEC = re.compile(r"DEC-[1-9][0-9]{0,8}")


def _blank(value: Optional[str]) -> bool:
    return value is None or value.strip() in _BLANK


def _tasks(ctx: Context, code: str) -> Tuple[List[Item], List[Finding]]:
    doc, findings = need(ctx, TASKS_FILE, code)
    return ([] if doc is None else [i for i in doc.items if i.id.startswith("TSK-")]), findings


def _patterns(task: Item) -> List[str]:
    entries = (e.strip().strip("`").strip() for e in task.fields.get("Code", "").split(","))
    return [e for e in entries if e not in _BLANK]


def code_patterns(task: Item) -> List["re.Pattern[str]"]:
    """The `Code` of `task` as expressions over paths."""
    return [pattern_regex(p) for p in _patterns(task)]


def matched(ctx: Context, task: Item) -> int:
    """How many files of the base the `Code` of `task` matches, the work directories left out."""
    if ctx.base is None:
        return 0
    wanted = [pattern_regex(p) for p in _patterns(task)]
    if not wanted:
        return 0
    return sum(
        1 for path in ctx.git.ls(ctx.base, "") if not path.startswith(_OWN) and any(w.fullmatch(nfc(path)) for w in wanted)
    )


def limit(ctx: Context) -> int:
    """The declared threshold; the default while the declaration cannot be read."""
    loaded = ctx.declaration
    return int(loaded.declaration.limit(_LIMIT) if loaded is not None else LIMITS[_LIMIT])


def over(ctx: Context) -> List[str]:
    """The tasks whose code is wider than the threshold."""
    parsed = ctx.parsed(TASKS_FILE)
    if parsed.doc is None or parsed.error is not None:
        return []
    threshold = limit(ctx)
    return [i.id for i in parsed.doc.items if i.id.startswith("TSK-") and matched(ctx, i) > threshold]


def reason_digest(task: Item) -> str:
    """What the confirmation of a wide task covers: its code and its reason."""
    text = task.fields.get("Code", "") + "\n" + task.fields.get("Over threshold reason", "")
    return digest(normalise_str(text))


def breakdown_01(ctx: Context) -> List[Finding]:
    """Each task serves or fixes something, names its code and how it is proved done."""
    code = "CAP-breakdown-01"
    tasks, findings = _tasks(ctx, code)
    for task in tasks:
        where = (TASKS_FILE, task.line)
        if _blank(task.fields.get("Serves")) and _blank(task.fields.get("Fixes")):
            findings.append(Finding(code, "`%s` không phục vụ yêu cầu nào (`Serves`) và không sửa phát hiện nào (`Fixes`)" % task.id, *where))
        if not _patterns(task):
            findings.append(Finding(code, "`%s` không ghi phần mã được đụng (`Code`)" % task.id, *where))
        if _blank(task.fields.get("Proof")):
            findings.append(Finding(code, "`%s` không ghi cách chứng minh xong (`Proof`)" % task.id, *where))
    return findings


def proof_warnings(ctx: Context) -> List[str]:
    """`Proof` that is neither `manual` nor a command line the declaration gives `implement`."""
    parsed = ctx.parsed(TASKS_FILE)
    if parsed.doc is None or parsed.error is not None or ctx.declaration is None:
        return []
    lines = [c.argv_text for c in ctx.declaration.declaration.commands("implement")]
    found = []
    for task in parsed.doc.items:
        proof = task.fields.get("Proof", "").strip().strip("`").strip()
        if not task.id.startswith("TSK-") or _blank(proof) or proof == _MANUAL:
            continue
        for line in lines:
            if proof == line:
                break
            if line.endswith(_ANY_MORE):
                head = line[: -len(_ANY_MORE)]
                if proof == head or proof.startswith(head + " "):
                    break
        else:
            found.append(
                "`Proof` của `%s` (`%s`) không phải `manual` và không khớp lệnh nào của `implement` trong lời khai; "
                "lát `implement` sẽ không chạy được nó" % (task.id, shown(proof))
            )
    return found


def warn_01(ctx: Context) -> List[Finding]:
    return [Finding("CAP-breakdown-01", said, TASKS_FILE) for said in proof_warnings(ctx)]


def warn_04(ctx: Context) -> List[Finding]:
    """A pattern of `Code` that names a folder of the base matches no file, so the width is never
    counted; a pattern for code still to be written matches nothing and is fine."""
    parsed = ctx.parsed(TASKS_FILE)
    if parsed.doc is None or parsed.error is not None or ctx.base is None or "base" in ctx.problems:
        return []
    files = [nfc(p) for p in ctx.git.ls(ctx.base, "") if not p.startswith(_OWN)]
    found = []
    for task in parsed.doc.items:
        if not task.id.startswith("TSK-"):
            continue
        for pattern in _patterns(task):
            folder = _TAIL.sub("", pattern)
            if "*" in folder or not any(f.startswith(folder + "/") for f in files):
                continue
            wanted = pattern_regex(pattern)
            if not any(wanted.fullmatch(f) for f in files):
                said = "mẫu `%s` ở `Code` của `%s` là một thư mục nên không khớp file nào; muốn cả thư mục thì viết `%s/**`"
                found.append(Finding("CAP-breakdown-04", said % (shown(pattern), task.id, shown(folder)), TASKS_FILE, task.line))
    return found


def breakdown_04(ctx: Context) -> List[Finding]:
    """A task wider than the threshold says why."""
    code = "CAP-breakdown-04"
    tasks, findings = _tasks(ctx, code)
    if "base" in ctx.problems:
        return findings + [Finding(code, "không đếm được file ở điểm xuất phát: %s" % ctx.problems["base"], TASKS_FILE)]
    wide = over(ctx)
    for task in tasks:
        if task.id in wide and _blank(task.fields.get("Over threshold reason")):
            said = "`%s` khớp %d file, vượt ngưỡng %d: ghi `Over threshold reason`, hay thu hẹp `Code`, hay chia task"
            findings.append(Finding(code, said % (task.id, matched(ctx, task), limit(ctx)), TASKS_FILE, task.line))
    return findings


def _confirmed(ctx: Context, code: str) -> List[Finding]:
    tasks, findings = _tasks(ctx, code)
    wide = over(ctx)
    for task in tasks:
        if task.id in wide and approvals.valid(ctx.records, task.id, reason_digest(task), ("confirm",)) is None:
            said = "lý do vượt ngưỡng của `%s` chưa được người xác nhận cho đúng `Code` và lý do này: người chạy `aw confirm %s`"
            findings.append(Finding(code, said % (task.id, task.id), TASKS_FILE, task.line))
    return findings


def breakdown_05(ctx: Context) -> List[Finding]:
    """The person confirmed each over-threshold reason."""
    return _confirmed(ctx, "CAP-breakdown-05")


def breakdown_06(ctx: Context) -> List[Finding]:
    """The confirmation of each over-threshold reason matches the code and reason as they are."""
    return _confirmed(ctx, "CAP-breakdown-06")


def inv_003(ctx: Context) -> List[Finding]:
    """Every task traces to a requirement or a finding; every requirement has a task."""
    code = "INV-003"
    requirements, findings = need(ctx, REQUIREMENTS_FILE, code)
    tasks, found = _tasks(ctx, code)
    findings += found
    if requirements is None or found:
        return findings
    served = set()
    for task in tasks:
        where = (TASKS_FILE, task.line)
        entries = [] if _blank(task.fields.get("Serves")) else split_list(task.fields.get("Serves", ""))
        fixes = task.fields.get("Fixes")
        if not entries and _blank(fixes):
            findings.append(Finding(code, "`%s` không truy về yêu cầu hay phát hiện nào" % task.id, *where))
        for entry in entries:
            error = resolve(entry, ctx) if _REQ.fullmatch(entry) else "`Serves` chỉ nhận `REQ-n`"
            if error is not None:
                findings.append(Finding(code, "`%s` phục vụ `%s` không giải được: %s" % (task.id, shown(entry), error), *where))
            else:
                served.add(entry)
        for entry in [] if _blank(fixes) else split_list(task.fields.get("Fixes", "")):
            error = resolve(entry, ctx) if _FIND.fullmatch(entry) else "`Fixes` chỉ nhận `FIND-n`"
            if error is not None:
                findings.append(Finding(code, "`%s` sửa `%s` không giải được: %s" % (task.id, shown(entry), error), *where))
    for item in requirements.items:
        if item.id.startswith("REQ-") and item.id not in served:
            findings.append(Finding(code, "`%s` không có task nào phục vụ" % item.id, TASKS_FILE))
    for ident in review.unplanned(ctx):
        findings.append(Finding(code, "phát hiện `%s` phải sửa mà chưa có task nào ghi `Fixes` nó" % ident, TASKS_FILE))
    return findings


def inv_004(ctx: Context) -> List[Finding]:
    """A task is based only on decisions the design has."""
    code = "INV-004"
    tasks, findings = _tasks(ctx, code)
    design = ctx.parsed(DESIGN_FILE)
    if design.error is not None and not design.missing:
        findings.append(Finding(code, design.error, DESIGN_FILE))
        return findings
    decisions = set() if design.doc is None else {i.id for i in design.doc.items if i.id.startswith("DEC-")}
    for task in tasks:
        if _blank(task.fields.get("Based on")):
            continue
        for entry in split_list(task.fields.get("Based on", "")):
            if not _DEC.fullmatch(entry) or entry not in decisions:
                why = "thiết kế không có quyết định đó" if design.doc is not None else "việc này không có `design`"
                findings.append(
                    Finding(code, "`%s` dựa trên `%s`: %s" % (task.id, shown(entry), why), TASKS_FILE, task.line)
                )
    return findings


def inv_005(ctx: Context) -> List[Finding]:
    """Each saved output was built from the inputs as they are now."""
    code = "INV-005"
    findings: List[Finding] = []
    order = ctx.contract.stage_ids()
    earlier: Set[str] = set()
    for stage in order:
        inputs = [i["artifact"] for i in ctx.contract.stage(stage)["inputs"] if i["artifact"] not in _NOT_COUNTED]
        # only what an earlier stage makes: a later output fed back does not make an artifact stale here
        inputs = [name for name in inputs if name in earlier]
        for output in (o["artifact"] for o in ctx.contract.stage(stage)["outputs"]):
            if ctx.work.version(output) is None:
                continue
            present = {name: v for name in inputs for v in [ctx.work.version(name)] if v is not None}
            if not present:
                continue
            built = ctx.state.artifacts.get(output, {}).get("built_from")
            if not isinstance(built, dict):
                findings.append(Finding(code, "`%s` không ghi được dựng từ phiên bản nào của input; lưu lại sau `aw next`" % output))
                continue
            for name in sorted(set(present) | (set(built) & set(inputs))):
                if built.get(name) != present.get(name):
                    findings.append(Finding(code, "`%s` được dựng từ bản khác của `%s` so với bản hiện tại" % (output, name)))
        earlier |= {o["artifact"] for o in ctx.contract.stage(stage)["outputs"]}
    return findings


def _job(ctx: Context) -> Tuple[List[str], List[str]]:
    """(optional, skipped) stages of the job type of the work."""
    job = ctx.job_type()
    for found in ctx.contract.data["job_types"]["types"]:
        if found["id"] == job:
            return list(found["optional"]), list(found["skipped"])
    return [], []


def _must_run(ctx: Context) -> List[str]:
    """The optional stages this work cannot skip: `design` of a `high` `bugfix` or `refactor`."""
    optional, _ = _job(ctx)
    return ["design"] if "design" in optional and is_high(ctx) else []


def optional_skips(ctx: Context) -> List[str]:
    """The optional stages this work does not run: recorded in `## Skipped stages` of a `requirements`
    the person approved as it is now, and not one the work has to run."""
    parsed = ctx.parsed(REQUIREMENTS_FILE)
    if parsed.doc is None or parsed.error is not None or approval_problem(ctx, "requirements") is not None:
        return []
    optional, _ = _job(ctx)
    required = _must_run(ctx)
    recorded = {row.get("Stage", "").strip().strip("`") for row in parsed.doc.tables.get("Skipped stages", [])}
    return [s for s in optional if s in recorded and s not in required]


def skip_warnings(ctx: Context) -> List[str]:
    """A recorded skip of a stage this work has to run: `INV-013` refuses it at `breakdown`, long after
    the person approved it, so it is said while `requirements` can still be changed."""
    parsed = ctx.parsed(REQUIREMENTS_FILE)
    if parsed.doc is None or parsed.error is not None:
        return []
    recorded = {row.get("Stage", "").strip().strip("`") for row in parsed.doc.tables.get("Skipped stages", [])}
    return [
        "việc `%s` mức `high` không được bỏ `%s`: bỏ dòng đó khỏi `## Skipped stages`, không thì tới `breakdown` bị chặn"
        % (ctx.job_type(), stage)
        for stage in _must_run(ctx)
        if stage in recorded
    ]


def warn_skips(ctx: Context) -> List[Finding]:
    return [Finding("INV-013", said, REQUIREMENTS_FILE) for said in skip_warnings(ctx)]


def inv_013(ctx: Context) -> List[Finding]:
    """Only an optional stage is recorded as skipped, with a reason; one that did not run is recorded;
    a `high` `bugfix` or `refactor` runs `design`."""
    code = "INV-013"
    requirements, findings = need(ctx, REQUIREMENTS_FILE, code)
    if requirements is None:
        return findings
    optional, _ = _job(ctx)
    must_run = _must_run(ctx)
    recorded = set()
    for row in requirements.tables.get("Skipped stages", []):
        stage, reason = row.get("Stage", "").strip().strip("`"), row.get("Reason", "")
        if stage == NONE:
            findings.append(
                Finding(
                    code,
                    "`## Skipped stages` phải là bảng rỗng (giữ dòng header, không có dòng nào) — không nhận `none`",
                    REQUIREMENTS_FILE,
                )
            )
            continue
        recorded.add(stage)
        if stage in must_run:
            findings.append(Finding(code, "việc `%s` mức `high` không được bỏ `%s`" % (ctx.job_type(), stage), REQUIREMENTS_FILE))
        elif stage not in optional:
            findings.append(
                Finding(code, "`%s` không được bỏ: loại việc `%s` không ghi nó là stage Optional" % (shown(stage), ctx.job_type()), REQUIREMENTS_FILE)
            )
        elif _blank(reason):
            findings.append(Finding(code, "bỏ `%s` mà không ghi lý do" % stage, REQUIREMENTS_FILE))
    order = ctx.contract.stage_ids()
    for stage in optional:
        if order.index(stage) > order.index("breakdown"):
            continue  # it may still run
        outputs = [o["artifact"] for o in ctx.contract.stage(stage)["outputs"]]
        if all(ctx.work.version(a) is not None for a in outputs):
            continue
        if stage in must_run:
            if stage not in recorded:
                findings.append(Finding(code, "việc `%s` mức `high` phải chạy `%s`" % (ctx.job_type(), stage), REQUIREMENTS_FILE))
        elif stage not in recorded:
            findings.append(
                Finding(code, "`%s` không chạy mà `## Skipped stages` của `requirements` không ghi bỏ nó" % stage, REQUIREMENTS_FILE)
            )
    return findings
