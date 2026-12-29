"""The scan of `implement` (spec SP4b2 §5.5): secrets and the machine rules of the repo, found on two trees
(the starting commit and the change) and compared. A finding is where it is and what, with the digest of its
line; never the value of a secret (INV-015)."""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
import threading
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from aw import journal, process, runner, sarif
from aw.checks import Context
from aw.declaration import Declaration, find_program, split_command
from aw.git import Git
from aw.secrets import scan_secrets
from aw.text import digest

SECRET = "secret"
RULE = "rule:"
_OWN = "docs/aw/"
_CODE_LINE = re.compile(r"^(.+?):([1-9][0-9]*): (.*)$")
_MAX_FILE = 4_000_000
_HIDDEN = "(thông điệp giống secret, không ghi)"
_IAC_NAMES = ("Dockerfile*", "*.tf", "docker-compose*.y*ml", "*.bicep")


@dataclass(frozen=True)
class Hit:
    group: str  # `secret` or `rule:<name>`
    file: str
    line: int
    kind: str  # the kind of secret, or the message of the rule
    line_hash: str
    suppressed_by: Optional[str] = None  # the pattern that matches the line or the one above
    level: str = "high"  # `low` … `critical`: of a scan group; a secret and a rule of the repo are `high`

    def key(self) -> Tuple[str, str, str, str]:
        return (self.group, self.file, self.kind, self.line_hash)

    def item(self) -> str:
        return item_of(self.to_dict())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "group": self.group,
            "file": self.file,
            "line": self.line,
            "kind": self.kind,
            "line_hash": self.line_hash,
            "suppressed_by": self.suppressed_by,
            "level": self.level,
        }

    @staticmethod
    def of(found: Dict[str, Any]) -> "Hit":
        return Hit(
            str(found["group"]), str(found["file"]), int(found["line"]), str(found["kind"]), str(found["line_hash"]), found.get("suppressed_by"),
            str(found.get("level", "high")),
        )


def item_of(found: Dict[str, Any]) -> str:
    """The stable code of a finding that blocks (spec SP4b2 §5.6). Not stored: written like that the scan of
    the save path would take it for an assignment of a secret."""
    group = str(found["group"])
    if group == SECRET:
        return "secret:%s#L%s:%s" % (found["file"], found["line"], found["kind"])
    if group.startswith(RULE):
        return "rule:%s:%s#L%s" % (group[len(RULE) :], found["file"], found["line"])
    if not found["file"]:  # a result with no place: known by its rule and the digest of its message
        return "%s:%s:%s" % (group, found["kind"], str(found["line_hash"])[-8:])
    return "%s:%s#L%s:%s" % (group, found["file"], found["line"], found["kind"])


def tracked(root: Path) -> List[str]:
    """The files git tracks at `root`, `docs/aw/` left out."""
    out = Git(root).run("ls-files", "-z", "--full-name")
    return sorted(p for p in out.split("\0") if p and not p.startswith(_OWN))


def _lines_of(root: Path, rel: str) -> Optional[List[str]]:
    path = root.joinpath(*rel.split("/"))
    try:
        if not path.is_file() or path.stat().st_size > _MAX_FILE:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\0" in raw:
        return None
    try:
        return raw.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return None


def secrets_in(root: Path, files: Sequence[str]) -> List[Hit]:
    """The secrets in the text files among `files` (UTF-8, no NUL), `docs/aw/` left out."""
    found: List[Hit] = []
    for rel in files:
        if rel.startswith(_OWN):
            continue
        lines = _lines_of(root, rel)
        if lines is None:
            continue
        for hit in scan_secrets("\n".join(lines)):
            text = lines[hit.line - 1] if 0 < hit.line <= len(lines) else ""
            found.append(Hit(SECRET, rel, hit.line, hit.kind, digest(text.rstrip("\r"))))
    return found


