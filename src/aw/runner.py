"""Run the commands of the project (spec SP4b2 §5.2–5.4, SP3b §5.9).

A command is one declared line of `Commands`; it runs without a shell, at the root of the tree under
examination, with nothing on its input. What is kept of what it printed has no line that looks like a
secret and no personal data the declaration masks (INV-015).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aw import journal, junit, process
from aw.console import Refused
from aw.declaration import Command, _matching, find_program, is_tracked, split_command
from aw.git import Git
from aw.secrets import mask_pii, scan_secrets
from aw.store import WorkDir

RUN_TIMEOUT = 1800.0  # seconds, for one command of the project (plan SP4b2, chỗ tự đặt 1)
TAIL = 4000  # characters of output kept: the end of it
_KEEP_BYTES = 1 << 18
COMMANDS_FILE = "evidence/commands.json"
FORMAT = 1
REPORT_LIMIT = 16 << 20  # bytes of a report taken as it is (`performance`, `dast`)
_JUNIT_KINDS = ("test", "e2e")
_RAW_KINDS = ("performance", "mutation", "dast", "scan", "deps", "signals", "release")


@dataclass(frozen=True)
class Ran:
    """One run: `exit_code` None when it did not end by itself; `tests` the statuses of the report of a
    `test` or `e2e` command; `report` the bytes of the report of a `performance` or `dast` command
    (never written out); `problem` why the run cannot count (no report, too slow, no program); `nothing`
    whether it gave no result at all (no program, could not start, no report): a run to make again, not
    a result to keep (D-154)."""

    argv: List[str]
    kind: str
    exit_code: Optional[int]
    tests: Optional[Dict[str, str]]
    problem: Optional[str]
    output: str
    at: str
    report: Optional[bytes] = None
    nothing: bool = False

    @property
    def ok(self) -> bool:
        if self.problem is not None or self.exit_code != 0:
            return False
        return self.tests is None or not any(s in ("failure", "error") for s in self.tests.values())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "argv": self.argv,
            "kind": self.kind,
            "exit_code": self.exit_code,
            "tests": self.tests,
            "problem": self.problem,
            "output": self.output,
            "at": self.at,
        }


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def match(commands: Sequence[Command], argv: Sequence[str]) -> Optional[Command]:
    """The declared line `argv` is: equal to it, or, for a line ending in ` *`, starting with it."""
    for command in commands:
        try:
            declared = split_command(command.argv_text)
        except ValueError:
            continue
        if list(argv) == declared:
            return command
        if command.argv_text.endswith(" *") and len(argv) >= len(declared) and list(argv[: len(declared)]) == declared:
            return command
    return None


def _spawn(program: str, argv: Sequence[str], root: Path) -> "subprocess.Popen[bytes]":
    args = [program, *argv[1:]]
    if sys.platform == "win32":
        return subprocess.Popen(
            args,
            cwd=str(root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    return subprocess.Popen(
        args,
        cwd=str(root),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )


def _shown(raw: bytes, masking: Tuple[bool, List[str]]) -> str:
    """The end of the output, with no line that looks like a secret, personal data masked."""
    lines = raw.decode("utf-8", "replace").split("\n")
    kept = [line for line in lines if not scan_secrets(line)]
    text = mask_pii("\n".join(kept), masking[1], masking[0])
    return text[-TAIL:]


def _failed(argv: Sequence[str], kind: str, problem: str, nothing: bool = False) -> Ran:
    return Ran(list(argv), kind, None, None, problem, "", now(), nothing=nothing)


NO_REPORT = "lệnh chạy xong mà không ghi báo cáo nào ở `Report`"
_CAUSE_LIMIT = 200


def _no_report(code: Optional[int], output: str) -> str:
    """Why a run left no report: with a failed exit, its code and the last line of what it printed (D-154).
    `output` has had every line that looks like a secret taken out (`_shown`)."""
    if code is None or code == 0:
        return NO_REPORT
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if not lines:
        return "mã thoát %d, không ghi báo cáo nào ở `Report`; chạy lệnh đó bằng tay để xem lỗi" % code
    last = lines[-1]
    if len(last) > _CAUSE_LIMIT:
        last = last[: _CAUSE_LIMIT - 1] + "…"
    return "mã thoát %d, không ghi báo cáo nào ở `Report`; %s" % (code, last)


def execute(
    root: Path,
    command: Command,
    argv: Sequence[str],
    masking: Tuple[bool, List[str]],
    timeout: float = RUN_TIMEOUT,
    git: Optional[Git] = None,
) -> Ran:
    """Run `argv` (matched to `command`) at `root`. An old report that git does not track is removed first;
    one that it tracks stops the run. A `test` command must leave a JUnit report; `performance` and `dast` a report.
    The log gets numbers of the run, no word of it."""
    with journal.timed("run", command.kind) as told:
        ran = _executed(root, command, argv, masking, timeout, git)
        told.update(exit=ran.exit_code, problem=ran.problem is not None)
        if ran.tests is not None:
            told.update(tests=len(ran.tests), failed=sum(s in ("failure", "error") for s in ran.tests.values()))
    return ran


def _executed(
    root: Path, command: Command, argv: Sequence[str], masking: Tuple[bool, List[str]], timeout: float, git: Optional[Git]
) -> Ran:
    program = find_program(root, argv[0]) if argv else None
    if program is None:
        shown_name = ("`%s`" % argv[0]) if argv and not scan_secrets(argv[0]) else "của lệnh"
        return _failed(
            argv, command.kind, "không tìm thấy chương trình %s trong `PATH` của phiên này (thiếu venv?)" % shown_name, True
        )
    if command.report is not None:
        old = _matching(root, command.report)
        tracked = is_tracked(git) if git is not None else (lambda _rel: False)
        if any(tracked(p.relative_to(root).as_posix()) for p in old):
            return _failed(argv, command.kind, "`Report` khớp một file git đang theo dõi; máy không xoá nó")
        for path in old:
            try:
                path.unlink()
            except OSError as e:
                return _failed(argv, command.kind, "không xoá được báo cáo cũ: %s" % (e.strerror or "lỗi"))
        folder = _report_dir(root, command.report)
        if folder is not None:
            try:
                folder.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                return _failed(argv, command.kind, "không tạo được thư mục báo cáo: %s" % (e.strerror or "lỗi"))
    try:
        proc = _spawn(program, argv, root)
    except OSError as e:
        return _failed(argv, command.kind, "không chạy được: %s" % (e.strerror or "lỗi"), True)
    box = bytearray()
    reader = threading.Thread(target=process.keep_end, args=(proc.stdout, box, _KEEP_BYTES), daemon=True)
    reader.start()
    try:
        code: Optional[int] = proc.wait(timeout)
        problem = None
    except subprocess.TimeoutExpired:
        process.kill(proc)
        process.reap(proc)
        code, problem = None, "chạy quá %g giây" % timeout
    reader.join(5)
    output = _shown(bytes(box), masking)
    tests: Optional[Dict[str, str]] = None
    report: Optional[bytes] = None
    if problem is None and command.report is not None and command.kind in _JUNIT_KINDS:
        tests, problem = _read_reports(root, command.report)
    if problem is None and command.report is not None and command.kind in _RAW_KINDS:
        report, problem = _raw_report(root, command.report)
    nothing = problem == NO_REPORT
    if nothing:
        problem = _no_report(code, output)
    if command.report is not None:
        _drop_reports(root, command.report, git)
    return Ran(list(argv), command.kind, code, tests, problem, output, now(), report, nothing)


def _report_dir(root: Path, pattern: str) -> Optional[Path]:
    """The directory a report is written into, when `pattern` names one under `root`. A clean checkout of
    the starting commit has no untracked folder such as `.aw/`, and a command that cannot create it
    leaves no report (Node's junit reporter exits 7 on ENOENT)."""
    parts: List[str] = []
    for part in Path(pattern).parts:
        if part in ("", ".", "..") or any(ch in part for ch in "*?["):
            break
        parts.append(part)
    if len(parts) < 2:
        return None
    folder = root.joinpath(*parts[:-1])
    try:
        folder.resolve().relative_to(root.resolve())
    except ValueError:
        return None
    return folder


def _drop_reports(root: Path, pattern: str, git: Optional[Git]) -> None:
    """The report was made by this run and git does not track it: remove it, so that the tree stays as the agent left it."""
    tracked = is_tracked(git) if git is not None else (lambda _rel: False)
    for path in _matching(root, pattern):
        if not tracked(path.relative_to(root).as_posix()):
            try:
                path.unlink()
            except OSError:
                pass


def _raw_report(root: Path, pattern: str) -> Tuple[Optional[bytes], Optional[str]]:
    files = _matching(root, pattern)
    if not files:
        return None, NO_REPORT
    if len(files) > 1:
        return None, "`Report` khớp nhiều hơn một file"
    try:
        with open(files[0], "rb") as f:
            raw = f.read(REPORT_LIMIT + 1)
    except OSError as e:
        return None, "không đọc được báo cáo: %s" % (e.strerror or "lỗi")
    if len(raw) > REPORT_LIMIT:
        return None, "báo cáo lớn hơn %d byte" % REPORT_LIMIT
    return raw, None


def _read_reports(root: Path, pattern: str) -> Tuple[Optional[Dict[str, str]], Optional[str]]:
    files = _matching(root, pattern)
    if not files:
        return None, NO_REPORT
    rank = {"passed": 0, "skipped": 1, "failure": 2, "error": 3}
    merged: Dict[str, str] = {}
    for path in files:
        try:
            for name, status in junit.read(path).items():
                merged[name] = max(merged.get(name, "passed"), status, key=rank.__getitem__)
        except junit.JunitError as e:
            return None, str(e)
    return merged, None


def log(work: WorkDir, stage: str, ran: Ran) -> None:
    """Append the run to `evidence/commands.json`; the output stays out of it (INV-017: what ran, when)."""
    from aw import store

    try:
        saved = json.loads(work.read(COMMANDS_FILE) or "")
        runs = list(saved["commands"]) if isinstance(saved, dict) else []
    except (ValueError, KeyError):
        runs = []
    runs.append({"stage": stage, "argv": ran.argv, "exit_code": ran.exit_code, "at": ran.at})
    saved = {"format": FORMAT, "work": work.name, "commands": runs}
    result = store.save_json(work, COMMANDS_FILE, saved, "aw: ghi lệnh đã chạy ở %s" % stage)
    if not result.ok:
        raise Refused("; ".join(result.messages()))
