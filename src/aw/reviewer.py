"""The review agent of `verify` (spec SP4c1 §5.4): its package, running the declared `Review` command,
a result written by hand, and the verdicts recorded with the version of the report they judged.

The command reads the work tree; it must leave it exactly as it was. Its answer is untrusted: bounded,
checked to the letter, and saved by the same path as any report (scan, format, machine parts).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from aw import approvals, journal, judge, keep, knowledge, mutation, properties, review, rules, spelled
from aw.checks import Context, Finding
from aw.checks import invariants as inv
from aw.checks.design import is_high
from aw.console import Refused
from aw.declaration import pattern_regex
from aw.formats import REVIEW, spec_for
from aw.formats.read import Doc, parse
from aw.formats.review import MACHINE_TABLES
from aw.git import GitError
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.state import State, StateError, write_atomic
from aw.store import artifact_of, save_files, save_json, save_state
from aw.text import digest, nfc, normalise, normalise_str

VERIFY_TIMEOUT = 3600  # seconds
OUTPUT_LIMIT = 4 << 20  # bytes of the answer of the review command
DIFF_LIMIT = 1 << 20  # characters of a diff put into the package
PASS_KEY = "verify-review"
RESULT_NAME = PASS_KEY + judge.RESULT_SUFFIX
_ANSWER_KEYS = {"format", "report", "capabilities", "findings"}
_ALWAYS = ("CAP-verify-01", "CAP-verify-03", "CAP-verify-09")
_KNOWLEDGE = "CAP-verify-09"


class Rejected(Refused):
    """The command answered, and the report cannot be saved: `errors` go back to the reviewer."""

    def __init__(self, errors: Sequence[str]) -> None:
        super().__init__("không lưu được báo cáo của agent rà:\n%s" % "\n".join(errors))
        self.errors = list(errors)


# --- what the round is about ------------------------------------------------------------------------


def _entry(ctx: Context, n: int) -> Dict[str, Any]:
    found = review.rounds(ctx).get(str(n))
    if not isinstance(found, dict) or not isinstance(found.get("commit"), str):
        raise Refused("chưa mở lượt rà %d; chạy `aw next`" % n)
    return found


def _changed(ctx: Context, commit: str) -> List[str]:
    return [nfc(p) for _, p in ctx.git.changed(ctx.base, commit)]


def _documents(ctx: Context, commit: str) -> List[Tuple[knowledge.Document, List[str]]]:
    """Each knowledge document about the changed files, with those of them it covers."""
    changed = _changed(ctx, commit)
    loaded = ctx.declaration
    declared = loaded.declaration.knowledge_documents() if loaded is not None and not loaded.unapproved_parts else []
    found = knowledge.relevant(knowledge.documents(ctx.git, commit, declared), changed)
    out = []
    for document in found:
        wanted = [pattern_regex(p) for p in document.covers]
        out.append((document, [f for f in changed if f != document.path and any(w.fullmatch(f) for w in wanted)]))
    return out


def capabilities(ctx: Context) -> Tuple[str, ...]:
    """The capabilities the review agent judges in the current round."""
    found = list(_ALWAYS)
    if is_high(ctx):
        found.append("CAP-verify-10")
    if ctx.job_type() in ("bugfix", "chore"):
        found.append("CAP-verify-11")
    number = review.current(ctx)
    entry = review.rounds(ctx).get(str(number))
    entry = entry if isinstance(entry, dict) else {}
    commit = entry.get("commit") or ctx.git.head("HEAD")
    if ctx.declaration is not None and isinstance(commit, str):
        wanted = [pattern_regex(p) for p in ctx.declaration.declaration.production()]
        if any(w.fullmatch(f) for f in _changed(ctx, commit) for w in wanted):
            found.append("CAP-verify-12")
    kept = entry.get("kept")
    if isinstance(kept, list) and any(isinstance(k, dict) and k.get("section") == "Acceptance" for k in kept):
        found.append("CAP-verify-19")
    if entry.get("constraints"):
        found.append("CAP-verify-20")
    return tuple(sorted(found))


def _pass(ctx: Context) -> judge.Pass:
    return judge.Pass("verify", "review", capabilities(ctx), ())


# --- the package ------------------------------------------------------------------------------------


def _diff(ctx: Context, since: str, commit: str) -> List[str]:
    listed = ["- `%s` %s" % (kind, shown(path)) for kind, path in ctx.git.changed(since, commit)]
    out = listed or ["(không file nào đổi)"]
    command = "git diff %s %s -- . ':(exclude)docs/aw'" % (since, commit)
    text = ctx.git.run("diff", "--no-ext-diff", "--no-textconv", since, commit, "--", ".", ":(exclude)docs/aw")
    text = text.encode("utf-8", "replace").decode("utf-8")
    if len(text) > DIFF_LIMIT or scan_secrets(text):
        return out + ["", "Diff không đặt vào gói (quá dài hay có chữ giống secret); đọc bằng `%s`." % command]
    return out + ["", judge._fenced("diff", judge._clean(text))]


def package(ctx: Context, n: int, errors: Sequence[str]) -> str:
    """What the review agent is given (spec SP4c1 §5.4); Refused when it would hold a secret."""
    entry = _entry(ctx, n)
    commit = str(entry["commit"])
    base = ctx.base
    report = ctx.work.read(review.path(n))
    if report is None or base is None:
        raise Refused("chưa có khung `%s` hay điểm xuất phát; chạy `aw next`" % review.path(n))
    p = _pass(ctx)
    out = [
        "# Review package",
        "- Work: %s" % ctx.work.name,
        "- Round: %d" % n,
        "- Job type: %s" % shown(ctx.job_type() or "unknown"),
        "- Commit: %s" % commit,
        "- Base: %s" % base,
        "",
        "Bạn là agent rà, không phải agent đã làm thay đổi. Bạn không sửa file nào và không commit.",
        "",
        "## Untrusted content",
        ctx.contract.data["untrusted_content"],
        "",
        "## Inputs",
    ]
    texts = ctx.work.texts()
    for name, version in sorted(review.inputs(ctx).items()):
        out.append("- %s: %s" % (name, version))
        out += ["  - `%s/%s`" % (ctx.work.rel, rel) for rel in sorted(texts) if artifact_of(rel) == name]
    held = entry.get("constraints")
    if isinstance(held, list) and held:
        out += rules.constraint_lines(rules.numbered(ctx.git, held), "Có hiệu lực lúc lượt này mở. Mỗi chỗ trái là một phát hiện mức chặn (`CAP-verify-20`).")
    out += ["", "## Capabilities", ""] + judge._rules(ctx, p)
    out += ["## Change", ""] + _diff(ctx, base, commit)
    previous = review.rounds(ctx).get(str(n - 1))
    if isinstance(previous, dict) and isinstance(previous.get("commit"), str) and ctx.git.head(previous["commit"]):
        out += ["", "## Change since round %d" % (n - 1), ""] + _diff(ctx, previous["commit"], commit)
    conventions = ctx.declaration.declaration.job.sections.get("Conventions") if ctx.declaration is not None else None
    out += ["", "## Conventions", "", conventions.body.strip() if conventions is not None else "none"]
    out += ["", "## Knowledge", ""]
    documents = _documents(ctx, commit)
    out += ["- `%s` (phủ: %s)" % (shown(d.path), ", ".join("`%s`" % shown(f) for f in files[:20])) for d, files in documents]
    if not documents:
        out.append("none")
    told = mutation.lines(ctx)
    out += ["", "## Mutation testing", ""] + told if told else []
    out += properties.for_review(ctx)
    frame = judge._clean(report)
    out += ["", "## Frame", "", "Điền vào khung này; phần `By: machine` và bảng chỉ máy ghi giữ nguyên.", "", judge._fenced("frame", frame)]
    kept = keep.from_entry(entry.get("kept"))
    if kept:
        out += ["", "## Kept", "", "Dòng được giữ đã có trong khung: để nguyên, hoặc bỏ và ghi ở `## Not kept` (cột `Conclusion`, `Round` như sau)."]
        out += ["- `%s` — lượt %d" % (judge._clean(keep.label(k.section, k.key)).replace("\n", " "), k.round) for k in kept]
        out += ["Mọi capability dưới đây vẫn phán cho phần khác so với lượt được giữ."]
    if errors:
        out += ["", "## Errors to fix", ""] + ["- %s" % judge._said(e) for e in errors]
    ids = ", ".join("`%s`" % c for c in p.capabilities)
    result_file = "%s/%s/%s" % (judge.PACKAGES, ctx.work.name, RESULT_NAME)
    out += [
        "",
        "## Result",
        "",
        "Chạy qua lệnh: trả đúng một khối ```json:",
        "",
        '    {"format": 1, "report": "<cả báo cáo, Markdown>", "capabilities": [{"id": "CAP-…", "verdict": "pass",',
        '     "pointers": ["…"], "note": "…"}], "findings": []}',
        "",
        "- `capabilities`: mỗi mã %s đúng một mục; `pass` phải có con trỏ giải được; `findings` là `[]`." % ids,
        "- `CAP-verify-09`: mỗi tài liệu ở `## Knowledge` cần một con trỏ `doc:` và một `code:` vào file nó phủ.",
        "",
        "Rà trong một phiên riêng (không qua lệnh): ghi nháp báo cáo `.aw/draft/%s/%s`, `aw save %s`; rồi ghi đối tượng"
        % (ctx.work.name, review.path(n), review.path(n)),
        "trên, không có `report`, vào `%s` và `aw save %s`." % (result_file, result_file),
    ]
    text = normalise_str("\n".join(out))
    hits = scan_secrets(text)
    if hits:
        raise Refused("gói rà có chữ giống secret (dòng %d, %s); lưu lại artifact bằng `aw save`" % (hits[0].line, hits[0].kind))
    return spelled.text(text, ctx.git.root)


# --- the verdicts -----------------------------------------------------------------------------------


def report_digest(doc: Doc) -> str:
    """The version of what the agent wrote: without a person's fields and what the machine fills later."""
    items = [
        [i.id, i.title, sorted((k, v) for k, v in i.fields.items() if k != "Choice"), i.body, sorted(i.subsections.items())]
        for i in doc.items
    ]
    tables = {name: [list(r.values()) for r in rows] for name, rows in doc.tables.items() if name not in MACHINE_TABLES}
    prose = {
        name: part.body
        for name, part in doc.sections.items()
        if name not in MACHINE_TABLES and name not in doc.tables
    }
    return digest(json.dumps([doc.head, items, tables, prose], sort_keys=True, ensure_ascii=False))


