"""The commands of a work besides `start`, `source add`, `status` (spec SP4a §5.2, §5.6; SP3b §5.1, §5.7):
`save` for the agent; `approve`, `answer`, `set`, `confirm`, `reject`, `continue` for the person;
`reopen` for both.

A person's command shows what it is about to record, asks for `yes` at the console, records it and
saves what it changes in one commit through the save path. Whatever the agent wrote is shown as it
is to the eye (`packages.shown_text`); what the person types is checked before it is written.
"""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from aw import approvals, checks, decisions, depcmd, directives, exceptions, journal, judge, loop, merging, packages, pending, prtext, redo, review, reviewer, runner
from aw import publish as publishing, target as targets
from aw import evidence, machine_runs
from aw.checks import Context, approval_problem, breakdown, deploy, design
from aw.checks.registry import IMPLEMENTED, SLICE
from aw.checks.breakdown import TASKS_FILE
from aw.checks.design import DESIGN_FILE
from aw.checks.require import QUESTIONS_FILE
from aw.console import Console, Refused, require_human
from aw.contract import Contract, load_contract
from aw.formats import ARTIFACT_FILES, DESIGN, OPEN_QUESTIONS, REQUIREMENTS, REVIEW, SAVEABLE, review_number, spec_for
from aw.formats.directives import CANCEL
from aw.formats.read import HEAD, Doc, parse, render
from aw.formats.review import DECIDED
from aw.formats.schema import FieldSpec, FileSpec
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.state import Reopen, State
from aw.store import (
    WORK_ITEM_FILE,
    SaveResult,
    WorkDir,
    _parts,
    _version,
    save_files,
    save_record,
    save_sources,
    save_state,
    tampered,
)
from aw.text import digest, normalise, normalise_str

APPROVABLE = ("work-item", "requirements", "design")
REJECTABLE = APPROVABLE + ("task-plan", "review-report")  # a plan is not approved; the person may still send it back
# († field, the kind of owner: an item prefix or `head`) -> the artifact
HUMAN_FIELDS: Dict[Tuple[str, str], str] = {
    ("Risk", HEAD): "requirements",
    ("Durable", "REQ"): "requirements",
    ("Durable", "DEC"): "design",
    ("Resolution", "ALERT"): "requirements",
    ("Release", HEAD): "delivery",
    ("Decision", "CMT"): "comments",
    ("Window", HEAD): "operational-feedback",
    ("Decision", "OPS"): "operational-feedback",
    ("Rollback", "OPS"): "operational-feedback",
}
# artifacts whose † fields are set without the stage's checks passing first: the gate of `deploy`
# needs the very field being set, and a comment belongs to no stage
_NO_STAGE_CHECK = ("delivery", "comments", "operational-feedback")
_WITH_REASON = {"Release": "no", "Decision": "skip"}
_OPS_REASON = {"Decision": "dismiss"}  # the word that carries a reason for an item of `operate`
_QUESTION = re.compile(r"Q-[1-9][0-9]{0,8}")
_ITEM = re.compile(r"([A-Z]+)-[1-9][0-9]{0,8}")
_DECISION = re.compile(r"DEC-[1-9][0-9]{0,8}")
_TASK = re.compile(r"TSK-[1-9][0-9]{0,8}")
_DIRECTIVE = re.compile(r"DIR-[1-9][0-9]{0,8}")
_REASON_LINES = 50
_CAUSE = re.compile(r"[A-Z]{1,10}-[1-9][0-9]{0,8}")
_TEXT_LIMIT = 2000
_SOURCE_DRAFT = re.compile(r"([1-9][0-9]{0,5})\.md")
_EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


@functools.lru_cache(maxsize=None)
def _contract() -> Contract:
    """The contract, read once per process (it is the engine's own, fixed while it runs)."""
    return load_contract()


def build(work: WorkDir) -> Context:
    """The context of `work` as saved now."""
    return checks.build(work, _contract())


_build = build


def factory(work: WorkDir) -> loop.ContextFactory:
    return lambda: build(work)


def _typed(value: str, what: str) -> str:
    """Words a person (or the agent's command line) gives, fit to be written into a file: one line,
    printable, not empty, not too long, no secret. Never quoted back."""
    value = value.strip()
    if scan_secrets(value):
        raise Refused("%s giống một secret nên không ghi (không in lại)" % what)
    if not value:
        raise Refused("%s rỗng; chưa ghi gì" % what)
    if len(value) > _TEXT_LIMIT:
        raise Refused("%s dài quá %d ký tự; chưa ghi gì" % (what, _TEXT_LIMIT))
    if any(not (c.isprintable() or c == " ") for c in value):
        raise Refused("%s có ký tự điều khiển hay ký tự ẩn; chưa ghi gì" % what)
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise Refused("%s không phải UTF-8; chưa ghi gì" % what) from None
    return value


def _snapshot(ctx: Context, rel: str) -> Tuple[str, Doc]:
    """The text of a saved file the person's command writes into, read once, and its parse: what is
    shown is this text and what is stamped is built from it. Refused when the file is not as the save
    path recorded it, is malformed, or is not what the checks above were run on."""
    if rel in tampered(ctx.work):
        raise Refused("%s/%s đã bị sửa ngoài `aw save`; lưu lại nó trước (`aw save %s`)" % (ctx.work.rel, rel, rel))
    parsed = ctx.parsed(rel)
    if parsed.doc is None or parsed.error is not None:
        raise Refused(parsed.error or "chưa có `%s`" % rel)
    text = ctx.work.read(rel)
    spec = spec_for(rel)
    assert spec is not None
    doc = parse(spec, text, rel)[0] if text is not None else None
    if text is None or doc is None or doc.parts != parsed.doc.parts:
        raise Refused("%s đã đổi trong lúc đọc; chưa ghi gì, chạy lại lệnh" % rel)
    return text, doc


def _with_field(text: str, doc: Doc, owner: str, name: str, value: str) -> str:
    """`text` with the field `name` of `owner` holding `value`; every other line as it is."""
    if owner == HEAD:
        line = doc.head_lines.get(name)
    else:
        item = doc.item(owner)
        line = item.field_lines.get(name) if item is not None else None
    lines = text.split("\n")
    if line is None or not lines[line - 1].startswith("- %s:" % name):
        raise Refused("không thấy trường `%s` của `%s` để ghi" % (name, owner))
    lines[line - 1] = "- %s: %s" % (name, value)
    return "\n".join(lines)


def _with_value(spec: FileSpec, owner: str, name: str, value: str, snapshot: Tuple[str, Doc]) -> Tuple[str, str, Doc]:
    """(file, its text with `value` in the † field, the parse of that): nothing else of it changed. Refused otherwise."""
    rel = [r for r, s in ARTIFACT_FILES.items() if s is spec][0]
    text, doc = snapshot
    new_text = normalise_str(_with_field(text, doc, owner, name, value))
    new_doc, problems = parse(spec, new_text, rel)
    new_item = new_doc.item(owner)
    held = new_doc.head.get(name) if owner == HEAD else (new_item.fields.get(name) if new_item is not None else None)
    if problems or held != value:
        raise Refused("giá trị làm `%s` sai khuôn (ký tự đặc biệt?); chưa ghi gì" % rel)
    if any(new_doc.parts.get(k) != v for k, v in doc.parts.items() if k != owner):
        raise Refused("ghi trường đổi cả phần khác của `%s`; chưa ghi gì" % rel)
    return rel, new_text, new_doc


def mark_durable(console: Console, ctx: Context, artifact: str, ident: str, mark: Callable[[str, Dict[str, str]], approvals.Record]) -> None:
    """Write `Durable: yes` on an item with the record `mark` makes of (its digest, the value): for `aw.ruled` only."""
    rel = loop.FILE_OF[artifact]
    spec = ARTIFACT_FILES[rel]
    problems = loop.not_ready(ctx, loop.stage_of(ctx, artifact) or "")
    if problems:
        raise Refused("`%s` chưa đạt kiểm của máy hay bước chấm; làm xong đã:\n%s" % (artifact, "\n".join("- %s" % packages.shown_text(p) for p in problems)))
    snapshot = _snapshot(ctx, rel)
    if snapshot[1].item(ident) is None:
        raise Refused("không có `%s` trong %s" % (ident, rel))
    _, new_text, new_doc = _with_value(spec, ident, "Durable", "yes", snapshot)
    found = mark(new_doc.parts[ident], {"%s.Durable" % ident: "yes"})
    records = [*ctx.records, found]
    saved = save_files(
        ctx.work, {rel: new_text}, "aw: luật đặt dấu lưu bền cho %s" % ident, approvals.human_values(records, new_doc), None, found,
        keep_drafts=True, high_records=_high_records(ctx, spec, records),
    )
    _refuse_unless(saved, "không ghi được")
    _update_draft(console, ctx.work, spec, rel, ident, "Durable", "yes")


