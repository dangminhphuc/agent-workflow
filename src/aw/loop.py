"""The run loop (spec SP4a §5.3, SP3b §5.3, §5.7, §5.8): the next step of a work, reopening, the
failure limit.

Nothing is remembered as "the current stage": each call works it out from the saved files, the
records and `state.json`. Within a stage the order is fixed: the declaration approved → outputs there
and built from the inputs as they are → the machine's `pre` checks → the judges → what waits on a
person → the machine's `post` checks. The first stage not done is the one acted on; a stage asked
to be reopened is not done until it is done again with something new (a new version or a newer
approval).

Every count is the engine's: a finding counts once per new version of the stage's artifacts, and
only for what the agent must fix. Anything that waits on a person never counts towards `stuck`.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from aw import approvals, decisions, directives, evidence, exceptions, judge, kept_records, machine_runs, merged, merging, mutation, operate, publish, records, redo, release, review, reviewer, target, tasks, treesetup
from aw.checks import Context, Finding, approval_of, approval_problem
from aw.checks import implement as implement_checks
from aw.checks import deploy as deploy_checks
from aw.checks import operate as operate_checks
from aw.checks import registry
from aw.checks.breakdown import optional_skips, over, reason_digest
from aw.checks.design import is_high
from aw.checks.breakdown import TASKS_FILE
from aw.checks.invariants import leftover_skipped, leftover_text
from aw.checks.require import QUESTIONS_FILE, REQUIREMENTS_FILE, answer_record
from aw.console import Refused
from aw.declaration import APPROVALS_DIR
from aw.formats import ARTIFACT_FILES
from aw.formats.directives import CANCEL
from aw.git import GitError
from aw.formats.read import Doc, Item
from aw.formats.requirements import NONE
from aw.formats.scaffold import skeleton
from aw.pointers import shown, split_list
from aw.state import Reopen, State
from aw.store import save_state, write_draft
from aw.text import digest, set_digest
from aw.work import draft_item

SAID = ("directive", "paused", "cancelled")  # what the words of the person make of a step (`aw.directives`)
# the agent is told so when it goes on all the same; no word of the person is in it: a refusal is kept in the log
HELD = {
    "directive": "Người vừa nói thêm (%s): chạy `aw next` rồi xếp loại trước.",
    "paused": "Người cho việc này tạm dừng. Dừng lại, đừng sửa gì; người gõ `/aw tiếp` thì việc chạy tiếp.",
    "cancelled": "Người đã huỷ việc này. Dừng lại, đừng sửa gì; việc mới thì người mở ở checkout chính.",
    "human": "Lời người nói (%s) đang chờ người trả lời. Dừng lại, chạy `aw show` và in cho người các lệnh cần gõ.",
}
KINDS = ("work", "fix", "human", "session", "stuck", "done", *SAID)
PRE, JUDGE, POST = "pre", "judge", "post"
_PHASES = (PRE, JUDGE, POST)
STAGE_IMPLEMENT = "implement"
STAGE_VERIFY = "verify"
STAGE_DEPLOY = "deploy"
STAGE_OPERATE = "operate"
_TAMPERED = "review_tampered"  # state.other: the tree as a review command left it after changing it
_REVIEW_LOOP = judge.REVIEW_LOOP  # state.other: how many runs of the review command, and why the last report was refused
_BY_MACHINE = ("CAP-verify-04", "CAP-verify-05", "CAP-verify-14")  # checked once the machine has run
DEFAULT_FAILURE_LIMIT = 3
_SAME = 2  # times the limit: how often the same finding may come back on files nobody touched (spec SP13 §4)
_AT = "%Y-%m-%dT%H:%M:%S.%fZ"
# artifact -> its file in the work directory
FILE_OF: Dict[str, str] = {spec.kind: rel for rel, spec in ARTIFACT_FILES.items()}

ContextFactory = Callable[[], Context]


@dataclass(frozen=True)
class Step:
    """What the agent does next. `items`: what the step is about (artifacts, ids, findings); `text`:
    why, in a few lines."""

    stage: str
    kind: str
    items: List[str] = field(default_factory=list)
    text: str = ""
    warnings: List[str] = field(default_factory=list)


class NotImplementedStage(Exception):
    """The next stage belongs to a later slice of the engine."""

    def __init__(self, stage: str, slice: str) -> None:
        super().__init__("%s chưa làm, thuộc lát %s" % (stage, slice))
        self.stage = stage
        self.slice = slice


# --- what a stage reads and writes -----------------------------------------------------------------


def outputs(ctx: Context, stage: str) -> List[str]:
    return [o["artifact"] for o in ctx.contract.stage(stage)["outputs"]]


def approved_outputs(ctx: Context, stage: str) -> List[str]:
    return [o["artifact"] for o in ctx.contract.stage(stage)["outputs"] if o.get("approval")]


def written(ctx: Context, stage: str) -> List[str]:
    """The outputs of `stage` the agent writes as files; the evidence a stage keeps is the machine's."""
    return [a for a in outputs(ctx, stage) if a in FILE_OF]


def input_versions(ctx: Context, stage: str) -> Dict[str, str]:
    """The version of each input of `stage` that exists, as saved now: what the agent is handed."""
    found: Dict[str, str] = {}
    for entry in ctx.contract.stage(stage)["inputs"]:
        if stage == "plan" and entry["artifact"] == "operational-feedback":
            continue  # a new work reads an item of `operate` through `aw start --ops`; this work's own file is no input of its plan
        version = ctx.work.version(entry["artifact"])
        if stage == "breakdown" and entry["artifact"] == review.ARTIFACT:
            version = review.fixed_version(ctx)  # a round that only opened asks nothing of the plan
        if version is not None:
            found[entry["artifact"]] = version
    if stage == STAGE_OPERATE:
        signals = ctx.work.version("signals")  # a new look at production asks the agent to read it again
        if signals is not None:
            found["signals"] = signals
    return found


def stage_of(ctx: Context, artifact: str) -> Optional[str]:
    """The stage whose output `artifact` is."""
    for stage in ctx.contract.stage_ids():
        if artifact in outputs(ctx, stage):
            return stage
    return None


def _versions(ctx: Context, artifacts: Sequence[str]) -> Dict[str, str]:
    return {a: v for a in artifacts for v in [ctx.work.version(a)] if v is not None}


def _attempt(ctx: Context, stage: str) -> str:
    """What one try of the agent at `stage` is: the versions of its inputs and outputs."""
    return set_digest(_versions(ctx, [*input_versions(ctx, stage), *outputs(ctx, stage)]))


def failure_limit(ctx: Context) -> int:
    """`Failure limit` of the declaration; the default while it cannot be read (the agent cannot raise it)."""
    if ctx.declaration is None:
        return DEFAULT_FAILURE_LIMIT
    try:
        return max(1, int(ctx.declaration.declaration.limit("Failure limit")))
    except (KeyError, ValueError):
        return DEFAULT_FAILURE_LIMIT


def now() -> str:
    """The time as the engine writes it into its records."""
    return _now()


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_AT)


# --- what waits on a person ------------------------------------------------------------------------


def _blank(value: Optional[str]) -> bool:
    return value is None or value.strip() in ("", NONE, "TODO")


def _doc(ctx: Context, rel: str) -> Optional[Doc]:
    parsed = ctx.parsed(rel)
    return parsed.doc if parsed.error is None else None


def unanswered(ctx: Context) -> List[str]:
    """The `blocking` questions with no answer of the person in force."""
    questions = _doc(ctx, QUESTIONS_FILE)
    if questions is None:
        return []
    return [
        q.id
        for q in questions.items
        if q.id.startswith("Q-") and q.fields.get("Level") == "blocking" and answer_record(ctx, questions, q) is None
    ]


INTERVIEW = "interview"  # state.other: `SKIPPED` when the person said to write without asking first
SKIPPED = "skipped"
ASKED_FIRST = 3  # the `blocking` questions the agent may ask before it writes the requirements (D-213)


def interviewed(ctx: Context) -> List[str]:
    """The questions that wait for the person before any requirement is written; none once `requirements.md` is there."""
    if ctx.work.version("requirements") is not None or ctx.state.other.get(INTERVIEW) == SKIPPED:
        return []
    return unanswered(ctx)


def asks_first(ctx: Context) -> bool:
    """The agent may still ask before it writes: nothing is asked, nothing is written, and the person did not say no."""
    unasked = ctx.work.version("requirements") is None and ctx.work.read(QUESTIONS_FILE) is None
    return unasked and ctx.state.other.get(INTERVIEW) != SKIPPED


def skip_interview(ctx: Context) -> None:
    """The person wants the requirements written at once."""
    _change(ctx, lambda state: state.other.__setitem__(INTERVIEW, SKIPPED), "aw: người bảo viết yêu cầu luôn, không hỏi trước")


def unresolved_alerts(ctx: Context) -> List[str]:
    doc = _doc(ctx, REQUIREMENTS_FILE)
    if doc is None:
        return []
    return [i.id for i in doc.items if i.id.startswith("ALERT-") and _blank(i.fields.get("Resolution"))]


