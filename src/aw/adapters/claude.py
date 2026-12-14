"""Spec SP5a §5.1: Claude Code's `PreToolUse` hook in and out of `aw.guard`.

Only here do the tool names of Claude Code appear. `handle` never raises: anything it cannot read
or decide becomes a denial, because a hook that crashes lets the tool run.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Mapping

from aw import guard
from aw.pointers import shown

_READ = ("Read", "Grep", "Glob", "LS")
_WRITE = ("Edit", "Write", "MultiEdit", "NotebookEdit")
_INERT = ("TodoWrite", "AskUserQuestion", "ToolSearch", "SubagentHandback", "ExitPlanMode", "EnterPlanMode")

TOOL_KINDS: Dict[str, str] = {
    **{t: "read" for t in _READ},
    **{t: "write" for t in _WRITE},
    **{t: "inert" for t in _INERT},
    "Bash": "shell",
    "WebFetch": "fetch",
    "WebSearch": "search",
    "Agent": "subagent",
    "Task": "subagent",
}
# the field of `tool_input` that the core is told, and the name it goes by there
_FIELDS: Dict[str, Dict[str, str]] = {
    "write": {"Edit": "file_path", "Write": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"},
    "shell": {"Bash": "command"},
    "fetch": {"WebFetch": "url"},
}
_NAMES = {"write": "path", "shell": "command", "fetch": "url"}


def kind_of(tool: str) -> str:
    return TOOL_KINDS.get(tool, "other")


def _answer(decision: str, **more: Any) -> str:
    out: Dict[str, Any] = {"hookEventName": "PreToolUse", "permissionDecision": decision, **more}
    return json.dumps({"hookSpecificOutput": out}, ensure_ascii=False)


def _broken(why: str) -> str:
    reason = "`aw guard` không chạy được (%s). Dừng lại và báo người; người chạy `aw next` ở terminal để xem lỗi." % shown(why)
    return _answer("deny", permissionDecisionReason=reason)


def _decide(event: Any) -> str:
    if not isinstance(event, dict):
        raise ValueError("JSON của hook không phải một đối tượng")
    tool = event.get("tool_name")
    tool_input = event.get("tool_input")
    if not isinstance(tool, str) or not tool:
        raise ValueError("thiếu tool_name")
    if not isinstance(tool_input, dict):
        raise ValueError("thiếu tool_input")
    raw_cwd = event.get("cwd", os.getcwd())
    if not isinstance(raw_cwd, str) or not Path(raw_cwd).is_dir():
        raise ValueError("cwd không phải một thư mục")
    kind = kind_of(tool)
    payload: Dict[str, str] = {}
    if kind in _NAMES:
        field = _FIELDS[kind].get(tool)
        value = tool_input.get(field) if field else None
        if not isinstance(value, str):
            raise ValueError("tool_input của %s thiếu `%s`" % (tool, field))
        payload[_NAMES[kind]] = value
    decision = guard.decide(kind, tool, payload, Path(raw_cwd))
    if isinstance(decision, guard.Deny):
        return _answer("deny", permissionDecisionReason=decision.reason)
    if isinstance(decision, guard.Rewrite):
        changed: Mapping[str, Any] = {**tool_input, "command": decision.command}
        return _answer("allow", updatedInput=dict(changed))
    return _answer("allow")


def handle(stdin_text: str) -> str:
    """The JSON the hook prints for the JSON it was given. Always a string; never raises."""
    try:
        return _decide(json.loads(stdin_text))
    except Exception as e:  # noqa: BLE001 — the whole point: nothing gets out as a traceback
        return _broken("%s: %s" % (type(e).__name__, e))