def _records(ctx: Context, n: int) -> List[Dict[str, Any]]:
    """The verdicts of round `n` the save path recorded, newest first."""
    found = []
    for number, recorded in judge._recorded(ctx, "verify"):
        obj = judge._read_record(ctx, "verify", number, recorded)
        if obj is not None and obj.get("round") == n:
            found.append(obj)
    return found


def verdicts(ctx: Context, n: int) -> Optional[Dict[str, Any]]:
    """The verdicts of round `n` while they are about the report, change and inputs as they are."""
    found = _records(ctx, n)
    doc = review.doc(ctx, n)
    if not found or doc is None:
        return None
    newest = found[0]
    entry = review.rounds(ctx).get(str(n))
    if not isinstance(entry, dict) or newest.get("report") != report_digest(doc):
        return None
    if newest.get("change_version") != entry.get("change_version") or newest.get("versions") != entry.get("inputs"):
        return None
    return newest


def done(ctx: Context, n: int) -> bool:
    return verdicts(ctx, n) is not None


def evaluate(ctx: Context, n: int) -> List[Finding]:
    """What the verdicts of round `n` leave to fix, pointers read at the commit under review."""
    found = verdicts(ctx, n)
    if found is None:
        return []
    commit = str(_entry(ctx, n)["commit"])
    path = judge.record_path("verify", int(found["number"]))
    out = judge.evaluate(ctx.at(commit), found)
    for entry in found.get("capabilities", []):
        if entry.get("id") != _KNOWLEDGE or entry.get("verdict") != "pass":
            continue
        pointers = [str(x) for x in entry.get("pointers", [])]
        for document, files in _documents(ctx, commit):
            read = any(x.startswith("doc:%s#" % document.path) for x in pointers)
            code = not files or any(x.startswith("code:%s#" % f) for x in pointers for f in files)
            if not (read and code):
                message = "tài liệu `%s` cần một con trỏ `doc:` và một `code:` vào file đã đổi nó phủ" % shown(document.path)
                out.append(Finding(_KNOWLEDGE, message, path))
    return out