def suppressed(lines: Sequence[str], line: int, patterns: Sequence[str]) -> Optional[str]:
    """The pattern that matches the line `line` (from 1) or the one above it."""
    for number in (line, line - 1):
        if 1 <= number <= len(lines):
            for pattern in patterns:
                try:
                    if re.search(pattern, lines[number - 1]):
                        return pattern
                except re.error:
                    continue
    return None


def with_suppression(root: Path, hits: Sequence[Hit], patterns: Sequence[str]) -> List[Hit]:
    """Each hit with the pattern that switches it off in place, read from the tree at `root`."""
    cache: Dict[str, List[str]] = {}
    out: List[Hit] = []
    for hit in hits:
        lines = cache.setdefault(hit.file, _lines_of(root, hit.file) or [])
        out.append(replace(hit, suppressed_by=suppressed(lines, hit.line, patterns)))
    return out


def _read_all(stream: Any, box: bytearray) -> None:
    """Everything the rule prints (a rule's hits are all of its lines: none may be dropped)."""
    try:
        while True:
            chunk = os.read(stream.fileno(), 65536)
            if not chunk:
                return
            box.extend(chunk)
    except (OSError, ValueError):
        return


def rule_hits(root: Path, name: str, command: str, timeout: float) -> Tuple[List[Hit], Optional[str]]:
    """Run the command of a rule at `root`: its hits (lines `<file>:<line>: <message>`), and why it could not
    run (an exit code other than 0 and 1, a program not found, too long)."""
    with journal.timed("run", "rule") as told:
        hits, why = _rule_hits(root, name, command, timeout)
        told.update(items=len(hits), problem=why is not None)
    return hits, why


def _rule_hits(root: Path, name: str, command: str, timeout: float) -> Tuple[List[Hit], Optional[str]]:
    try:
        argv = split_command(command)
    except ValueError:
        return [], "lệnh của luật không đọc được"
    program = find_program(root, argv[0]) if argv else None
    if program is None:
        return [], "không tìm thấy chương trình của luật"
    try:
        proc = runner._spawn(program, argv, root)
    except OSError as e:
        return [], "không chạy được: %s" % (e.strerror or "lỗi")
    box = bytearray()
    reader = threading.Thread(target=_read_all, args=(proc.stdout, box), daemon=True)
    reader.start()
    try:
        proc.wait(timeout)
    except subprocess.TimeoutExpired:
        process.kill(proc)  # the rule and everything it started
        process.reap(proc)
        return [], "chạy quá %g giây" % timeout
    reader.join(5)
    raw = bytes(box)
    if proc.returncode not in (0, 1):
        return [], "lệnh thoát với mã %s" % proc.returncode
    hits: List[Hit] = []
    for text in raw.decode("utf-8", "replace").splitlines():
        m = _CODE_LINE.match(text)
        if m is None:
            continue
        rel, line, message = m.group(1), int(m.group(2)), m.group(3).strip()
        lines = _lines_of(root, rel) or []
        at = lines[line - 1] if 0 < line <= len(lines) else ""
        shown = _HIDDEN if scan_secrets(message) else message
        hits.append(Hit(RULE + name, rel, line, shown, digest(at.rstrip("\r"))))
    return hits, None


def _is_iac(root: Path, rel: str) -> bool:
    base = rel.rsplit("/", 1)[-1]
    if any(fnmatch.fnmatch(base, pattern) for pattern in _IAC_NAMES):
        return True
    if base.endswith((".yml", ".yaml")):
        lines = _lines_of(root, rel) or []
        return any(l.startswith("apiVersion:") for l in lines) and any(l.startswith("kind:") for l in lines)
    return False


def kinds(root: Path, files: Sequence[str]) -> Dict[str, bool]:
    """Which of the groups that apply only to some code (`iac`, `container`) have such code among `files`."""
    return {
        "iac": any(_is_iac(root, rel) for rel in files),
        "container": any(rel.rsplit("/", 1)[-1].startswith("Dockerfile") for rel in files),
    }


