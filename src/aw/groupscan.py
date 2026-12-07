"""One scan group on one tree (spec SP4d1 §5.2): the command the repo declares for it, the SARIF it writes,
the hits the engine compares. The engine knows no scanner: only the command and the SARIF report."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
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


def _hit(root: Path, group: str, result: sarif.Result) -> scan.Hit:
    """A result as a hit: where it is, the digest of that line; with no place, the digest of its message."""
    if result.file is None:
        return scan.Hit(group, "", 0, result.rule, digest(result.message), None, result.level)
    lines = scan._lines_of(root, result.file) or []
    line = result.line or 0
    at = lines[line - 1] if 0 < line <= len(lines) else ""
    return scan.Hit(group, result.file, line, result.rule, digest(at.rstrip("\r")), None, result.level)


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