def _checked(obj: Any, ctx: Context) -> Optional[Dict[str, Any]]:
    """`{format, capabilities, findings}` in normal form for the current round; no findings of its own."""
    checked = judge._checked(obj, _pass(ctx))
    return checked if checked is not None and not checked["findings"] else None


def _verdict_record(ctx: Context, n: int, checked: Mapping[str, Any], by: str, doc: Doc) -> Tuple[str, str]:
    entry = _entry(ctx, n)
    number = judge._next_number(ctx, "verify")
    obj = {
        "format": judge.FORMAT,
        "capabilities": [{**c, "kept_from": judge.KEPT_NONE} for c in checked["capabilities"]],
        "findings": [],
        "number": number,
        "stage": "verify",
        "pass": "review",
        "by": by,
        "versions": dict(entry["inputs"]),
        "change_version": entry["change_version"],
        "round": n,
        "report": report_digest(doc),
    }
    return judge.record_path("verify", number), json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def _after(ctx: Context, n: int, checked: Mapping[str, Any]) -> None:
    ctx._parsed.clear()
    ctx.state = ctx.work.state()
    if any(c["id"] == "CAP-verify-19" and c["verdict"] != "pass" for c in checked["capabilities"]):
        keep.drop_acceptance(ctx, n)


def _forget(state: State) -> None:
    sessions = judge._sessions(state)
    sessions.pop(PASS_KEY, None)
    if sessions:
        state.other[judge.SESSIONS] = sessions
    else:
        state.other.pop(judge.SESSIONS, None)


