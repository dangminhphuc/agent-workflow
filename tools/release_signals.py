"""Spec SP6a §4.7: the `signals` command of this repo, a thin one: since the latest successful run of
`release.yml`, the finished runs of CI and of the release workflow, and the open issues created since, as
`aw-signals/1`. An error of `gh` is exit 1 and no report: it is not "no signals".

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
    latest = _json(run, runs + ["release.yml", "--status", "success", "-L", "1", "--json", "createdAt"])
    if not latest:
        return []
    since = str(latest[0]["createdAt"])
    out: List[Dict[str, Any]] = []
    for workflow in WORKFLOWS:
        for found in _json(run, runs + [workflow, "-L", "50", "--json", "databaseId,createdAt,conclusion,status"]):
            if found["status"] != "completed" or str(found["createdAt"]) < since:
                continue
            ok = found["conclusion"] == "success"
            out.append(
                {"id": "run-%d" % found["databaseId"], "kind": "metric", "name": "workflow %s" % workflow,
                 "at": found["createdAt"], "text": _clean(str(found["conclusion"])), "value": 1 if ok else 0}
            )
    for issue in _json(run, ["gh", "issue", "list", "--state", "open", "--limit", "50", "--json", "number,title,createdAt"]):
        if str(issue["createdAt"]) >= since:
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
