"""Spec SP6a §4.7: the `release` command of this repo. Says, as `aw-release/1`, what became of the commit it is
given: the oldest `v*` tag that holds it and has a published GitHub Release decides (a pre-release counts as
rolled back); with no Release yet, the run of `release.yml` for the newest such tag. An error of `git` or `gh`
is exit 1 and no report: not knowing is neither `pending` nor `failed`.

    release_status.py <out.json> <full sha>
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

Run = Callable[[List[str]], "subprocess.CompletedProcess[str]"]
_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_BROKEN = ("failure", "cancelled", "timed_out")


class Unknown(Exception):
    pass


def shell(argv: List[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)


def _out(run: Run, argv: List[str]) -> str:
    proc = run(argv)
    if proc.returncode != 0:
        lines = proc.stderr.strip().splitlines()
        raise Unknown("%s: %s" % (" ".join(argv[:3]), lines[-1] if lines else "mã %d" % proc.returncode))
    return proc.stdout


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _view(run: Run, tag: str) -> Optional[Dict[str, Any]]:
    """The GitHub Release of `tag`; None when there is none."""
    argv = ["gh", "release", "view", tag, "--json", "isPrerelease,isDraft,publishedAt"]
    proc = run(argv)
    if proc.returncode != 0 and "release not found" in proc.stderr:
        return None
    found = json.loads(_out(lambda _a: proc, argv))
    assert isinstance(found, dict)
    return found


def status(run: Run, sha: str) -> Dict[str, str]:
    _out(run, ["git", "fetch", "-q", "--tags", "origin"])
    tags = _out(run, ["git", "tag", "--list", "v*", "--contains", sha, "--sort=creatordate"]).split()
    if not tags:
        return {"status": "pending"}

    def of(tag: str, state: str, at: str) -> Dict[str, str]:
        commit = _out(run, ["git", "rev-list", "-n1", tag]).strip()
        return {"status": state, "commit": commit, "version": tag, "at": at}

    for tag in tags:
        found = _view(run, tag)
        if found is None or found.get("isDraft"):
            continue
        if found.get("isPrerelease"):
            return {**of(tag, "rolled-back", _now()), "note": "Release %s bị đánh dấu pre-release" % tag}
        return of(tag, "success", str(found.get("publishedAt")))
    newest = tags[-1]
    runs = json.loads(_out(run, ["gh", "run", "list", "--workflow", "release.yml", "--branch", newest, "--json", "conclusion", "-L", "1"]))
    if runs and runs[0].get("conclusion") in _BROKEN:
        return of(newest, "failed", _now())
    return {"status": "pending"}


def main(argv: Optional[List[str]] = None, run: Run = shell) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or _SHA.fullmatch(args[1]) is None:
        print("dùng: release_status.py <out.json> <sha đầy đủ>", file=sys.stderr)
        return 2
    try:
        found = status(run, args[1])
    except (Unknown, OSError, ValueError, subprocess.TimeoutExpired) as e:
        print("release: không biết được kết quả: %s" % e, file=sys.stderr)
        return 1
    out = Path(args[0])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"format": "aw-release/1", **found}, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