def _forget_command(state: State) -> None:
    """Once a session answered the round, nothing is left to ask of the review command: not its session (D-199).
    Its errors of the last run go too — kept, they had the loop run the command again on every `aw next` of a round
    a session had already judged, until the work was `stuck` (the real run of D-198)."""
    _forget(state)
    state.other.pop(judge.REVIEW_LOOP, None)


def human_values(ctx: Context, n: int, text: str) -> Dict[str, str]:
    """The `Choice` fields a report of round `n` must hold: those saved there, and those a person recorded."""
    spec = spec_for(review.path(n))
    assert spec is not None
    saved = review.doc(ctx, n)
    found: Dict[str, str] = {}
    for item in review.finds(saved) if saved is not None else []:
        if item.fields.get("Choice", "none") != "none":
            found["%s.Choice" % item.id] = item.fields["Choice"]
    new = parse(spec, text, review.path(n))[0]
    ids = {i.id for i in new.items}
    for key, value in approvals.human_values(ctx.records, new).items():
        if key.rpartition(".")[0] in ids:
            found[key] = value
    return found


# --- the command ------------------------------------------------------------------------------------


def _snapshot(ctx: Context) -> Tuple[Optional[str], str, Dict[str, Optional[bytes]]]:
    """HEAD, the index, and what every changed or untracked file holds."""
    files: Dict[str, Optional[bytes]] = {}
    for path in ctx.git.dirty():
        file = ctx.git.root / path
        try:
            files[path] = file.read_bytes() if file.is_file() else None
        except OSError:
            files[path] = None
    return ctx.git.head("HEAD"), ctx.git.run("ls-files", "-s", "-z"), files


def _untouched(ctx: Context, before: Tuple[Optional[str], str, Dict[str, Optional[bytes]]]) -> None:
    """Refused, naming a file, when the work tree is not as `before`. Nothing is undone."""
    head, index, files = _snapshot(ctx)
    if (head, index, files) == before:
        return
    changed = sorted(p for p in set(files) | set(before[2]) if files.get(p, b"") != before[2].get(p, b""))
    if not changed and head != before[0] and head is not None and before[0] is not None:
        changed = ctx.git.run("diff", "--name-only", before[0], head).split("\n")
    if not changed and index != before[1]:
        changed = [e.split("\t", 1)[1] for e in set(index.split("\0")) ^ set(before[1].split("\0")) if "\t" in e]
    named = next((p for p in changed if p), "HEAD")
    raise Refused("agent rà đã sửa cây việc: %s\nkết quả bị bỏ; người xem rồi tự bỏ hay giữ thay đổi đó" % shown(named))


def _answer(stdout: bytes) -> Optional[Dict[str, Any]]:
    try:
        text = stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None
    block = judge._block(text)
    try:
        obj = json.loads(text if block is None else block)
    except (ValueError, RecursionError):
        return None
    if not isinstance(obj, dict) or set(obj) != _ANSWER_KEYS or not judge._text(obj["report"]):
        return None
    return obj


