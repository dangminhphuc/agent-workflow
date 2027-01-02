"""Spec SP27 §4, §5: commit what `tools/bump.py` changed on top of the commit CI tested, and put that commit and its
tag on `main`, both or neither.

    python tools/release_publish.py <version> <full sha>

Prints `state=` for `$GITHUB_OUTPUT`: `pushed`; `resumed` when an earlier run of this commit has pushed them already;
`overtaken` when `main` has a newer commit, whose own run then releases both. Any other refusal is exit 1. It never
forces: a tag somebody made meanwhile stays where it is.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bump import FILES, SHAPE  # noqa: E402

Run = Callable[[List[str]], "subprocess.CompletedProcess[str]"]
MAIN = "refs/heads/main"
NAME = "github-actions[bot]"
EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def shell(argv: List[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)


def _git(run: Run, *argv: str) -> str:
    proc = run(["git", *argv])
    if proc.returncode != 0:
        raise RuntimeError("git %s: %s" % (argv[0], proc.stderr.strip() or "mã %d" % proc.returncode))
    return proc.stdout


def _remote(run: Run, ref: str) -> Optional[str]:
    """The commit `ref` has on `origin`, fetched; None when there is no such ref."""
    if not _git(run, "ls-remote", "origin", ref).strip():
        return None
    _git(run, "fetch", "-q", "--no-tags", "origin", ref)
    return _git(run, "rev-parse", "FETCH_HEAD^{commit}").strip()


def publish(run: Run, version: str, sha: str) -> str:
    tag = "refs/tags/v" + version
    there = _remote(run, tag)
    if there is not None and _git(run, "rev-list", "-n1", "--parents", there).split()[1:] == [sha]:
        return "resumed"
    changed = _git(run, "diff", "--name-only", "HEAD").split()
    if _git(run, "rev-parse", "HEAD").strip() != sha or sorted(changed) != sorted(FILES):
        raise RuntimeError("cây đang mở không phải %s cộng đúng thay đổi của tools/bump.py: %s" % (sha[:12], changed))
    _git(run, "add", "--", *FILES)
    _git(run, "-c", "user.name=" + NAME, "-c", "user.email=" + EMAIL, "commit", "-q", "-m", "aw: nâng %s" % version)
    try:
        _git(run, "push", "--atomic", "origin", "HEAD:" + MAIN, "HEAD:" + tag)
    except RuntimeError:
        if _remote(run, tag) == _git(run, "rev-parse", "HEAD").strip():
            return "pushed"  # it was taken, and only the answer was lost
        main_now = _remote(run, MAIN)
        if main_now is None or main_now == sha or run(["git", "merge-base", "--is-ancestor", sha, main_now]).returncode != 0:
            raise
        return "overtaken"
    return "pushed"


def main(argv: Optional[List[str]] = None, run: Run = shell) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or SHAPE.fullmatch(args[0]) is None or _SHA.fullmatch(args[1]) is None:
        print("dùng: release_publish.py <YYYY.MM.N> <sha đầy đủ>", file=sys.stderr)
        return 2
    try:
        state = publish(run, args[0], args[1])
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        print("release: không đẩy được %s: %s" % (args[0], e), file=sys.stderr)
        return 1
    if state == "overtaken":
        print("release: main đã có commit mới hơn %s; lần chạy của commit đó phát hành gom cả" % args[1][:12], file=sys.stderr)
    print("state=%s" % state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
