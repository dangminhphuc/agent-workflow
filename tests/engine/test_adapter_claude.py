"""Spec SP5a §5.1, §5.1.2: the Claude Code hook JSON in and out of `aw guard`."""

from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

import pytest

from aw import cli, commands, guard, judge, loop, pending
from aw import person as person_core
from aw.adapters import claude
from aw.console import Console
from aw.git import Git

from .checks_data import REQUIREMENTS
from .conftest import FakeConsole
from .flow_data import Flow


REAL_EXECUTE = judge.execute  # the `Flow` fixtures put a fake in its place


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


def test_the_tool_that_returns_a_schema_answer_is_let_through(
    judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`claude --json-schema`, as the judge and review commands run it, answers through this tool: it reads, writes
    and runs nothing. Held back, no judge run of the engine ever finishes in a work."""
    root = Flow(judged_repo, monkeypatch, capsys).work.git.root
    event = {"hook_event_name": "PreToolUse", "tool_name": "StructuredOutput", "tool_input": {}, "cwd": str(root)}
    assert json.loads(claude.handle(json.dumps(event))) == {}
    assert call("BrandNewTool", {}, root)["permissionDecision"] == "deny"  # the guard does stand in this work


@pytest.mark.parametrize("skill", ["aw-next", "aw-approvals"])
def test_the_agent_may_load_a_command_that_only_goes_on(asked: Flow, skill: str) -> None:
    """D-223: Claude Code runs a slash command the agent picks through `Skill`; these two only load a text."""
    event = {"hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": skill}, "cwd": str(asked.tree)}
    assert json.loads(claude.handle(json.dumps(event))) == {}


def test_a_judging_session_hands_in_its_result_under_the_hook(flow: Flow) -> None:
    """D-223, the whole way: the step asks a session, the hook lets it write where the package says, `aw save` takes it."""
    flow.judge.broken = True
    flow.to_plan_saved()
    assert flow.next()["step"] == "session"
    rel = ".aw/judge/%s/plan-stage.result.json" % flow.work.name
    assert rel in (flow.tree / ".aw" / "judge" / flow.work.name / "plan-stage.md").read_text(encoding="utf-8")
    event = {"tool_name": "Write", "tool_input": {"file_path": str(flow.tree / rel), "content": "{}"}, "cwd": str(flow.tree)}
    assert json.loads(claude.handle(json.dumps(event))) == {}
    result = {
        "format": 1,
        "capabilities": [
            {"id": code, "verdict": "pass", "pointers": ["src:1.1"], "note": "Khớp."} for code in ("CAP-plan-02", "CAP-plan-09")
        ],
        "findings": [],
    }
    (flow.tree / rel).write_text(json.dumps(result), encoding="utf-8")
    flow.ok("save", rel)
    assert flow.next()["step"] == "human"


@pytest.mark.parametrize("skill", ["aw", "aw-approve", "aw-reject", "aw-rule", "aw-start", "x:aw-next", "AW-NEXT", "deploy", "", None, ["aw-next"]])
def test_every_other_skill_stays_closed(asked: Flow, skill: Any) -> None:
    assert call("Skill", {"skill": skill}, asked.tree)["permissionDecision"] == "deny"


def test_words_after_aw_next_are_said_not_to_be_kept(asked: Flow) -> None:
    assert spoken(asked.tree, "aw-next", "Them ma vung 83") == {
        "systemMessage": "aw · chưa ghi: /aw-next chỉ chạy tiếp. Giao việc thì gõ /aw <lời>."
    }
    assert spoken(asked.tree, "aw-next") == {}


def test_the_commands_tell_the_agent_to_call_one_simple_command_at_a_time() -> None:
    written = claude.files()
    for name in ("aw", "aw-next", "aw-approve", "aw-reject"):
        assert "Mỗi lần gọi `Bash` một lệnh đơn" in written[".claude/commands/%s.md" % name], name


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


# --- the two hooks through which the person speaks (spec SP10 §5.2) ---------------------------------


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    made = Flow(judged_repo, monkeypatch, capsys)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(made.tree))
    return made


@pytest.fixture
def asked(flow: Flow) -> Flow:
    flow.to_plan_approved()
    flow.to_require_saved()
    assert flow.next()["step"] == "human"
    return flow


def spoken(cwd: Path, name: str, words: str = "", session: str = "s1") -> Dict[str, Any]:
    event = {
        "hook_event_name": "UserPromptExpansion",
        "command_name": name,
        "command_args": words,
        "prompt": ("/%s %s" % (name, words)).strip(),
        "session_id": session,
        "cwd": str(cwd),
    }
    out: Dict[str, Any] = json.loads(claude.person(json.dumps(event)))
    assert "\n" not in out.get("systemMessage", "")  # Claude Code puts its own prefix on every line of it
    return out


def stopped(cwd: Path, last: str = "", again: bool = False, session: str = "s1") -> Dict[str, Any]:
    event = {"hook_event_name": "Stop", "last_assistant_message": last, "stop_hook_active": again, "session_id": session, "cwd": str(cwd)}
    out: Dict[str, Any] = json.loads(claude.person(json.dumps(event)))
    assert "\n" not in out.get("systemMessage", "")
    return out


def submitted(cwd: Path, prompt: str) -> Dict[str, Any]:
    event = {"hook_event_name": "UserPromptSubmit", "prompt": prompt, "session_id": "s1", "cwd": str(cwd)}
    out: Dict[str, Any] = json.loads(claude.person(json.dumps(event)))
    return out


def test_commands_pasted_together_are_blocked_and_told_apart(asked: Flow) -> None:
    code = waiting_package(asked).code
    pasted = "/aw-approve %s\n\n  /aw-next\n" % code
    want = (
        "aw · CHƯA ghi gì: bạn gửi 2 lệnh trong một lời nhắn, mỗi lời nhắn chỉ nhận một lệnh. Gõ lần lượt:\n"
        "  /aw-approve %s\n  /aw-next" % code
    )
    assert submitted(asked.tree, pasted) == {"decision": "block", "reason": want}
    # whichever of the two hooks sees it first
    event = {"hook_event_name": "UserPromptExpansion", "command_name": "aw-approve", "command_args": code + "\n/aw-next", "prompt": pasted}
    said = json.loads(claude.person(json.dumps({**event, "session_id": "s1", "cwd": str(asked.tree)})))
    assert said == {"decision": "block", "reason": want}
    assert waiting_package(asked).code == code


@pytest.mark.parametrize(
    "prompt",
    [
        "/aw-next",
        "/aw Hiện tên tỉnh\nkhi gõ số cố định",  # the words of one command may take several lines
        "/aw-approve 7C91 nghĩa là gì\nvà /aw-next để làm gì?",
        "hai lệnh này:\n/aw-approve 7C91\n/aw-next\nkhác nhau chỗ nào?",  # a question that quotes the commands
        "/awful\n/awful",
        "",
    ],
)
def test_one_command_or_plain_words_go_through(asked: Flow, prompt: str) -> None:
    assert submitted(asked.tree, prompt) == {}


def test_a_command_below_other_words_is_said_not_to_be_read(asked: Flow) -> None:
    assert submitted(asked.tree, "xem rồi, ổn\n/aw-approve") == {
        "systemMessage": "aw · chưa ghi: engine chỉ đọc lệnh `/aw…` đứng một mình ở đầu lời nhắn. Gõ riêng: /aw-approve"
    }


def test_commands_below_other_words_are_all_said_not_to_be_read(asked: Flow) -> None:
    # not blocked: the words above them are for the agent
    assert submitted(asked.tree, "làm tiếp đi\n/aw-approve\n/aw-next") == {
        "systemMessage": "aw · chưa ghi: engine chỉ đọc lệnh `/aw…` đứng một mình ở đầu lời nhắn. Gõ riêng từng lệnh: /aw-approve · /aw-next"
    }


def test_pasting_is_not_looked_at_outside_a_work(judged_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(judged_repo.root))
    assert submitted(judged_repo.root, "xem rồi\n/aw-approve") == {}


def waiting_package(flow: Flow) -> pending.Package:
    ctx = commands.build(flow.work)
    found = pending.current(ctx, loop.peek(lambda: ctx))
    assert found is not None
    return found


def test_on_the_agents_turn_aw_says_where_the_work_is_and_the_agent_goes_on(flow: Flow) -> None:
    flow.to_plan_approved()
    assert spoken(flow.tree, "aw") == {"systemMessage": "aw · require (2/8): tới lượt agent. Bạn chưa phải làm gì; agent làm tiếp."}
    assert stopped(flow.tree, "xong") == {}


def test_a_typed_command_is_blocked_with_the_package_or_let_through_with_one_line(asked: Flow) -> None:
    package = waiting_package(asked)
    assert spoken(asked.tree, "aw") == {"decision": "block", "reason": pending.render(package)}
    assert "systemMessage" in spoken(asked.tree, "aw", "sao lại là năm lần?")
    assert spoken(asked.tree, "aw-approve", package.code) == {"systemMessage": "aw · đã duyệt gói %s" % package.code}
    assert commands.build(asked.work).records[-1].by["via"] == "claude"


def test_words_of_the_person_between_the_hooks_and_the_agent(asked: Flow) -> None:
    kept = spoken(asked.tree, "aw", "khoá sau ba lần thôi")
    assert kept == {"systemMessage": "aw · đã ghi lời bạn (DIR-1). Agent xem nó đụng gì rồi mới làm tiếp."}
    sent_back = stopped(asked.tree, "xong")
    assert sent_back["decision"] == "block" and "DIR-1" in sent_back["reason"] and "aw next" in sent_back["reason"]
    asked.ok("directive", "DIR-1", "change", "--on", "REQ-1")
    told = stopped(asked.tree, "xong")
    assert told == {"systemMessage": "aw · hiểu lời bạn (DIR-1) là đổi ý, đụng REQ-1. Không đúng thì gõ: /aw DIR-1 <nói lại>"}
    assert stopped(asked.tree, "xong") == {}
    assert spoken(asked.tree, "aw", "dừng")["decision"] == "block"


def test_the_agent_is_told_what_the_steps_of_the_words_are() -> None:
    for text in (*claude.PERSON_COMMANDS.values(), claude.files()[claude.NEXT_COMMAND]):
        if "aw.py next" in text:
            for step in ("`directive`", "`paused`", "`cancelled`"):
                assert step in text


def test_the_end_of_a_turn_without_the_package(asked: Flow) -> None:
    package = waiting_package(asked)
    held = stopped(asked.tree, "xong")
    assert held["decision"] == "block" and held["reason"].endswith(pending.render(package))
    assert stopped(asked.tree, "xong", again=True) == {"systemMessage": "aw · gói %s đang chờ bạn; gõ /aw để xem" % package.code}
    assert stopped(asked.tree, "```text\n%s\n```" % pending.render(package)) == {}


def test_another_command_is_not_the_persons(asked: Flow) -> None:
    for name in ("aw-approvals", "commit", ""):
        assert spoken(asked.tree, name, "x") == {}, name


def test_a_line_that_would_break_is_joined(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(person_core, "command", lambda *a: person_core.Answer(True, "một\nhai"))
    assert spoken(asked.tree, "aw", "x") == {"systemMessage": "một hai"}


def test_outside_a_work_the_person_is_sent_to_it(judged_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(judged_repo.root))
    assert spoken(judged_repo.root, "aw") == {"decision": "block", "reason": "aw · mở phiên ở worktree của việc rồi gõ lại"}
    assert stopped(judged_repo.root, "xong") == {}


def test_the_work_is_the_one_of_the_project_not_of_the_cwd(asked: Flow) -> None:
    assert spoken(asked.repo.root, "aw")["decision"] == "block"  # the agent moved; the session did not


def test_a_broken_engine_never_holds_the_agent(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*a: Any) -> Any:
        raise RuntimeError("hỏng")

    monkeypatch.setattr(person_core, "command", broken)
    monkeypatch.setattr(person_core, "stop", broken)
    assert stopped(asked.tree, "xong") == {}
    out = spoken(asked.tree, "aw-approve", "D25F")
    assert out["decision"] == "block" and out["reason"].startswith("aw · CHƯA ghi gì: engine lỗi (")
    assert "Xem `aw show` ở terminal" in out["reason"]
    assert json.loads(claude.person('{"hook_event_name": "Stop"')) == {}
    assert json.loads(claude.person('{"hook_event_name": "UserPromptExpansion"'))["decision"] == "block"


@pytest.mark.parametrize("gone", [False, True])
def test_a_broken_state_file_tells_the_person_what_to_type(asked: Flow, gone: bool) -> None:
    """D-240: `/aw` said only that the engine failed, or, with the file gone, to open the session where it was open."""
    rel = "docs/aw/%s/state.json" % asked.work.name
    file = asked.work.path / "state.json"
    file.unlink() if gone else file.write_text("{", encoding="utf-8")
    out = spoken(asked.tree, "aw")
    assert out["decision"] == "block" and "`git checkout HEAD -- %s`" % rel in out["reason"] and "gõ lại" in out["reason"], out
    code, said = asked.run("next")
    assert code == 1 and "`git checkout HEAD -- %s`" % rel in said
    asked.git.run("checkout", "HEAD", "--", rel)
    assert asked.run("next")[0] == 0


def test_the_cli_reads_the_hook_from_stdin(asked: Flow, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    event = {"hook_event_name": "UserPromptExpansion", "command_name": "aw", "command_args": "", "session_id": "s1", "cwd": str(asked.tree)}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
    console = FakeConsole([])
    assert cli.main(["person", "--format", "claude"], console) == 0
    assert json.loads(console.output[-1])["decision"] == "block"


def test_show_package_prints_what_the_stop_hook_compares(asked: Flow) -> None:
    code, out = asked.run("show", "--package")
    assert code == 0 and out.strip() == pending.render(waiting_package(asked))
    assert stopped(asked.tree, "```text\n%s\n```" % out.strip()) == {}


def test_show_package_when_nothing_waits(flow: Flow) -> None:
    code, out = flow.run("show", "--package")
    assert code == 0 and "không có gì chờ bạn" in out


@pytest.mark.parametrize(
    "tool, tool_input",
    [
        ("Skill", {"skill": "aw-approve", "args": "D25F"}),
        ("Bash", {"command": "claude -p '/aw-approve D25F'"}),
        ("Bash", {"command": "python3 aw/aw.py person --format claude"}),
        ("Write", {"file_path": ".aw/person/x.json", "content": "{}"}),
        ("Write", {"file_path": "docs/aw/x/approvals.json", "content": "[]"}),
    ],
    ids=["skill", "claude -p", "aw person", "shown record", "approvals"],
)
def test_every_known_way_to_forge_a_mark_is_denied(asked: Flow, tool: str, tool_input: Dict[str, str]) -> None:
    out = call(tool, tool_input, asked.tree)
    assert out["permissionDecision"] == "deny"


def test_a_judge_the_engine_started_is_not_asked_for_the_package(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    """A judge or review command of the engine loads the hooks of the worktree; nobody reads it there,
    and a package appended to its answer would break its result."""
    assert stopped(asked.tree, "{}")["decision"] == "block"
    seen = [sys.executable, "-c", "import os; print(os.environ.get('AW_JUDGE', 'none'))"]
    out, why = REAL_EXECUTE(seen, asked.tree, b"", 60)
    assert why == "" and out is not None and out.strip() == b"1"
    monkeypatch.setenv("AW_JUDGE", "1")
    assert stopped(asked.tree, "{}") == {}
    assert spoken(asked.tree, "aw")["decision"] == "block"  # what a person types is read as ever


@pytest.mark.parametrize(
    "tool, tool_input",
    [
        ("Bash", {"command": "python3 aw/aw.py save x.json"}),
        ("Bash", {"command": "python3 aw/aw.py run -- pytest"}),
        ("Bash", {"command": "aw next"}),
        ("Write", {"file_path": ".aw/draft/x/requirements.md"}),
        ("Agent", {"prompt": "x"}),
    ],
)
def test_a_judge_the_engine_started_only_reads(flow: Flow, monkeypatch: pytest.MonkeyPatch, tool: str, tool_input: Dict[str, str]) -> None:
    """Its settings are those of the worktree, whose `permissions` let the writing session run `aw …` unasked."""
    monkeypatch.setenv("AW_JUDGE", "1")
    out = call(tool, tool_input, flow.tree)
    assert out["permissionDecision"] == "deny" and "chỉ đọc" in out["permissionDecisionReason"], out
    for name, given in (("Bash", {"command": "git status"}), ("Bash", {"command": "cat a.py"}), ("Read", {"file_path": "a.py"})):
        assert json.loads(claude.handle(json.dumps({"tool_name": name, "tool_input": given, "cwd": str(flow.tree)}))) == {}


# --- review findings (SP10a, fresh reviewer) ---------------------------------------------------------


def test_a_stop_hook_that_cannot_run_lets_the_agent_stop(tmp_path: Path) -> None:  # I7: exit 2 would block
    import shutil
    import subprocess

    bash = shutil.which("bash")
    if bash is None or shutil.which("python3") is None:
        pytest.skip("needs bash and python3")
    ends = json.loads(claude.files()[claude.SETTINGS])["hooks"]["Stop"][0]["hooks"][0]["command"]
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)}  # no `aw/aw.py` there: python exits 2
    done = subprocess.run([bash, "-c", ends], env=env, stdin=subprocess.DEVNULL, capture_output=True)
    assert done.returncode == 0


def from_a_console_of_cp1252(monkeypatch: pytest.MonkeyPatch, raw: bytes) -> FakeConsole:
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(raw), encoding="cp1252"))
    console = FakeConsole([])
    assert cli.main(["person", "--format", "claude"], console) == 0
    return console


def rejecting(tree: Path, words: str) -> bytes:
    event = {"hook_event_name": "UserPromptExpansion", "command_name": "aw-reject", "command_args": words, "session_id": "s1", "cwd": str(tree)}
    return json.dumps(event, ensure_ascii=False).encode("utf-8", "surrogateescape")


def test_the_hook_is_utf8_whatever_the_console_speaks(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:  # M4
    from_a_console_of_cp1252(monkeypatch, rejecting(asked.tree, "Đổi cách khác"))
    assert commands.build(asked.work).records[-1].note == "Đổi cách khác"


def test_words_that_are_not_utf8_are_blocked_not_let_through(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:  # M4
    console = from_a_console_of_cp1252(monkeypatch, rejecting(asked.tree, "l\udcffi"))
    out = json.loads(console.output[-1])
    assert out["decision"] == "block" and out["reason"].startswith("aw · CHƯA ghi: ")
