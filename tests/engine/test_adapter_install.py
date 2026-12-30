"""Spec SP5a §5.2, §5.5, §5.6: the files `aw start` writes, `aw adapter claude`, the fingerprint."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from aw import cli, init, reviewer, runner, work
from aw.adapters import claude
from aw.console import Refused
from aw.git import Git

NAME = "2026-12-14-thu"


def with_wrapper(repo: Git) -> Git:
    path = repo.root / "aw" / "aw.py"
    path.parent.mkdir(exist_ok=True)
    path.write_text("# wrapper\n", encoding="utf-8")
    repo.commit(["aw/aw.py"], "wrapper")
    return repo


def started(repo: Git) -> Git:
    return Git(work.start(with_wrapper(repo), NAME, "main"))


def test_start_writes_the_files(declared_repo: Git) -> None:
    tree = started(declared_repo)
    written = [claude.SETTINGS, claude.NEXT_COMMAND, claude.APPROVALS_COMMAND, claude.JUDGE_COMMAND, *claude.PERSON_COMMANDS]
    for rel in written:
        assert (tree.root / rel).is_file(), rel
    assert tree.run("status", "--porcelain").strip() == ""  # excluded, so the tree stays clean
    record = json.loads((tree.root / ".aw" / "adapter" / (NAME + ".json")).read_text(encoding="utf-8"))
    assert record["format"] == 1
    assert sorted(record["files"]) == sorted(written)


def test_settings_is_one_hook_on_every_tool_and_three_for_the_person(declared_repo: Git) -> None:
    tree = started(declared_repo)
    data = json.loads((tree.root / claude.SETTINGS).read_text(encoding="utf-8"))
    [entry] = data["hooks"]["PreToolUse"]
    assert entry["matcher"] == "*"
    [hook] = entry["hooks"]
    assert hook["type"] == "command"
    assert hook["command"] == 'python3 "$CLAUDE_PROJECT_DIR/aw/aw.py" guard --format claude || exit 2'  # no pinned interpreter (D-157)
    assert sorted(data["hooks"]) == ["PreToolUse", "Stop", "UserPromptExpansion", "UserPromptSubmit"]
    said = 'python3 "$CLAUDE_PROJECT_DIR/aw/aw.py" person --format claude'
    [[typed], [ends]] = [e["hooks"] for event in ("UserPromptExpansion", "Stop") for e in data["hooks"][event]]
    assert typed == {"type": "command", "command": said + " || exit 2", "timeout": 600}
    assert ends == {"type": "command", "command": said + " || exit 0", "timeout": 600}  # never exit 2: that holds the agent
    [sent] = data["hooks"]["UserPromptSubmit"]
    assert sent["hooks"] == [ends]  # an engine that cannot start must not stop plain words


def test_settings_let_a_long_step_run_and_ask_nothing_the_guard_answers(declared_repo: Git) -> None:
    data = json.loads((started(declared_repo).root / claude.SETTINGS).read_text(encoding="utf-8"))
    longest = 1000 * (reviewer.VERIFY_TIMEOUT + runner.RUN_TIMEOUT)  # one `aw next` may run the tests, then a review
    assert sorted(data["env"]) == ["BASH_DEFAULT_TIMEOUT_MS", "BASH_MAX_TIMEOUT_MS"]
    assert all(isinstance(v, str) and int(v) >= longest for v in data["env"].values())
    allowed = data["permissions"]["allow"]
    assert "Bash(python3 aw/aw.py *)" in allowed and "Edit(.aw/draft/**)" in allowed and "Write(.aw/draft/**)" in allowed
    assert {"Bash(git %s *)" % sub for sub in ("status", "diff", "log", "show")} <= set(allowed)
    assert sorted(data["permissions"]) == ["allow"]  # it takes nothing away and changes no mode


def test_the_judging_command_does_one_pass_and_stops() -> None:
    text = claude.files()[claude.JUDGE_COMMAND]
    head, body = text.split("\n---\n", 1)
    assert "disable-model-invocation: true" in head  # a person opens the session that judges
    for wanted in ("python3 aw/aw.py next", "`session`", "python3 aw/aw.py save", "/aw-next", "phiên này đã viết"):
        assert wanted in body, wanted


def test_the_commands_of_the_person_are_the_loop_of_aw_next_in_a_package() -> None:
    assert sorted(claude.PERSON_COMMANDS) == [".claude/commands/aw-approve.md", ".claude/commands/aw-reject.md", ".claude/commands/aw-rule.md", ".claude/commands/aw.md"]
    for rel, text in claude.PERSON_COMMANDS.items():
        head, body = text.split("\n---\n", 1)
        assert "disable-model-invocation: true" in head, rel  # the agent cannot call it with the Skill tool
        assert body.lstrip().startswith('Lời của người: "$ARGUMENTS"'), rel
        if rel.endswith("aw-rule.md"):  # it ends with a rule shown to the person, not with the next step of the work
            assert 'python3 aw/aw.py rule propose "<dòng>"' in body and "```text" in body and "dừng" in body
            continue
        assert "python3 aw/aw.py next" in body and "python3 aw/aw.py show --package" in body and "```text" in body, rel
        assert "python3 aw/aw.py show` và in nguyên văn các lệnh" not in body, rel
    assert claude.files()[claude.NEXT_COMMAND] == claude._NEXT  # /aw-next is as before

def test_commands_name_the_worktree_wrapper_not_bare_aw(declared_repo: Git) -> None:
    """D-161 finding 1: a bare `aw` resolves on PATH — the person's machine had the v1 wrapper there —
    so what the agent is told to run is always `python3 aw/aw.py <lệnh>`, the worktree's own copy."""
    wanted = claude.files()
    for path, subs in (
        (claude.NEXT_COMMAND, ("next", "save", "show", "run")),
        (claude.APPROVALS_COMMAND, ("status", "show")),
    ):
        text = wanted[path]
        for sub in subs:
            assert "python3 aw/aw.py %s" % sub in text, (path, sub)
            assert re.search(r"(?<![/\w.])aw %s" % sub, text) is None, (path, sub)