def unkept(ctx: Context, by_person: bool = False) -> List[str]:
    """The decisions of the design the person has not agreed to as they are now (`by_person`: with their own word)."""
    doc = _doc(ctx, decisions.DESIGN_FILE)
    if doc is None:
        return []
    high = is_high(ctx)
    return [i.id for i in doc.items if i.id.startswith("DEC-") and not decisions.kept(ctx, doc, i.id, high, by_person)]


def unconfirmed(ctx: Context) -> List[str]:
    """The tasks wider than the threshold whose reason the person has not confirmed as it is."""
    doc = _doc(ctx, TASKS_FILE)
    if doc is None:
        return []
    wide = over(ctx)
    return [
        i.id for i in doc.items if i.id in wide and approvals.valid(ctx.records, i.id, reason_digest(i), ("confirm",)) is None
    ]


def waiting(ctx: Context, stage: str) -> List[str]:
    """What the person must do for `stage`, in the order they do it: answer the `blocking` questions
    (the requirements may change with the answers), then resolve the alerts, then approve; for
    `design`, agree to each decision, then approve; for `breakdown`, confirm each wide task."""
    if stage == "require":
        questions = unanswered(ctx)
        if questions:
            return questions
        items = unresolved_alerts(ctx)
    elif stage == "design":
        items = unkept(ctx)
    elif stage == "breakdown":
        items = unconfirmed(ctx)
    elif stage == STAGE_OPERATE:
        items = [i for h in operate_checks.holds(ctx) for i in h.items]
    elif stage == "implement":
        items = ["aw task record %s" % t for t in tasks_waiting(ctx)] + ["aw confirm %s" % e for e in exceptions.pending(ctx)]
        items += ["aw confirm dep:%s" % d for d in implement_checks.deps_waiting(ctx)]
    else:
        items = []
    return items + [a for a in approved_outputs(ctx, stage) if approval_problem(ctx, a) is not None]


def tasks_waiting(ctx: Context) -> List[str]:
    """Manual tasks committed and waiting for the record of a person."""
    return [i.id for i in tasks.items(ctx) if tasks.status(ctx, i.id) == tasks.WAITING]


# --- readiness for the person ----------------------------------------------------------------------


def judgements(ctx: Context, stage: str) -> List[Tuple[judge.Pass, Optional[Dict[str, object]]]]:
    """Each judge pass of `stage` with its current judgement (None while there is none)."""
    return [(p, judge.current(ctx, p)) for p in judge.passes(ctx, stage)]


def not_ready(ctx: Context, stage: str) -> List[str]:
    """Why the work of `stage` cannot be put before the person yet: a `pre` check that fails, a judge
    pass without a current judgement, or one that leaves something to fix. Empty when it can."""
    problems = [str(f) for f in registry.run(stage, registry.PRE, ctx)[0]]
    for p, found in judgements(ctx, stage):
        if found is None:
            problems.append("lượt chấm `%s` chưa có kết quả hiện hành: agent chạy `aw next`" % p.key)
        else:
            problems += [str(f) for f in judge.evaluate(ctx, found)]
    number = review.current(ctx)
    if stage == STAGE_VERIFY and number is not None:
        problems += [str(f) for f in reviewer.evaluate(ctx, number)]
    return problems


# --- failures ---------------------------------------------------------------------------------------


def _count(state: State, stage: str, phase: str, found: Sequence[Finding], attempt: str, most: int = 0) -> None:
    """Count the codes of `found` once per new attempt; forget those of this stage that passed (every
    earlier phase passed, and the codes of this phase not found). `same`: how often in a row a code came back with the
    same words on the same attempt, up to `most` (0, for `peek`: left as it is); it says that calling again does nothing."""
    codes = {f.code for f in found}
    for code in list(state.failures):
        entry = state.failures[code]
        if not isinstance(entry, dict) or entry.get("stage") != stage:
            continue
        before = entry.get("phase") in _PHASES and _PHASES.index(str(entry.get("phase"))) < _PHASES.index(phase)
        if before or (entry.get("phase") == phase and code not in codes):
            del state.failures[code]
    for code in sorted(codes):
        old = state.failures.get(code)
        count = old.get("count") if isinstance(old, dict) else None
        told = digest("\n".join(sorted(str(f) for f in found if f.code == code)))
        entry = {"seen": attempt, "stage": stage, "phase": phase, "told": told, "same": 1}
        if not isinstance(old, dict) or type(count) is not int or old.get("stage") != stage:
            state.failures[code] = {"count": 1, **entry}
        elif old.get("seen") != attempt:
            state.failures[code] = {"count": count + 1, **entry}
        elif old.get("told") != told:
            state.failures[code] = {"count": count, **entry}
        elif most:
            old["same"] = min(most, _whole(old.get("same")) + 1)


def _forget_stage(state: State, stage: str, phases: Sequence[str] = _PHASES) -> None:
    """Drop the counts of `stage` found in one of `phases`."""
    for code in list(state.failures):
        entry = state.failures[code]
        if isinstance(entry, dict) and entry.get("stage") == stage and entry.get("phase") in phases:
            del state.failures[code]


def _forget(run: _Run, ctx: Context, stage: str, phases: Sequence[str]) -> None:
    held = [e for e in ctx.state.failures.values() if isinstance(e, dict) and e.get("stage") == stage and e.get("phase") in phases]
    if run.act and held:
        _change(ctx, lambda s: _forget_stage(s, stage, phases), "aw: bộ đếm lỗi %s" % stage)


def _whole(value: object) -> int:
    return value if type(value) is int else 0


def _over(state: State, codes: Sequence[str], limit: int) -> List[Tuple[str, int]]:
    out = []
    for code in codes:
        entry = state.failures.get(code)
        count = entry.get("count") if isinstance(entry, dict) else None
        if type(count) is int and count >= limit:
            out.append((code, count))
    return out


def _change(ctx: Context, change: Callable[[State], None], message: str) -> None:
    """Change `state.json` through the save path; Refused when it cannot be saved."""
    saved = save_state(ctx.work, change, message)
    if not saved.ok:
        raise Refused("không ghi được state.json:\n%s" % "\n".join(saved.messages()))


# --- one stage --------------------------------------------------------------------------------------


@dataclass
class _Run:
    factory: ContextFactory
    act: bool


def _findings_text(found: Sequence[Finding]) -> List[str]:
    return [str(f) for f in found]


def _fix(
    run: _Run,
    ctx: Context,
    stage: str,
    phase: str,
    found: List[Finding],
    warnings: List[str],
    attempt: Optional[str] = None,
    how: str = "sửa theo danh sách lỗi, lưu bằng `aw save`, rồi gọi `aw next`",
) -> Step:
    """`fix`, counted; `stuck` once a code failed `Failure limit` attempts in a row. `attempt`: what one try
    is when it is not the versions of the files of the stage (a task: its commit and the files it changed)."""
    attempt = attempt if attempt is not None else _attempt(ctx, stage)
    limit = failure_limit(ctx)
    most = _SAME * limit
    if run.act:
        _change(ctx, lambda s: _count(s, stage, phase, found, attempt, most), "aw: bộ đếm lỗi %s" % stage)
        state = ctx.work.state()
    else:
        state = ctx.work.state()
        _count(state, stage, phase, found, attempt)
    over = _over(state, sorted({f.code for f in found}), limit)
    items = _findings_text(found)
    if over:
        tried = ", ".join("`%s` %d lần" % pair for pair in over)
        text = (
            "đã thử %s mà vẫn không đạt (trần lỗi %d). Dừng: nói với người đã thử gì; người xem rồi chạy "
            "`aw continue` để cho thử tiếp" % (tried, limit)
        )
        return Step(stage, "stuck", items, text, warnings)
    stood = sorted(f.code for f in found if _whole(state.failures.get(f.code, {}).get("same")) >= most)
    if stood:
        text = (
            "đã gọi `aw next` %d lần mà các phát hiện trên vẫn y nguyên và không file nào của stage đổi: agent không tự gỡ được. "
            "Dừng: nói với người đang vướng gì; người gỡ (xem `docs/guide/khi-engine-hong.md` của repo engine) rồi chạy `aw continue`" % most
        )
        return Step(stage, "stuck", items, text, warnings)
    return Step(stage, "fix", items, how, warnings)


def _rejection(ctx: Context, stage: str) -> Optional[str]:
    """The person's rejection of an output of `stage`, while that output is as they rejected it."""
    for artifact in outputs(ctx, stage):
        newest = approval_of(ctx, artifact)
        if newest is not None and newest.kind == "reject" and newest.digest == ctx.work.version(artifact):
            return "người duyệt từ chối `%s`: %s" % (artifact, newest.note or "(không ghi lý do)")
    return None


def _counted(versions: Mapping[str, str]) -> Dict[str, str]:
    """The inputs an output is held against: an answer that differs from its assumption changes
    `requirements`, one that agrees makes nothing old (INV-005)."""
    return {a: v for a, v in versions.items() if a != "open-questions"}


