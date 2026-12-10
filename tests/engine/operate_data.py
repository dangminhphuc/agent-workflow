"""A repo whose `signals` command is a script printing what a file says (SP4d3): the stand-in for a monitoring system."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw import operate, records
from aw.checks import Context
from aw.git import Git

from .checks_data import loaded_declaration
from .implement_data import CMD_PY, COMMANDS, commit_tests, implement_context

REPORT = ".aw/signals.json"
SCRIPT = '''import pathlib, sys
src = pathlib.Path("signals.out")
out = pathlib.Path(".aw/signals.json")
out.parent.mkdir(exist_ok=True)
out.write_bytes(src.read_bytes() if src.exists() else b"")
'''
OK_SIGNAL = {"id": "s1", "kind": "metric", "name": "login_failures", "at": "2026-12-10T08:30:00Z", "text": "tăng gấp ba", "value": 3.0}
RELEASED = "2026-12-10T08:00:00Z"
RESULT_BASE = (
    "# Delivery result\n\n- Merged version: sha256:ab\n- Merge commit: " + "a" * 40 + "\n- Merged by: Người Thử <thu@example.invalid>\n"
    "- Detected: fast-forward\n- Commit author: Người Thử <thu@example.invalid>\n- Released version: 1.2.0\n"
)


def report(*found: Dict[str, Any]) -> str:
    return json.dumps({"format": "aw-signals/1", "signals": list(found)})


def result_text(released_at: str = RELEASED, rolled_back: str = "none") -> str:
    return RESULT_BASE + "- Released at: %s\n- Rolled back: %s\n" % (released_at, rolled_back)


def operate_declaration(command: bool = True) -> Any:
    row = "\n| operate | signals | `%s sig.py` | `%s` |" % (CMD_PY, REPORT) if command else ""
    return loaded_declaration(Commands=COMMANDS + row)


def operate_context(repo: Git, out: Optional[str] = None, command: bool = True, **changes: Optional[str]) -> Context:
    """A context over `repo` whose `signals` command prints `out` (a file the script copies)."""
    files = {"sig.py": SCRIPT}
    if out is not None:
        files["signals.out"] = out
    commit_tests(repo, {}, files, message="lệnh signals")
    return implement_context(repo, None, loaded=operate_declaration(command), **changes)


def put_result(repo: Git, name: str, text: str) -> None:
    said = records.write(repo, name, {"delivery-result.md": text}, "aw: kết quả")
    assert said is None, said


def clock(monkeypatch: pytest.MonkeyPatch, when: str) -> None:
    fixed = datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    monkeypatch.setattr(operate, "now", lambda: fixed)


def stored_signals(ctx: Context) -> List[Dict[str, Any]]:
    return operate.rounds(ctx)