def test_start_notes_say_to_open_a_new_session(declared_repo: Git) -> None:
    notes: list = []  # type: ignore[type-arg]
    tree = work.start(with_wrapper(declared_repo), NAME, "main", notes=notes)
    assert "/aw-next" in notes[0] and str(tree) in notes[0]


def test_no_wrapper_no_claude_dir(declared_repo: Git) -> None:
    notes: list = []  # type: ignore[type-arg]
    tree = work.start(declared_repo, NAME, "main", notes=notes)
    assert not (tree / ".claude").exists()
    assert "aw/aw.py" in notes[0]


def test_a_committed_command_file_refuses_and_leaves_nothing(declared_repo: Git) -> None:
    with_wrapper(declared_repo)
    path = declared_repo.root / claude.NEXT_COMMAND
    path.parent.mkdir(parents=True)
    path.write_text("của team\n", encoding="utf-8")
    declared_repo.commit([claude.NEXT_COMMAND], "team có /aw-next")
    with pytest.raises(Refused, match="aw-next.md"):
        work.start(declared_repo, NAME, "main")
    assert declared_repo.branches("aw/*") == []
    assert not (declared_repo.root.parent / (declared_repo.root.name + ".aw") / NAME).exists()


def test_adapter_command_restores_files(declared_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    tree = started(declared_repo)
    (tree.root / claude.SETTINGS).unlink()
    (tree.root / claude.NEXT_COMMAND).write_text("sửa tay\n", encoding="utf-8")
    monkeypatch.chdir(tree.root)
    assert cli.main(["adapter", "claude"]) == 0
    assert (tree.root / claude.SETTINGS).is_file()
    assert "sửa tay" not in (tree.root / claude.NEXT_COMMAND).read_text(encoding="utf-8")
    assert claude.fingerprint_problems(tree, NAME) == []
    assert "/aw-next" in capsys.readouterr().out


def test_fingerprint_problems(declared_repo: Git) -> None:
    tree = started(declared_repo)
    assert claude.fingerprint_problems(tree, NAME) == []
    path = tree.root / claude.APPROVALS_COMMAND
    path.write_bytes(path.read_bytes() + b" ")
    assert claude.fingerprint_problems(tree, NAME) == [claude.APPROVALS_COMMAND]
    (tree.root / claude.SETTINGS).unlink()
    assert sorted(claude.fingerprint_problems(tree, NAME) or []) == sorted([claude.SETTINGS, claude.APPROVALS_COMMAND])


def test_no_fingerprint_is_none(declared_repo: Git) -> None:
    tree = Git(work.start(declared_repo, NAME, "main"))
    assert claude.fingerprint_problems(tree, NAME) is None


# --- aw init ----------------------------------------------------------------------------------------


def test_init_writes_and_commits_aw_start(repo: Git) -> None:
    init.run(repo)
    assert (repo.root / claude.START_PATH).read_text(encoding="utf-8") == claude.START_COMMAND
    assert repo.ls("HEAD", claude.START_PATH) == [claude.START_PATH]
    assert "aw/aw.py" in repo.ls("HEAD", "aw/aw.py")


def test_init_keeps_an_existing_aw_start(repo: Git) -> None:
    path = repo.root / claude.START_PATH
    path.parent.mkdir(parents=True)
    path.write_text("của team\n", encoding="utf-8")
    lines = init.run(repo)
    assert path.read_text(encoding="utf-8") == "của team\n"
    assert any("đã có, giữ nguyên" in line and "aw-start" in line for line in lines)


# --- aw next (spec §5.6) ----------------------------------------------------------------------------


def next_json(tree: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> dict:  # type: ignore[type-arg]
    monkeypatch.chdir(tree.root)
    assert cli.main(["next", "--json"]) == 0
    return json.loads(capsys.readouterr().out.splitlines()[-1])  # type: ignore[no-any-return]


def next_text(tree: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> str:
    monkeypatch.chdir(tree.root)
    assert cli.main(["next"]) == 0
    return capsys.readouterr().out


def evidence_of(tree: Git) -> Path:
    return tree.root / "docs" / "aw" / NAME / "evidence" / "adapter.json"


def test_next_without_adapter_says_nothing(declared_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    tree = Git(work.start(declared_repo, NAME, "main"))
    assert "adapter" not in next_text(tree, monkeypatch, capsys)
    assert not evidence_of(tree).exists()


def test_next_with_intact_files_says_nothing(declared_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    tree = started(declared_repo)
    assert "aw adapter claude" not in next_text(tree, monkeypatch, capsys)
    assert not evidence_of(tree).exists()


def test_next_warns_once_in_the_evidence(declared_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    tree = started(declared_repo)
    before = next_json(tree, monkeypatch, capsys)
    (tree.root / claude.SETTINGS).unlink()
    text = next_text(tree, monkeypatch, capsys)
    assert "file adapter thiếu hay lệch: %s" % claude.SETTINGS in text and "aw.py adapter claude" in text
    after = next_json(tree, monkeypatch, capsys)
    assert {k: after[k] for k in ("stage", "step", "items")} == {k: before[k] for k in ("stage", "step", "items")}  # the step goes on as before
    found = json.loads(evidence_of(tree).read_text(encoding="utf-8"))
    assert len(found["runs"]) == 1
    assert set(found["runs"][0]) == {"at", "stage", "reason"}
    next_text(tree, monkeypatch, capsys)
    assert len(json.loads(evidence_of(tree).read_text(encoding="utf-8"))["runs"]) == 1
