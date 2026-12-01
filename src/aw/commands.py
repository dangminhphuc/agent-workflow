"""The commands of a work besides `start`, `source add`, `status` (spec SP4a §5.2, §5.6; SP3b §5.1, §5.7):
`save` for the agent; `approve`, `answer`, `set`, `confirm`, `reject`, `continue` for the person;
`reopen` for both.

A person's command shows what it is about to record, asks for `yes` at the console, records it and
saves what it changes in one commit through the save path. Whatever the agent wrote is shown as it
is to the eye (`packages.shown_text`); what the person types is checked before it is written.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from aw import approvals, checks, judge, loop, packages
from aw.checks import Context, approval_problem, design
from aw.checks.registry import IMPLEMENTED, SLICE
from aw.checks.require import QUESTIONS_FILE, REQUIREMENTS_FILE
from aw.console import Console, Refused, require_human
from aw.contract import Contract, load_contract
from aw.formats import ARTIFACT_FILES, DESIGN, OPEN_QUESTIONS, REQUIREMENTS
from aw.formats.read import HEAD, Doc, parse
from aw.formats.schema import FieldSpec, FileSpec
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.state import Reopen, State
from aw.store import WORK_ITEM_FILE, SaveResult, WorkDir, _parts, _version, save_files, save_record, save_sources, tampered
from aw.text import normalise, normalise_str

APPROVABLE = ("work-item", "requirements")
# † field -> (the artifact, the kind of owner: an item prefix or `head`)
HUMAN_FIELDS: Dict[str, Tuple[str, str]] = {
    "Risk": ("requirements", HEAD),
    "Durable": ("requirements", "REQ"),
    "Resolution": ("requirements", "ALERT"),
}
_QUESTION = re.compile(r"Q-[1-9][0-9]{0,8}")
_ITEM = re.compile(r"([A-Z]+)-[1-9][0-9]{0,8}")
_CAUSE = re.compile(r"[A-Z]{1,10}-[1-9][0-9]{0,8}")
_TEXT_LIMIT = 2000
_SOURCE_DRAFT = re.compile(r"([1-9][0-9]{0,5})\.md")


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
    spec = ARTIFACT_FILES[rel]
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
    by = approvals.confirm(console, ctx.git)
    fresh = _build(ctx.work)
    if fresh.work.read(rel) != text:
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
    a draft, or a saved file edited by hand; a bare name is looked for among the drafts, then the
    saved files."""
    given = Path(arg)
    candidates = [given if given.is_absolute() else cwd / given]
    if not given.is_absolute() and "/" not in arg and "\\" not in arg:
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
    ctx = _build(work)
    if arg.endswith(judge.RESULT_SUFFIX):
        given = Path(arg)
        p = judge.save_result(ctx, given if given.is_absolute() else cwd / given)
        return "đã lưu kết quả chấm lượt `%s` (by: manual); gọi `aw next`" % p.key
    outside = _outside(ctx)
    if outside:
        listed = ", ".join("`%s`" % shown(p) for p in outside[:10])
        raise Refused("INV-017: stage này chỉ được ghi thư mục việc; file đổi ngoài nó: %s. Bỏ các thay đổi đó rồi lưu lại" % listed)
    rel, path, from_saved = _located(work, arg, cwd)
    if from_saved and (work.draft / rel).exists():
        raise Refused("có cả nháp `%s`; lưu nháp đó, hoặc xoá nó rồi lưu bản sửa tay" % rel)
    if rel.startswith("sources/"):
        raise Refused("nguồn được lưu cùng work item: `aw save %s`" % WORK_ITEM_FILE)
    if rel == WORK_ITEM_FILE:
        return _save_work_item(ctx)
    spec = ARTIFACT_FILES.get(rel)
    if spec is None:
        known = ", ".join("`%s`" % name for name in sorted(ARTIFACT_FILES))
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
    built = ctx.state.pending.get(stage)
    saved = save_files(work, {rel: text}, "aw: lưu %s" % rel, human, built, high_records=_high_records(ctx, spec, ctx.records))
    _refuse_unless(saved, "không lưu `%s`" % rel)
    return "đã lưu %s/%s; gọi `aw next`" % (work.rel, rel)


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
    saved = save_sources(ctx.work, drafts, masking, "aw: lưu work item", None, ctx.state.pending.get("plan"))
    _refuse_unless(saved, "không lưu work item")
    notes = ["đã lưu %s/%s%s" % (ctx.work.rel, WORK_ITEM_FILE, " cùng %d nguồn" % len(drafts) if drafts else "")]
    if saved.secrets or any("[redacted: secret]" in (ctx.work.read(r) or "") for r in ["sources/%d.md" % n for n in drafts]):
        notes.append("có đoạn chứa secret nên máy đã bỏ cả đoạn và thêm NOTICE")
    return "; ".join(notes) + "; gọi `aw next`"


# --- approve, reject --------------------------------------------------------------------------------


def _artifact(name: str) -> str:
    if name not in APPROVABLE:
        raise Refused("duyệt được: %s" % ", ".join("`%s`" % a for a in APPROVABLE + ("declaration",)))
    return name


