"""Spec SP6a §4.7: the `signals` command of this repo, a thin one: since the latest GitHub Release was published,
the runs of CI and of the release workflow that finished after that, and the open issues created after that, as
`aw-signals/1`. The mark is the Release and not a run of `release.yml`: that one also ends well on a push to `main` that
releases nothing (spec SP27 §8). The run that published it counts, as it ends later (the first signal of the release:
with no signal at all, `operate` never ends), and so does a run made before it but finished after it (D-191).
An error of `gh` is exit 1 and no report: it is not "no signals".

    release_signals.py <out.json>
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aw.secrets import scan_secrets  # noqa: E402

Run = Callable[[List[str]], "subprocess.CompletedProcess[str]"]
WORKFLOWS = ("ci.yml", "release.yml")
MAX_TEXT = 300


class Unknown(Exception):
    pass


def shell(argv: List[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)


def _json(run: Run, argv: List[str]) -> List[Dict[str, Any]]:
    proc = run(argv)
    if proc.returncode != 0:
        lines = proc.stderr.strip().splitlines()
        raise Unknown("%s: %s" % (" ".join(argv[:3]), lines[-1] if lines else "mã %d" % proc.returncode))
    found = json.loads(proc.stdout)
    assert isinstance(found, list)
    return found


def _clean(text: str) -> str:
    """One printable line the engine accepts; a title that looks like a secret is left out, not the whole report."""
    line = "".join(c if c.isprintable() else " " for c in text).strip()[:MAX_TEXT].strip()
    if scan_secrets(line):
        return "(tiêu đề giống secret, đã ẩn)"
    return line or "(không có tiêu đề)"


def signals(run: Run) -> List[Dict[str, Any]]:
    runs = ["gh", "run", "list", "--workflow"]
    releases = _json(run, ["gh", "release", "list", "-L", "20", "--json", "publishedAt,isDraft"])
    published = [str(r["publishedAt"]) for r in releases if not r["isDraft"] and r["publishedAt"]]
    if not published:
        return []
    cut = max(published)
    out: List[Dict[str, Any]] = []
    for workflow in WORKFLOWS:
        for found in _json(run, runs + [workflow, "-L", "50", "--json", "databaseId,createdAt,updatedAt,conclusion,status"]):
            ended = str(found.get("updatedAt") or found["createdAt"])
            if found["status"] != "completed" or ended < cut:
                continue
            ok = found["conclusion"] == "success"
            out.append(
                {"id": "run-%d" % found["databaseId"], "kind": "metric", "name": "workflow %s" % workflow,
                 "at": ended, "text": _clean(str(found["conclusion"])), "value": 1 if ok else 0}
            )
    for issue in _json(run, ["gh", "issue", "list", "--state", "open", "--limit", "50", "--json", "number,title,createdAt"]):
        if str(issue["createdAt"]) >= cut:
            out.append(
                {"id": "issue-%d" % issue["number"], "kind": "alert", "name": "issue",
                 "at": issue["createdAt"], "text": _clean(str(issue["title"]))}
            )
    return out


def main(argv: Optional[List[str]] = None, run: Run = shell) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("dùng: release_signals.py <out.json>", file=sys.stderr)
        return 2
    try:
        found = signals(run)
    except (Unknown, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as e:
        print("signals: không lấy được: %s" % e, file=sys.stderr)
        return 1
    out = Path(args[0])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"format": "aw-signals/1", "signals": found}, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
