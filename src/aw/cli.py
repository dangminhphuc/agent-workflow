"""Spec SP4a §5.2: arguments and exit codes (0 done, 1 failed or refused, 2 wrong usage)."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, NoReturn, Optional

from aw_compiler.streams import utf8_output
from aw.text import nfc

from . import __version__, approvals, comments, commands, declaration, directives, evidence, importing, init, journal, kept_records, knowledge, loop, packages, pending, prompts, pydeps, scan, session, spelled, sync, taskcmd, work
from .checks import Context
from .formats.directives import MEANINGS
from .console import Console, Refused, TtyConsole, require_human
from .git import Git, GitError
from .secrets import scan_secrets
from .state import StateError
from .store import WorkDir

# commands of SP3b / SP3c that this slice does not have, with the slice that brings each
LATER_COMMANDS: Dict[str, str] = {}

# commands that take words of a person: the log keeps no text of their run (spec SP11 §4)
PERSONAL: FrozenSet[str] = frozenset(
    ("person", "answer", "set", "choose", "confirm", "reject", "reopen", "comment", "import", "source", "accept", "approve", "read-sensitive", "continue", "publish", "merge", "rule", "say")
)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        if scan_secrets(message):  # argparse quotes the argument it refuses
            message = "tham số giống secret, không in lại"
        self.exit(2, "aw: gọi lệnh sai (%s)\n" % message)


def _parser() -> argparse.ArgumentParser:
    p = _Parser(prog="aw", description="Engine của quy trình trong interface/.", add_help=False)
    p.add_argument("-h", "--help", action="help", help="in trợ giúp")
    p.add_argument("--version", action="store_true", help="in phiên bản của engine")
    commands = p.add_subparsers(dest="command", metavar="<lệnh>")
    commands.add_parser("init", help="cài vào repo: nhánh aw/setup và aw/repo.md")
    sub = commands.add_parser("declaration", help="lời khai của repo").add_subparsers(dest="action", metavar="check")
    check = sub.add_parser("check", help="kiểm khuôn aw/repo.md")
    check.add_argument("--run", action="store_true", help="chạy thử lệnh test, e2e (chỉ người)")
    approve = commands.add_parser("approve", help="đóng dấu duyệt (chỉ người)")
    approve.add_argument("target", choices=["declaration", "touched", "work-item", "requirements", "design", "review-report"], help="thứ cần duyệt")
    start = commands.add_parser("start", help="tạo việc: nhánh aw/<tên> và worktree riêng", allow_abbrev=False)  # the hook looks for `--session`
    start.add_argument("name", help="<YYYY-MM-DD>-<tên ngắn a-z0-9->")
    start.add_argument("--target", metavar="<nhánh>", help="nhánh đích")
    start.add_argument("--from", dest="from_branch", metavar="<nhánh>", help="nhận việc đã làm dở ở nhánh này")
    start.add_argument("--asked", action="store_true", help="từ lời người vừa gõ sau `/aw` ở checkout chính (agent gọi)")
    start.add_argument("--session", help=argparse.SUPPRESS)  # the hook of the main checkout adds it
    start.add_argument("--ops", metavar="<việc>:OPS-n", help="mở việc từ một mục `operate` đã quyết `new-work`")
    imp = commands.add_parser("import", help="đưa tài liệu viết ở nơi khác cho agent (chỉ người)")
    imp.add_argument("artifact", help="requirements, design hay task-plan")
    imp.add_argument("file", type=Path)
    source = commands.add_parser("source", help="nguồn của việc").add_subparsers(dest="action", metavar="add|drop")
    add = source.add_parser("add", help="gõ lời của bạn thành một nguồn (chỉ người)")
    add.add_argument("name", help="tên việc")
    drop = source.add_parser("drop", help="bỏ một nguồn agent đã ghi mà chưa ai duyệt")
    drop.add_argument("number", type=int, metavar="<số>")
    status = commands.add_parser("status", help="các việc của repo")
    status.add_argument("--json", action="store_true", help="mỗi việc một dòng JSON")
    status.add_argument("--full", action="store_true", help="kiểm lại từ đầu các dấu duyệt đã commit còn đủ không")
    nxt = commands.add_parser("next", help="bước kế của việc (agent)")
    nxt.add_argument("--json", action="store_true", help="in JSON thay cho gói")
    save = commands.add_parser("save", help="lưu nháp, hay kết quả chấm làm tay (agent)")
    save.add_argument("file", help="file nháp, file đã lưu người sửa tay, hay <lượt>.result.json")
    showing = commands.add_parser("show", help="in gói đang chờ người")
    showing.add_argument("--package", action="store_true", help="in gói một mã, đúng từng chữ engine đối chiếu lúc agent dừng")
    again = commands.add_parser("redo", help="danh sách làm lại")
    added = again.add_subparsers(dest="redo_command", metavar="<việc>", required=True).add_parser("add", help="thêm mục")
    added.add_argument("id", metavar="<mã>")
    added.add_argument("reason", nargs="+", metavar="<lý do>")
    meant = commands.add_parser("directive", help="xếp loại lời người vừa nói về việc (agent)")
    meant.add_argument("id", metavar="DIR-n")
    meant.add_argument("meaning", metavar="<loại>", help=", ".join(MEANINGS))
    meant.add_argument("--on", nargs="+", default=[], metavar="<mục,…>", help="mục mà lời đổi ý đụng tới: `REQ-n`, `DEC-n`, `DES-n`, `TSK-n`, hay tên artifact")
    meant.add_argument("--but", default="", metavar="<một câu>", help="lời phản biện của agent, nói một lần, tối đa 200 ký tự")
    task = commands.add_parser("task", help="task của implement").add_subparsers(dest="task_command", metavar="<việc>", required=True)
    task.add_parser("start", help="mở task kế, hay mở lại một task đã xong (agent)").add_argument("task", nargs="?", metavar="TSK-n")
    task.add_parser("done", help="commit mã của task và chạy cách chứng minh (agent)")
    task.add_parser("record", help="ghi bản kiểm tay của task (chỉ người)").add_argument("task", metavar="TSK-n")
    exception = commands.add_parser("exception", help="ngoại lệ cho mục đang chặn ở implement").add_subparsers(
        dest="exception_command", metavar="<việc>", required=True
    )
    added = exception.add_parser("add", help="đề nghị ngoại lệ (agent); người xác nhận bằng `aw confirm EXC-n`")
    added.add_argument("item", metavar="<mục>")
    added.add_argument("reason", nargs="+", metavar="<lý do>")
    repro = commands.add_parser("repro", help="khai test tái hiện lỗi của việc bugfix (agent)")
    repro.add_argument("test", metavar="test:<file>::<tên>")
    running = commands.add_parser("run", help="chạy một lệnh của dự án trong danh sách của stage (agent)")
    running.add_argument("argv", nargs=argparse.REMAINDER, metavar="-- <lệnh>")
    known = commands.add_parser("knowledge", help="tri thức liên quan tới mấy file")
    known.add_argument("paths", nargs="+", metavar="<đường dẫn>", help="file hay mẫu đường dẫn")
    say = commands.add_parser("say", help="nói với việc này: đổi ý, dừng, huỷ, trả lời một mục, như `/aw <lời>` trong phiên Claude Code (chỉ người)")
    say.add_argument("words", nargs="+", metavar="lời")
    answer = commands.add_parser("answer", help="trả lời một câu hỏi (chỉ người)")
    answer.add_argument("question", metavar="Q-n")
    setter = commands.add_parser("set", help="đặt trường của người (chỉ người)")
    setter.add_argument("owner", metavar="<mã|head>")
    setter.add_argument("field", metavar="<trường>")
    setter.add_argument("value", metavar="<giá trị>")
    choose = commands.add_parser("choose", help="chọn phương án của một quyết định ở việc high (chỉ người)")
    choose.add_argument("decision", metavar="<DEC-n>")
    confirm = commands.add_parser("confirm", help="xác nhận một phần (chỉ người)")
    confirm.add_argument("target", metavar="<đích>")
    reject = commands.add_parser("reject", help="từ chối một artifact (chỉ người)")
    reject.add_argument("target", metavar="<artifact>")
    reject.add_argument("reason", nargs="+", metavar="<lý do>")
    reopen = commands.add_parser("reopen", help="mở lại một stage")
    reopen.add_argument("stage")
    reopen.add_argument("--because", required=True, metavar="<mã>")
    reopen.add_argument("reason", nargs="+", metavar="<lý do>")
    commands.add_parser("continue", help="cho agent thử tiếp sau trần lỗi, hay thôi chờ phiên khác (chỉ người)")
    commands.add_parser("publish", help="đẩy nhánh của việc và mở pull request theo `## Pull request` (chỉ người)")
    commands.add_parser("merge", help="merge đúng bản đã rà vào nhánh đích, theo `Merge` của `## Pull request` (chỉ người)")
    commands.add_parser("accept", help="ghi lời chấp nhận của người yêu cầu (chỉ người)")
    comment = commands.add_parser("comment", help="đưa một góp ý PR vào việc (chỉ người)")
    comment.add_argument("file", nargs="?", help="file chứa góp ý; bỏ trống thì dán vào terminal rồi Ctrl-D")
    syncing = commands.add_parser("sync", help="kéo nhánh đích về nhánh việc (agent)")
    mode = syncing.add_mutually_exclusive_group()
    mode.add_argument("--continue", dest="continue_", action="store_true", help="hoàn tất sau khi giải xung đột")
    mode.add_argument("--abort", action="store_true", help="bỏ lần sync đang dở")
    adapter = commands.add_parser("adapter", help="ghi lại file adapter của agent vào worktree của việc").add_subparsers(
        dest="agent", metavar="claude|text", required=True
    )
    adapter.add_parser("claude", help="ghi lại `.claude/` và dấu vân (agent và người đều chạy được)")
    plain = adapter.add_parser("text", help="in lời dặn vòng làm việc cho một agent khác Claude Code; không hook nào canh nó")
    plain.add_argument("--judge", action="store_true", help="lời dặn cho phiên chấm riêng")
    asking = commands.add_parser("agent", help="lệnh chấm và rà cho `## Agent commands` của lời khai (engine gọi)").add_subparsers(
        dest="agent", metavar="claude", required=True
    )
    asking.add_parser("claude", help="Claude Code chấm hay rà; gói ở stdin, kết quả ở stdout").add_argument(
        "mode", choices=["judge", "judge-isolated", "review"]
    )
    forge = commands.add_parser("forge", help="mở hay merge pull request, cho `## Pull request` của lời khai (engine gọi)")
    forge.add_argument("action", choices=["github", "github-merge"], help="`github`: `aw-pr/1` ở stdin, link ở stdout; `github-merge`: `aw-merge/1` ở stdin")
    forge.add_argument("--method", choices=["merge", "squash", "rebase"], default="merge", help="cách merge ở GitHub, cho `github-merge`")
    guarding = commands.add_parser("guard", help="hook của agent: quyết định một lệnh gọi tool (agent không gọi)")
    guarding.add_argument("--format", required=True, choices=["claude"], help="hook của agent nào")
    guarding.add_argument("--home", action="store_true", help="hook của checkout chính: phiên chưa ở việc nào thì cho qua")
    speaking = commands.add_parser("person", help="hook của agent: lệnh người gõ trong phiên (agent không gọi)")
    speaking.add_argument("--format", required=True, choices=["claude"], help="hook của agent nào")
    speaking.add_argument("--home", action="store_true", help="hook của checkout chính: im lặng trong worktree của một việc")
    commands.add_parser("read-sensitive", help="đọc mã nhạy cảm bị đụng và ghi tên (chỉ người)")
    log = commands.add_parser("log", help="log chẩn đoán của engine trên máy này").add_subparsers(dest="action", metavar="export")
    out = log.add_parser("export", help="gom log thành một file để đưa về repo engine (chỉ mã và số đo)")
    out.add_argument("--full", action="store_true", help="giữ cả lời engine đã nói (có thể có đường dẫn file, tên yêu cầu)")
    stats = commands.add_parser("stats", help="một việc tốn bao nhiêu dấu của người, lượt chấm, thời gian chờ, chi phí")
    stats.add_argument("name", nargs="?", metavar="<việc>", help="bỏ trống: việc của worktree này, hay mọi việc ở checkout chính")
    stats.add_argument("--json", action="store_true", help="mỗi việc một dòng JSON")
    ruling = commands.add_parser("rule", help="các luật bạn đã đặt: ràng buộc, tự quyết, uỷ quyền")
    ruled = ruling.add_subparsers(dest="action", metavar="add|drop|propose|use")
    rule_add = ruled.add_parser("add", help="đặt một luật (chỉ người)")
    rule_add.add_argument("line", nargs="+", metavar="<dòng>")
    rule_drop = ruled.add_parser("drop", help="thu hồi một luật (chỉ người)")
    rule_drop.add_argument("number", type=int, metavar="<số>")
    rule_propose = ruled.add_parser("propose", help="agent viết lời của người thành một luật để trình; chưa có hiệu lực")
    rule_propose.add_argument("line", nargs="+", metavar="<dòng>")
    rule_use = ruled.add_parser("use", help="agent quyết một mục mà một luật để agent chọn")
    rule_use.add_argument("said", nargs="+", metavar="<mục> <giá trị>: <lý do>")
    learnt = commands.add_parser("lessons", help="điều bạn hay chọn, hay từ chối qua các việc, thành luật đề xuất (chỉ đọc)")
    learnt.add_argument("--json", action="store_true", help="in một object `aw-lessons/1`")
    living = commands.add_parser("spec", help="hệ thống đang phải đúng điều gì: yêu cầu của các việc đã xong, và thứ giữ chúng (chỉ đọc)")
    living.add_argument("wanted", nargs="?", metavar="<file hay chữ>", help="chỉ những yêu cầu dựa vào file, thư mục này, hay có chữ này; in đủ lời")
    living.add_argument("--json", action="store_true", help="in một object `aw-spec/1`")
    gating = commands.add_parser("gate", help="việc của nhánh này merge được chưa, cho CI của pull request (chỉ đọc)")
    gating.add_argument("--commit", metavar="<sha>", help="commit đầu của pull request: phải đúng là commit đang đứng")
    gating.add_argument("--json", action="store_true", help="in một object `aw-gate/1`")
    lister = commands.add_parser("deplist", help="liệt kê phụ thuộc trực tiếp của dự án Python ở thư mục hiện tại (`aw-deps/1`)")
    lister.add_argument("out", help="file báo cáo JSON sẽ ghi")
    return p


def _repo() -> Git:
    """The worktree the command is run in."""
    here = Git(Path.cwd())
    return Git(Path(here.run("rev-parse", "--show-toplevel").rstrip("\r\n")))


def _check_declaration(console: Console, git: Git, run: bool) -> int:
    found, problems = declaration.parse_declaration(declaration.read_worktree(git))
    if found is None:
        for problem in problems:
            console.write(str(problem))
        return 1
    console.write("%s đúng khuôn" % declaration.PATH)
    for line in scan.undeclared(git, found):
        console.write("chú ý: " + line)
    left = declaration.waiting(git).parts
    console.write("chưa duyệt: " + ", ".join(left) if left else "đã duyệt mọi phần, dấu đã commit")
    if run and not declaration.trial(console, git, found):
        return 1
    return 0


def _start(console: Console, git: Git, name: str, target: str, from_branch: Optional[str] = None, ops: Optional[str] = None) -> int:
    notes: List[str] = []
    tree = work.start(git, name, target, from_branch, ops, notes)
    base = work.current(Git(tree)).state().proposed_base
    console.write("đã tạo việc %s, nhánh `aw/%s`" % (name, name))
    console.write("worktree: %s" % tree)
    console.write("điểm xuất phát đề xuất: %s (nhánh đích `%s`)" % (base, target))
    for note in work.target_notes(git, target):
        console.write(note)
    for said in notes:
        console.write(said)
    from .adapters import claude

    if work._work_of(git.run("branch", "--show-current").strip()) is None and (git.root / claude.WRAPPER).is_file():
        claude.install_home(git)  # `/aw` here lists the works; a clone has none of its files
    console.write("làm tiếp trong worktree đó: `aw next`")
    return 0


_WHO = {
    "human": "người", "stuck": "người (`aw continue`)", "session": "phiên agent khác", "done": "không ai: đã xong",
    "directive": "agent xếp loại lời người vừa nói", "paused": "người: đang tạm dừng", "cancelled": "không ai: đã huỷ",
}  # the kind of a step -> who it waits for


def _peek(item: WorkDir) -> work.Status:
    """The stage, step and what it waits for of a work, changing nothing; `-` where not known."""
    try:
        step = loop.peek(commands.factory(item))
    except loop.NotImplementedStage as e:
        return work.Status(item.name, e.stage, "-", "stage `%s` thuộc lát %s" % (e.stage, e.slice))
    except (Refused, GitError, StateError, OSError, ValueError):  # another work's files: shown as unknown
        return work.Status(item.name)
    who = _WHO.get(step.kind, "agent")
    items = ", ".join(step.items[:5])
    return work.Status(item.name, step.stage, step.kind, "%s: %s" % (who, items) if items else who, list(step.items))


def _peek_full(item: WorkDir) -> work.Status:
    kept_records.forget(item.git)  # the memory of the last clean check is for speed: look again from the start
    return _peek(item)


def _status(console: Console, git: Git, as_json: bool, full: bool = False) -> int:
    found = work.status(git, _peek_full if full else _peek)
    if as_json:
        for s in found:
            data = {"format": packages.FORMAT, "work": s.name, "stage": s.stage, "step": s.step, "items": list(s.items)}
            console.write(json.dumps(data, ensure_ascii=False, sort_keys=True))
        return 0
    if not found:
        console.write("không có việc nào")
    blocks = [
        "step: %s\nwork: %s\nstage: %s\nwaiting: %s" % (s.step or "-", s.name, s.stage or "-", s.waiting or "-")
        for s in found
    ]
    if blocks:
        console.write("\n\n".join(blocks))
    return 0


def _adapter_gap(git: Git, item: WorkDir, ctx: Context, step: loop.Step) -> None:
    """Spec SP5a §5.6: a warning, and a line in the evidence, when the files of the agent adapter are gone or changed.
    Never stops the step (D-004)."""
    from .adapters import claude

    problems = claude.fingerprint_problems(git, item.name)
    if not problems:
        return
    reason = "file adapter thiếu hay lệch: %s" % ", ".join(problems)
    step.warnings.append("%s; chạy `aw adapter claude` rồi mở phiên agent mới" % reason)
    try:
        evidence.note_adapter_gap(ctx, step.stage, reason, loop.now())
    except Exception as e:  # noqa: BLE001 — never stop the step for a record
        journal.crash(e)  # the warning above stands; the evidence is a record, not a gate


def _next(console: Console, git: Git, as_json: bool) -> int:
    item = work.current(git)
    with work.exclusive(item, work.LOCK_WAIT):
        return _next_of(console, git, item, as_json)


def _next_of(console: Console, git: Git, item: WorkDir, as_json: bool) -> int:
    sync.refuse_while_merging(item)
    try:
        step = loop.next_step(commands.factory(item))
    except loop.NotImplementedStage as e:
        print("aw: %s" % e, file=sys.stderr)
        return 1
    if step.kind == "human" and not directives.asked(step.items):  # a rule decides nothing the person changed their mind about
        step = _by_rules(item, step)
    from . import person

    journal.step(step.stage, step.kind, step.items, step.text)
    person.keep_step(item, step)
    ctx = commands.build(item)
    _adapter_gap(git, item, ctx, step)
    if step.kind == "done":
        from . import closing, lessons

        session.release(work._main_worktree(git), item.name)
        step.warnings.extend(lessons.hint(git))
        step = replace(step, text="%s\n\n%s" % (step.text, closing.said(ctx)))
    if as_json:
        console.write(json.dumps(packages.as_json(ctx, step), ensure_ascii=False, sort_keys=True))
    else:
        console.write(packages.step_text(ctx, step))
    return 0


def _by_rules(item: WorkDir, step: loop.Step) -> loop.Step:
    """`step`, which waits on the person, once the rules they set decided what they may."""
    from . import ruled  # not loaded by the hooks

    if ruled.renewed(item, step):  # what was found holds for the rules of before
        step = loop.next_step(commands.factory(item))
    marking = ruled.marks_first(item, step)
    if marking is not None:
        return marking
    told = ruled.decide(item, step)
    if told:
        step = loop.next_step(commands.factory(item))
        step.warnings.extend(told)
    if step.kind != "human":
        return step
    ctx = commands.build(item)
    left = ruled.choices_for_agent(ctx) if step.stage == loop.STAGE_VERIFY else []
    step.warnings.extend(ruled.durable_hint(ctx, step.stage))
    return ruled.for_agent(step, left) if left else step


def _show(console: Console, git: Git, package: bool = False) -> int:
    item = work.current(git)
    if package:
        from . import person

        found = person.waiting(item)
        console.write("không có gì chờ bạn" if found is None else person.screen(item, found))
        return 0
    try:
        step = loop.peek(commands.factory(item))
        stage, kind = step.stage, step.kind
    except loop.NotImplementedStage as e:
        stage, kind = e.stage, "-"
    ctx = commands.build(item)
    if kind in loop.SAID:
        console.write(packages.step_text(ctx, step))
        return 0
    if kind == "human" and directives.asked(step.items):
        ident = step.items[0]
        how = "lệnh: " + directives.how(ctx, ident)
        console.write("\n".join(["step: human", *pending.rows(pending.of_words(ctx, ident)), prompts.annotate(how)]))
        return 0
    console.write("step: %s\n%s" % (kind, prompts.annotate(packages.human(ctx, stage))))
    if kind == "done":
        from . import closing

        console.write(closing.said(ctx))
    return 0


def _knowledge(console: Console, git: Git, paths: List[str]) -> int:
    """Read at the base of the work this worktree is of, else at `HEAD`. Changes nothing."""
    try:
        ctx = commands.build(work.current(git))
        commit, loaded = ctx.base, ctx.declaration
    except Refused:  # not in a work
        commit = git.head("HEAD")
        try:
            loaded = declaration.load_at(git, commit, [])
        except Refused:
            loaded = None
    found: List[knowledge.Document] = []
    if commit is not None:
        declared: List[str] = []
        if loaded is None or loaded.unapproved_parts:
            console.write("chưa đọc được lời khai đã duyệt: chỉ xét `%s`" % knowledge.FOLDER)
        else:
            declared = loaded.declaration.knowledge_documents()
        files: List[str] = []
        tree = git.ls(commit, "")
        for given in paths:
            if "*" in given:
                wanted = declaration.pattern_regex(nfc(given))
                files += [f for f in tree if wanted.fullmatch(nfc(f))]
            else:
                files.append(given)
        found = knowledge.relevant(knowledge.documents(git, commit, declared), files)
    for one in found:
        note = " (sai khuôn: %s)" % one.problem if one.problem else ""
        console.write(packages.shown_text("- %s%s" % (one.path, note)))
    if not found:
        console.write("không có tri thức liên quan")
    return 0


def _work_command(console: Console, git: Git, parsed: argparse.Namespace) -> int:
    item = work.current(git)
    if parsed.command == "run":  # it writes nothing of the work and may take long
        return _command_of(console, item, parsed)
    with work.exclusive(item, work.LOCK_WAIT) as lock:
        return _command_of(work.Unheld(console, lock, work.LOCK_WAIT), item, parsed)


def _command_of(console: Console, item: WorkDir, parsed: argparse.Namespace) -> int:
    command = parsed.command
    if command == "sync":
        if not parsed.abort and not parsed.continue_:  # one that is under way is brought to its end first
            commands.refuse_held(item)
        console.write(sync.abort(item) if parsed.abort else sync.continue_(item) if parsed.continue_ else sync.start(item))
        return 0
    sync.refuse_while_merging(item)
    if command in ("repro", "exception", "redo"):
        commands.refuse_held(item)
    if command == "import":
        said = importing.add(console, item, parsed.artifact, parsed.file)
    elif command == "comment":
        said = comments.add(console, item, Path(parsed.file) if parsed.file else None)
    elif command == "save":
        said = commands.save(item, parsed.file, Path.cwd())
    elif command == "approve":
        said = commands.approve(console, item, parsed.target)
    elif command == "say":
        from aw import person

        said = person.say(console, item, " ".join(parsed.words))
    elif command == "answer":
        said = commands.answer(console, item, parsed.question)
    elif command == "set":
        said = commands.set_field(console, item, parsed.owner, parsed.field, parsed.value)
    elif command == "choose":
        said = commands.choose(console, item, parsed.decision)
    elif command == "confirm":
        said = commands.confirm(console, item, parsed.target)
    elif command == "publish":
        said = commands.publish(console, item)
    elif command == "merge":
        said = commands.merge(console, item)
    elif command == "accept":
        said = commands.accept(console, item)
    elif command == "read-sensitive":
        said = commands.read_sensitive(console, item)
    elif command == "reject":
        said = commands.reject(console, item, parsed.target, " ".join(parsed.reason))
    elif command == "task":
        if parsed.task_command == "start":
            said = taskcmd.start(item, parsed.task)
        elif parsed.task_command == "done":
            said = taskcmd.done(item)
        else:
            said = taskcmd.record(console, item, parsed.task)
    elif command == "repro":
        said = evidence.repro(item, parsed.test)
    elif command == "exception":
        said = commands.exception_add(item, parsed.item, " ".join(parsed.reason))
    elif command == "run":
        code, said = commands.run_command(item, [a for a in parsed.argv if a != "--"] if parsed.argv[:1] == ["--"] else parsed.argv)
        console.write(said)
        return code
    elif command == "directive":
        refs = [r for r in " ".join(parsed.on).replace(",", " ").split()]
        said = directives.perform(item, console, parsed.id, parsed.meaning, refs, parsed.but)
        journal.attach(codes=journal.codes([parsed.id]))
    elif command == "redo":
        said = commands.redo_add(item, parsed.id, " ".join(parsed.reason))
    elif command == "reopen":
        said = commands.reopen(console, item, parsed.stage, parsed.because, " ".join(parsed.reason))
    else:
        said = commands.continue_(console, item)
    console.write(said)
    return 0


def _deplist(out: str) -> int:
    """`aw deplist <file>`: the lister of Python dependencies; it needs no repo (it runs in a tree of any kind)."""
    report, bad = pydeps.listing(Path.cwd())
    if bad:
        for why in bad:
            print("aw: không đọc được phụ thuộc: %s" % why, file=sys.stderr)
        return 1
    Path(out).write_bytes(report)
    return 0


def _utf8_stdin() -> str:
    """What a person typed, as the agent sends it: UTF-8 whatever the console speaks. A byte that is not
    stays in the text, so that the words holding it are refused rather than written."""
    raw = getattr(sys.stdin, "buffer", None)
    return sys.stdin.read() if raw is None else str(raw.read(), "utf-8", "surrogateescape")


def _hook(console: Console, name: str, home: bool = False) -> int:
    """`aw guard|person --format claude`: the hook's JSON in at stdin, the answer out; always exit 0."""
    from .adapters import claude

    try:
        text = sys.stdin.read() if name == "guard" else _utf8_stdin()
    except Exception:  # noqa: BLE001 — answered below as a broken input
        text = ""
    console.write(claude.handle(text, home) if name == "guard" else claude.person(text, home))
    return 0