def approve(console: Console, work: WorkDir, artifact: str) -> str:
    """`aw approve <work-item|requirements>`: show the artifact (only the parts changed since the last
    approval), with the judgements, then record the person's approval of exactly that version."""
    require_human(console)
    approvals.identity(work.git)
    artifact = _artifact(artifact)
    # the files as they are now: shown below, and what is stamped is the version and parts of these
    seen = work.texts()
    ctx = _build(work)
    stage = loop.stage_of(ctx, artifact) or ""
    version = _version(seen, artifact)
    if version is None:
        raise Refused("chưa có `%s` để duyệt" % artifact)
    problems = loop.not_ready(ctx, stage)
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
    if approval_problem(ctx, artifact) is None and not reopened:
        return "`%s` đã được duyệt ở phiên bản này; không có gì để duyệt" % artifact
    view = packages.artifact_view(ctx, artifact, seen)
    view += ["", "Kết quả chấm:"] + packages.judge_view(ctx, stage)
    manual = packages.manual_judged(ctx, stage)
    if manual:
        view.append(
            "\n!!! CẢNH BÁO: lượt %s chấm bằng tay (by: manual) dù lời khai có lệnh chấm. Lệnh chấm có thể đã bị "
            "làm hỏng để né nó; chỉ duyệt khi bạn đã tự đọc kỹ." % ", ".join("`%s`" % k for k in manual)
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


def reject(console: Console, work: WorkDir, artifact: str, reason: str) -> str:
    """`aw reject <artifact> <lý do>`: the agent gets `work` with the reason while the artifact stays as rejected."""
    require_human(console)
    approvals.identity(work.git)
    artifact = _artifact(artifact)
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
    """`aw confirm`: nothing of `plan` and `require` is confirmed apart (spec SP3a §5.7)."""
    require_human(console)
    raise Refused(
        "không có gì để xác nhận riêng ở lát này (lý do vượt ngưỡng, phụ thuộc mới, ngoại lệ, lời khai bị đụng "
        "thuộc lát SP4b1, SP4b2, SP4c); `%s` không phải đích hợp lệ" % shown(target)
    )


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
    done = loop.current_stage(factory(work)) not in IMPLEMENTED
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
    """`aw set <id|head> <trường> <giá trị>`: `Risk` (head), `Durable` (REQ-n), `Resolution` (ALERT-n)."""
    require_human(console)
    approvals.identity(work.git)
    if name not in HUMAN_FIELDS:
        raise Refused("đặt được: %s" % ", ".join("`%s`" % n for n in HUMAN_FIELDS))
    artifact, kind = HUMAN_FIELDS[name]
    m = _ITEM.fullmatch(owner)
    if (kind == HEAD and owner != HEAD) or (kind != HEAD and (m is None or m.group(1) != kind)):
        wanted = "`head`" if kind == HEAD else "`%s-<số>`" % kind
        raise Refused("`%s` là trường của %s" % (name, wanted))
    spec = REQUIREMENTS
    field = _field_spec(spec, owner, name)
    allowed = list(field.values or ()) + ([field.default] if field.default and field.default not in (field.values or ()) else [])
    if value not in allowed:
        raise Refused("`%s` nhận: %s" % (name, ", ".join("`%s`" % v for v in allowed)))
    ctx = _build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    problems = loop.not_ready(ctx, "require")
    if problems:
        raise Refused(
            "`requirements` chưa đạt kiểm của máy hay bước chấm nên chưa trình được:\n%s"
            % "\n".join("- %s" % packages.shown_text(p) for p in problems)
        )
    snapshot = _snapshot(ctx, REQUIREMENTS_FILE)
    doc = snapshot[1]
    if owner != HEAD and doc.item(owner) is None:
        raise Refused("không có `%s` trong %s" % (owner, REQUIREMENTS_FILE))
    old = doc.head.get(name) if owner == HEAD else doc.item(owner).fields.get(name)  # type: ignore[union-attr]
    console.write("\n".join(packages._part_text(ctx, artifact, owner)))
    console.write("Đặt `%s` của `%s`: %s → %s" % (name, owner, shown(old or ""), value))
    _write_field(console, ctx, spec, owner, name, value, "%s:%s" % (artifact, owner), {}, snapshot)
    return "đã đặt `%s` của `%s` là `%s`; agent gọi `aw next`" % (name, owner, value)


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


def continue_(console: Console, work: WorkDir) -> str:
    """`aw continue`: the person lets the agent try again after `stuck` (spec SP3b §5.8)."""
    require_human(console)
    ctx = _build(work)
    counted = ctx.state.failures
    if not counted:
        return "không có bộ đếm lỗi nào"
    for code, entry in sorted(counted.items()):
        count = entry.get("count") if isinstance(entry, dict) else "?"
        console.write("- %s: %s lần" % (shown(code), count))
    if console.ask("Gõ yes để đặt lại bộ đếm lỗi và cho agent thử tiếp: ") != "yes":
        raise Refused("không đặt lại: câu trả lời không phải `yes`")
    loop.reset_failures(ctx)
    return "đã đặt lại bộ đếm lỗi; agent gọi `aw next`"