def undeclared(git: Git, declaration: Declaration) -> List[str]:
    """What `declaration` leaves out that `implement` stops on (`groups`, `CAP-implement-05`, `-12`): said while the
    declaration is being made, not when the code is written (D-225)."""
    off, commands = declaration.disabled_groups(), declaration.group_commands()
    applies = kinds(git.root, git.ls("HEAD", ""))
    how = "khai lệnh ở `### Group commands`, hay tắt ở `### Disabled groups` kèm lý do"
    out = [
        "`%s`: chưa khai lệnh nên stage `implement` của mọi việc sẽ dừng lại; %s" % (name, how)
        for name in ("sast", "sca", "iac", "container")
        if applies.get(name, True) and name not in off and name not in commands
    ]
    have = declaration.dependency_commands()
    missing = [role for role in ("list", "check") if role not in have]
    if declaration.reputation() and missing:
        out.append(
            "`reputation`: chưa khai lệnh %s ở `### Dependency commands` nên stage `implement` của mọi việc sẽ dừng lại; khai nó, hay tắt "
            "`Dependency reputation` kèm lý do" % ", ".join("`%s`" % role for role in missing)
        )
    return out


def groups(ctx: Context, trees: Sequence[Tuple[Path, Sequence[str]]], runs: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """group -> `run`, `disabled`, `not-applicable`, `not-declared` (no command in the declaration), `failed` (the
    command could not count) or `pending` (`reputation`, a later task). `runs` are those on the change: group ->
    something with a `state`."""
    assert ctx.declaration is not None
    declaration = ctx.declaration.declaration
    off = declaration.disabled_groups()
    commands = declaration.group_commands()
    added = {name for name, _, _ in declaration.added_groups()}
    runs = runs or {}
    found: Dict[str, str] = {SECRET: "disabled" if SECRET in off else "run"}
    applies: Dict[str, bool] = {"iac": False, "container": False}
    for root, files in trees:
        for name, yes in kinds(root, files).items():
            applies[name] = applies[name] or yes
    for name in ("sast", "sca", "iac", "container") + tuple(sorted(added)):
        if name in off:
            found[name] = "disabled"
        elif name in applies and not applies[name]:
            found[name] = "not-applicable"
        elif name not in commands and name not in added:
            found[name] = "not-declared"
        else:
            found[name] = "failed" if name in runs and runs[name].state != "run" else "run"
    found["reputation"] = "pending" if declaration.reputation() else "disabled"
    return found


def compare(base: Optional[List[Hit]], change: List[Hit], touched: Set[str], threshold: int = 0) -> List[Dict[str, Any]]:
    """Each hit on the change: new (not on the starting commit by file, kind, digest of the line) or not, and
    whether it blocks (spec SP4b2 §5.5, SP4d1 §5.3). `threshold` is the `Blocking severity` as an index of `sarif.SEVERITIES`. `base` None: nothing to compare with, every hit is new."""
    old: Dict[Tuple[str, str, str, str], Hit] = {h.key(): h for h in base or []}
    out: List[Dict[str, Any]] = []
    for hit in change:
        before = old.get(hit.key())
        new = before is None
        if hit.group == SECRET:
            # a switch added with the change never frees a secret; one that was there, on the same line, does
            freed = before is not None and before.suppressed_by is not None and hit.suppressed_by is not None
            blocking = new or (hit.file in touched and not freed)
        elif hit.group.startswith(RULE):
            blocking = new and hit.suppressed_by is None
        else:  # a group that runs a command: its level (`SEVERITIES` index) against the limit of the declaration
            blocking = new and hit.suppressed_by is None and sarif.SEVERITIES.index(hit.level) >= threshold
        out.append({**hit.to_dict(), "new": new, "blocking": blocking, "suppressed": hit.suppressed_by is not None})
    return out