def _stats(console: Console, git: Git, name: Optional[str], as_json: bool) -> int:
    from . import stats  # not loaded by the hooks

    name = name or work._work_of(git.run("branch", "--show-current").strip())
    if name is not None and not work._is_name(name):
        raise Refused("tên việc không đúng dạng `<YYYY-MM-DD>-<tên ngắn a-z0-9->`")
    found = [stats.of(git, name)] if name is not None else stats.every(git)
    if as_json:
        for s in found:
            console.write(json.dumps(stats.as_json(s), ensure_ascii=False, sort_keys=True))
    elif not found:
        console.write("không có việc nào")
    else:
        console.write(stats.text(found[0]) if name is not None else stats.table(found))
    return 0


def _spec(console: Console, git: Git, wanted: Optional[str], as_json: bool) -> int:
    from . import living  # not loaded by the hooks

    found = living.read(git)
    said = json.dumps(living.as_json(found, wanted), ensure_ascii=False, sort_keys=True) if as_json else living.text(found, wanted)
    console.write(said)
    return 0


def _lessons(console: Console, git: Git, as_json: bool) -> int:
    from . import lessons  # not loaded by the hooks

    found = lessons.read(git)
    console.write(json.dumps(lessons.as_json(found), ensure_ascii=False, sort_keys=True) if as_json else lessons.text(found))
    return 0


