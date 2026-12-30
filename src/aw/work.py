"""The commands of one work: `aw start`, `aw source add`, `aw status` (spec SP3b §5.1, §5.2; SP4a §5.2).

A work lives on the branch `aw/<name>` in the worktree `<repo>.aw/<name>`. Names and targets come from
an agent's command line: a name must match `NAME`, a target must be exactly the name of a branch that
exists, so that neither can leave its directory or be read by git as an option or a revision.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional, Set, Tuple

from aw import declaration
from aw.console import NOT_UTF8, Console, Refused, require_human
from aw.formats import OPERATIONAL_FEEDBACK, SOURCE, WORK_ITEM, source_path
from aw.formats.read import TODO, parse
from aw.formats.scaffold import skeleton
from aw.formats.work_item import MAX_SOURCE_NUMBER, SOURCE_COLUMNS, SOURCE_NUMBER
from aw.git import Git, GitError
from aw.markdown import Heading, Table, lex_blocks
from aw.secrets import scan_secrets
from aw.state import State, StateError, rescue
from aw.store import (
    DRAFTS,
    ROOT,
    WORK_ITEM_FILE,
    Masking,
    WorkDir,
    approved_sources,
    save_person_source,
    save_start,
    save_without_source,
    tampered,
    write_draft,
)
from aw.text import normalise

BRANCH_PREFIX = "aw/"
NO_BASE = "none"
NAME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+")
_NAME_LIMIT = 100  # the name is a directory twice in a path; Windows limits those
_END = "."
_PERSON_ROW = "| %d | person | none | trusted | none |"
# longer numbers are nobody's source: the save path refuses them
_SOURCE_NUMBER = re.compile(r"(%s)\.md" % SOURCE_NUMBER)
_ROW_NUMBER = re.compile(r"[0-9]{1,%d}" % len(str(MAX_SOURCE_NUMBER)))
_OBJECT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_LINE_LIMIT = 4095  # bytes a terminal in line mode takes in one line (Linux); the rest is dropped


@dataclass(frozen=True)
class Status:
    """A work as `aw status` shows it; `stage`, `step`, `waiting` are None where not computed."""

    name: str
    stage: Optional[str] = None
    step: Optional[str] = None
    waiting: Optional[str] = None
    items: List[str] = field(default_factory=list)


def _is_name(name: str) -> bool:
    return len(name) <= _NAME_LIMIT and NAME.fullmatch(name) is not None


def _work_of(branch: str) -> Optional[str]:
    """The work a branch belongs to; None for any other branch, `aw/setup` included."""
    name = branch[len(BRANCH_PREFIX) :]
    return name if branch.startswith(BRANCH_PREFIX) and _is_name(name) else None


def _refuse_secret(value: str, what: str) -> None:
    """Checked first, so that no later message quotes it."""
    if scan_secrets(value):
        raise Refused("%s giống một secret nên không dùng được (không in lại giá trị)" % what)


def _no_symlinks(git: Git, name: str) -> None:
    """Refused when the engine's writes for this work would go through a symlink, out of the worktree."""
    for rel in (ROOT + "/" + name, DRAFTS + "/" + name):
        path = git.root
        for part in rel.split("/"):
            path = path / part
            _refuse_link(path)
        for directory, dirs, files in os.walk(path):
            for entry in dirs + files:
                _refuse_link(Path(directory) / entry)


def _refuse_link(path: Path) -> None:
    if path.is_symlink():
        raise Refused("%s là symlink; thư mục việc và nháp phải là thư mục, file thật trong worktree" % path)


# --- target ----------------------------------------------------------------------------------------