def work_reasons(ctx: Context, stage: str) -> List[str]:
    """Why the agent has to write the outputs of `stage` (again); empty when they stand."""
    inputs = _counted(input_versions(ctx, stage))
    reasons = []
    for artifact in written(ctx, stage):
        if ctx.work.version(artifact) is None:
            reasons.append("chưa có `%s`" % artifact)
            continue
        entry = ctx.state.artifacts.get(artifact)
        built = entry.get("built_from") if isinstance(entry, dict) else None
        built = _counted(built) if isinstance(built, dict) else None
        if built != inputs:
            changed = sorted(a for a in set(inputs) | set(built or {}) if (built or {}).get(a) != inputs.get(a))
            what = ", ".join("`%s`" % a for a in changed) if changed else "input"
            reasons.append("`%s` không dựng từ phiên bản hiện tại của %s; xét lại theo bản mới rồi lưu" % (artifact, what))
    rejected = _rejection(ctx, stage)
    if rejected is not None:
        reasons.append(rejected)
    if stage == "breakdown":
        reasons += ["phát hiện `%s` của báo cáo đã duyệt chưa có task nào ghi nó ở `Fixes`" % f for f in review.unplanned(ctx)]
    said = directives.doing(ctx, written(ctx, stage))
    if said and not _behind(ctx, fetch=False):
        reasons += [_change_said(ctx, found, touched) for found, touched in said]
    return reasons


def _change_said(ctx: Context, found: Item, touched: Sequence[str]) -> str:
    cited = directives.cited(found)
    rest = " (cả lời: `%s/%s`)" % (ctx.work.rel, directives.FILE) if cited.endswith("…") else ""
    return "người đổi ý (%s): “%s”%s; đụng %s" % (found.id, cited, rest, ", ".join(touched))


def _frames(ctx: Context, stage: str) -> None:
    """A frame in the drafts for each output with neither a draft nor a saved file."""
    for artifact in outputs(ctx, stage):
        rel = FILE_OF.get(artifact)
        if rel is None or (ctx.work.draft / rel).exists() or ctx.work.read(rel) is not None:
            continue
        if artifact == "work-item":
            text = draft_item(ctx.state.proposed_base or "TODO", str(ctx.state.other.get("target", "TODO")))
        else:
            text = skeleton(ARTIFACT_FILES[rel])
        write_draft(ctx.work, rel, text)


def _work(run: _Run, ctx: Context, stage: str, reasons: List[str]) -> Step:
    """`work`: what to write, from the inputs as they are now (recorded as `pending`)."""
    inputs = input_versions(ctx, stage)
    if run.act:
        _frames(ctx, stage)
        listed = {e["id"] for e in redo.entries(ctx, stage)}
        marked = [(id, why) for id, why in redo.compute(ctx, stage).marked if id not in listed]

        def hand(state: State) -> None:
            state.pending[stage] = dict(inputs)
            state.redo += [{"stage": stage, "id": id, "reason": why, "by": "machine"} for id, why in marked]

        _change(ctx, hand, "aw: giao %s" % stage)
    return Step(stage, "work", reasons, "viết hay sửa artifact của stage theo gói, lưu bằng `aw save`, rồi gọi `aw next`")


# --- the stage `implement` (spec SP4b2 §5.3) -------------------------------------------------------


def _try_of(ctx: Context, tid: str, paths: Sequence[str]) -> str:
    """One try at a task: the commit it stands at and what is in the files that changed since."""
    entry = ctx.state.other.get("tasks", {}).get(tid, {})
    parts = {"commit": digest(str(entry.get("commit", ""))), "tries": digest(str(entry.get("tries", 0)))}
    for rel in paths:
        path = ctx.git.root.joinpath(*rel.split("/"))
        parts[rel] = digest(path.read_bytes().decode("utf-8", "replace")) if path.is_file() else "gone"
    return set_digest(parts)


def _dirty_code(ctx: Context) -> List[str]:
    return [p for p in ctx.git.dirty() if not p.startswith("docs/aw/")]


def _base_run(run: _Run, ctx: Context) -> Optional[Step]:
    """The run of the tests at the starting commit, once (made by the machine before the first line of code)."""
    saved = (evidence.load(ctx, "test") or {}).get("base")
    if isinstance(saved, dict) and saved.get("key") == evidence.base_key(ctx) and not saved.get("broken"):
        return None
    if not run.act:
        return Step(STAGE_IMPLEMENT, "work", [], "chờ lượt chạy test ở điểm xuất phát: agent gọi `aw next`")
    broken = evidence.ensure_base(ctx)
    if broken is not None:
        return Step(STAGE_IMPLEMENT, "human", ["declaration"], "%s. Người xem lệnh test trong lời khai rồi nhắn “tiếp”" % broken)
    return None


def _implement_gate(run: _Run, ctx: Context) -> Optional[Step]:
    """The steps of `implement` before its checks: base run, the tasks in order, code that no task owns, the run
    on the change. None once every task is done and the run on the change is as the code is."""
    stage = STAGE_IMPLEMENT
    changed = tasks.stale(ctx)
    if changed or not tasks.seen_plan(ctx):
        if not run.act:
            return Step(stage, "work", changed, "kế hoạch task đã đổi: agent gọi `aw next` để đặt lại các task trên")
        _change(ctx, lambda s: tasks.observe(s, ctx), "aw: ghi kế hoạch task đã thấy")
        ctx = run.factory()
        if changed:
            evidence.forget_final(ctx)
            ctx = run.factory()
    held = _base_run(run, ctx)
    if held is not None:
        return held
    if run.act:
        ctx = run.factory()
    open_id = tasks.current(ctx)
    if open_id is not None:
        entry = ctx.state.other.get("tasks", {}).get(open_id, {})
        item = next(i for i in tasks.items(ctx) if i.id == open_id)
        last = entry.get("last")
        if tasks.status(ctx, open_id) == tasks.WAITING:
            return Step(stage, "human", [open_id], "task `%s` chờ bản kiểm tay: người chạy `aw task record %s`" % (open_id, open_id))
        if last in ("proof", "undeclared"):
            why = (
                "cách chứng minh của %s không đạt; sửa mã rồi `aw task done`" % open_id
                if last == "proof"
                else "file ngoài phần `Code` của %s chưa khai ở `Outside plan`; khai rồi `aw task done`" % open_id
            )
            attempt = _try_of(ctx, open_id, [] if last == "proof" else _dirty_code(ctx))
            return _fix(run, ctx, stage, PRE, [Finding("task:%s" % open_id, why)], [], attempt, "sửa mã rồi `aw task done` (không phải `aw next`)")
        return _work(run, ctx, stage, ["làm task `%s` — %s (`Code`: %s); xong thì `aw task done`" % (open_id, item.title, item.fields.get("Code", ""))])
    dirty = _dirty_code(ctx)
    if dirty:
        stray = tasks.outside(ctx, "none", dirty)
        if stray:
            found = [Finding("CAP-implement-03", "file đổi khi không task nào mở, chưa khai ở `Outside plan` (Task: none): %s" % ", ".join("`%s`" % p for p in stray))]
            return _fix(run, ctx, stage, PRE, found, [], _try_of(ctx, "none", dirty))
        return _work(run, ctx, stage, ["có file đổi ngoài task đã khai; `aw task done` để commit (không chạy `Proof`)"])
    todo = [i for i in tasks.items(ctx) if tasks.status(ctx, i.id) != tasks.DONE]
    if todo:
        return _work(run, ctx, stage, ["task kế là `%s` — %s; `aw task start`" % (todo[0].id, todo[0].title)])
    perf = ctx.job_type() == "perf"
    if not evidence.final(ctx) or evidence.security_retry(ctx) or (perf and not evidence.performance_final(ctx)) or mutation.due(ctx):
        if not run.act:
            return Step(stage, "work", [], "chờ lượt cuối trên thay đổi: agent gọi `aw next`")
        if not evidence.final(ctx):
            evidence.run_final_tests(ctx)
        if evidence.security_retry(ctx):
            evidence.run_final_security(ctx)
        if perf and not evidence.performance_final(ctx):
            evidence.run_performance(ctx)
        if mutation.due(ctx):
            mutation.run(ctx)
    if run.act:
        evidence.fill_repro(run.factory())
    return None


def _closable(ctx: Context, entry: Reopen) -> bool:
    """R8: a reopened stage closes once something changed: a version of an artifact it approves, or an
    approval newer than the request. A stage that approves none closes once an output changed."""
    recorded = entry.extra.get("versions")
    asked = approvals.moment(str(entry.extra.get("at", "")))
    approved = approved_outputs(ctx, entry.stage)
    if not approved:
        if not isinstance(recorded, dict):
            return True
        return any(recorded.get(a) != ctx.work.version(a) for a in outputs(ctx, entry.stage))
    for artifact in approved:
        if not isinstance(recorded, dict) or recorded.get(artifact) != ctx.work.version(artifact):
            return True
        found = approval_of(ctx, artifact)
        at = approvals.moment(found.at) if found is not None else None
        if found is not None and found.kind != "reject" and at is not None and asked is not None and at > asked:
            return True
    return False


# --- the stage `verify` (spec SP4c1 §5.2) -----------------------------------------------------------


def _tree_mark(ctx: Context) -> Optional[str]:
    """The code as it is: the version of the change, and the content of each file not committed."""
    head = ctx.git.head("HEAD")
    if head is None:
        return None
    parts = {"change": digest(ctx.git.change_version(head))}
    inside = ctx.work.rel + "/"
    for rel in ctx.git.dirty():
        if not rel.startswith(inside):
            file = ctx.git.root.joinpath(*rel.split("/"))
            parts["file " + rel] = digest(file.read_bytes().decode("utf-8", "replace")) if file.is_file() else "gone"
    return set_digest(parts)