def _rule(console: Console, git: Git, parsed: argparse.Namespace) -> int:
    from . import rules  # not loaded by the hooks

    if parsed.action is None:
        console.write(rules.listing(git))
    elif parsed.action == "add":
        require_human(console)
        typed = " ".join(parsed.line)
        line = rules.parse(typed)[1]
        console.write("Luật sẽ đặt: %s" % line)
        name = work._work_of(git.run("branch", "--show-current").strip())
        rule, why = rules.add(git, line, typed, name, approvals.confirm(console, git))
        console.write(rules.set_as(rule, why))
    elif parsed.action == "propose":
        from . import person, proposed

        item = work.current(git)
        with work.exclusive(item, work.LOCK_WAIT):
            console.write(person.screen(item, proposed.propose(item, " ".join(parsed.line))))
    elif parsed.action == "use":
        console.write(_rule_use(console, work.current(git), " ".join(parsed.said), work.LOCK_WAIT))
    else:
        require_human(console)
        rule = rules.one(rules.load(git), parsed.number)
        console.write("Luật sẽ thu hồi: %s" % rules.told(rule))
        rule, why = rules.drop(git, parsed.number, approvals.confirm(console, git))
        console.write(rules.dropped_as(rule, why))
    return 0


def _rule_use(console: Console, item: WorkDir, said: str, wait: float) -> str:
    """One choice at a time: an agent types them in parallel, and each rewrites the report."""
    from . import ruled  # not loaded by the hooks

    with work.exclusive(item, wait):
        commands.refuse_held(item)
        return ruled.use(console, item, said)