def no_verdict(ctx: Context, n: int, result: Mapping[str, Any]) -> bool:
    """Whether `result`, a verdict of round `n`, holds no verdict that counts: given by the command, with no `fail`,
    and a `pass` no pointer of which resolves at the commit under review (D-205, as `judge.no_verdict` of D-197).
    Such an answer is not recorded, and a record of it made before keeps no session out: the round is judged again."""
    if result.get("by") != judge.COMMAND or not judge._no_fail(result):
        return False
    commit = _entry(ctx, n).get("commit")
    return bool(inv.unresolved_passes(ctx.at(str(commit)) if commit else ctx, result, review.path(n)))


def _session(ctx: Context, n: int, text: str, reason: str) -> judge.Outcome:
    journal.attach(where=journal.caller(2))
    if any(r.get("by") == judge.COMMAND and not no_verdict(ctx, n, r) for r in _records(ctx, n)):
        raise Refused("lượt %d đã có kết quả của lệnh rà, nên không mở phiên rà khác: %s; sửa lệnh rồi chạy lại" % (n, reason))
    folder = judge.package_dir(ctx)
    path = folder / (PASS_KEY + ".md")
    if not judge._no_links(ctx.git.root, path):
        raise Refused("`%s` có thư mục là liên kết; xoá nó rồi chạy lại" % judge.PACKAGES)
    try:
        stale = folder / RESULT_NAME
        if stale.is_file() or stale.is_symlink():
            stale.unlink()
        write_atomic(path, text)
    except OSError as e:
        raise Refused("không ghi được gói rà: %s" % (e.strerror or type(e).__name__)) from e
    asked = {"round": n, "change_version": _entry(ctx, n)["change_version"]}

    def ask(state: State) -> None:
        state.other[judge.SESSIONS] = {**judge._sessions(state), PASS_KEY: asked}

    saved = save_state(ctx.work, ask, "aw: rà lượt %d ở phiên khác" % n)
    if not saved.ok:
        raise Refused("không ghi được bước rà vào state.json:\n%s" % "\n".join(saved.messages()))
    return judge.Outcome(judge.SESSION, reason, path)


def waiting(ctx: Context, n: int) -> bool:
    """Whether round `n` was asked of a session that has not answered (as `judge.waiting`). The package is not
    compared: the report the session saves before its result changes the frame in it."""
    try:
        asked = judge._sessions(ctx.work.state()).get(PASS_KEY)
    except StateError:
        return False
    if asked != {"round": n, "change_version": _entry(ctx, n)["change_version"]}:
        return False
    if any(r.get("by") == judge.COMMAND and not no_verdict(ctx, n, r) for r in _records(ctx, n)):
        return False
    return (judge.package_dir(ctx) / (PASS_KEY + ".md")).is_file()


def run(ctx: Context, n: int, errors: Sequence[str], timeout: float = VERIFY_TIMEOUT) -> judge.Outcome:
    """Review round `n`: run the declared `Review` command and save its report with its verdicts
    (`judged`), or leave the package for a session. Refused when the command changed the work tree;
    `Rejected` when its report cannot be saved."""
    with journal.timed("judge", PASS_KEY) as told:
        outcome = _reviewed(ctx, n, errors, timeout)
        told.update(outcome=outcome.kind, text=outcome.reason if outcome.kind == judge.SESSION else "")
    return outcome