def _tampered(ctx: Context) -> Optional[Step]:
    """While the code is still as a review command left it, nothing goes on: no stage may commit or pass
    what the reviewer wrote."""
    found = ctx.state.other.get(_TAMPERED)
    if not isinstance(found, dict) or found.get("mark") != _tree_mark(ctx):
        return None
    why = str(found.get("why", ""))
    return Step(STAGE_VERIFY, "human", [why], "agent rà đã đổi mã; người bỏ thay đổi đó (hoàn lại hay revert commit), rồi nhắn “tiếp”")


def _loop_state(ctx: Context) -> Tuple[int, List[str]]:
    """(runs of the review command so far, why its last report could not be saved)."""
    found = ctx.state.other.get(_REVIEW_LOOP)
    found = found if isinstance(found, dict) else {}
    tries, errors = found.get("tries"), found.get("errors")
    return tries if type(tries) is int else 0, [str(e) for e in errors] if isinstance(errors, list) else []


def _ran_review(run: _Run, errors: Sequence[str]) -> Context:
    ctx = run.factory()
    tries = _loop_state(ctx)[0] + 1
    _change(ctx, lambda s: s.other.update({_REVIEW_LOOP: {"tries": tries, "errors": list(errors)}}), "aw: một lượt rà")
    return run.factory()


def _review_attempt(ctx: Context) -> str:
    return digest("%d\n%s\n" % (_loop_state(ctx)[0], ctx.work.version(review.ARTIFACT)))


def _says_merge(ctx: Context, n: int) -> bool:
    report = review.doc(ctx, n)
    return report is not None and report.head.get("Merge verdict") == "merge"


def _report_problems(ctx: Context, n: int) -> Tuple[List[Finding], List[Finding]]:
    """What the reviewer has to fix in the report of round `n`: (its shape and verdicts, what the machine
    found failing that the report does not answer yet)."""
    found = registry.run(STAGE_VERIFY, registry.PRE, ctx)[0]
    shape = [f for f in found if f.code not in _BY_MACHINE] + reviewer.evaluate(ctx, n)
    ran = _says_merge(ctx, n) and machine_runs.ready(ctx, n)
    return shape, [f for f in found if ran and f.code in _BY_MACHINE]


def _refused_by_person(ctx: Context, n: int) -> List[str]:
    """What a person said no to, while it is as they refused it."""
    out = []
    rejected = _rejection(ctx, STAGE_VERIFY)
    if rejected is not None:
        out.append(rejected)
    if not _says_merge(ctx, n):
        return out
    now = exceptions.blocking(ctx)
    for entry in exceptions.listed(ctx):
        if entry["item"] in now and exceptions.state_of(ctx, entry, now[entry["item"]]) == "rejected":
            out.append("người duyệt từ chối ngoại lệ `%s` (`%s`): ghi mục đó thành phát hiện `block`, hay viết lại lý do" % (entry["id"], entry["item"]))
    for target, value, _ in implement_checks.touched(ctx):
        newest = approvals.in_force(ctx.records, target, ("confirm", "reject"))
        if newest is not None and newest.kind == "reject" and newest.digest == value:
            out.append("người duyệt từ chối phần bị đụng `%s`: %s" % (target, newest.note or "(không ghi lý do)"))
    return out


def _unfixed(ctx: Context) -> List[str]:
    """The findings to fix of the approved report of the current round, when every one has its task and
    the change is still the one that was reviewed: nothing was fixed."""
    number = review.current(ctx)
    if number is None or review.approved(ctx) != number or review.unplanned(ctx):
        return []
    entry = review.rounds(ctx).get(str(number)) or {}
    return review.to_fix(ctx) if entry.get("change_version") == evidence.current_version(ctx) else []


def _questions_waited(ctx: Context, n: int) -> List[str]:
    """For a `do-not-merge` with nothing to fix: the unanswered questions its `pending` rows name."""
    report = review.doc(ctx, n)
    if report is None or _says_merge(ctx, n):
        return []
    if any(i.fields.get("Level") == "block" or i.fields.get("Choice") == "fix" for i in review.finds(report)):
        return []
    asked = ctx.parsed(QUESTIONS_FILE).doc
    waiting_ids = {i.id for i in (asked.items if asked is not None else []) if i.fields.get("Answer", NONE) in ("", NONE)}
    named = [
        q
        for row in report.tables.get("Verdicts", [])
        if row.get("Verdict") == "pending"
        for q in split_list(row.get("Questions", ""))
    ]
    return list(dict.fromkeys(q for q in named if q in waiting_ids))


# how a wait for a session ends without its answer (D-209)
_OR_RERUN = "Hay, khi lệnh khai ở lời khai chạy lại được, người chạy `aw continue` để gọi lại nó. Dừng ở đây."
_OR_CONTINUE = "Muốn thôi chờ và chạy lại lệnh thì người chạy `aw continue`. Dừng ở đây."


def _review(run: _Run, ctx: Context, n: int) -> Tuple[Optional[Step], Context]:
    """Steps 2 and 3: one run of the review agent when it has not reviewed or has something to fix.
    None once the report stands."""
    stage = STAGE_VERIFY
    done = reviewer.done(ctx, n)
    shape, machine = _report_problems(ctx, n) if done else ([], [])
    refused = _refused_by_person(ctx, n) if done else []
    stored = _loop_state(ctx)[1]
    if done and not (shape or machine or refused or stored):
        return None, ctx
    limit = failure_limit(ctx)
    held = [c for c, e in ctx.state.failures.items() if isinstance(e, dict) and e.get("stage") == stage]
    over = _over(ctx.state, sorted(held), limit)
    errors = stored + _findings_text(shape + machine) + refused
    if over:
        tried = ", ".join("`%s` %d lần" % pair for pair in over)
        text = "đã thử %s mà vẫn không đạt (trần lỗi %d). Người xem rồi chạy `aw continue` để cho thử tiếp" % (tried, limit)
        return Step(stage, "stuck", errors, text), ctx
    result = "%s/%s/%s" % (judge.PACKAGES, ctx.work.name, reviewer.RESULT_NAME)
    if reviewer.waiting(ctx, n):
        text = (
            "lượt rà %d đã giao cho một phiên agent khác và chưa có kết quả: phiên đó làm gói `%s/%s/%s.md`, lưu báo cáo, ghi "
            "kết quả vào `%s` rồi chạy `aw save %s`. %s" % (n, judge.PACKAGES, ctx.work.name, reviewer.PASS_KEY, result, result, _OR_CONTINUE)
        )
        return Step(stage, "session", errors, text), ctx
    if not run.act:
        return Step(stage, "work", errors, "chờ agent rà: agent gọi `aw next`"), ctx
    before = _tree_mark(ctx)
    again = "agent rà phải sửa báo cáo; gọi `aw next` để rà lại"
    try:
        outcome = reviewer.run(ctx, n, errors)
    except reviewer.Rejected as e:
        ctx = _ran_review(run, e.errors)
        found = [Finding("verify:report", x) for x in e.errors]
        return _fix(run, ctx, stage, PRE, found, [], _review_attempt(ctx), again), ctx
    except Refused as e:
        why = str(e)
        ctx = run.factory()
        after = _tree_mark(ctx)
        if after != before:
            _change(ctx, lambda s: s.other.update({_TAMPERED: {"mark": after, "why": why}}), "aw: agent rà đã đổi mã")
        return Step(stage, "human", [why], "không rà được; người xem lời trên và xử lý, rồi nhắn “tiếp”"), ctx
    if outcome.kind == judge.SESSION:
        ctx = run.factory()
        text = (
            "lượt rà %d cần một phiên agent khác (%s). Bảo người mở phiên mới và đưa gói `%s`; phiên đó lưu báo cáo, "
            "ghi kết quả vào `%s` rồi chạy `aw save %s`. %s" % (n, outcome.reason, outcome.package_path, result, result, _OR_RERUN)
        )
        if shape or machine:
            counted = _fix(run, ctx, stage, PRE if shape else JUDGE, shape or machine, [], _review_attempt(ctx), again)
            if counted.kind == "stuck":
                return counted, ctx
        return Step(stage, "session", errors, text), ctx
    ctx = _ran_review(run, [])
    shape, machine = _report_problems(ctx, n)
    if shape or machine:
        return _fix(run, ctx, stage, PRE if shape else JUDGE, shape or machine, [], _review_attempt(ctx), again), ctx
    refused = _refused_by_person(ctx, n)
    if refused:  # counted: a reviewer that does not answer a rejection must not be run for ever
        found = [Finding("verify:rejected", x) for x in refused]
        return _fix(run, ctx, stage, POST, found, [], _review_attempt(ctx), again), ctx
    return None, ctx