def _gate(console: Console, git: Git, commit: Optional[str], as_json: bool) -> int:
    from . import gate  # not loaded by the hooks

    item = work.current(git)
    sync.refuse_while_merging(item)
    found = gate.look(item, commands.factory(item), commit)
    console.write(json.dumps(gate.as_json(found), ensure_ascii=False, sort_keys=True) if as_json else gate.text(found))
    return 0 if found.open else 1


def _run(console: Console, parsed: argparse.Namespace) -> int:
    if parsed.command in ("guard", "person"):
        return _hook(console, parsed.command, getattr(parsed, "home", False))
    if parsed.command == "deplist":
        return _deplist(parsed.out)
    if parsed.command == "agent":
        from .adapters import claude_agent

        return claude_agent.main([parsed.mode])
    if parsed.command == "forge":
        from .adapters import github

        return github.main(parsed.action, parsed.method)
    if parsed.command == "log":
        from . import logexport

        console.write(logexport.export(Path.cwd(), parsed.full))
        return 0
    git = _repo()
    if parsed.command == "adapter" and parsed.agent == "text":
        from .adapters import plain

        console.write((plain.JUDGE if parsed.judge else plain.LOOP).rstrip("\n"))
        return 0
    if parsed.command == "adapter":
        from .adapters import claude

        name = work._work_of(git.run("branch", "--show-current").strip())
        for said in [claude.install(git, work.current(git).name, replace=True)] if name is not None else claude.install_home(git):
            console.write(said)
        return 0
    if parsed.command == "init":
        for line in init.run(git):
            console.write("- " + line)
        return 0
    if parsed.command == "declaration":
        return _check_declaration(console, git, parsed.run)
    if parsed.command == "start":
        if parsed.asked:
            from . import home

            return home.begin(console, git, parsed.name, parsed.target, parsed.from_branch, parsed.session)
        assert parsed.target is not None  # `main` looks
        return _start(console, git, parsed.name, parsed.target, parsed.from_branch, parsed.ops)
    if parsed.command == "source" and parsed.action == "drop":
        item = work.current(git)
        with work.exclusive(item, work.LOCK_WAIT):
            work.drop_source(item, parsed.number)
        console.write("đã bỏ nguồn %d của việc" % parsed.number)
        return 0
    if parsed.command == "source":
        item = work.current(git, parsed.name)
        with work.exclusive(item, work.LOCK_WAIT) as lock:
            number = work.add_person_source(item, work.Unheld(console, lock, work.LOCK_WAIT))
        console.write("đã ghi nguồn %d: %s/sources/%d.md" % (number, item.rel, number))
        return 0
    if parsed.command == "status":
        return _status(console, git, parsed.json, parsed.full)
    if parsed.command == "stats":
        return _stats(console, git, parsed.name, parsed.json)
    if parsed.command == "lessons":
        return _lessons(console, git, parsed.json)
    if parsed.command == "rule":
        return _rule(console, git, parsed)
    if parsed.command == "spec":
        return _spec(console, git, parsed.wanted, parsed.json)
    if parsed.command == "gate":
        return _gate(console, git, parsed.commit, parsed.json)
    if parsed.command == "next":
        return _next(console, git, parsed.json)
    if parsed.command == "show":
        return _show(console, git, parsed.package)
    if parsed.command == "knowledge":
        return _knowledge(console, git, parsed.paths)
    if parsed.command == "approve" and parsed.target == "declaration":
        console.write(declaration.approve(console, git))
        return 0
    return _work_command(console, git, parsed)