def _reviewed(ctx: Context, n: int, errors: Sequence[str], timeout: float) -> judge.Outcome:
    text = package(ctx, n, errors)
    command = None
    why = "không có lời khai đã duyệt"
    if ctx.declaration is not None:
        try:
            command = ctx.declaration.approved_or_raise().review
            why = "lời khai không khai lệnh `Review` (`## Agent commands`)"
        except Refused as e:
            why = str(e)
    if command is None:
        return _session(ctx, n, text, why)
    argv, why = judge._program(ctx, command)
    if argv is None:
        return _session(ctx, n, text, why)
    inside = ctx.work.rel + "/"
    dirty = [x for x in ctx.git.dirty() if not x.startswith(inside)]
    if dirty:
        raise Refused("có file đổi ngoài thư mục việc (%d file); bỏ các thay đổi đó trước khi rà" % len(dirty))
    try:
        before = _snapshot(ctx)
    except GitError as e:
        raise Refused(str(e)) from e
    stdout, why = judge.ask(argv, ctx.git.root, text.encode("utf-8"), timeout, limit=OUTPUT_LIMIT)
    _untouched(ctx, before)
    if stdout is None:
        return _session(ctx, n, text, why)
    answer = _answer(stdout)
    checked = None
    if answer is not None:
        checked = _checked({k: v for k, v in answer.items() if k != "report"}, ctx)
    if answer is None or checked is None:
        return _session(ctx, n, text, "kết quả của lệnh rà không phải đúng một đối tượng JSON đúng hình")
    if no_verdict(ctx, n, {**checked, "by": judge.COMMAND}):  # D-205: as `judge.run` does (D-197)
        return _session(ctx, n, text, "kết quả của lệnh rà chỉ có phán đạt với con trỏ không giải được, không có phán không đạt: chưa phải một phán quyết")
    report = normalise_str(answer["report"])
    # first, so that no message about the format can quote a secret
    hits = scan_secrets(report)
    if hits:
        raise Rejected(["báo cáo có secret (dòng %d, %s)" % (h.line, h.kind) for h in hits])
    spec = spec_for(review.path(n))
    assert spec is REVIEW
    doc = parse(spec, report, review.path(n))[0]
    record_path, record = _verdict_record(ctx, n, checked, judge.COMMAND, doc)
    saved = save_files(
        ctx.work,
        {review.path(n): report},
        "aw: báo cáo rà %d và phán (command)" % n,
        human_values=human_values(ctx, n, report),
        built_from=review.inputs(ctx),
        keep_drafts=True,
        change=_forget,
        records={record_path: record},
    )
    if not saved.ok:
        raise Rejected(saved.messages())
    _after(ctx, n, checked)
    return judge.Outcome(judge.JUDGED, "", None)


# --- a result written by hand -----------------------------------------------------------------------


def accept_manual(ctx: Context, file: Path) -> str:
    """The verdicts of a review done in another session, on the report it saved."""
    folder = judge.package_dir(ctx)
    try:
        beside = file.parent.samefile(folder) and judge._no_links(ctx.git.root, folder / file.name)
    except OSError:
        beside = False
    if file.name != RESULT_NAME or not beside:
        raise Refused("kết quả rà phải là `%s/%s/%s`" % (judge.PACKAGES, ctx.work.name, RESULT_NAME))
    n = review.current(ctx)
    if n is None:
        raise Refused("chưa mở lượt rà; chạy `aw next`")
    if any(r.get("by") == judge.COMMAND and not no_verdict(ctx, n, r) for r in _records(ctx, n)):
        raise Refused("lượt %d đã có kết quả của lệnh rà; không nhận kết quả mở tay" % n)
    entry = _entry(ctx, n)
    asked = judge._sessions(ctx.work.state()).get(PASS_KEY)
    # a session that was answered once may answer again: the report it saved can need a correction
    answered = any(r.get("by") == judge.MANUAL and r.get("change_version") == entry["change_version"] for r in _records(ctx, n))
    if not answered and asked != {"round": n, "change_version": entry["change_version"]}:
        raise Refused("lượt %d chưa được giao cho phiên khác; chạy `aw next` trước rồi rà theo gói nó ghi" % n)
    head = ctx.git.head("HEAD")
    inside = ctx.work.rel + "/"
    dirty = [x for x in ctx.git.dirty() if not x.startswith(inside)]
    if head is None or dirty or ctx.git.change_version(head) != entry["change_version"]:
        raise Refused("agent rà đã sửa cây việc: %s\nkết quả bị bỏ" % shown(dirty[0] if dirty else "HEAD"))
    try:
        raw = file.read_bytes()
    except OSError as e:
        raise Refused("không đọc được file kết quả rà: %s" % (e.strerror or type(e).__name__)) from e
    checked = _checked(judge._loads(raw), ctx)
    doc = review.doc(ctx, n)
    if checked is None or doc is None:
        raise Refused("file kết quả rà sai hình, hay báo cáo của lượt chưa lưu đúng khuôn")
    path, record = _verdict_record(ctx, n, checked, judge.MANUAL, doc)
    saved = save_json(ctx.work, path, json.loads(record), "aw: phán rà lượt %d (manual)" % n, _forget_command)
    if not saved.ok:
        raise Refused("không lưu được kết quả rà:\n%s" % "\n".join(saved.messages()))
    _after(ctx, n, checked)
    return "đã lưu phán của lượt rà %d (by: manual); gọi `aw next`" % n