def _verify_gate(run: _Run, ctx: Context) -> Tuple[Optional[Step], Context]:
    """The nine steps of spec SP4c1 §5.2. None once the report says `merge`, is approved and nothing is
    left to fix; `peek` runs nothing and writes nothing."""
    stage = STAGE_VERIFY
    unfixed = _unfixed(ctx)
    if unfixed:
        found = [Finding("verify:unfixed", "phát hiện chưa được sửa: `%s` đã có task mà mã không đổi" % f) for f in unfixed]
        return _fix(run, ctx, stage, PRE, found, [], how="mở lại kế hoạch để thêm một task sửa nó (`aw reopen breakdown --because %s <lý do>`), rồi gọi `aw next`" % unfixed[0]), ctx
    stale_said = ""
    if review.needed(ctx):
        stale_said = _review_stale_said(ctx)
        if not run.act:
            return Step(stage, "work", [], "chờ mở lượt rà: agent gọi `aw next`", [stale_said]), ctx
        fetched = target.refresh(ctx)  # D-080: rà xong rồi mới phải kéo nhánh đích về là rà hai lần
        if target.behind(ctx, fetched):
            text = "nhánh đích `%s` đã đi tiếp: chạy `aw sync` rồi `aw next`, chưa mở lượt rà" % target.name(ctx)
            return Step(stage, "work", [], text), ctx
        try:
            review.open_round(ctx)
        except Refused as e:
            return Step(stage, "human", [str(e)], "không mở được lượt rà; người xem lời trên"), ctx

        def fresh(s: State) -> None:
            s.other.pop(_REVIEW_LOOP, None)
            _forget_stage(s, stage)

        _change(run.factory(), fresh, "aw: bắt đầu lượt rà")
        ctx = run.factory()
    number = review.current(ctx)
    assert number is not None

    held, ctx = _review(run, ctx, number)
    if held is None:
        held, ctx = _verify_tail(run, ctx, number)
    if held is not None and stale_said:
        held.warnings.append(stale_said)
    return held, ctx


def _verify_tail(run: "_Run", ctx: Context, number: int) -> Tuple[Optional[Step], Context]:
    """The steps of the gate after the reviewer: the machine's runs, the questions, the person's marks."""
    stage = STAGE_VERIFY
    if _says_merge(ctx, number) and not machine_runs.ready(ctx, number):
        if not run.act:
            return Step(stage, "work", [], "chờ máy chạy e2e, đo và quét động: agent gọi `aw next`"), ctx
        try:
            machine_runs.ensure(ctx, number)
        except Refused as e:
            return Step(stage, "human", [str(e)], "máy không chạy được kiểm của lượt rà; người xem lời trên"), ctx
        ctx = run.factory()
        empty = machine_runs.not_run(ctx, number)
        if empty:  # D-154: not kept; the next `aw next` runs it again
            why = machine_runs.blocking(ctx, number)
            said = "; ".join("%s: %s" % (code, why.get(code, "không có kết quả")) for code in empty)
            text = "máy chạy không cho kết quả (%s). Người xem môi trường (venv, `PATH`) hay lệnh trong lời khai rồi nhắn “tiếp”"
            return Step(stage, "human", ["declaration"], text % said), ctx
        failed = _report_problems(ctx, number)[1]
        if failed:
            how = "agent rà ghi kết quả không đạt thành phát hiện hay ngoại lệ; gọi `aw next`"
            return _fix(run, ctx, stage, JUDGE, failed, [], _review_attempt(ctx), how), ctx
    _forget(run, ctx, stage, (PRE, JUDGE))

    questions = _questions_waited(ctx, number)
    if questions:
        items = ["aw answer %s" % q for q in questions]
        return Step(stage, "human", items, "chưa kết luận được vì câu hỏi đang chờ người trả lời; " + decisions.THEN), ctx
    unruled = _unruled(ctx, stage)
    if unruled is not None:
        return unruled, ctx
    people = review.people(ctx, number)
    if approval_problem(ctx, review.ARTIFACT) is not None:
        people.append(review.ARTIFACT)
    if people:
        text = "chờ người duyệt: %s. In gói cho người bằng `aw show`; %s" % (", ".join(people), decisions.THEN)
        return Step(stage, "human", people, text), ctx
    post = registry.run(stage, registry.POST, ctx)[0]
    if post:
        return _fix(run, ctx, stage, POST, post, []), ctx
    _forget(run, ctx, stage, (POST,))
    left = review.to_fix(ctx)
    if left:  # `breakdown` comes first and asks for a task for each; only a job that skips it gets here
        return Step(stage, "human", left, "còn phát hiện cần sửa mà việc này không chạy `breakdown`; người quyết định"), ctx
    return None, ctx


def _review_stale_said(ctx: Context) -> str:
    """Why the current round no longer matches (D-151 phát hiện 8): name the artifacts that changed, so the
    cascade cost — a re-run of the review — is said, not discovered."""
    number = review.current(ctx)
    if number is None:
        return "chưa có lượt rà nào: mở lượt rà đầu tiên"
    entry = review.rounds(ctx).get(str(number))
    changed: List[str] = []
    files = {spec.kind: name for name, spec in ARTIFACT_FILES.items()}
    if isinstance(entry, dict):
        old = entry.get("inputs")
        old = old if isinstance(old, dict) else {}
        for artifact, version in review.inputs(ctx).items():
            if old.get(artifact) != version:
                changed.append(files.get(artifact, artifact))
        if entry.get("change_version") != evidence.current_version(ctx) and "change.md" not in changed:
            changed.append("một commit mới của thay đổi")
    if not changed:
        changed = ["thay đổi chưa rõ"]
    return "%s đã đổi sau lượt rà %d: lượt rà đó hết hiệu lực, cần mở lượt rà mới" % (", ".join(changed), number)


def _merged_with(ctx: Context, found: merged.Merge) -> Optional[str]:
    """How the engine merged `found`, in a command of the person; None when they merged it themselves."""
    kept = merging.kept(ctx)
    if kept is None or kept.commit != found.commit:
        return None
    return "engine, mã %s" % kept.code if kept.code else "engine, `aw merge`"


def _result_text(found: merged.Merge, by: str, engine: Optional[str]) -> str:
    lines = [
        "# Delivery result",
        "",
        "- Merged version: %s" % found.merged_version,
        "- Merge commit: %s" % found.commit,
        "- Merged by: %s" % by,
        *(["- Merged with: %s" % engine] if engine is not None else []),
        "- Detected: %s" % found.detected,
        "- Commit author: %s <%s>" % found.author,
    ]
    if found.mismatch is not None:
        lines.append("- Mismatch: %s" % found.mismatch)
    return "\n".join(lines + ["- Released version: none", ""])


def _people_step(stage: str, found: Sequence[deploy_checks.Hold]) -> Step:
    items = [i for h in found if h.kind == "human" for i in h.items]
    why = "; ".join(h.text for h in found if h.kind == "human")
    return Step(stage, "human", items, "chờ người: %s. In gói bằng `aw show`; %s" % (why, decisions.THEN))


def _merge_of(ctx: Context, head: Optional[str], entry: object) -> Optional[merged.Merge]:
    """The commit that brought the approved change `entry` into the target at `head`; None while none did."""
    if head is None or not isinstance(entry, dict):
        return None
    return merged.find(ctx.git, head, ctx.base, str(entry.get("commit")), str(entry.get("change_version")), ctx.git.head("HEAD"))


def is_merged(ctx: Context, fetch: bool = True) -> bool:
    """The change of the work is in its target branch. Once a review is approved the target is fetched first (unless
    `fetch` is off): a person may have merged it on the server a moment ago."""
    if records.read(ctx.git, ctx.work.name, deploy_checks.RESULT_FILE) is not None:
        return True
    number = review.approved(ctx)
    if number is None:
        return False
    return _merge_of(ctx, target.refresh(ctx, fetch=fetch).head, review.rounds(ctx).get(str(number))) is not None


