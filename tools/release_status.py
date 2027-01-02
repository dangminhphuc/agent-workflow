"""Spec SP6a §4.7: the `release` command of this repo. Says, as `aw-release/1`, what became of the commit it is
given: the oldest `v*` tag that holds it and has a published GitHub Release decides (a pre-release counts as
rolled back); with no Release yet, the run of `release.yml` for the newest such tag. A push to `main` gets its tag
only after CI (spec SP27 §8), so with no tag the run of that push decides, and a tag the bot put on has no run of its
own: the run is that of the commit under it. An error of `git` or `gh` is exit 1 and no report: not knowing is neither
`pending` nor `failed`.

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
_DATED = re.compile(r"v[0-9]{4}\.[0-9]{2}\.[1-9][0-9]*")
_NO_TAG = "chưa có thẻ"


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


def _broke(run: Run, *which: str) -> Optional[bool]:
    """Whether the latest run of `release.yml` that `which` picks broke; None when there is no such run."""
    runs = json.loads(_out(run, ["gh", "run", "list", "--workflow", "release.yml", *which, "--json", "conclusion", "-L", "1"]))
    return runs[0].get("conclusion") in _BROKEN if runs else None


def status(run: Run, sha: str) -> Dict[str, str]:
    _out(run, ["git", "fetch", "-q", "--tags", "origin"])
    tags = _out(run, ["git", "tag", "--list", "v*", "--contains", sha, "--sort=creatordate"]).split()
    if not tags:
        if _broke(run, "--commit", sha):
            return {"status": "failed", "commit": sha, "version": _NO_TAG, "at": _now()}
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
    broke = _broke(run, "--branch", newest)
    if broke is None and _DATED.fullmatch(newest):
        broke = _broke(run, "--commit", _out(run, ["git", "rev-parse", newest + "^"]).strip())
    if broke:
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