def _called(parsed: argparse.Namespace) -> str:
    """The command as the log names it: the words the parser knows, none that were typed."""
    said = [str(parsed.command)]
    for part in ("action", "task_command", "redo_command", "exception_command", "agent", "mode"):
        if getattr(parsed, part, None):
            said.append(str(getattr(parsed, part)))
    if parsed.command == "approve":
        said.append(parsed.target)
    if parsed.command == "directive" and parsed.meaning in MEANINGS:
        said.append(parsed.meaning)
    said += ["--" + flag.rstrip("_") for flag in ("continue_", "abort", "run", "full") if getattr(parsed, flag, False) is True]
    return " ".join(said)


def _misused(parser: argparse.ArgumentParser, args: List[str]) -> None:
    """A call the parser refused: which command, if there is one of that name; what was typed stays out."""
    known: List[Any] = [a.choices for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    name = args[0] if args and any(args[0] in choices for choices in known) else "?"
    with journal.timed("command", name, here=Path.cwd()):
        journal.attach(exit=2, error="usage")


def main(argv: Optional[List[str]] = None, console: Optional[Console] = None) -> int:
    """`console` is where the person's commands talk to them; only a test in this process replaces it."""
    utf8_output()  # here, not only at the entry point: `main` is also called on its own
    console = TtyConsole() if console is None else console
    args = list(sys.argv[1:] if argv is None else argv)
    # refused before parsing: whatever follows the command, the answer is the same
    if args and args[0] in LATER_COMMANDS:
        print("aw %s: chưa làm, thuộc lát %s" % (args[0], LATER_COMMANDS[args[0]]), file=sys.stderr)
        return 1
    parser = _parser()
    try:
        parsed = parser.parse_args(args)
        needs_action = parsed.command in ("declaration", "source", "log")
        if not parsed.version and (parsed.command is None or (needs_action and not parsed.action)):
            parser.error("thiếu lệnh")
        if parsed.command == "start" and parsed.target is None and not parsed.asked:
            parser.error("thiếu --target <nhánh>: nhánh đích của việc")
    except SystemExit as e:  # argparse: --help (0) and wrong usage (2)
        if e.code:
            _misused(parser, args)
        return e.code if isinstance(e.code, int) else 2
    if parsed.version:
        print(__version__)
        return 0
    hook = parsed.command in ("guard", "person")
    root = spelled.root_of(Path.cwd())
    if root is not None and not hook:  # a hook answers in JSON, spelled by its adapter
        console = spelled.Spelled(console, root)
    kind = parsed.command if hook else "command"
    with journal.timed(kind, _called(parsed), here=Path.cwd(), quiet=parsed.command in PERSONAL) as told:
        told["exit"] = 1
        try:
            told["exit"] = _run(console, parsed)
        except (Refused, GitError, StateError) as e:
            journal.refused(e)
            said = "aw: %s" % e
            print(said if root is None else spelled.text(said, root), file=sys.stderr)
        except BaseException as e:
            journal.crash(e)
            raise
        return int(told["exit"])