def _deploy_gate(run: _Run, ctx: Context) -> Tuple[Optional[Step], Context]:
    """`deploy` (spec SP4c2 §5.2, SP6a §4.5): the person sets `Release` and confirms, the gate opens, the person
    merges, the machine recognises the merge and writes its result on the records branch; with a release it then
    waits for the result of that too. None once it is all there."""
    stage = STAGE_DEPLOY
    name = ctx.work.name
    result = records.read(ctx.git, name, deploy_checks.RESULT_FILE)
    if result is not None:
        if not records.pushed(ctx.git, name, deploy_checks.RESULT_FILE, fetch=run.act):
            if not run.act:  # looking only: the push is for `aw next`
                return Step(stage, "work", [deploy_checks.RESULT_FILE], "kết quả merge chưa lên `%s`: agent gọi `aw next` để đẩy" % records.RECORDS_BRANCH), ctx
            said = records.write(ctx.git, name, {deploy_checks.RESULT_FILE: result}, "aw: kết quả merge của %s" % name)
            if said is not None:
                return Step(stage, "human", [said], "kết quả merge chưa đẩy được lên `%s`; xem lời trên rồi nhắn “tiếp”" % records.RECORDS_BRANCH), ctx
        if "- Mismatch:" in result:
            text = "phiên bản đã merge khác phiên bản đã rà; không quay lại `implement` vì thay đổi đã merge. Mở việc mới bằng `aw start` với nguồn trỏ về việc này"
            return Step(stage, "human", [deploy_checks.RESULT_FILE], text), ctx
        if _released(ctx):
            return _release_step(run, ctx)
        return None, ctx
    reasons = work_reasons(ctx, stage)
    if reasons:
        return _work(run, ctx, stage, reasons), ctx
    blocking = [f for f in registry.run(stage, registry.PRE, ctx)[0] if not f.code.startswith("CAP-deploy-")]
    if blocking:
        return _fix(run, ctx, stage, registry.PRE, blocking, []), ctx
    _forget(run, ctx, stage, (registry.PRE,))
    fetched = target.refresh(ctx, fetch=run.act)
    found = deploy_checks.holds(ctx)
    number = review.approved(ctx)
    entry = review.rounds(ctx).get(str(number)) if number is not None else None
    merge = _merge_of(ctx, fetched.head, entry)
    if merge is not None:  # the target moved because of the merge (or after it): that is not a reason to sync
        found = [h for h in found if h.items != ["aw sync"]]
    if found:
        if found[0].kind == "human":
            return _people_step(stage, found), ctx
        return Step(stage, "work", list(found[0].items), found[0].text), ctx
    if fetched.head is None or not isinstance(entry, dict):
        why = fetched.error or "không đọc được lượt rà đã duyệt"
        return Step(stage, "human", [why], "không nhận ra merge được; người xem lời trên"), ctx
    if merge is None:
        differing = merged.differing(ctx.git, fetched.head, ctx.base, str(entry.get("commit")))
        notes = ["lần fetch cuối: %s" % (fetched.last_fetch or "chưa fetch lần nào")]
        notes += ["file chưa khớp bản đã rà: %s" % ", ".join(differing[:10])] if differing else []
        if fetched.error:
            notes.append("fetch lỗi: %s" % fetched.error)
        sending = publish.lines(ctx)
        if merging.planned(ctx) is not None:
            text = "chỉ còn merge: người chạy `aw merge` để engine merge đúng bản đã rà vào `%s`, hay tự merge rồi nhắn “tiếp”." % target.name(ctx)
            return Step(stage, "human", ["merge"], "\n".join([*sending[:1], text, "; ".join(notes)])), ctx
        if sending:
            return Step(stage, "human", ["merge"], "\n".join([*sending, "; ".join(notes)])), ctx
        text = "mọi điều kiện đã đạt: người merge bằng cách của bạn (git hay GitHub), đẩy lên `%s`, rồi nhắn “tiếp”. %s" % (target.name(ctx), "; ".join(notes))
        return Step(stage, "human", ["merge"], text), ctx
    confirmed = deploy_checks.confirmed(ctx)
    if not run.act or confirmed is None:
        return Step(stage, "work", [], "chờ máy ghi kết quả merge: agent gọi `aw next`"), ctx
    said = records.write(ctx.git, name, {deploy_checks.RESULT_FILE: _result_text(merge, deploy_checks.person(confirmed), _merged_with(ctx, merge))}, "aw: kết quả merge của %s" % name)
    if said is not None:
        return Step(stage, "human", [said], "đã thấy merge nhưng chưa ghi được lên `%s`; xem lời trên rồi nhắn “tiếp”" % records.RECORDS_BRANCH), ctx
    return _deploy_gate(run, run.factory())


def _release_step(run: _Run, ctx: Context) -> Tuple[Optional[Step], Context]:
    """After the merge of a released change (spec SP6a §4.5): ask the `release` command until it reports a success
    or a rollback. The engine never releases and never rolls back; it only asks. None once there is a result."""
    stage = STAGE_DEPLOY
    if operate.released_at(ctx) is not None or operate.rolled_back(ctx):
        return None, ctx
    if not run.act:
        return Step(stage, "work", [], "chờ máy hỏi kết quả phát hành: agent gọi `aw next`"), ctx
    report, why = release.look(ctx)
    if report is None:
        cause = why or "không hỏi được kết quả phát hành"
        return Step(stage, "human", [cause], "không lấy được kết quả phát hành; làm theo lời trên rồi nhắn “tiếp”"), ctx
    if report.status == "pending":
        return Step(stage, "human", ["phát hành"], "đã merge, chưa có kết quả phát hành: người phát hành (hay chờ hệ thống triển khai) rồi nhắn “tiếp”"), ctx
    if report.status == "failed":
        text = "bản phát hành %s không đạt: người hoàn tác hoặc phát hành lại ở hệ thống triển khai, rồi nhắn “tiếp”"
        return Step(stage, "human", ["hoàn tác hoặc phát hành lại"], text % report.version), ctx
    said = release.record(ctx, report)
    if said is not None:
        return Step(stage, "human", [said], "có kết quả phát hành nhưng chưa ghi được lên `%s`; xem lời trên rồi nhắn “tiếp”" % records.RECORDS_BRANCH), ctx
    return None, run.factory()


# --- the stage `operate` (spec SP4d3 §5.4) ---------------------------------------------------------


def _released(ctx: Context) -> bool:
    """A release happened, so there is something to watch; `Release: no` (or no delivery) is done at once."""
    doc = deploy_checks.delivery(ctx)
    return doc is not None and deploy_checks.release_word(doc) == "yes"


_FINAL_LOOK = "operate_final_look"  # state.other: when the one look after the end of the window was taken


def _needs_look(ctx: Context) -> bool:
    """Whether the machine takes signals now: not closed, and inside the window, or the window ended and the one last
    look at what came before its end is not taken yet."""
    if operate.closed(ctx):
        return False
    if operate.in_window(ctx):
        return True
    return operate.ends_at(ctx) is not None and not ctx.state.other.get(_FINAL_LOOK)


def _operate_before(run: _Run, ctx: Context) -> Tuple[Optional[Step], Context]:
    """What `operate` needs before the usual checks: the file to exist, the person's `Window`, the release time,
    and a look at the monitoring system. A step, or None to go on; the context is renewed after a look."""
    stage = STAGE_OPERATE
    if ctx.work.version("operational-feedback") is None:
        return _work(run, ctx, stage, ["chưa có `operational-feedback`"]), ctx
    if operate.window(ctx) is None and not operate.rolled_back(ctx):
        return Step(stage, "human", ["aw set head Window <n>d"], "người đặt độ dài khoảng theo dõi (`7d`, `12h`) rồi nhắn “tiếp”"), ctx
    if not operate.rolled_back(ctx) and operate.released_at(ctx) is None:
        text = "`delivery-result.md` chưa có `Released at`: chưa có kết quả phát hành đạt"
        return Step(stage, "human", [deploy_checks.RESULT_FILE], text), ctx
    early, ctx = _watch_release(run, ctx)
    if early is not None:
        return early, ctx
    if run.act and _needs_look(ctx):
        final = not operate.in_window(ctx)
        _, why = operate.observe(ctx)
        if why is not None:
            return Step(stage, "human", [why], "không lấy được tín hiệu; làm theo lời trên rồi nhắn “tiếp”"), ctx
        if final:  # the look after the end is taken once, so a later outage of the monitor does not reopen a finished stage
            at = operate.now().strftime("%Y-%m-%dT%H:%M:%SZ")
            _change(ctx, lambda st: st.other.__setitem__(_FINAL_LOOK, at), "aw: đã nhìn lần cuối sau khoảng theo dõi")
        ctx = run.factory()
    return None, ctx


def _result_pushed(ctx: Context) -> Optional[str]:
    """A newer `delivery-result.md` that is only on the local records branch (its push failed) is pushed again;
    None when it is on `origin` or has been pushed now, else why not."""
    name = ctx.work.name
    if records.pushed(ctx.git, name, deploy_checks.RESULT_FILE, fetch=True):
        return None
    text = records.read(ctx.git, name, deploy_checks.RESULT_FILE)
    if text is None:
        return None
    return records.write(ctx.git, name, {deploy_checks.RESULT_FILE: text}, "aw: kết quả phát hành của %s" % name)


def _watch_release(run: _Run, ctx: Context) -> Tuple[Optional[Step], Context]:
    """While a release is watched, or waits for a rollback the person decided on, ask `release` whether it was
    rolled back (spec SP6a §4.6); then note the time of the rollback on the items the person rolled back for."""
    stage = STAGE_OPERATE
    if not run.act:
        return None, ctx
    kept = _result_pushed(ctx)
    if kept is not None:
        return Step(stage, "human", [kept], "kết quả phát hành chưa đẩy được lên `%s`; xem lời trên rồi nhắn “tiếp”" % records.RECORDS_BRANCH), ctx
    declared = ctx.declaration.declaration.release_command() if ctx.declaration is not None else None
    if declared is not None and not operate.rolled_back(ctx) and (_needs_look(ctx) or operate.decided_rollback(ctx)):
        report, why = release.look(ctx)
        cause = why
        if report is not None and report.status == "failed":
            cause = "bản phát hành %s nay được báo là không đạt: người hoàn tác hoặc phát hành lại" % report.version
        elif report is not None and report.status == "rolled-back":
            cause = release.record(ctx, report)
        if cause is not None:
            return Step(stage, "human", [cause], "kết quả phát hành: làm theo lời trên rồi nhắn “tiếp”"), ctx
        ctx = run.factory()
    if operate.rolled_back(ctx):
        said = operate.note_rollback(ctx)
        if said is not None:
            return Step(stage, "human", [said], "không ghi được giờ hoàn tác vào `operational-feedback.md`; xem lời trên"), ctx
        ctx = run.factory()
    return None, ctx


