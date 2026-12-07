"""One scan group on one tree (spec SP4d1 §5.2): the command the repo declares for it, the SARIF it writes,
the hits the engine compares. The engine knows no scanner: only the command and the SARIF report."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote
from typing import List, Sequence

from aw import sarif, scan
from aw.checks import Context
from aw.declaration import Command
from aw.git import Git
from aw.text import digest

RUN = "run"
FAILED = "failed"


@dataclass(frozen=True)
class GroupRun:
    """What one group did at one tree: `state` is `run` or `failed` (and `why`), the hits it found, the tool and
    version it names in its report, and the digest of the command as declared."""

    state: str
    why: str
    hits: List[scan.Hit] = field(default_factory=list)
    tool: str = ""
    command_digest: str = ""


_DRIVE = re.compile(r"/[A-Za-z]:/")


def relative_file(uri: str, root: Path) -> str:
    """The file of a SARIF uri as a path in the tree at `root` (`/`, no `./`, no `file://`, percent-escapes undone,
    an absolute path under `root` made relative). `""` for a place that is not in the tree (an absolute path
    outside it, a `..`): such a result is known by its message."""
    name = uri[len("file://") :] if uri.startswith("file://") else uri
    name = unquote(name).replace("\\", "/")
    if _DRIVE.match(name):  # `file:///C:/x`: the slash before the drive letter is not part of the path
        name = name[1:]
    for base in {root.as_posix(), root.resolve().as_posix()}:
        if name.startswith(base.rstrip("/") + "/"):
            name = name[len(base.rstrip("/")) + 1 :]
            break
    while name.startswith("./"):
        name = name[2:]
    if name.startswith("/") or ".." in name.split("/"):
        return ""
    return name


def _hit(root: Path, group: str, result: sarif.Result) -> scan.Hit:
    """A result as a hit: where it is, the digest of that line. With no place, or a line that cannot be read, the
    digest of its message instead (so two results of the same rule on the same file are two hits)."""
    file = relative_file(result.file, root) if result.file is not None else ""
    lines = scan._lines_of(root, file) if file else None
    line = result.line or 0
    if not file or lines is None or not 0 < line <= len(lines):
        return scan.Hit(group, file, line if file else 0, result.rule, digest(result.message), None, result.level)
    return scan.Hit(group, file, line, result.rule, digest(lines[line - 1].rstrip("\r")), None, result.level)


def run_group(ctx: Context, git: Git, group: str, command: Command, patterns: Sequence[str]) -> GroupRun:
    """Run `command` at the tree of `git`; a scanner exits 0 or 1. `failed` when it cannot count: it did not run,
    wrote no report or one that is not SARIF, or changed the tree."""
    from aw.machine_runs import run_command  # not at the top: `machine_runs` imports `evidence`, which imports this

    made = digest(command.argv_text)
    ran, why = run_command(ctx, git, command, ok_codes=(0, 1))
    if why is not None:
        return GroupRun(FAILED, why, command_digest=made)
    if ran.report is None:
        return GroupRun(FAILED, "lệnh không ghi báo cáo", command_digest=made)
    try:
        results, tool = sarif.read(ran.report)
    except sarif.SarifError as e:
        return GroupRun(FAILED, str(e), command_digest=made)
    hits = scan.with_suppression(git.root, [_hit(git.root, group, r) for r in results], list(patterns))
    return GroupRun(RUN, "", hits, tool, made)