def target_refs(git: Git, target: str) -> List[str]:
    """The full refs of the branch `target`: the local one, then origin's. Compared as whole names."""
    existing = set(git.run("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes/origin").splitlines())
    if target == "HEAD" or target.startswith(("-", BRANCH_PREFIX)):
        return []
    for spelling in dict.fromkeys((target, unicodedata.normalize("NFC", target), unicodedata.normalize("NFD", target))):
        found = [ref for ref in ("refs/heads/" + spelling, "refs/remotes/origin/" + spelling) if ref in existing]
        if found:  # a branch kept in one Unicode form, a work item saved in the other
            return found
    return []


def _last_fetch(git: Git) -> Optional[float]:
    common = git.root / git.run("rev-parse", "--git-common-dir").rstrip("\r\n")
    times = []
    for path in [common / "FETCH_HEAD", *common.glob("worktrees/*/FETCH_HEAD")]:
        with suppress(OSError):
            times.append(path.stat().st_mtime)
    return max(times) if times else None


def target_notes(git: Git, target: str) -> List[str]:
    """What the person should know about how fresh the head of the target is."""
    when = _last_fetch(git)
    if when is None:
        notes = ["lần fetch cuối: chưa fetch lần nào"]
    else:
        at = datetime.fromtimestamp(when, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        notes = ["lần fetch cuối: %s" % at]
    refs = target_refs(git, target)
    if len(refs) == 2 and git.head(refs[0]) != git.head(refs[1]):
        notes.append("lưu ý: `origin/%s` khác `%s` cục bộ; đã lấy đầu nhánh cục bộ" % (target, target))
    return notes


# --- start -----------------------------------------------------------------------------------------


def _main_worktree(git: Git) -> Path:
    """The directory of the repo itself, also when asked from the worktree of a work."""
    common = (git.root / git.run("rev-parse", "--git-common-dir").rstrip("\r\n")).resolve()
    return common.parent if common.name == ".git" else git.root.resolve()


def _taken(git: Git, name: str, targets: List[str]) -> Optional[str]:
    """Where the name is in use already."""
    branch = BRANCH_PREFIX + name
    for ref in git.run("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes").splitlines():
        if ref == "refs/heads/" + branch or (ref.startswith("refs/remotes/") and ref.endswith("/" + branch)):
            return "nhánh `%s`" % ref
    for ref in targets:
        if git.ls(ref, ROOT + "/" + name):
            return "%s/%s trên `%s`" % (ROOT, name, ref)
    return None


_OPS_ITEM = re.compile(r"OPS-[1-9][0-9]{0,8}")


def _ops_source(git: Git, ops: str) -> Tuple[str, str]:
    """(the `Ref` of the source, its text) for `<việc>:OPS-n` of another work: its item must say `new-work` (spec SP4d3 §5.5)."""
    name, _, item_id = ops.partition(":")
    if not _is_name(name) or _OPS_ITEM.fullmatch(item_id) is None:
        raise Refused("`--ops` phải có dạng `<tên việc>:OPS-<số>`, như `2026-12-10-dang-nhap:OPS-2`")
    raw = git.show(BRANCH_PREFIX + name, "%s/%s/operational-feedback.md" % (ROOT, name))
    if raw is None:
        raise Refused("việc `%s` không có `operational-feedback.md` ở nhánh `%s%s`" % (name, BRANCH_PREFIX, name))
    try:
        doc, problems = parse(OPERATIONAL_FEEDBACK, raw.decode("utf-8"), "operational-feedback.md")
    except UnicodeDecodeError:
        raise Refused("`operational-feedback.md` của việc `%s` không phải UTF-8" % name) from None
    found = doc.item(item_id)
    if problems or found is None:
        raise Refused("việc `%s` không có mục `%s` đọc được" % (name, item_id))
    if found.fields.get("Decision", "").split(":", 1)[0].strip() != "new-work":
        raise Refused("`%s` chưa được người quyết `new-work` (`aw set %s Decision new-work`); chưa mở việc từ nó được" % (item_id, item_id))
    return ops, found.body.strip()


def draft_item(base: str, target: str) -> str:
    text = skeleton(WORK_ITEM)
    text = text.replace("- Base: %s\n" % TODO, "- Base: %s\n" % base, 1)
    return text.replace("- Target: %s\n" % TODO, "- Target: %s\n" % target, 1)


def start(
    git: Git, name: str, target: str, from_branch: Optional[str] = None, ops: Optional[str] = None, notes: Optional[List[str]] = None
) -> Path:
    """Create the work `name` for the branch `target`: its branch and worktree, `state.json`, a draft.

    Returns the worktree; `notes`, when given, gets what to tell the person about the agent adapter.
    Whatever fails leaves neither branch nor worktree behind.
    """
    _refuse_secret(name, "tên việc")
    _refuse_secret(target, "tên nhánh đích")
    try:
        target.encode("utf-8")
    except UnicodeError:
        # it goes into files, which are UTF-8
        raise Refused("tên nhánh đích không phải UTF-8 nên không dùng được: %s" % ascii(target)) from None
    if not _is_name(name):
        raise Refused(
            "tên việc phải là `<YYYY-MM-DD>-<tên ngắn a-z0-9->`, tối đa %d ký tự; không nhận %s"
            % (_NAME_LIMIT, ascii(name[:_NAME_LIMIT]))
        )
    ops_source = _ops_source(git, ops) if ops is not None else None
    refs = target_refs(git, target)
    head = git.head(refs[0]) if refs else None
    if head is None:
        raise Refused(
            "nhánh đích phải là tên một nhánh đã có commit, không phải nhánh `aw/*`; không dùng được %s "
            "(repo chưa có commit: người commit lời khai vào nhánh đích trước)" % ascii(target)
        )
    used = _taken(git, name, refs)
    if used is not None:
        raise Refused("tên việc `%s` đã có (%s); chọn tên khác" % (name, used))
    fork: Optional[str] = None
    if from_branch is not None:
        _refuse_secret(from_branch, "tên nhánh --from")
        sources = target_refs(git, from_branch)
        start_at = git.head(sources[0]) if sources else None
        if start_at is None or head is None:
            raise Refused("`--from` phải là tên một nhánh đã có commit (không phải nhánh `aw/*`); không dùng được %s" % ascii(from_branch))
        try:
            fork = git.run("merge-base", sources[0], refs[-1]).strip()  # origin's head of the target when there is one
        except GitError:
            raise Refused("nhánh `%s` và nhánh đích `%s` không có tổ tiên chung" % (from_branch, target)) from None
        head = start_at
    # code is every tracked file but the declaration and what the engine wrote
    code = any(not p.startswith(("aw/", ROOT + "/")) for p in git.ls(head, ""))
    base = fork if fork is not None else (head if code else NO_BASE)

    main = _main_worktree(git)
    home = main.parent / (main.name + ".aw")
    tree = home / name
    if os.path.lexists(tree):
        raise Refused("%s đã có; dọn nó (`git worktree prune` nếu là worktree cũ) hoặc chọn tên khác" % tree)
    made_home = not home.exists()
    branch = BRANCH_PREFIX + name
    git.exclude(".aw/")
    added = False
    try:
        git.add_worktree(tree, branch, head)
        added = True
        inside = Git(tree)
        _no_symlinks(inside, name)
        item = WorkDir(inside, name)
        text = draft_item(base, target)
        if ops_source is not None:
            row = _with_source_row(text, "| 1 | operate | %s | untrusted | none |" % ops_source[0])
            text = row if row is not None else text
            quote = "\n".join(("> " + line).rstrip() for line in ops_source[1].split("\n"))
            made = write_draft(item, source_path(1), "# Source 1\n\n## P1\n%s\n" % quote)
            if not made.ok:
                raise Refused("không tạo được nguồn từ mục `operate`:\n%s" % "\n".join(made.messages()))
        drafted = write_draft(item, WORK_ITEM_FILE, text)
        if not drafted.ok:
            raise Refused("không tạo được việc:\n%s" % "\n".join(drafted.messages()))
        # before the first commit, so that a refusal still finds the branch where `add_worktree` made it
        from aw.adapters import claude  # here: the adapter reads `work`, so a top-level import would loop

        said = claude.install(inside, name)
        if notes is not None:
            notes.append(said)
        saved = save_start(item, base, target)
        if not saved.ok:
            raise Refused("không tạo được việc:\n%s" % "\n".join(saved.messages()))
    except BaseException as e:
        if added:
            git.drop_worktree(tree, branch, head)
        if made_home:
            with suppress(OSError):
                home.rmdir()
        if isinstance(e, OSError):
            raise Refused("không tạo được việc: %s" % e) from e
        raise
    return tree


# --- the work of this worktree ---------------------------------------------------------------------


def _where(git: Git, name: Optional[str]) -> str:
    """Where to run a command of the work `name` (or of any work)."""
    found = [
        (path, work)
        for path, work in ((p, _work_of(b or "")) for p, b in git.worktrees())
        if work is not None and name in (None, work)
    ]
    if found:
        return "chạy trong worktree của việc:\n" + "\n".join("  %s: %s" % (work, path) for path, work in found)
    if name is None:
        return "chưa có việc nào có worktree; tạo bằng `aw start`"
    return "việc `%s` không có worktree; tạo bằng `aw start`, hay `git worktree add` cho nhánh đã có" % name


# --- one writer at a time ---------------------------------------------------------------------------

LOCK_WAIT = 30.0  # seconds a command waits for another one of the same work
_LOCK = ".aw/lock"

if sys.platform == "win32":
    import msvcrt

    def _try_lock(handle: int) -> bool:
        os.lseek(handle, 0, os.SEEK_SET)  # the lock is on the first byte
        try:
            msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True

    def _unlock(handle: int) -> None:
        os.lseek(handle, 0, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _try_lock(handle: int) -> bool:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True

    def _unlock(handle: int) -> None:
        fcntl.flock(handle, fcntl.LOCK_UN)


class Busy(Refused):
    """Another command of this work holds the lock."""


class Lock:
    """The lock of a work, in the process that has it."""

    def __init__(self, handle: int) -> None:
        self._handle = handle

    def take(self, wait: float) -> None:
        until = time.monotonic() + wait
        while not _try_lock(self._handle):
            if time.monotonic() >= until:
                raise Busy("đang có một lệnh `aw` khác chạy ở việc này (của agent, hay của người ở terminal); đợi nó xong rồi chạy lại")
            time.sleep(0.05)

    @contextmanager
    def released(self, wait: float) -> Iterator[None]:
        """Others may write while the body runs; the lock is taken again after it."""
        _unlock(self._handle)
        yield
        self.take(wait)


class Unheld:
    """The console of a person's command at a terminal, holding `lock`: the lock is let go while they
    type, so that the agent goes on. What they typed is then checked against the work as it is by then
    (the commands compare it with what was shown) and written under the lock."""

    def __init__(self, console: Console, lock: Lock, wait: float) -> None:
        self._console, self._lock, self._wait = console, lock, wait

    def interactive(self) -> bool:
        return self._console.interactive()

    def write(self, text: str) -> None:
        self._console.write(text)

    def ask(self, prompt: str) -> str:
        with self._lock.released(self._wait):
            return self._console.ask(prompt)

    def read_all(self, prompt: str) -> str:
        with self._lock.released(self._wait):
            return self._console.read_all(prompt)


@contextmanager
def exclusive(work: WorkDir, wait: float) -> Iterator[Lock]:
    """Only one command at a time writes the work of this worktree: the agent's, or the person's typed
    while it runs. The lock is one of the system, on `.aw/lock`: it goes with the process that holds it,
    however that ends. Waits `wait` seconds, then `Busy`. Not to be taken twice in one process."""
    path = work.git.root / _LOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = os.open(str(path), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        lock = Lock(handle)
        lock.take(wait)
        yield lock
    finally:
        os.close(handle)  # closing releases the lock


def current(git: Git, name: Optional[str] = None) -> WorkDir:
    """The work of this worktree, told by its branch `aw/<name>`; Refused elsewhere, saying where to go."""
    if name is not None:
        _refuse_secret(name, "tên việc")
    if name is not None and not _is_name(name):
        raise Refused("tên việc không đúng dạng `<YYYY-MM-DD>-<tên ngắn a-z0-9->`")
    here = _work_of(git.run("branch", "--show-current").strip())
    if here is None or name not in (None, here):
        raise Refused("lệnh của một việc chỉ chạy trong worktree của nó; %s" % _where(git, name))
    _no_symlinks(git, here)
    item = WorkDir(git, here)
    if not item.state().path.is_file():
        if git.show("HEAD", "%s/state.json" % item.rel) is not None:  # it was there: the file is lost, not the work
            raise StateError("mất file %s/state.json%s" % (item.rel, rescue(item.state().path)))
        raise Refused("nhánh `%s%s` không có %s/state.json: việc phải được tạo bằng `aw start`" % (BRANCH_PREFIX, here, item.rel))
    return item


# --- source add ------------------------------------------------------------------------------------


def _declaration(item: WorkDir, state: State) -> declaration.Declaration:
    """The approved declaration read at the starting point of the work (spec SP3c §5.5)."""
    base = state.proposed_base
    if base is None or not (base == NO_BASE or _OBJECT_ID.fullmatch(base)):
        raise Refused("`proposed_base` trong state.json phải là mã commit hoặc `%s`; việc tạo bằng `aw start`" % NO_BASE)
    target = state.other.get("target")
    refs = target_refs(item.git, target) if isinstance(target, str) else []
    refs.append("refs/heads/" + BRANCH_PREFIX + item.name)
    loaded = declaration.load_at(item.git, None if base == NO_BASE else base, refs)
    return loaded.approved_or_raise()


def masking(work: WorkDir) -> Masking:
    """How the declaration of the work masks personal data in what a person types."""
    return _declaration(work, work.state()).masking()


def _table(text: str) -> Optional[Table]:
    """The table of `## Sources` in a work item, saved or drafted."""
    inside = False
    for block in lex_blocks(text)[0]:
        if isinstance(block, Heading) and block.level <= 2:
            inside = block.level == 2 and block.text == "Sources"
        elif inside and isinstance(block, Table):
            return block if block.header == SOURCE_COLUMNS else None
    return None


def _with_row(text: str, number: int) -> Optional[str]:
    """`text` with a person's source added to the table, the blank row of the frame dropped; None if
    there is no such table. Every other line stays as it is."""
    return _with_source_row(text, _PERSON_ROW % number)


def _with_source_row(text: str, row: str) -> Optional[str]:
    """`text` with `row` added to the table of `## Sources`, the blank row of the frame dropped; None if there is no table."""
    table = _table(text)
    if table is None:
        return None
    lines = text.split("\n")
    kept = [
        line
        for line in lines[table.line - 1 : table.end_line]
        if not all(cell.strip().startswith(TODO) for cell in line.strip().strip("|").split("|"))
    ]
    lines[table.line - 1 : table.end_line] = kept + [row]
    return "\n".join(lines)


def _next_number(item: WorkDir, state: State, texts: List[str]) -> int:
    """Above every source saved, once saved, drafted, or named in a table (`Replaces` included: a number
    already pointed at is not the person's to take). Refused when no number is left."""
    names: Set[str] = {rel[len("sources/") :] for rel in state.files if rel.startswith("sources/")}
    names.update("%s.md" % number for number in state.person_sources)
    for directory in (item.path / "sources", item.draft / "sources"):
        if directory.is_dir():
            names.update(p.name for p in directory.iterdir())
    numbers = [int(m.group(1)) for m in map(_SOURCE_NUMBER.fullmatch, names) if m]
    for text in texts:
        table = _table(text)
        cells = [cell for row in table.rows for cell in (row[0], row[-1])] if table else []
        numbers += [int(cell) for cell in cells if _ROW_NUMBER.fullmatch(cell)]
    highest = max(numbers, default=0)
    if highest >= MAX_SOURCE_NUMBER:
        raise Refused(
            "đã dùng tới số nguồn lớn nhất (%d), không còn số cho nguồn mới; sửa bảng `## Sources` "
            "hay file nguồn mang số đó" % MAX_SOURCE_NUMBER
        )
    return highest + 1


def _saved_item(item: WorkDir) -> Optional[str]:
    """The saved work item, fit to be added to."""
    text = item.read(WORK_ITEM_FILE)
    if text is None:
        return None
    if WORK_ITEM_FILE in tampered(item):
        raise Refused("%s/%s đã bị sửa ngoài `aw save`; lưu lại nó trước" % (item.rel, WORK_ITEM_FILE))
    if parse(WORK_ITEM, text, WORK_ITEM_FILE)[1] or _table(text) is None:
        raise Refused("%s/%s không đúng khuôn; sửa và lưu lại nó trước" % (item.rel, WORK_ITEM_FILE))
    return text


def _typed(console: Console) -> str:
    console.write("Gõ lời của bạn, nhiều dòng được; kết thúc bằng một dòng chỉ có `.`")
    lines: List[str] = []
    try:
        while True:
            line = console.ask("> ")
            if line.strip() == _END:
                break
            lines.append(line)
            if len(line.encode("utf-8", "surrogatepass")) >= _LINE_LIMIT:
                console.write(
                    "cảnh báo: dòng %d dài từ %d byte, giới hạn một dòng của terminal; phần sau có thể đã mất. "
                    "Kiểm lại nguồn đã ghi, nếu thiếu thì gõ lại thành nhiều dòng ngắn hơn" % (len(lines), _LINE_LIMIT)
                )
        text = "\n".join(lines)
        text.encode("utf-8")
    except UnicodeError:
        raise Refused(NOT_UTF8) from None
    if not text.strip():
        raise Refused("nguồn rỗng; chưa ghi gì")
    return text


def has_source(work: WorkDir) -> bool:
    """Whether the work has a source: saved, typed by a person, or drafted by the agent."""
    state = work.state()
    if state.person_sources or any(rel.startswith("sources/") for rel in state.files):
        return True
    drafted = work.draft / "sources"
    return drafted.is_dir() and any(drafted.iterdir())


def add_person_source(work: WorkDir, console: Console) -> int:
    """`aw source add`: the person types their own words; they are saved as a `person` source.

    The engine scans, masks and commits them. The row goes into the saved work item (saved with the
    source) and into its draft; while none is saved, only the source is saved and the draft gets the
    row. Returns the number of the source.
    """
    require_human(console)
    state = work.state()
    _declaration(work, state)
    # fail before the person types
    saved = _saved_item(work)
    try:
        drafted: Optional[str] = normalise((work.draft / WORK_ITEM_FILE).read_bytes())
    except (OSError, UnicodeDecodeError):
        drafted = None  # said below, once the source is typed
    _next_number(work, state, [t for t in (saved, drafted) if t is not None])

    return record_person_source(work, console, _typed(console))


def record_person_source(work: WorkDir, console: Console, text: str) -> int:
    """Save `text`, a person's own words, as their next `person` source; what is left to say goes to `console`.
    Returns the number. Two places know words are a person's: `aw source add`, typed at a terminal, and the hook
    of an agent session that was handed what they typed after `/aw`."""
    # everything is read here: the files may have changed while the person typed
    _no_symlinks(work.git, work.name)
    state = work.state()
    how = masking(work)
    saved = _saved_item(work)
    draft: Optional[str] = None
    missing = False
    try:
        draft = normalise((work.draft / WORK_ITEM_FILE).read_bytes())
    except FileNotFoundError:
        missing = True
    except (OSError, UnicodeDecodeError):
        console.write("không đọc được nháp %s; nó được giữ nguyên, không thêm dòng nguồn vào đó" % WORK_ITEM_FILE)
    number = _next_number(work, state, [t for t in (saved, draft) if t is not None])
    item_text = _with_row(saved, number) if saved is not None else None
    result = save_person_source(work, number, text, how, "aw: lời người duyệt, nguồn %d" % number, item_text)
    if not result.ok:
        hint = "\ngõ lại, bỏ secret ra" if result.secrets else ""
        raise Refused("không ghi nguồn, chưa ghi gì:\n%s%s" % ("\n".join(result.messages()), hint))
    if "[redacted: secret]" in (work.read(source_path(number)) or ""):
        console.write("có đoạn chứa secret nên máy đã bỏ cả đoạn (xem NOTICE trong work item); hãy cân nhắc đổi secret đó")
    if missing and saved is None:
        state = work.state()
        draft = draft_item(state.proposed_base or TODO, str(state.other.get("target", TODO)))
    if draft is not None:
        _update_draft(work, console, draft, number)
    return number


def _without_source(text: str, number: int) -> str:
    """The work item `text` without the row of source `number` and without the notices of its paragraphs."""
    table = _table(text)
    if table is None:
        return text
    lines = text.split("\n")
    rows = lines[table.line - 1 : table.end_line]
    lines[table.line - 1 : table.end_line] = [r for r in rows if r.strip().strip("|").split("|")[0].strip() != str(number)]
    text = "\n".join(lines)
    doc = parse(WORK_ITEM, text, WORK_ITEM_FILE)[0]
    for item in doc.items:
        if item.id.startswith("NOTICE-") and item.fields.get("Paragraph", "").startswith("src:%d." % number):
            text = text.replace(doc.text(item.id).strip("\n"), "")
    return text


def drop_source(work: WorkDir, number: int, by_person: bool = False) -> None:
    """`aw source drop <n>`: take back a source, saved or only drafted, that no approval of the work item holds
    (D-225). The agent takes back its own; what the person typed is theirs (`by_person`: `/aw bỏ nguồn <n>`)."""
    _no_symlinks(work.git, work.name)
    state = work.state()
    rel = source_path(number) if 1 <= number <= MAX_SOURCE_NUMBER else ""
    saved = _saved_item(work)
    path = work.draft / WORK_ITEM_FILE
    try:
        draft: Optional[str] = normalise(path.read_bytes())
    except (OSError, UnicodeDecodeError):
        draft = None  # nothing to change in it
    found: Dict[str, str] = {}  # number -> what it replaces, of every source there is
    for name in [n[len("sources/") :] for n in state.files if n.startswith("sources/")] + [p.name for p in (work.draft / "sources").glob("*.md")]:
        match = _SOURCE_NUMBER.fullmatch(name)
        if match is not None:
            found[match.group(1)] = "none"
    for text in (saved, draft):
        table = _table(text) if text is not None else None
        for row in table.rows if table is not None else []:
            if _ROW_NUMBER.fullmatch(row[0]):
                found[row[0]] = row[-1]
    if str(number) not in found:
        raise Refused("không có nguồn %d; đang có %s" % (number, ", ".join(sorted(found, key=int)) or "không có gì"))
    if rel in approved_sources(work):
        raise Refused("nguồn %d đã nằm trong dấu xác nhận work item nên không bỏ được; nguồn đổi thì thêm nguồn mới" % number)
    if str(number) in state.person_sources and not by_person:
        raise Refused("nguồn %d là lời người gõ, chỉ họ bỏ được: người gõ /aw bỏ nguồn %d" % (number, number))
    newer = sorted((n for n, old in found.items() if old == str(number)), key=int)
    if newer:
        raise Refused("nguồn %s đang thay nó (`Replaces`); bỏ nguồn %s trước" % (newer[0], newer[0]))
    if len(found) == 1:
        raise Refused("nguồn %d là nguồn duy nhất của việc; thêm nguồn khác rồi hãy bỏ nó" % number)
    if rel in state.files:
        result = save_without_source(work, number, _without_source(saved, number) if saved is not None else None, "aw: bỏ nguồn %d" % number)
        if not result.ok:
            raise Refused("không bỏ được nguồn %d, chưa đổi gì:\n%s" % (number, "\n".join(result.messages())))
    if draft is not None:
        write_draft(work, WORK_ITEM_FILE, _without_source(draft, number))
    try:
        work.draft.joinpath(*rel.split("/")).unlink()
    except OSError:
        pass  # it was never drafted


def _update_draft(work: WorkDir, console: Console, draft: str, number: int) -> None:
    """Give the draft the row, and the notices the engine added, so that saving it keeps both."""
    text = _with_row(draft, number)
    wrong = "không thấy bảng `## Sources`"
    if text is not None:
        saved = work.read(WORK_ITEM_FILE)
        if saved is not None:
            doc = parse(WORK_ITEM, saved, WORK_ITEM_FILE)[0]
            have = parse(WORK_ITEM, text, WORK_ITEM_FILE)[0]
            for notice in doc.items:
                if have.item(notice.id) is None:
                    text = text.rstrip("\n") + "\n\n" + doc.text(notice.id)
        result = write_draft(work, WORK_ITEM_FILE, text)
        if result.ok:
            return
        wrong = "; ".join(result.messages())
    console.write(
        "chưa thêm được dòng nguồn vào nháp %s (%s); thêm tay dòng: %s" % (WORK_ITEM_FILE, wrong, _PERSON_ROW % number)
    )


# --- status ----------------------------------------------------------------------------------------


def _target_of(git: Git, name: str) -> Optional[str]:
    """The target the committed `state.json` of a work branch names; None if it cannot be read."""
    raw = git.show("refs/heads/" + BRANCH_PREFIX + name, "%s/%s/state.json" % (ROOT, name))
    try:
        target = json.loads((raw or b"").decode("utf-8"))["target"]
    except (ValueError, KeyError, TypeError, RecursionError):
        return None
    return target if isinstance(target, str) else None


def worktree_of(git: Git) -> Dict[str, Path]:
    """Work name -> its worktree, for every work that has one."""
    return {work: path for path, branch in git.worktrees() for work in [_work_of(branch or "")] if work is not None}


def status(git: Git, peek: Optional[Callable[[WorkDir], Status]] = None) -> List[Status]:
    """Every work: the branches `aw/<name>`, and those found on a target branch.

    Targets read: the ones the work branches name, what is checked out here, and origin's default.
    `peek` tells the stage and step of a work that has a worktree, from its files there.
    """
    found: Dict[str, Status] = {}
    targets: Set[str] = set()
    for branch in git.branches(BRANCH_PREFIX + "*"):
        name = _work_of(branch)
        if name is None:
            continue
        found[name] = Status(name)
        target = _target_of(git, name)
        if target is not None:
            targets.add(target)
    targets.add(git.run("branch", "--show-current").strip())
    refs = {ref for target in targets if target for ref in target_refs(git, target)}
    refs.update(("HEAD", "refs/remotes/origin/HEAD"))  # `HEAD`: no branch is checked out where CI runs a pull request
    for ref in sorted(refs):
        for path in git.ls(ref, ROOT):
            parts = path.split("/")
            if len(parts) > 3 and _is_name(parts[2]):
                found.setdefault(parts[2], Status(parts[2]))
    if peek is not None:
        trees = worktree_of(git)
        for name in found:
            if name in trees:
                found[name] = peek(WorkDir(Git(trees[name]), name))
    return [found[name] for name in sorted(found)]