def _write_field(
    console: Console,
    ctx: Context,
    spec: FileSpec,
    owner: str,
    name: str,
    value: str,
    record_target: str,
    extra: Dict[str, object],
    snapshot: Tuple[str, Doc],
    change: Optional[Callable[[State], None]] = None,
) -> Tuple[Doc, approvals.Record]:
    """Record the person's value of a † field and save the file with it, in one commit (with `change`
    of `state.json`, if any). `snapshot`: the text the person was shown and its parse; nothing is written
    when the file is not that text any more."""
    rel, new_text, new_doc = _with_value(spec, owner, name, value, snapshot)
    by = approvals.confirm(console, ctx.git)
    fresh = _build(ctx.work)
    if fresh.work.read(rel) != snapshot[0]:
        raise Refused("%s đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % rel)
    values = {"%s.%s" % (owner, name): value}
    found = approvals.record(
        "set",
        record_target,
        new_doc.parts[owner],
        by,
        extra={"artifact": spec.kind, "values": values, **extra},
        after=approvals.newest_at(fresh.records, record_target),
    )
    human = approvals.human_values([*fresh.records, found], new_doc)
    saved = save_files(
        ctx.work,
        {rel: new_text},
        "aw: người ghi %s.%s" % (owner, name),
        human,
        None,
        found,
        keep_drafts=True,
        change=change,
        high_records=_high_records(fresh, spec, [*fresh.records, found]),
    )
    _refuse_unless(saved, "không ghi được")
    _update_draft(console, ctx.work, spec, rel, owner, name, value)
    return new_doc, found


def _high_records(ctx: Context, spec: FileSpec, records: Sequence[approvals.Record]) -> Optional[Sequence[approvals.Record]]:
    """What a save of `design.md` is held against in a `high` job; None for any other save."""
    return records if spec is DESIGN and design.is_high(ctx) else None


def _update_draft(console: Console, work: WorkDir, spec: FileSpec, rel: str, owner: str, name: str, value: str) -> None:
    """Give the agent's draft of `rel` the person's value too, so that saving it keeps the value."""
    path = work.draft / rel
    if not path.is_file():
        return
    try:
        text = normalise(path.read_bytes())
        doc = parse(spec, text, rel)[0]
        new_text = _with_field(text, doc, owner, name, value)
    except (OSError, UnicodeDecodeError, Refused):
        console.write("chưa ghi được `%s` vào nháp %s; agent chép giá trị đã lưu vào nháp trước khi lưu nó" % (name, rel))
        return
    try:
        path.write_bytes(new_text.encode("utf-8"))
    except OSError:
        console.write("chưa ghi được nháp %s" % rel)


def _refuse_unless(saved: SaveResult, what: str) -> None:
    if not saved.ok:
        raise Refused("%s, chưa ghi gì:\n%s" % (what, "\n".join(saved.messages())))


# --- save ---------------------------------------------------------------------------------------------


def _located(work: WorkDir, arg: str, cwd: Path) -> Tuple[str, Path, bool]:
    """(path in the work directory, file, whether it is the saved file) of what `aw save <arg>` names:
    a draft, or a saved file edited by hand; a bare name, and `review/<n>.md` as the review package
    writes it, are looked for among the drafts, then the saved files."""
    given = Path(arg)
    candidates = [given if given.is_absolute() else cwd / given]
    if not given.is_absolute() and ("/" not in arg and "\\" not in arg or review_number(arg) is not None):
        candidates += [work.draft / arg, work.path / arg]
    for path in candidates:
        try:
            if not path.is_file():
                continue
            resolved = path.resolve()
        except (OSError, RuntimeError, ValueError):  # a name too long, a NUL, a link loop
            continue
        for root, saved in ((work.draft, False), (work.path, True)):
            try:
                rel = resolved.relative_to(root.resolve()).as_posix()
            except (ValueError, OSError):
                continue
            return rel, path, saved
    raise Refused(
        "không thấy file để lưu: chỉ lưu nháp ở `.aw/draft/%s/` hay file đã lưu ở `%s/` (người sửa tay)" % (work.name, work.rel)
    )


def _outside(ctx: Context) -> List[str]:
    inside = ctx.work.rel + "/"
    return sorted(p for p in ctx.git.dirty() if not p.startswith(inside))


def save(work: WorkDir, arg: str, cwd: Path) -> str:
    """`aw save <file>`: a draft (or a saved file edited by hand) through the save path, or a judge's
    result written by hand. Returns what to tell; Refused with every reason otherwise."""
    refuse_held(work)
    ctx = _build(work)
    if arg.endswith(judge.RESULT_SUFFIX):
        given = Path(arg)
        file = given if given.is_absolute() else cwd / given
        if file.name == reviewer.RESULT_NAME:
            return reviewer.accept_manual(ctx, file)
        p = judge.save_result(ctx, file)
        return "đã lưu kết quả chấm lượt `%s` (by: manual); gọi `aw next`" % p.key
    rel, path, from_saved = _located(work, arg, cwd)
    spec_of = ARTIFACT_FILES.get(rel)
    # the statement of the change is written while the code is being changed (spec SP4b2 §5.2)
    outside = [] if spec_of is not None and loop.stage_of(ctx, spec_of.kind) == "implement" else _outside(ctx)
    if outside:
        listed = ", ".join("`%s`" % shown(p) for p in outside[:10])
        raise Refused("INV-017: stage này chỉ được ghi thư mục việc; file đổi ngoài nó: %s. Bỏ các thay đổi đó rồi lưu lại" % listed)
    if from_saved and (work.draft / rel).exists():
        raise Refused("có cả nháp `%s`; lưu nháp đó, hoặc xoá nó rồi lưu bản sửa tay" % rel)
    if rel.startswith("sources/"):
        raise Refused("nguồn được lưu cùng work item: `aw save %s`" % WORK_ITEM_FILE)
    if rel == WORK_ITEM_FILE:
        return _save_work_item(ctx)
    number = review_number(rel)
    if number is not None and number != review.current(ctx):
        raise Refused("chỉ lưu được báo cáo của lượt rà hiện tại; `aw next` mở lượt")
    spec = spec_for(rel) if number is not None else ARTIFACT_FILES.get(rel)
    if spec is None:
        known = ", ".join("`%s`" % name for name in SAVEABLE)
        raise Refused("không lưu được `%s`; lưu được: %s, và `<lượt>%s` của bước chấm" % (shown(rel), known, judge.RESULT_SUFFIX))
    try:
        text = normalise(path.read_bytes())
    except UnicodeDecodeError:
        raise Refused("`%s` không phải UTF-8" % rel) from None
    except OSError as e:
        raise Refused("không đọc được `%s`: %s" % (rel, e.strerror)) from e
    stage = loop.stage_of(ctx, spec.kind) or ""
    human = approvals.human_values(ctx.records, parse(spec, text, rel)[0]) if "approvals" not in ctx.problems else {}
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    if number is not None:
        human = reviewer.human_values(ctx, number, text)
    _refuse_long_interview(ctx, rel, text)
    built, before = ctx.state.pending.get(stage), work.version(spec.kind)
    saved = save_files(work, {rel: text}, "aw: lưu %s" % rel, human, built, high_records=_high_records(ctx, spec, ctx.records))
    _refuse_unless(saved, "không lưu `%s`" % rel)
    return "đã lưu %s/%s%s; gọi `aw next`" % (work.rel, rel, _as_it_was(work, spec.kind, before))


def _as_it_was(work: WorkDir, artifact: str, before: Optional[str]) -> str:
    """The agent saved `artifact` with nothing changed: said of the words of the person that still had to reach it."""
    same = directives.keep_as_is(work, artifact) if before is not None and work.version(artifact) == before else []
    return "; đã ghi: giữ nguyên, không đổi chữ nào theo %s" % ", ".join(same) if same else ""


def _refuse_long_interview(ctx: Context, rel: str, text: str) -> None:
    """Before `requirements.md` is there the agent asks once, and little (D-213). It has to be stopped when the file is
    saved: a `blocking` question that is saved can neither go nor be lowered (D-094)."""
    if rel != QUESTIONS_FILE or ctx.work.version("requirements") is not None:
        return

    def blocking(doc: Optional[Doc]) -> List[str]:
        return [q.id for q in doc.items if q.id.startswith("Q-") and q.fields.get("Level", "").strip() == "blocking"] if doc is not None else []

    before = ctx.parsed(QUESTIONS_FILE).doc
    now, saved = blocking(parse(OPEN_QUESTIONS, text, rel)[0]), blocking(before)
    new = [q for q in now if q not in saved]
    if not new:
        return
    if before is not None and set(saved) - set(loop.unanswered(ctx)):
        raise Refused("đã hỏi một lượt rồi: viết và lưu `requirements.md` trước, rồi mới lưu câu mới (%s) để người trả lời cùng lúc duyệt" % ", ".join(new))
    if len(now) > loop.ASKED_FIRST:
        raise Refused(
            "chưa có `requirements.md`: lượt hỏi trước tối đa %d câu `blocking`, đang có %d. Giữ những câu mà trả lời khác đi thì cả yêu cầu đổi; "
            "câu còn lại để `non-blocking`, hay lưu sau `requirements.md`" % (loop.ASKED_FIRST, len(now))
        )


def _save_work_item(ctx: Context) -> str:
    if ctx.declaration is None:
        raise Refused(ctx.problems.get("declaration") or ctx.problems.get("base") or "chưa đọc được lời khai")
    masking = ctx.declaration.approved_or_raise().masking()
    drafts: Dict[int, str] = {}
    folder = ctx.work.draft / "sources"
    if folder.is_dir():
        for path in sorted(folder.iterdir()):
            m = _SOURCE_DRAFT.fullmatch(path.name)
            if m is None or not path.is_file():
                raise Refused("nháp nguồn phải tên `<số>.md` (không có `%s`)" % shown(path.name))
            try:
                drafts[int(m.group(1))] = path.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                raise Refused("nháp nguồn `%s` không phải UTF-8" % path.name) from None
    before = ctx.work.version("work-item")
    saved = save_sources(ctx.work, drafts, masking, "aw: lưu work item", None, ctx.state.pending.get("plan"))
    _refuse_unless(saved, "không lưu work item")
    notes = ["đã lưu %s/%s%s" % (ctx.work.rel, WORK_ITEM_FILE, " cùng %d nguồn" % len(drafts) if drafts else "")]
    if saved.secrets or any("[redacted: secret]" in (ctx.work.read(r) or "") for r in ["sources/%d.md" % n for n in drafts]):
        notes.append("có đoạn chứa secret nên máy đã bỏ cả đoạn và thêm NOTICE")
    return "; ".join(notes) + _as_it_was(ctx.work, "work-item", before) + "; gọi `aw next`"


# --- approve, reject --------------------------------------------------------------------------------


def _artifact(name: str, allowed: Sequence[str] = APPROVABLE, what: str = "duyệt") -> str:
    if name not in allowed:
        more = ("declaration",) if what == "duyệt" else ()
        raise Refused("%s được: %s" % (what, ", ".join("`%s`" % a for a in tuple(allowed) + more)))
    return name


def approve(console: Console, work: WorkDir, artifact: str) -> str:
    """`aw approve <work-item|requirements|design>`: show the artifact (only the parts changed since
    the last approval), with the judgements, then record the person's approval of exactly that version.
    For `design` of a `normal` job, each decision not agreed to as it is gets its own `yes` first."""
    require_human(console)
    _refuse_unread(work)
    if artifact == "touched":
        return approve_touched(console, work)
    if artifact == "review-report":
        return _approve_report(console, work)
    approvals.identity(work.git)
    artifact = _artifact(artifact)
    # the files as they are now: shown below, and what is stamped is the version and parts of these
    seen = work.texts()
    ctx = _build(work)
    stage = loop.stage_of(ctx, artifact) or ""
    version = _version(seen, artifact)
    if version is None:
        raise Refused("chưa có `%s` để duyệt" % artifact)
    skipped = stage not in loop.order(ctx)  # left over from before the work skipped the stage
    if artifact == "design" and design.is_high(ctx):
        waiting = loop.unkept(ctx)
        if waiting:
            doc = _snapshot(ctx, DESIGN_FILE)[1]
            said = [
                "`aw confirm %s`" % d if decisions.chosen(ctx, doc, d) else "`aw choose %s`" % d for d in waiting
            ]
            raise Refused("việc `high`: mỗi quyết định được chọn rồi giữ trước khi duyệt thiết kế: %s" % ", ".join(said))
    problems = [] if skipped else loop.not_ready(ctx, stage)
    if problems:
        raise Refused(
            "`%s` chưa đạt kiểm của máy hay bước chấm nên chưa trình được:\n%s"
            % (artifact, "\n".join("- %s" % packages.shown_text(p) for p in problems))
        )
    if artifact == "requirements":
        open_questions = loop.unanswered(ctx)
        if open_questions:
            raise Refused("trả lời câu `blocking` trước (`aw answer %s`); yêu cầu có thể đổi theo câu trả lời" % open_questions[0])
        alerts = loop.unresolved_alerts(ctx)
        if alerts:
            raise Refused("xử lý lời báo trước: `aw set %s Resolution not-followed|legitimate`" % alerts[0])
    reopened = any(r.stage == stage for r in ctx.state.reopen)
    ruled = checks.approved_by_rule(ctx, artifact) is not None  # the person may still put their own word on it
    each = loop.unkept(ctx, by_person=ruled) if artifact == "design" else []
    if approval_problem(ctx, artifact) is None and not reopened and not each and not ruled:
        return "`%s` đã được duyệt ở phiên bản này; không có gì để duyệt" % artifact
    for decision in each:
        _agree(console, work, ctx, decision, seen)
    if each:
        ctx = _build(work)
    view = packages.artifact_view(ctx, artifact, seen)
    view += ["", "Kết quả chấm:"] + packages.judge_view(ctx, stage)
    manual = packages.manual_judged(ctx, stage)
    if manual:
        view.append(
            "\n!!! CẢNH BÁO: lượt %s chấm bằng tay (by: manual) dù lời khai có lệnh chấm. Lệnh chấm có thể đã bị "
            "làm hỏng để né nó; chỉ duyệt khi bạn đã tự đọc kỹ." % ", ".join("`%s`" % k for k in manual)
        )
    if skipped:
        view.append(
            "\n!!! Việc này đã bỏ `%s`: bản dưới đây không qua kiểm hay chấm lại. Duyệt để các stage sau được đọc nó, "
            "hoặc mở lại `require` để không bỏ nữa." % stage
        )
    changed = "`%s` đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % artifact
    if work.texts() != seen:  # something read for the view may be newer than `seen`: show nothing
        raise Refused(changed)
    console.write("\n".join(view))
    console.write("\nDuyệt `%s` phiên bản %s" % (artifact, version))
    by = approvals.confirm(console, work.git)
    fresh = _build(work)
    if work.texts() != seen:
        raise Refused(changed)
    found = approvals.record(
        "approve", artifact, version, by, _parts(seen, artifact), after=approvals.newest_at(fresh.records, artifact)
    )
    _refuse_unless(save_record(work, found, "aw: duyệt %s" % artifact), "không ghi được dấu")
    return "đã duyệt `%s`; agent gọi `aw next`" % artifact


def _agree(console: Console, work: WorkDir, ctx: Context, decision: str, seen: Dict[str, str]) -> None:
    """Show one decision of a `normal` design and record the person's `yes` to it as it is."""
    doc = _snapshot(ctx, DESIGN_FILE)[1]
    changed = "`design` đã đổi trong lúc bạn đọc; chưa ghi gì thêm, chạy lại lệnh"
    if work.texts() != seen:
        raise Refused(changed)
    console.write("\n".join(packages._part_text(ctx, "design", decision)))
    console.write("\nDuyệt quyết định `%s`" % decision)
    by = approvals.confirm(console, work.git)
    fresh = _build(work)
    if work.texts() != seen:
        raise Refused(changed)
    _record_kept(work, fresh, doc, decision, by)


def _record_kept(work: WorkDir, ctx: Context, doc: Doc, decision: str, by: Dict[str, str]) -> None:
    found = approvals.record(
        "confirm", decision, decisions.kept_digest(doc, decision), by, after=approvals.newest_at(ctx.records, decision)
    )
    _refuse_unless(save_record(work, found, "aw: người duyệt %s" % decision), "không ghi được dấu")


def reject(console: Console, work: WorkDir, artifact: str, reason: str) -> str:
    """`aw reject <artifact> <lý do>`: the agent gets `work` with the reason while the artifact stays as rejected."""
    if _DIRECTIVE.fullmatch(artifact):
        require_human(console)
        approvals.identity(work.git)
        return _on_directive(console, work, artifact, "reject", _typed(reason, "lý do"))
    if exceptions.EXC.fullmatch(artifact):
        return exceptions.reject(console, work, artifact, reason)
    if depcmd.DEP.fullmatch(artifact):
        return depcmd.reject(console, work, artifact, reason)
    require_human(console)
    approvals.identity(work.git)
    artifact = _artifact(artifact, REJECTABLE, "từ chối")
    reason = _typed(reason, "lý do")
    ctx = _build(work)
    version = ctx.work.version(artifact)
    if version is None:
        raise Refused("chưa có `%s`" % artifact)
    console.write("Từ chối `%s` phiên bản %s, lý do: %s" % (artifact, version, packages.shown_text(reason)))
    by = approvals.confirm(console, work.git)
    fresh = _build(work)
    if fresh.work.version(artifact) != version:
        raise Refused("`%s` đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % artifact)
    found = approvals.record("reject", artifact, version, by, note=reason, after=approvals.newest_at(fresh.records, artifact))
    _refuse_unless(save_record(work, found, "aw: từ chối %s" % artifact), "không ghi được")
    return "đã từ chối `%s`; agent gọi `aw next` để sửa theo lý do" % artifact


def confirm(console: Console, work: WorkDir, target: str) -> str:
    """`aw confirm <đích>`: the person agrees to one part apart from the whole (spec SP3a §5.7)."""
    require_human(console)
    approvals.identity(work.git)
    if _DIRECTIVE.fullmatch(target):
        return _on_directive(console, work, target, "confirm")
    _refuse_unread(work)
    if target == "rollback":
        return _confirm_rollback(console, work)
    if _DECISION.fullmatch(target):
        return _confirm_decision(console, work, target)
    if _TASK.fullmatch(target):
        return _confirm_task(console, work, target)
    if exceptions.EXC.fullmatch(target):
        return exceptions.confirm(console, work, target)
    if depcmd.DEP.fullmatch(target):
        return depcmd.confirm(console, work, target)
    raise Refused(
        "xác nhận được: `rollback` (`Release` và `## Rollback` của `delivery.md`), `DEC-n` (việc `high`), `TSK-n` (vượt ngưỡng số file), `EXC-n` (ngoại lệ); `dep:<tên>` (phụ thuộc mới không có quyết định), `DIR-n` (lời đổi ý hay huỷ việc); lời khai bị đụng thuộc lát SP4c1; "
        "`%s` không phải đích hợp lệ" % shown(target)
    )


def _on_directive(console: Console, work: WorkDir, ident: str, kind: str, reason: Optional[str] = None) -> str:
    """The person agrees to what following their own words would undo or end (`confirm`), or takes the words back
    (`reject`): spec SP10 §5.4."""
    ctx = _build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    if loop.is_merged(ctx):
        raise Refused("việc này đã merge. Muốn đổi thì mở việc mới.")
    waits = directives.answerable(ctx, ident, kind)
    if kind == "confirm" and directives.meaning(waits) != CANCEL:
        _refuse_unread(work)
    ended, seen = directives.cancelled(ctx), pending.of_words(ctx, ident)
    kept = directives.unmoved(ctx, waits) and directives.status(ctx, waits) == directives.ASK
    console.write("\n".join(pending.rows(seen)))
    if reason is not None:
        console.write("\n%s: %s" % ("Phải đổi" if kept else "Không làm theo `%s`, lý do" % ident, packages.shown_text(reason)))
    by = approvals.confirm(console, work.git)
    fresh = _build(work)
    said = directives.answerable(fresh, ident, kind)
    if pending.of_words(fresh, ident) != seen:
        raise Refused("`%s` hay cái giá của nó đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % ident)
    if kept and reason is not None:  # the agent says that nothing has to change, and the person says that it has to
        directives.say_again(work, ident, reason)
        return "đã ghi thêm vào `%s`: agent đọc lại rồi sửa; agent gọi `aw next`" % ident
    found = approvals.record(kind, ident, seen[0].digest, by, note=reason, after=approvals.newest_at(fresh.records, ident))
    cancels = directives.meaning(said) == CANCEL
    if kind == "confirm":
        what = "huỷ việc" if cancels else "đồng ý giữ nguyên" if kept else "đồng ý đổi"
        done = (
            "đã huỷ việc này. Nhánh, hồ sơ và worktree còn nguyên; đổi ý thì gõ /aw tiếp"
            if cancels
            else "đã ghi: giữ nguyên, không đổi gì theo `%s`; agent gọi `aw next`" % ident
            if kept
            else "đã đồng ý làm lại %s theo `%s`; agent gọi `aw next`" % (", ".join(directives.cost(fresh, directives.on(said)).tasks), ident)
        )
    else:
        what = "không làm theo %s" % ident
        done = "đã rút lệnh huỷ: việc chạy tiếp" if ended else "đã thôi: không huỷ việc này" if cancels else "đã rút `%s`: không đổi gì theo lời đó" % ident
        done += "; agent gọi `aw next`"
    _refuse_unless(save_record(work, found, "aw: người %s (%s)" % (what, ident)), "không ghi được dấu")
    told = _to_the_pull_request(work, not ended) if cancels and (ended or kind == "confirm") else ""
    return "%s. %s" % (done, told) if told else done


def _to_the_pull_request(work: WorkDir, ends: bool) -> str:
    """The gate of a pull request reads what is on `origin`: send it that the work ended, or goes on. What to tell the
    person, `""` when the branch never left this machine. It never raises: the mark is written."""
    try:
        return publishing.follow(_build(work), ends)
    except Exception as e:  # noqa: BLE001 — see above
        journal.unexpected(e)
        return publishing.not_followed(_build(work), ends, publishing.git_reason(str(e) or type(e).__name__))


def refuse_held(work: WorkDir) -> None:
    """The agent writes nothing while the words of the person come first. The hooks say so too; an agent without hooks
    is stopped here only (spec SP10 §5.4)."""
    held = loop.held_by_words(factory(work))
    if held is not None:
        raise Refused(loop.held(held))  # not the step's own text: it has their words, and a refusal is kept in the log


def _refuse_unread(work: WorkDir) -> None:
    """Nothing is approved over words the agent has not read: they may be about the very thing. They count while the
    work rests too, or while an end waits for its code: a step then speaks of that alone."""
    unread = loop.unread(factory(work))
    if unread:
        raise Refused("lời bạn vừa nói (%s) chưa được xử lý: để agent gọi `aw next` và đọc lời đó trước, rồi duyệt" % ", ".join(unread))


def _refuse_once_merged(ctx: Context) -> None:
    """`Release` and what was confirmed with it are fixed by the merge: a release may already be on its way, and a
    work that turned out not to release (or the reverse) would end with no result and nothing watched (spec SP6a §2)."""
    from aw import records
    from aw.checks import deploy as deploy_checks

    if records.read(ctx.git, ctx.work.name, deploy_checks.RESULT_FILE) is not None:
        raise Refused("việc này đã merge (kết quả ở `%s`): `Release` và xác nhận không đổi được nữa; phát hành lại hay hoàn tác làm ở hệ thống triển khai" % records.RECORDS_BRANCH)


def _confirm_rollback(console: Console, work: WorkDir) -> str:
    """The person agrees to `Release` and `## Rollback` of `delivery.md` as they are, before they merge (CAP-deploy-03)."""
    from aw.checks import deploy as deploy_checks

    ctx = _build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    _refuse_once_merged(ctx)
    doc = deploy_checks.delivery(ctx)
    if doc is None:
        raise Refused("chưa có `delivery.md`; agent soạn rồi `aw save delivery.md`")
    word = deploy_checks.release_word(doc)
    if word == "none":
        raise Refused("chưa đặt `Release`: `aw set head Release yes|\"no: <lý do>\"`")
    if deploy_checks.unwritten(deploy_checks.rollback_text(doc)):
        raise Refused("`## Rollback` của `delivery.md` chưa viết; agent viết rồi `aw save delivery.md`")
    if deploy_checks.confirmed(ctx) is not None:
        return "`Release` và `## Rollback` đã được xác nhận đúng như bây giờ; không có gì để xác nhận"
    head = ["--- `delivery.md`", "- Release: %s" % shown(doc.head.get("Release", ""))]
    if word == "yes":
        head.append("- Environment: %s" % shown(deploy_checks.environment(doc)))
    console.write("\n".join(head + ["", packages.shown_text(deploy_checks.rollback_text(doc))]))
    if word == "yes":
        console.write("\nXác nhận đường lui của bản phát hành này, trước khi bạn merge")
    else:
        console.write("\nXác nhận “không phát hành” và `## Rollback` này, trước khi bạn merge")
    wanted = deploy_checks.rollback_digest(ctx)
    by = approvals.confirm(console, ctx.git)
    fresh = _build(work)
    if deploy_checks.rollback_digest(fresh) != wanted or wanted is None:
        raise Refused("delivery.md đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh")
    found = approvals.record(
        "confirm", deploy_checks.ROLLBACK_TARGET, wanted, by,
        after=approvals.newest_at(fresh.records, deploy_checks.ROLLBACK_TARGET),
    )
    what = "phát hành" if word == "yes" else "không phát hành"
    _refuse_unless(save_record(work, found, "aw: người xác nhận %s và đường lui" % what), "không ghi được dấu")
    return "đã xác nhận; người merge bằng cách của bạn rồi gọi `aw next`"


def _confirm_task(console: Console, work: WorkDir, task: str) -> str:
    """The person agrees to why a task wider than the threshold has to be that wide (CAP-breakdown-05)."""
    ctx = _build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    problems = loop.not_ready(ctx, "breakdown")
    if problems:
        raise Refused(
            "`task-plan` chưa đạt kiểm của máy hay bước chấm nên chưa trình được:\n%s"
            % "\n".join("- %s" % packages.shown_text(p) for p in problems)
        )
    text, doc = _snapshot(ctx, TASKS_FILE)
    item = doc.item(task)
    if item is None:
        raise Refused("không có `%s` trong %s" % (task, TASKS_FILE))
    if task not in breakdown.over(ctx):
        raise Refused("`%s` không vượt ngưỡng số file nên không có gì để xác nhận" % task)
    if task not in loop.unconfirmed(ctx):
        return "lý do của `%s` đã được xác nhận cho đúng `Code` này; không có gì để xác nhận" % task
    console.write("\n".join(packages.task_view(ctx, item)))
    console.write("\nXác nhận lý do vượt ngưỡng của `%s`" % task)
    by = approvals.confirm(console, ctx.git)
    fresh = _build(work)
    if fresh.work.read(TASKS_FILE) != text:
        raise Refused("%s đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % TASKS_FILE)
    found = approvals.record(
        "confirm", task, breakdown.reason_digest(item), by, after=approvals.newest_at(fresh.records, task)
    )
    _refuse_unless(save_record(work, found, "aw: người xác nhận %s" % task), "không ghi được dấu")
    return "đã xác nhận lý do của `%s`; agent gọi `aw next`" % task


# --- the decisions of a `high` design ----------------------------------------------------------------


def _decision(work: WorkDir, dec: str) -> Tuple[Context, str, Doc]:
    """The context, text and parse of the design in which the person acts on `dec`: a `high` job whose
    `design` is saved, built from the inputs as they are, and has `dec` with at least two options."""
    ctx = _build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    if not design.is_high(ctx):
        raise Refused(
            "chỉ việc mức `high` mới chọn và giữ từng quyết định; ở việc `normal` người duyệt bằng `aw approve design`"
        )
    stale = loop.work_reasons(ctx, "design")
    if stale:
        raise Refused(
            "agent còn phải viết `design` (`aw next`):\n%s" % "\n".join("- %s" % packages.shown_text(s) for s in stale)
        )
    text, doc = _snapshot(ctx, DESIGN_FILE)
    item = doc.item(dec)
    if item is None:
        raise Refused("không có `%s` trong %s" % (dec, DESIGN_FILE))
    broken = design.decision_problems(ctx, item)
    if broken:
        raise Refused(
            "`%s` chưa trình được, agent còn phải sửa (`aw next`):\n%s"
            % (dec, "\n".join("- %s" % packages.shown_text(f.message) for f in broken))
        )
    return ctx, text, doc


def choose(console: Console, work: WorkDir, dec: str) -> str:
    """`aw choose DEC-n` (`high` jobs, CAP-design-07): the person reads the problem and the options —
    never the critique of an earlier choice —, chooses, and gives the reason in their words; the file
    gets `Chosen` and `### Reason`, loses `### Critique`, and the record of the choice goes in the same
    commit."""
    require_human(console)
    approvals.identity(work.git)
    if not _DECISION.fullmatch(dec):
        raise Refused("quyết định phải viết `DEC-<số>`")
    ctx, text, doc = _decision(work, dec)
    console.write("\n".join(packages.decision_view(doc, dec, critique=False)))
    item = doc.item(dec)
    assert item is not None
    letters = design.options(item)
    letter = console.ask("Phương án bạn chọn (%s): " % "/".join(letters)).strip()
    if letter not in letters:
        raise Refused("phải gõ đúng chữ của một phương án (%s); chưa ghi gì" % ", ".join(letters))
    console.write("Lý do bạn chọn, bằng lời của bạn; mỗi lần một dòng, dòng trống để kết.")
    lines: List[str] = []
    while True:
        line = console.ask("lý do> ")
        if not line.strip():
            break
        lines.append(_typed(line, "lý do"))
        if len(lines) > _REASON_LINES:
            raise Refused("lý do dài quá %d dòng; chưa ghi gì" % _REASON_LINES)
    if not lines:
        raise Refused("lý do rỗng; chưa ghi gì")
    reason = "\n".join(lines)
    new_text, new_doc = _with_choice(doc, dec, letter, reason)
    console.write(packages.shown_text("Ghi ở `%s`: Chosen: %s, lý do:\n%s" % (dec, letter, reason)))
    by = approvals.confirm(console, ctx.git)
    fresh = _build(work)
    if fresh.work.read(DESIGN_FILE) != text:
        raise Refused("%s đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % DESIGN_FILE)
    values = {dec + ".Chosen": letter, dec + ".Reason": reason}
    target = dec + decisions.CHOICE
    found = approvals.record(
        "set",
        target,
        decisions.choice_digest(new_doc, dec),
        by,
        extra={"artifact": DESIGN.kind, "values": values, "body": decisions.body_digest(new_doc, dec)},
        after=approvals.newest_at(fresh.records, target),
    )
    records = [*fresh.records, found]
    saved = save_files(
        work,
        {DESIGN_FILE: new_text},
        "aw: người chọn ở %s" % dec,
        approvals.human_values(records, new_doc),
        None,
        found,
        keep_drafts=True,
        high_records=records,
    )
    _refuse_unless(saved, "không ghi được")
    _choice_into_draft(console, work, dec, letter, reason, decisions.body_digest(new_doc, dec))
    return "đã ghi lựa chọn `%s` ở `%s`; agent gọi `aw next` để phản biện" % (letter, dec)


def _with_choice(doc: Doc, dec: str, letter: str, reason: str) -> Tuple[str, Doc]:
    """`design` with the choice of `dec` written; Refused when the words typed would be anything but
    the text of `### Reason`."""
    before = parse(DESIGN, render(doc), DESIGN_FILE)[0]
    item = before.item(dec)
    assert item is not None
    item.fields["Chosen"] = letter
    item.subsections["Reason"] = reason
    item.subsections.pop("Critique", None)
    new_text = normalise_str(render(before))
    new_doc, problems = parse(DESIGN, new_text, DESIGN_FILE)
    held = new_doc.item(dec)
    others = any(new_doc.parts.get(k) != v for k, v in doc.parts.items() if k != dec)
    if (
        problems
        or others
        or held is None
        or held.fields != item.fields
        or held.subsections != item.subsections
        or held.body != item.body
    ):
        raise Refused(
            "lý do làm `%s` sai khuôn (dòng mở bằng `#`, `<…>` hay ký tự đặc biệt?); chưa ghi gì" % DESIGN_FILE
        )
    return new_text, new_doc


def _choice_into_draft(console: Console, work: WorkDir, dec: str, letter: str, reason: str, body: str) -> None:
    """Give the agent's draft the person's choice too, while it puts the decision the same way."""
    path = work.draft / DESIGN_FILE
    if not path.is_file():
        return
    try:
        doc, problems = parse(DESIGN, normalise(path.read_bytes()), DESIGN_FILE)
        if problems or doc.item(dec) is None or decisions.body_digest(doc, dec) != body:
            raise Refused("nháp khác bản đã lưu")
        path.write_bytes(_with_choice(doc, dec, letter, reason)[0].encode("utf-8"))
    except (OSError, UnicodeDecodeError, Refused):
        console.write(
            "chưa ghi được lựa chọn vào nháp %s; agent chép `Chosen` và `### Reason` từ bản đã lưu vào nháp trước khi lưu nó"
            % DESIGN_FILE
        )


def _confirm_decision(console: Console, work: WorkDir, dec: str) -> str:
    """The person keeps their choice in `dec` after reading the critique."""
    ctx, text, doc = _decision(work, dec)
    if not decisions.chosen(ctx, doc, dec):
        raise Refused("bạn chưa chọn ở `%s` (như nó đang là): `aw choose %s`" % (dec, dec))
    item = doc.item(dec)
    assert item is not None
    if "Critique" not in item.subsections:
        raise Refused("`%s` chưa có `### Critique`; agent viết phản biện trước (`aw next`)" % dec)
    if decisions.kept(ctx, doc, dec, True):
        return "`%s` đã được bạn giữ như nó đang là; không có gì để xác nhận" % dec
    console.write("\n".join(packages.decision_view(doc, dec, critique=True)))
    console.write("\nGiữ lựa chọn ở `%s` (muốn đổi thì trả lời khác `yes` rồi `aw choose %s`)" % (dec, dec))
    by = approvals.confirm(console, ctx.git)
    fresh = _build(work)
    if fresh.work.read(DESIGN_FILE) != text:
        raise Refused("%s đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % DESIGN_FILE)
    _record_kept(work, fresh, doc, dec, by)
    return "đã giữ lựa chọn ở `%s`; agent gọi `aw next`" % dec


# --- answer, set -------------------------------------------------------------------------------------


def answer(console: Console, work: WorkDir, qid: str) -> str:
    """`aw answer Q-n`: the person's answer, whether it differs from the assumption, recorded as kind
    `set` on `Q-n` with the digest of the part holding the answer. A different answer reopens a
    `require` that was done."""
    require_human(console)
    approvals.identity(work.git)
    if not _QUESTION.fullmatch(qid):
        raise Refused("câu hỏi phải viết `Q-<số>`")
    ctx = _build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    snapshot = _snapshot(ctx, QUESTIONS_FILE)
    doc = snapshot[1]
    item = doc.item(qid)
    if item is None:
        raise Refused("không có `%s` trong %s" % (qid, QUESTIONS_FILE))
    stages = ctx.contract.stage_ids()
    now = loop.current_stage(factory(work))
    done = now not in stages or stages.index(now) > stages.index("require")
    console.write(packages.shown_text(doc.text(qid)))
    given = _typed(console.ask("Câu trả lời của bạn (một dòng): "), "câu trả lời")
    if given.lower() in ("none", "todo"):
        raise Refused("câu trả lời không được là `none` hay `TODO`")
    differs = console.ask("Khác giả định? (yes/no): ").strip()
    if differs not in ("yes", "no"):
        raise Refused("phải gõ đúng `yes` hoặc `no`; chưa ghi gì")
    console.write("Ghi `%s`: Answer: %s (khác giả định: %s)" % (qid, packages.shown_text(given), differs))
    change = None
    if differs == "yes" and done:
        entry = loop.reopen_entry(ctx, "require", qid, "câu trả lời %s khác giả định" % qid, "human")
        change = lambda state: state.reopen.append(entry)  # noqa: E731 — one commit with the answer
    _write_field(console, ctx, OPEN_QUESTIONS, qid, "Answer", given, qid, {"differs": differs}, snapshot, change)
    said = "đã ghi câu trả lời `%s`" % qid
    if change is not None:
        said += "; khác giả định nên `require` được mở lại"
    return said + "; agent gọi `aw next`"


def _field_spec(spec: FileSpec, owner: str, name: str) -> FieldSpec:
    specs = spec.head if owner == HEAD else [f for s in spec.items if owner.startswith(s.prefix + "-") for f in s.fields]
    for found in specs:
        if found.name == name and found.human:
            return found
    raise Refused("`%s` không phải trường người ghi của `%s`" % (shown(name), shown(owner)))


def set_field(console: Console, work: WorkDir, owner: str, name: str, value: str) -> str:
    """`aw set <id|head> <trường> <giá trị>`: `Risk` (head), `Durable` (REQ-n, DEC-n),
    `Resolution` (ALERT-n)."""
    require_human(console)
    approvals.identity(work.git)
    if name == "Choice":
        return _set_choice(console, work, owner, value)
    kinds = [k for n, k in HUMAN_FIELDS if n == name]
    if not kinds:
        names = dict.fromkeys(n for n, _ in HUMAN_FIELDS)
        raise Refused("đặt được: %s" % ", ".join("`%s`" % n for n in names))
    m = _ITEM.fullmatch(owner)
    kind = HEAD if owner == HEAD else (m.group(1) if m is not None else "")
    if kind not in kinds:
        wanted = " hay ".join("`head`" if k == HEAD else "`%s-<số>`" % k for k in kinds)
        raise Refused("`%s` là trường của %s" % (name, wanted))
    artifact = HUMAN_FIELDS[name, kind]
    rel = loop.FILE_OF[artifact]
    spec = ARTIFACT_FILES[rel]
    field = _field_spec(spec, owner, name)
    allowed = list(field.values or ()) + ([field.default] if field.default and field.default not in (field.values or ()) else [])
    word = (_OPS_REASON if kind == "OPS" else _WITH_REASON).get(name)
    if name == "Window":
        from aw import operate

        if operate.parse_window(value) is None:
            raise Refused("`Window` là `<n>d` hay `<n>h` (n nguyên dương), như `7d` hay `12h`")
    elif word is not None and value.split(":", 1)[0].strip() == word:
        reason = value.split(":", 1)[1].strip() if ":" in value else ""
        if not reason:
            raise Refused("`%s: <lý do>`: thiếu lý do" % word)
        value = "%s: %s" % (word, _typed(reason, "lý do"))
    elif value not in allowed:
        shown_values = [("%s: <lý do>" % v if v == word else v) for v in allowed]
        raise Refused("`%s` nhận: %s" % (name, ", ".join("`%s`" % v for v in shown_values)))
    ctx = _build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    if name == "Release":
        _refuse_once_merged(ctx)
    problems = [] if artifact in _NO_STAGE_CHECK else loop.not_ready(ctx, loop.stage_of(ctx, artifact) or "")
    if problems:
        raise Refused(
            "`%s` chưa đạt kiểm của máy hay bước chấm nên chưa trình được:\n%s"
            % (artifact, "\n".join("- %s" % packages.shown_text(p) for p in problems))
        )
    snapshot = _snapshot(ctx, rel)
    doc = snapshot[1]
    if owner != HEAD and doc.item(owner) is None:
        raise Refused("không có `%s` trong %s" % (owner, rel))
    proposed = doc.item(owner).fields.get("Proposed", "") if name == "Decision" and owner != HEAD else ""  # type: ignore[union-attr]
    extra: Dict[str, object] = {}
    if kind == "OPS":
        from aw import operate as watching

        found = doc.item(owner)
        assert found is not None
        extra["content"] = watching.content_digest(found)  # the person's word covers the item as shown, not a later one
        dismissing = name == "Decision" and value.split(":", 1)[0].strip() == "dismiss"
        if dismissing and found.fields.get("Source", "").strip() == "delivery-result":
            raise Refused("`%s` là lỗi đã gây hoàn tác: luôn thành việc mới (`new-work`), không bỏ được" % owner)
        if dismissing and found.fields.get("Rollback", "none").strip() == "yes":
            raise Refused("`%s` đã quyết hoàn tác: luôn thành việc mới (`new-work`), không bỏ được" % owner)
        if name == "Rollback" and value == "yes" and found.fields.get("Decision", "none").split(":", 1)[0].strip() == "dismiss":
            raise Refused("`%s` đã quyết bỏ (`dismiss`); quyết `new-work` trước rồi mới quyết hoàn tác" % owner)
    if name == "Decision" and value == "fix" and proposed not in ("code", "requirement"):
        raise Refused("`fix` chỉ cho góp ý `code` hay `requirement`; góp ý `question` thì `reply`, hay `skip: <lý do>`")
    old = doc.head.get(name) if owner == HEAD else doc.item(owner).fields.get(name)  # type: ignore[union-attr]
    console.write("\n".join(packages._part_text(ctx, artifact, owner)))
    console.write("Đặt `%s` của `%s`: %s → %s" % (name, owner, shown(old or ""), value))
    _write_field(console, ctx, spec, owner, name, value, "%s:%s" % (artifact, owner), extra, snapshot)
    if name == "Decision" and kind == "CMT":
        from aw import comments

        comments.on_decision(work, owner, value)
    return "đã đặt `%s` của `%s` là `%s`; agent gọi `aw next`" % (name, owner, value)


# --- the redo list ------------------------------------------------------------------------------------


def redo_add(work: WorkDir, id: str, reason: str) -> str:
    """`aw redo add <mã> <lý do>`: the agent adds an item of the current stage to the redo list; there
    is no command that takes one out."""
    reason = _typed(reason, "lý do")
    stage = loop.current_stage(factory(work))
    ctx = _build(work)
    known = redo.items(ctx, stage)
    if id not in known:
        have = ", ".join("`%s`" % i for i in known) or "không có mục nào"
        raise Refused("`%s` không phải mục của stage hiện tại (`%s`); thêm được: %s" % (shown(id), stage, have))
    if any(e["id"] == id for e in redo.entries(ctx, stage)):
        return "`%s` đã ở danh sách làm lại" % id
    entry = {"stage": stage, "id": id, "reason": reason, "by": "agent"}

    def change(state: State) -> None:
        state.redo.append(entry)

    _refuse_unless(save_state(work, change, "aw: thêm %s vào danh sách làm lại" % id), "không ghi được")
    return "đã thêm `%s` vào danh sách làm lại" % id


# --- reopen, continue ---------------------------------------------------------------------------------


def reopen(console: Console, work: WorkDir, stage: str, because: str, reason: str) -> str:
    """`aw reopen <stage> --because <mã> <lý do>`. A person who answers `yes` at the console reopens
    any stage; anyone else is the agent, and only asks to go back to a stage before the current one."""
    ctx = _build(work)
    stages = ctx.contract.stage_ids()
    if stage not in stages:
        raise Refused("stage phải là một trong %s" % ", ".join("`%s`" % s for s in stages))
    if stage not in IMPLEMENTED:
        raise Refused("%s chưa làm, thuộc lát %s" % (stage, SLICE.get(stage, "sau")))
    if stage not in loop.order(ctx):
        raise Refused("việc này không chạy `%s`; muốn chạy lại stage đã bỏ thì mở lại `require` và sửa `## Skipped stages`" % stage)
    if not _CAUSE.fullmatch(because):
        raise Refused("`--because` phải là mã gây ra, như `Q-1`, `FIND-2`, `CMT-3`, `TSK-4`")
    reason = _typed(reason, "lý do")
    by = "agent"
    if console.interactive():
        try:
            said = console.ask("Bạn là người duyệt và muốn mở lại `%s`? Gõ yes (khác: ghi là agent xin): " % stage)
        except Refused:
            said = ""
        if said == "yes":
            by = "human"
    if by == "agent":
        current = loop.current_stage(factory(work))
        if stages.index(stage) >= stages.index(current):
            raise Refused("agent chỉ xin quay về stage đứng trước stage hiện tại (`%s`); người tự chạy `aw reopen` nếu cần" % current)
    if any(r.stage == stage and r.because == because for r in ctx.state.reopen):
        return "`%s` đã có yêu cầu mở lại vì `%s`" % (stage, because)
    loop.add_reopen(ctx, stage, because, reason, by)
    return "đã mở lại `%s` (%s xin); gọi `aw next`" % (stage, by)


NOTHING_COUNTED = "không có bộ đếm lỗi nào, cũng không chờ phiên nào"


def continue_(console: Console, work: WorkDir) -> str:
    """`aw continue`: the person ends the rest they gave the work, lets the agent try again after `stuck` (spec
    SP3b §5.8), or ends the wait for a session, so that the command is run again (D-209)."""
    require_human(console)
    ctx = _build(work)
    counted = ctx.state.failures
    asked = judge._sessions(ctx.state)
    rest = directives.paused(ctx)
    if not counted and not asked and rest is None:
        return NOTHING_COUNTED
    if rest is not None:
        console.write("- việc đang tạm dừng: “%s”" % shown(rest))
    for code, entry in sorted(counted.items()):
        count = entry.get("count") if isinstance(entry, dict) else "?"
        console.write("- %s: %s lần" % (shown(code), count))
    for key in sorted(asked):
        console.write("- lượt `%s` đang giao cho phiên khác: thôi chờ thì kết quả của phiên đó không còn được nhận" % shown(key))
    if console.ask("Gõ yes để đặt lại bộ đếm lỗi, thôi chờ phiên khác và cho agent thử tiếp: ") != "yes":
        raise Refused("không đặt lại: câu trả lời không phải `yes`")
    if rest is not None:
        directives.resume(work)
    if counted or asked:
        loop.reset_failures(_build(work))
    done = (["việc chạy tiếp"] if rest is not None else []) + (["đã đặt lại bộ đếm lỗi"] if counted else []) + (["đã thôi chờ phiên khác"] if asked else [])
    return "%s; agent gọi `aw next`" % ", ".join(done)


# --- pushing the branch and opening its pull request (spec SP25) -------------------------------------


def _at_merge(work: WorkDir) -> Tuple[Context, loop.Step]:
    """The work as it is, and its step; `step.items == ["merge"]` when only the merge is left."""
    ctx = _build(work)
    return ctx, loop.peek(lambda: ctx)


def _waits_for_merge(step: loop.Step) -> bool:
    return (step.stage, step.kind, list(step.items)) == (loop.STAGE_DEPLOY, "human", ["merge"])


def send(work: WorkDir, again: bool) -> str:
    """Push the branch and open its pull request, when the merge is all that is left; what to tell the person, one
    line, and `""` when there is nothing to send. Only a command of the person calls it. `again`: they typed it to go
    on, and a pull request that is open for this very commit is not opened once more.

    It never raises: it runs after a mark was written, and a failure here must not read as if none was."""
    try:
        return _send(work, again)
    except Exception as e:  # noqa: BLE001 — see above
        journal.unexpected(e)
        return publishing.not_pushed(publishing.git_reason(str(e) or type(e).__name__))


def _send(work: WorkDir, again: bool) -> str:
    ctx = _build(work)
    if publishing.command(ctx) is None or not _waits_for_merge(loop.peek(lambda: ctx)):  # asked before the network is
        return ""
    fetched = targets.refresh(ctx)
    if fetched.error is not None:
        return publishing.not_pushed(publishing.git_reason(fetched.error))
    ctx, step = _at_merge(work)
    if list(step.items) == ["aw sync"]:  # the target moved on: the person was told that this would push
        return "CHƯA đẩy nhánh: nhánh đích vừa có commit mới, agent phải `aw sync` trước"
    if not _waits_for_merge(step):  # merged a moment ago
        return ""
    kept = publishing.kept(ctx) if again else None
    if kept is not None and kept.url is not None and kept.commit == ctx.git.head("HEAD"):
        said = publishing.still_open(ctx, kept)
        if said is not None:
            return said
    title, body = prtext.title(ctx), prtext.body(ctx)
    if scan_secrets("%s\n%s" % (title, body)):
        return publishing.not_pushed("hồ sơ có chữ giống secret, mà lời PR ghép từ hồ sơ")
    return publishing.answer(publishing.run(ctx, title, body))


def publish(console: Console, work: WorkDir) -> str:
    """`aw publish`: what approving the package of `deploy` in a session does, for the person at a terminal."""
    require_human(console)
    ctx, step = _at_merge(work)
    if publishing.command(ctx) is None:
        raise Refused("lời khai đã duyệt chưa có `Open` ở `## Pull request` (`aw/repo.md`) nên engine không đẩy gì; thêm dòng đó, hay tự đẩy nhánh và mở PR")
    if not _waits_for_merge(step):
        raise Refused("chỉ đẩy khi mọi điều kiện của `deploy` đã đạt và chỉ còn chờ merge; việc đang ở `%s`. Agent gọi `aw next`" % step.stage)
    url = ctx.git.push_url()
    console.write(
        "sẽ đẩy nhánh `%s` lên %s và mở PR vào `%s`; bạn vẫn là người merge"
        % (publishing.branch(ctx), publishing.place(url) if url is not None else "`origin` (chưa có)", shown(targets.name(ctx) or ""))
    )
    if console.ask("Gõ yes để đẩy nhánh và mở PR: ") != "yes":
        raise Refused("không đẩy: câu trả lời không phải `yes`")
    return send(work, False) or "chưa đẩy gì: nhánh đích vừa đổi; agent gọi `aw next`"


# --- the merge, inside the command of the person (spec SP10 §5.6) -------------------------------------


def merge_now(work: WorkDir, wanted: str, code: str, words: str) -> Optional[str]:
    """Merge what the package showed (`wanted`: its `merging.digest_of`); why not, None when it is merged. Only a
    command of the person calls it, in the same breath as their approval: nothing is kept that would merge later.

    It never raises: marks may have been written just before it."""
    try:
        return _merge_now(work, wanted, code, words)
    except Refused as e:
        return str(e)
    except Exception as e:  # noqa: BLE001 — see above
        journal.unexpected(e)
        return publishing.git_reason(str(e) or type(e).__name__)


def _merge_now(work: WorkDir, wanted: str, code: str, words: str) -> Optional[str]:
    before = _build(work)
    fetched = targets.refresh(before)
    if fetched.error is not None:
        return "không hỏi được `origin`: " + publishing.git_reason(fetched.error)
    ctx, step = _at_merge(work)
    goal = shown(targets.name(ctx) or "")
    if list(step.items) == ["aw sync"]:
        return "`%s` vừa có commit mới, agent phải `aw sync` trước" % goal
    if not _waits_for_merge(step):
        return None if loop.is_merged(ctx) else "điều kiện trước khi merge vừa đổi"
    record, by = deploy.confirmed(ctx), approvals.identity(work.git)
    if record is None or record.by.get("email") != by["email"]:
        return "git ở đây là %s, không phải người đã xác nhận đường lui: người đó merge, hay bạn chạy `aw confirm rollback` để xác nhận lại" % by["email"]
    plan = merging.planned(ctx)
    if plan is None or merging.digest_of(plan) != wanted:
        return "`%s`, PR hay bản đã rà vừa đổi, khác lúc bạn xem gói" % goal
    return merging.run(ctx, plan, prtext.title(ctx), code, words)


def merge(console: Console, work: WorkDir) -> str:
    """`aw merge`: what approving the package of the merge in a session does, for the person at a terminal."""
    require_human(console)
    ctx = _build(work)
    if merging.declared(ctx) is None:
        raise Refused("lời khai đã duyệt chưa có `Merge` ở `## Pull request` (`aw/repo.md`) nên engine không merge; thêm dòng đó, hay tự merge")
    targets.refresh(ctx)
    ctx, step = _at_merge(work)
    if not _waits_for_merge(step):
        raise Refused("chỉ merge khi mọi điều kiện của `deploy` đã đạt và chỉ còn chờ merge; việc đang ở `%s`. Agent gọi `aw next`" % step.stage)
    package, plan = pending.current(ctx, step), merging.planned(ctx)
    if package is None or not package.items or plan is None:
        raise Refused("chưa merge được: %s" % step.text.replace("\n", " "))
    console.write("\n".join(pending.rows(package.items)))
    if console.ask("Gõ yes để merge ngay, dưới tên bạn: ") != "yes":
        raise Refused("không merge: câu trả lời không phải `yes`")
    why = merge_now(work, merging.digest_of(plan), "", "aw merge")
    if why is not None:
        raise Refused("CHƯA merge: " + why)
    return "đã merge vào `%s`; agent gọi `aw next` để ghi kết quả" % shown(plan.target)


def run_command(work: WorkDir, argv: List[str]) -> Tuple[int, str]:
    """`aw run -- <command>`: a line of `Commands` for the stage being worked on, run and logged
    (spec SP4b2 §5.2). Anything else is refused. Returns (exit code, what to print)."""
    stage = loop.current_stage(factory(work))
    if stage != "implement":
        raise Refused("`aw run` chạy lệnh của dự án ở stage `implement`; việc đang ở `%s`" % stage)
    ctx = build(work)
    if ctx.declaration is None:
        raise Refused(ctx.problems.get("declaration") or "chưa đọc được lời khai")
    declared = ctx.declaration.approved_or_raise()
    command = runner.match(declared.commands(stage), argv) if argv else None
    if command is None:
        raise Refused("lệnh ngoài danh sách của stage `%s` trong lời khai; chỉ chạy được lệnh đã khai" % stage)
    ran = runner.execute(work.git.root, command, argv, declared.masking(), git=work.git)
    runner.log(work, stage, ran)
    lines = [ran.output.rstrip()] if ran.output.strip() else []
    lines.append(
        "lệnh thoát với mã %s%s" % (ran.exit_code if ran.exit_code is not None else "-", "; " + ran.problem if ran.problem else "")
    )
    return (0 if ran.ok else 1), "\n".join(lines)


def round_of(ctx: Context) -> Tuple[int, str, Doc]:
    """The current round, its report as saved, and its parse."""
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    number = review.current(ctx)
    if number is None:
        raise Refused("chưa mở lượt rà; agent gọi `aw next`")
    text, doc = _snapshot(ctx, review.path(number))
    return number, text, doc


def _set_choice(console: Console, work: WorkDir, owner: str, value: str) -> str:
    """`aw set FIND-n Choice fix|skip`: whether a `should-fix` finding of the current round is fixed."""
    ctx = _build(work)
    number, text, doc = round_of(ctx)
    item = doc.item(owner)
    if item is None or not owner.startswith("FIND-") or item.fields.get("Level") != "should-fix":
        raise Refused("chỉ chọn được cho phát hiện `should-fix` của lượt rà hiện tại")
    if value not in ("fix", "skip"):
        raise Refused("`Choice` nhận: `fix`, `skip`")
    rel = review.path(number)
    new_text = normalise_str(_with_field(text, doc, owner, "Choice", value))
    shown_part = ["%s — %s" % (owner, packages.shown_text(item.title)), packages.shown_text(item.body)]
    console.write("\n".join(shown_part))
    console.write("Đặt `Choice` của `%s`: %s → %s" % (owner, shown(item.fields.get("Choice", "")), value))
    by = approvals.confirm(console, work.git)
    fresh = _build(work)
    if fresh.work.read(rel) != text:
        raise Refused("%s đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % rel)
    key = "%s.Choice" % owner
    target = "review-report:%s" % owner
    found = approvals.record(
        "set", target, review.choice_digest(item), by,
        extra={"artifact": "review-report", "values": {key: value}},
        after=approvals.newest_at(fresh.records, target),
    )
    if DECIDED in doc.sections:  # a rule may have decided it before: the table no longer lists that
        from aw import ruled

        doc = parse(REVIEW, new_text, rel)[0]
        ruled.tell(doc, [*fresh.records, found])
        new_text = normalise_str(render(doc))
    human = {**reviewer.human_values(fresh, number, new_text), key: value}
    saved = save_files(work, {rel: new_text}, "aw: người chọn %s" % owner, human, None, found, keep_drafts=True, engine=DECIDED in doc.sections)
    _refuse_unless(saved, "không ghi được")
    return "đã đặt `Choice` của `%s` là `%s`; agent gọi `aw next`" % (owner, value)


def save_report(ctx: Context, number: int, doc: Doc, message: str, record: approvals.Record) -> None:
    """Save the report of round `number` as `doc` with the record of a rule's decision: for `aw.ruled` only."""
    rel, text = review.path(number), normalise_str(render(doc))
    values = record.extra["values"]
    human = {**reviewer.human_values(ctx, number, text), **values}
    saved = save_files(ctx.work, {rel: text}, message, human, None, record, keep_drafts=True, engine=True)
    _refuse_unless(saved, "không ghi được")


def _merging(work: WorkDir) -> Tuple[Context, int, str, Doc]:
    """The current round when its report says `merge` and the change is the one it reviews."""
    ctx = _build(work)
    number, text, doc = round_of(ctx)
    if doc.head.get("Merge verdict") != "merge":
        raise Refused("báo cáo của lượt này không cho phán quyết `merge`: không cần lời này")
    entry = review.rounds(ctx).get(str(number)) or {}
    if entry.get("change_version") != evidence.current_version(ctx):
        raise Refused("thay đổi đã khác bản của lượt rà; agent gọi `aw next`")
    return ctx, number, text, doc


def _add_row(
    console: Console, work: WorkDir, number: int, text: str, table: str, row: Dict[str, str],
    target: str, covered: str,
) -> None:
    """A person's row in a machine table of the report, with its record, in one commit."""
    rel = review.path(number)
    by = approvals.confirm(console, work.git)
    fresh = _build(work)
    again = review.acceptance_digest(fresh) if target.startswith("acceptance:") else review.sensitive_digest(fresh)
    if fresh.work.read(rel) != text or again != covered:
        raise Refused("nội dung đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh")
    doc = parse(REVIEW, text, rel)[0]
    doc.tables[table] = [row]
    new_text = normalise_str(render(doc))
    found = approvals.record(
        "set", target, covered, by, extra={"name": row["Name"]}, after=approvals.newest_at(fresh.records, target)
    )
    saved = save_files(
        work, {rel: new_text}, "aw: người ghi `%s` của lượt rà %d" % (table, number),
        reviewer.human_values(fresh, number, new_text), None, found, keep_drafts=True, engine=True,
    )
    _refuse_unless(saved, "không ghi được")


def _cell(value: str) -> str:
    return value.replace("|", "/")


def accept(console: Console, work: WorkDir) -> str:
    """`aw accept`: who asked for the change accepts it against the requirements (CAP-verify-07)."""
    require_human(console)
    approvals.identity(work.git)
    ctx, number, text, doc = _merging(work)
    covered = review.acceptance_digest(ctx)
    console.write("\n".join(packages.artifact_view(ctx, "requirements")))
    name = _typed(console.ask("Tên người yêu cầu thay đổi: "), "tên")
    words: List[str] = []
    console.write("Lời chấp nhận (dòng trống để kết thúc):")
    while len(words) < _REASON_LINES:
        line = console.ask("> ")
        if not line.strip():
            break
        words.append(_typed(line, "lời chấp nhận"))
    said = _typed(" / ".join(words), "lời chấp nhận")
    row = {"Name": _cell(name), "Words": _cell(said), "Kept from": "none"}
    console.write("Ghi lời chấp nhận của %s: %s" % (row["Name"], row["Words"]))
    _add_row(console, work, number, text, review.ACCEPTANCE, row, "acceptance:%d" % number, covered)
    return "đã ghi lời chấp nhận; xem `aw show`"


def read_sensitive(console: Console, work: WorkDir) -> str:
    """`aw read-sensitive`: a named person read the sensitive code the change touches (CAP-verify-06)."""
    require_human(console)
    approvals.identity(work.git)
    ctx, number, text, doc = _merging(work)
    files = review.sensitive_files(ctx)
    if not files:
        raise Refused("thay đổi không đụng file mã nhạy cảm nào")
    covered = review.sensitive_digest(ctx)
    assert ctx.base is not None or not files
    for path in files:
        diff = ctx.git.run("diff", "--no-ext-diff", "--no-textconv", ctx.base or _EMPTY_TREE, "HEAD", "--", ":(top,literal)" + path)
        diff = diff.encode("utf-8", "replace").decode("utf-8")
        lines = ["(dòng có secret, không in)" if scan_secrets(x) else x for x in diff.split("\n")]
        console.write("\n===== `%s`\n%s" % (shown(path), packages.shown_text("\n".join(lines))))
    name = _cell(_typed(console.ask("Tên người đã đọc mã trên: "), "tên"))
    row = {"Name": name, "Kept from": "none"}
    _add_row(console, work, number, text, review.READERS, row, "sensitive:%d" % number, covered)
    return "đã ghi %s đã đọc %d file mã nhạy cảm; xem `aw show`" % (name, len(files))


def _approve_report(console: Console, work: WorkDir) -> str:
    """`aw approve review-report`: the last mark of a round (CAP-verify-08)."""
    require_human(console)
    approvals.identity(work.git)
    seen = work.texts()
    ctx = _build(work)
    number, text, doc = round_of(ctx)
    version = _version(seen, "review-report")
    assert version is not None
    if not reviewer.done(ctx, number):
        raise Refused("agent rà chưa rà xong bản báo cáo này; agent gọi `aw next`")
    if doc.head.get("Merge verdict") == "merge" and not machine_runs.ready(ctx, number):
        raise Refused("chưa có kết quả máy chạy cho bản này; agent gọi `aw next`")
    problems = loop.not_ready(ctx, "verify") if "verify" in IMPLEMENTED else []
    if problems:
        raise Refused(
            "báo cáo chưa đạt kiểm của máy; agent còn phải làm:\n%s"
            % "\n".join("- %s" % packages.shown_text(p) for p in problems)
        )
    left = review.people(ctx, number)
    if left:
        raise Refused("còn việc của bạn trước khi duyệt: %s" % ", ".join("`%s`" % c for c in left))
    if approval_problem(ctx, "review-report") is None:
        return "`review-report` đã được duyệt ở phiên bản này; không có gì để duyệt"
    console.write(packages.human(ctx, "verify"))
    console.write("\nDuyệt `review-report` phiên bản %s" % version)
    by = approvals.confirm(console, work.git)
    fresh = _build(work)
    if work.texts() != seen:
        raise Refused("`review-report` đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh")
    found = approvals.record(
        "approve", "review-report", version, by, _parts(seen, "review-report"),
        after=approvals.newest_at(fresh.records, "review-report"),
    )
    _refuse_unless(save_record(work, found, "aw: duyệt review-report"), "không ghi được dấu")
    return "đã duyệt `review-report`; agent gọi `aw next`"


def exception_add(work: WorkDir, item: str, reason: str) -> str:
    """`aw exception add <mục> <lý do>`: the agent asks for an exception to an item that blocks."""
    return exceptions.add(work, item, reason)


def approve_touched(console: Console, work: WorkDir) -> str:
    """`aw approve touched`: each part of the declaration and each fence file the change touches, read in full,
    gets its own mark (INV-018)."""
    from aw.checks import implement

    require_human(console)
    approvals.identity(work.git)
    ctx = build(work)
    wanted = [(t, d, text) for t, d, text in implement.touched(ctx) if t in implement.unmarked(ctx)]
    if not wanted:
        return "không có phần nào bị đụng chưa có dấu riêng"
    given = 0
    reviewing = review.current(ctx) is not None
    for target, value, text in wanted:
        console.write("\n===== `%s` (%s)\n%s" % (target, value, packages.shown_text(text)))
        kind, note = "confirm", None
        if reviewing:
            said = console.ask("Duyệt riêng `%s`? Gõ yes để duyệt, no để từ chối: " % target).strip()
            if said == "no":
                kind, note = "reject", _typed(console.ask("Lý do từ chối: "), "lý do")
            elif said != "yes":
                raise Refused("không gõ yes hay no; chưa ghi gì thêm")
            by = approvals.who(console, work.git)
        else:
            by = approvals.confirm(console, work.git, "Duyệt riêng `%s`? Gõ yes để duyệt: " % target)
        fresh = build(work)
        found = approvals.record(kind, target, value, by, note=note, after=approvals.newest_at(fresh.records, target))
        _refuse_unless(save_record(work, found, "aw: người duyệt riêng %s" % target), "không ghi được dấu")
        given += 1
    return "đã ghi %d dấu duyệt riêng" % given
