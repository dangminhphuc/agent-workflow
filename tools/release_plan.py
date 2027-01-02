"""Spec SP27 §3, §4: whether the commit just pushed to `main` is to be released, and as which version.

    python tools/release_plan.py <owner/repo> <full sha>

Prints `version=` (empty: no release) and `resume=` for `$GITHUB_OUTPUT`. A release is owed when a pull request was
merged into `main` since the last `v*` tag, whether by this push or by an earlier one whose run did not get to the
release. An error of `git` or `gh` is exit 1 and prints neither: not knowing is not "no release".
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, List, NamedTuple, Optional, Sequence

Run = Callable[[List[str]], "subprocess.CompletedProcess[str]"]
Sleep = Callable[[float], None]
MAIN = "main"
VIETNAM = timezone(timedelta(hours=7))  # the month of a version is that of the people who make it
ASKED, WAIT = 3, 10  # GitHub may not know yet, seconds after a merge, which pull request a commit came from
_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_DATED = re.compile(r"v([0-9]{4}\.[0-9]{2})\.([1-9][0-9]*)")


class Unknown(Exception):
    pass


class Plan(NamedTuple):
    """`version` empty: nothing to release. `resume`: its tag is on `main` already, only the Release may be missing."""

    version: str
    resume: bool = False


def shell(argv: List[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)


def _out(run: Run, argv: List[str]) -> str:
    proc = run(argv)
    if proc.returncode != 0:
        lines = proc.stderr.strip().splitlines()
        raise Unknown("%s: %s" % (" ".join(argv[:3]), lines[-1] if lines else "mã %d" % proc.returncode))
    return proc.stdout


def next_version(tags: Sequence[str], now: datetime) -> str:
    month = now.astimezone(VIETNAM).strftime("%Y.%m")
    dated = [m for m in map(_DATED.fullmatch, tags) if m is not None]
    return "%s.%d" % (month, max([int(m.group(2)) for m in dated if m.group(1) == month], default=0) + 1)


def resume(run: Run, sha: str) -> Optional[str]:
    """The tag of the bump this commit got in an earlier run: a dated tag on a commit whose parent is `sha`."""
    for tag in _out(run, ["git", "tag", "--list", "v*", "--contains", sha]).split():
        if _DATED.fullmatch(tag) and _out(run, ["git", "rev-list", "-n1", "--parents", tag]).split()[1:] == [sha]:
            return tag
    return None


def _since_last_tag(run: Run, sha: str) -> List[str]:
    """The pushes to `main` since the nearest `v*` tag, newest first: the first parents only."""
    tags = _out(run, ["git", "tag", "--list", "v*", "--merged", sha]).split()
    return _out(run, ["git", "rev-list", "--first-parent", sha, *["^" + t for t in tags], "--"]).split()


def _merges(run: Run, repo: str, sha: str) -> bool:
    """Whether `sha` is what merging a pull request into `main` made."""
    found = json.loads(_out(run, ["gh", "api", "repos/%s/commits/%s/pulls" % (repo, sha)]))
    return any(p["merged_at"] and p["base"]["ref"] == MAIN and p["merge_commit_sha"] == sha for p in found)


def owed(run: Run, repo: str, sha: str, sleep: Sleep) -> bool:
    pushes = _since_last_tag(run, sha)
    if any(_merges(run, repo, one) for one in pushes):
        return True
    for _ in range(ASKED - 1 if pushes else 0):
        sleep(WAIT)
        if _merges(run, repo, sha):
            return True
    return False


def plan(run: Run, repo: str, sha: str, now: datetime, sleep: Sleep) -> Plan:
    tag = resume(run, sha)
    if tag is not None:
        return Plan(tag[1:], True)
    if not owed(run, repo, sha, sleep):
        return Plan("")
    return Plan(next_version(_out(run, ["git", "tag", "--list", "v*"]).split(), now))


def main(argv: Optional[List[str]] = None, run: Run = shell, sleep: Sleep = time.sleep) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or _SHA.fullmatch(args[1]) is None:
        print("dùng: release_plan.py <chủ/repo> <sha đầy đủ>", file=sys.stderr)
        return 2
    try:
        found = plan(run, args[0], args[1], datetime.now(timezone.utc), sleep)
    except (Unknown, OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        print("release: không biết được có phải phát hành không: %s" % e, file=sys.stderr)
        return 1
    print("version=%s\nresume=%s" % (found.version, str(found.resume).lower()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
