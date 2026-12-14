"""Spec SP5a §5.1, §5.1.2: the Claude Code hook JSON in and out of `aw guard`."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
from typing import Any, Dict

import pytest

from aw import cli, guard
from aw.adapters import claude
from aw.git import Git


def call(tool: str, tool_input: Any, cwd: Path, **extra: Any) -> Dict[str, Any]:
    event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input, "cwd": str(cwd), **extra}
    out = json.loads(claude.handle(json.dumps(event)))
    assert set(out) == {"hookSpecificOutput"}
    assert out["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
    return out["hookSpecificOutput"]  # type: ignore[no-any-return]


def test_allow_makes_no_decision(repo: Git) -> None:
    """I4: an explicit `allow` would skip Claude Code's own permission system (its `ask` rules), so a
    plain `Allow` says nothing; only `Rewrite` answers with `permissionDecision: "allow"`."""
    event = {"tool_name": "Read", "tool_input": {"file_path": "x"}, "cwd": str(repo.root)}
    assert json.loads(claude.handle(json.dumps(event))) == {}


def test_deny_in_a_work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(guard, "decide", lambda kind, tool, payload, cwd: guard.Deny("Dùng `aw run -- <lệnh>`."))
    out = call("Bash", {"command": "pytest"}, tmp_path)
    assert out["permissionDecision"] == "deny"
    assert out["permissionDecisionReason"] == "Dùng `aw run -- <lệnh>`."


def test_rewrite_keeps_the_rest_of_the_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(guard, "decide", lambda kind, tool, payload, cwd: guard.Rewrite("git diff --no-textconv --no-ext-diff"))
    out = call("Bash", {"command": "git diff", "description": "xem"}, tmp_path)
    assert out["permissionDecision"] == "allow"
    assert out["updatedInput"] == {"command": "git diff --no-textconv --no-ext-diff", "description": "xem"}


def test_payload_is_drawn_per_tool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: Dict[str, Any] = {}

    def fake(kind: str, tool: str, payload: Any, cwd: Path) -> guard.Decision:
        seen.update(kind=kind, tool=tool, payload=dict(payload))
        return guard.Rewrite("y")  # Rewrite, not Allow: the helper reads `hookSpecificOutput`, gone for a plain Allow (I4)

    monkeypatch.setattr(guard, "decide", fake)
    for tool, field, key, kind in (
        ("Edit", "file_path", "path", "write"),
        ("Write", "file_path", "path", "write"),
        ("MultiEdit", "file_path", "path", "write"),
        ("NotebookEdit", "notebook_path", "path", "write"),
        ("Bash", "command", "command", "shell"),
        ("WebFetch", "url", "url", "fetch"),
    ):
        call(tool, {field: "V"}, tmp_path)
        assert seen == {"kind": kind, "tool": tool, "payload": {key: "V"}}, tool


def test_tool_kinds() -> None:
    assert claude.kind_of("Read") == "read" and claude.kind_of("Grep") == "read"
    assert claude.kind_of("TodoWrite") == "inert"
    assert claude.kind_of("WebSearch") == "search"
    assert claude.kind_of("Agent") == "subagent" and claude.kind_of("Task") == "subagent"
    assert claude.kind_of("mcp__x__y") == "other" and claude.kind_of("BrandNewTool") == "other"


def test_the_core_names_no_claude_tool() -> None:
    text = Path(guard.__file__).read_text(encoding="utf-8")
    for name in ("Bash", "Edit", "MultiEdit", "WebFetch", "NotebookEdit", "TodoWrite"):
        assert name not in text, name


# --- when aw guard itself breaks (Review Focus 3) -------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "{not json",
        "",
        "[]",
        "null",
        json.dumps({"tool_name": "Bash"}),  # no tool_input
        json.dumps({"tool_name": "Bash", "tool_input": "rm x", "cwd": "/"}),
        json.dumps({"tool_name": "Bash", "tool_input": {}, "cwd": "/"}),  # no command
        json.dumps({"tool_name": "Edit", "tool_input": {"file_path": 3}, "cwd": "/"}),
        json.dumps({"tool_input": {"command": "x"}, "cwd": "/"}),  # no tool_name
        json.dumps({"tool_name": "Bash", "tool_input": {"command": "x"}, "cwd": "/no/such/dir/at/all"}),
        json.dumps({"tool_name": "Bash", "tool_input": {"command": "x"}, "cwd": 7}),
    ],
)
def test_broken_input_is_a_denial(text: str) -> None:
    out = json.loads(claude.handle(text))["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    assert "`aw guard` không chạy được" in out["permissionDecisionReason"]
    assert "aw next" in out["permissionDecisionReason"]


def test_a_crash_in_decide_is_a_denial(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args: Any) -> guard.Decision:
        raise RuntimeError("hỏng")

    monkeypatch.setattr(guard, "decide", boom)
    out = call("Bash", {"command": "x"}, tmp_path)
    assert out["permissionDecision"] == "deny"
    assert "`aw guard` không chạy được" in out["permissionDecisionReason"]


def test_the_crash_reason_hides_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "gh" + "p_" + "aB3dE6gH9jK2mN5pQ8sT1vW4yZ7bC0eF3hJ6"

    def boom(*args: Any) -> guard.Decision:
        raise RuntimeError(secret)

    monkeypatch.setattr(guard, "decide", boom)
    assert secret not in claude.handle(json.dumps({"tool_name": "Bash", "tool_input": {"command": "x"}, "cwd": str(tmp_path)}))


# --- the command ------------------------------------------------------------------------------------


def test_cli_guard(repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    event = {"tool_name": "Read", "tool_input": {"file_path": "x"}, "cwd": str(repo.root)}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
    assert cli.main(["guard", "--format", "claude"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {}  # I4: no decision for a plain `Allow`


def test_cli_guard_with_garbage_still_exits_zero(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("\x00\x01 not json"))
    assert cli.main(["guard", "--format", "claude"]) == 0
    assert json.loads(capsys.readouterr().out)["hookSpecificOutput"]["permissionDecision"] == "deny"


# --- review findings (SP5a, fresh reviewer) ---------------------------------------------------------


def test_the_project_dir_of_the_hook_is_the_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C1
    seen: Dict[str, Any] = {}

    def fake(kind: str, tool: str, payload: Any, cwd: Path, root: Any = None) -> guard.Decision:
        seen["root"] = root
        return guard.Rewrite("y")  # not Allow: the helper reads `hookSpecificOutput`, gone for a plain Allow (I4)

    monkeypatch.setattr(guard, "decide", fake)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    call("Read", {"file_path": "x"}, tmp_path)
    assert seen["root"] == tmp_path
    monkeypatch.delenv("CLAUDE_PROJECT_DIR")
    call("Read", {"file_path": "x"}, tmp_path)
    assert seen["root"] is None


def test_a_hook_that_exits_one_still_blocks(tmp_path: Path) -> None:  # C2: only exit 2 blocks in Claude Code
    import shutil
    import subprocess

    bash, python = shutil.which("bash"), shutil.which("python3")
    if bash is None or python is None:
        pytest.skip("needs bash and python3")
    wrapper = tmp_path / "aw" / "aw.py"
    wrapper.parent.mkdir()
    wrapper.write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
    assert claude.HOOK_COMMAND.endswith("|| exit 2")
    done = subprocess.run([bash, "-c", claude.HOOK_COMMAND], env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)}, capture_output=True)
    assert done.returncode == 2