def _operate_after(ctx: Context) -> Optional[Step]:
    """When the usual checks pass: still watching, or nothing was ever reported, is not done."""
    stage = STAGE_OPERATE
    if not _released(ctx):
        return None
    if operate.decided_rollback(ctx) and not operate.rolled_back(ctx):
        text = "người đã quyết hoàn tác: người (hay hệ thống triển khai) hoàn tác theo đường lui, rồi nhắn “tiếp”; chờ lệnh `release` báo `rolled-back`"
        return Step(stage, "human", ["hoàn tác"], text)
    if operate.closed(ctx):
        return None
    end = operate.ends_at(ctx)
    if end is not None and operate.in_window(ctx):
        text = "còn theo dõi tới %s; gọi `aw next` sau để lấy tín hiệu mới" % end.strftime("%Y-%m-%dT%H:%M:%SZ")
        return Step(stage, "human", ["theo dõi"], text)
    if operate.signal_count(ctx) == 0:
        return Step(stage, "human", ["signals"], "hết khoảng theo dõi mà hệ thống giám sát chưa báo tín hiệu nào; người xem lệnh `signals` của lời khai rồi nhắn “tiếp”")
    return None


def _unruled(ctx: Context, stage: str) -> Optional[Step]:
    """A stop when what a rule decided in `stage` does not hold (INV-019): only the person mends that, by deciding
    themself, so it is no finding for the agent. It comes after the judges: without them the person could not decide."""
    from aw import ruled

    found = ruled.inv_019(ctx, stage)
    if not found:
        return None
    own = ruled.unheld(ctx, stage)
    if own:  # one package, that the person reads and approves
        return Step(stage, "human", own, "luật đã duyệt thay mà không có hiệu lực: %s" % "; ".join(f.message for f in found))
    said = "\n".join("- " + str(f) for f in found)  # `text` is what the person is shown
    text = "có quyết định theo luật không có hiệu lực, agent không tự sửa được. Dừng: người quyết lại từng mục:\n" + said
    return Step(stage, "human", _findings_text(found), text)


def _interview(ctx: Context) -> Optional[Step]:
    """The person answers what the agent asked before it writes the requirements (D-213). Nothing is remembered: the
    questions are there, and `requirements.md` is not."""
    questions = interviewed(ctx)
    if not questions:
        return None
    text = (
        "agent hỏi trước khi viết yêu cầu (%d câu). Người trả lời từng câu (`aw answer %s`), hay cho viết luôn theo các giả định đã ghi "
        "(`aw say \"cứ viết đi\"`). In gói cho người bằng `aw show`; %s" % (len(questions), questions[0], decisions.THEN)
    )
    return Step("require", "human", questions, text)


def _stage(run: _Run, ctx: Context, stage: str) -> Tuple[Optional[Step], Context]:
    """The step of `stage`, or None when it is done."""
    loaded = ctx.declaration
    if loaded is None or loaded.unapproved_parts:
        why = (
            "lời khai còn phần chưa duyệt: %s" % ", ".join(loaded.unapproved_parts)
            if loaded is not None
            else (ctx.problems.get("declaration") or ctx.problems.get("base") or "chưa đọc được lời khai")
        )
        text = "%s. Người duyệt chạy `aw approve declaration` (trên nhánh đích) rồi merge" % why
        return Step(stage, "human", ["declaration"], text), ctx

    left = leftover_skipped(ctx, stage)
    if left:
        why = "; ".join(leftover_text(a, approval_problem(ctx, a) or "") for a in left)
        return Step(stage, "human", left, why + ". In gói cho người bằng `aw show`; dừng ở đây"), ctx

    if run.act and stage in (STAGE_IMPLEMENT, STAGE_VERIFY):  # where the commands of the project run in the worktree
        broken = treesetup.ensure(ctx)
        if broken is not None:
            text = "chưa chuẩn bị được worktree: %s. Người sửa môi trường hay lời khai rồi nhắn “tiếp”" % broken
            return Step(stage, "human", ["declaration"], text), ctx

    if stage == STAGE_VERIFY:
        return _verify_gate(run, ctx)

    if stage == STAGE_DEPLOY:
        return _deploy_gate(run, ctx)

    if stage == STAGE_OPERATE:
        if not _released(ctx):
            return None, ctx  # no release: nothing to watch, nothing to write
        early, ctx = _operate_before(run, ctx)
        if early is not None:
            return early, ctx

    if stage == STAGE_IMPLEMENT:
        gated = _implement_gate(run, ctx)
        if gated is not None:
            return gated, ctx
        if run.act:
            ctx = run.factory()

    held_first = _interview(ctx) if stage == "require" else None
    if held_first is not None:
        return held_first, ctx

    reasons = work_reasons(ctx, stage)
    if reasons:
        return _work(run, ctx, stage, reasons), ctx

    if stage == "design":
        # a `high` design walks its four steps before any check of the stage; nothing here is counted
        held = decisions.gate(ctx)
        if held is not None:
            kind, items, text = held
            if kind == "work":
                return _work(run, ctx, stage, [text]), ctx
            return Step(stage, "human", items, text), ctx

    blocking, warned = registry.run(stage, registry.PRE, ctx)
    warnings = _findings_text(warned)
    if blocking:
        return _fix(run, ctx, stage, PRE, blocking, warnings), ctx

    found: List[Finding] = []
    for p in judge.passes(ctx, stage):
        current = judge.current(ctx, p)
        if current is None:
            result = "%s/%s/%s%s" % (judge.PACKAGES, ctx.work.name, p.key, judge.RESULT_SUFFIX)
            if judge.waiting(ctx, p):
                text = (
                    "lượt chấm `%s` đã giao cho một phiên agent khác và chưa có kết quả: phiên đó làm gói `%s/%s/%s.md`, ghi kết quả vào "
                    "`%s` rồi chạy `aw save %s`. %s" % (p.key, judge.PACKAGES, ctx.work.name, p.key, result, result, _OR_CONTINUE)
                )
                return Step(stage, "session", [p.key], text, warnings), ctx
            if not run.act:
                return Step(stage, "work", [p.key], "chờ chấm lượt `%s`: agent gọi `aw next`" % p.key, warnings), ctx
            try:
                outcome = judge.run(ctx, p)
            except Refused as e:
                return Step(stage, "fix", [str(e)], "bước chấm không chạy được; làm theo lời trên rồi gọi `aw next`", warnings), ctx
            if outcome.kind == judge.SESSION:
                where = outcome.package_path
                text = (
                    "lượt chấm `%s` cần một phiên agent khác (%s). Bảo người mở phiên mới và đưa gói `%s`; phiên đó "
                    "ghi kết quả vào `%s` rồi chạy `aw save %s`. %s" % (p.key, outcome.reason, where, result, result, _OR_RERUN)
                )
                return Step(stage, "session", [p.key], text, warnings), ctx
            ctx = run.factory()
            current = judge.current(ctx, p)
            if current is None:
                return Step(stage, "fix", [p.key], "kết quả chấm vừa ghi không đọc lại được; gọi lại `aw next`", warnings), ctx
        found += judge.evaluate(ctx, current)
    warnings += ["agent chấm ngờ: %s" % said for said in judge.doubts(ctx, stage)]
    if found:
        return _fix(run, ctx, stage, JUDGE, found, warnings), ctx

    # the machine's checks and the judges passed; a count of `post` stays until `post` passes too
    _forget(run, ctx, stage, (PRE, JUDGE))
    unruled = _unruled(ctx, stage)
    if unruled is not None:
        return unruled, ctx
    people = waiting(ctx, stage)
    post = registry.run(stage, registry.POST, ctx)[0]
    if people:
        text = "chờ người duyệt: %s. In gói cho người bằng `aw show`; %s" % (", ".join(people), decisions.THEN)
        return Step(stage, "human", people, text, warnings), ctx
    if post:
        return _fix(run, ctx, stage, POST, post, warnings), ctx
    _forget(run, ctx, stage, (POST,))
    if stage == STAGE_OPERATE:
        return _operate_after(ctx), ctx
    return None, ctx


# --- the loop ---------------------------------------------------------------------------------------


def order(ctx: Context) -> List[str]:
    """The stages this work runs, in order: the job type's skipped stages left out, and the optional
    ones an approved `requirements` records as skipped (`optional_skips`)."""
    job = ctx.job_type()
    skipped: List[str] = optional_skips(ctx)
    for found in ctx.contract.data["job_types"]["types"]:
        if found["id"] == job:
            skipped += found["skipped"]
    return [s for s in ctx.contract.stage_ids() if s not in skipped]


def _lost(ctx: Context) -> Tuple[Optional[Step], List[str]]:
    """A stop when an approval record that was committed is gone (spec SP4d2 §5.2), and a warning when
    that could not be checked. Words only of the record's target, kind, time and file (INV-015)."""
    try:
        lost = kept_records.verify(ctx.git, ctx.work.rel)
    except (GitError, OSError, ValueError) as e:
        return None, ["không kiểm được các dấu duyệt đã commit còn đủ không (%s); chạy lại `aw next` khi git ổn" % type(e).__name__]
    if not lost:
        return None, []
    lines = []
    files: Dict[str, None] = {}
    for m in lost:
        where = ctx.work.rel + "/" + kept_records.WORK_FILE if m.file == kept_records.WORK_FILE else APPROVALS_DIR + "/" + m.file
        files[where] = None
        lines.append("- %s (%s, %s) trong `%s`" % (m.target, m.kind, m.at, where))
    text = (
        "mất %d dấu duyệt đã commit:\n%s\n"
        "File chỉ hỏng ở worktree, chưa commit, thì người chạy `git checkout HEAD -- %s`. Đã commit rồi thì trả lại bằng `git checkout <commit trước khi mất> -- <tệp>` hay `git revert <commit làm mất>` "
        "(`git log --oneline -- <tệp>` tìm commit). Thu hồi một dấu là ghi bản ghi `reject`, không phải xoá."
    ) % (len(lost), "\n".join(lines), " ".join(files))
    return Step(ctx.contract.stage_ids()[0], "human", [m.label() for m in lost], text), []


def _step(factory: ContextFactory, act: bool) -> Step:
    stop, warned = _lost(factory())
    if stop is not None:
        return stop
    step = _stepped(factory, act)
    return replace(step, warnings=[*step.warnings, *warned]) if warned else step


def _behind(ctx: Context, fetch: bool) -> bool:
    """The merge is behind: what the person said about the work before it steers nothing any more."""
    return ctx.past_gate is not None or is_merged(ctx, fetch)


def _steered(factory: ContextFactory, ctx: Context, act: bool) -> Optional[Step]:
    """What the words of the person make of the work before anything else is handed out (spec SP10 §5.4): it is
    cancelled, it rests, they wait to be read, or the person has to agree to what they cost. None when it goes on.
    The step keeps the stage where the work stands."""
    over, rest, found = directives.ending(ctx), directives.paused(ctx), directives.opened(ctx)
    status = directives.status(ctx, found) if found is not None else directives.DONE
    if found is not None and directives.ends(ctx, found):
        rest = None  # a work that rests can still be ended
    if over is None and rest is None and status not in (directives.NEW, directives.ASK) or _behind(ctx, fetch=act):
        return None
    stage = _walked(_Run(factory, False), ctx).stage
    if over is not None:
        text = "người đã huỷ việc này (%s): “%s”. Không làm gì thêm ở đây; nhánh và hồ sơ được giữ, không merge." % (over.id, directives.cited(over))
        return Step(stage, "cancelled", [over.id], text)
    if rest is not None:
        text = "người cho việc này tạm dừng: “%s”. Dừng ở đây, đừng sửa gì; người gõ `/aw tiếp` thì việc chạy tiếp từ đúng chỗ này." % rest
        return Step(stage, "paused", [], text)
    assert found is not None
    if status == directives.NEW:
        text = "người vừa nói thêm (%s). Trước khi làm gì khác, đọc lời đó ở `%s/%s` rồi xếp loại bằng `aw directive`" % (found.id, ctx.work.rel, directives.FILE)
        return Step(stage, "directive", [found.id], text)
    if directives.meaning(found) == CANCEL:
        why = "chờ người xác nhận huỷ việc (%s)" % found.id
    elif directives.unmoved(ctx, found):
        why = "chờ người đồng ý rằng lời đổi ý (%s) không phải đổi gì: agent xét rồi và giữ nguyên" % found.id
    else:
        redone = directives.cost(ctx, directives.on(found)).tasks
        why = "chờ người đồng ý làm lại task đã xong vì lời đổi ý (%s): %s" % (found.id, ", ".join(redone))
    return Step(stage, "human", [found.id], "%s (%s). In gói cho người bằng `aw show`; %s" % (why, directives.how(ctx, found.id), decisions.THEN))


def held_by_words(factory: ContextFactory) -> Optional[Step]:
    """The step the words of the person make of the work, worked out only; None when they hold nothing."""
    return _steered(factory, factory(), False)


def unread(factory: ContextFactory) -> List[str]:
    """The words of the person that the agent has not read, whatever else holds the work; none once it is merged."""
    ctx = factory()
    found = [i.id for i in directives.items(ctx) if directives.status(ctx, i) == directives.NEW]
    return [] if not found or _behind(ctx, fetch=False) else found


def held(step: Step) -> str:
    """What the agent is told when it goes on while the words of the person come first."""
    said = HELD[step.kind]
    return said % shown(", ".join(step.items)) if "%s" in said else said


def _stepped(factory: ContextFactory, act: bool) -> Step:
    ctx = factory()
    tampered = _tampered(ctx)
    if tampered is not None:
        return tampered
    steered = _steered(factory, ctx, act)
    return steered if steered is not None else _walked(_Run(factory, act), ctx)


def _walked(run: _Run, ctx: Context) -> Step:
    """The step of the first stage that is not done."""
    factory, act = run.factory, run.act
    if "declaration" in ctx.problems and ctx.past_gate is None:
        # the gate is closed: the merge may be newer than the last fetch (D-185), so look once more
        target.refresh(ctx, fetch=act)
        ctx = factory()
    stages = ctx.contract.stage_ids()
    if ctx.past_gate is not None:  # the change is on the target and the engine moved on: what follows the merge is left
        stages = [stage for stage in stages if stage in (STAGE_DEPLOY, STAGE_OPERATE)]
    # which stages are skipped is read again each round: the person's approval may come in between
    for stage in stages:
        if stage not in order(ctx):
            continue
        if stage not in registry.IMPLEMENTED:
            raise NotImplementedStage(stage, registry.SLICE.get(stage, "sau"))
        step, ctx = _stage(run, ctx, stage)
        asked = [r for r in ctx.state.reopen if r.stage == stage]
        if step is not None:
            return _past_gate_said(step, ctx)
        if not asked:
            if act and redo.entries(ctx, stage):
                _change(ctx, lambda s: _clear_redo(s, stage), "aw: %s xong, đóng danh sách làm lại" % stage)
                ctx = factory()
            continue
        entry = asked[0]
        if not _closable(ctx, entry):
            reason = "mở lại `%s` vì `%s` (%s xin): %s" % (stage, entry.because, entry.by, entry.reason)
            return _past_gate_said(_work(run, ctx, stage, [reason]), ctx)
        if not act:
            continue
        def close(s: State) -> None:
            _close(s, entry)
            _clear_redo(s, stage)

        _change(ctx, close, "aw: đóng yêu cầu mở lại %s" % stage)
        ctx = factory()
    return _past_gate_said(Step(order(ctx)[-1], "done", [], "mọi stage đã xong"), ctx)


def _past_gate_said(step: Step, ctx: Context) -> Step:
    """The step with why the closed declaration gate was passed, when it was (D-185)."""
    said = ctx.past_gate
    return replace(step, warnings=[*step.warnings, said]) if said is not None else step


def _close(state: State, entry: Reopen) -> None:
    for k, r in enumerate(state.reopen):
        if r.to_dict() == entry.to_dict():
            del state.reopen[k]
            return


def _clear_redo(state: State, stage: str) -> None:
    state.redo[:] = [e for e in state.redo if not (isinstance(e, dict) and e.get("stage") == stage)]


def next_step(ctx_factory: ContextFactory) -> Step:
    """`aw next`: work out the step and do what needs no agent on the way (judges, frames, counts).

    Raises NotImplementedStage when the next stage is not in this slice.
    """
    return _step(ctx_factory, True)


def peek(ctx_factory: ContextFactory) -> Step:
    """The step `next` would give, changing nothing: no judge is run, nothing is written."""
    return _step(ctx_factory, False)


# --- reopen, continue -------------------------------------------------------------------------------


def current_stage(ctx_factory: ContextFactory) -> str:
    """The stage being worked on (the first stage of a later slice once these are all done)."""
    try:
        return peek(ctx_factory).stage
    except NotImplementedStage as e:
        return e.stage


def reopen_entry(ctx: Context, stage: str, because: str, reason: str, by: str) -> Reopen:
    """A request to reopen `stage`, with the versions of its outputs now and the time (R8)."""
    versions = _versions(ctx, outputs(ctx, stage))
    return Reopen(stage, because, reason, by, {"versions": versions, "at": _now()})


def add_reopen(ctx: Context, stage: str, because: str, reason: str, by: str) -> None:
    """Record a request to reopen `stage`, in a commit of its own."""
    entry = reopen_entry(ctx, stage, because, reason, by)

    def change(state: State) -> None:
        state.reopen.append(entry)

    _change(ctx, change, "aw: mở lại %s (%s)" % (stage, because))


def reset_failures(ctx: Context) -> Mapping[str, object]:
    """`aw continue`: forget every count, and every session still waited for (D-209). Returns what was counted."""
    before = dict(ctx.state.failures)

    def change(state: State) -> None:
        state.failures.clear()
        state.other.pop(judge.SESSIONS, None)

    _change(ctx, change, "aw: người cho chạy tiếp, đặt lại bộ đếm lỗi và thôi chờ phiên khác")
    return before


__all__ = [
    "KINDS",
    "SAID",
    "NotImplementedStage",
    "Step",
    "add_reopen",
    "current_stage",
    "next_step",
    "peek",
    "reopen_entry",
    "reset_failures",
]
