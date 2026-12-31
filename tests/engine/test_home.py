"""What the person types in the checkout the works start from (D-225): `/aw-setup`, `/aw`, `/aw-approve`. No work is
there, so nothing of `aw.person` applies; the one thing to approve is the declaration."""

from __future__ import annotations

import json
import re
import sys
from typing import Any, Dict

import pytest

from aw import approvals, cli, declaration, init, loop, work
from aw.adapters import claude, claude_agent
from aw.console import Refused
from aw.git import Git

from .conftest import FakeConsole, declaration_text, write_declaration

NAME = "2026-12-28-thu"


@pytest.fixture(autouse=True)
def no_claude(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(claude_agent, "declared", lambda: {})


def typed(git: Git, monkeypatch: pytest.MonkeyPatch, name: str, words: str = "") -> Dict[str, Any]:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(git.root))
    prompt = ("/%s %s" % (name, words)).strip()
    event = {"hook_event_name": "UserPromptExpansion", "command_name": name, "command_args": words, "prompt": prompt, "session_id": "s", "cwd": str(git.root)}
    out: Dict[str, Any] = json.loads(claude.person(json.dumps(event), home=True))
    return out


def blocked(git: Git, monkeypatch: pytest.MonkeyPatch, name: str, words: str = "") -> str:
    out = typed(git, monkeypatch, name, words)
    assert out.get("decision") == "block", out
    return str(out["reason"])


@pytest.fixture
def setting_up(repo: Git) -> Git:
    """After `aw init`, and after the agent filled the declaration."""
    init.run(repo)
    write_declaration(repo, declaration_text(Production_code="- `lib/**`"))
    return repo


def code_in(text: str) -> str:
    found = re.search(r"/aw-approve ([0-9A-F]{4})\b", text)
    assert found is not None, text
    return found.group(1)


# --- the package ------------------------------------------------------------------------------------


def test_aw_shows_the_declaration_with_a_code(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    said = blocked(setting_up, monkeypatch, "aw")
    assert "lời khai" in said and "aw/repo.md" in said and "nhánh `aw/setup`" in said
    assert "- `lib/**`" in said and "python -m pytest --junitxml=.aw/junit.xml" in said
    # what says nothing takes one line, not eleven parts
    [none] = [line for line in said.split("\n") if "Không khai" in line]
    assert "Sensitive code" in none and "Runbook" in none
    [default] = [line for line in said.split("\n") if "Mặc định" in line]
    assert "PII masking" in default
    assert "`sast`" in said  # what will stop `implement`, before the person signs
    code_in(said)


def test_the_code_approves_it(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    code = code_in(blocked(setting_up, monkeypatch, "aw"))
    out = typed(setting_up, monkeypatch, "aw-approve", code.lower())
    assert "decision" not in out and "đã duyệt lời khai" in out["systemMessage"], out
    assert declaration.load_at(setting_up, "HEAD", []).unapproved_parts == []
    records = declaration._records_at(setting_up, "HEAD")
    assert records and all(r.by["words"] == "/aw-approve %s" % code.lower() and r.by["via"] == "claude" for r in records)
    assert "aw/repo.md" not in setting_up.dirty()


@pytest.mark.parametrize("words", ["", "0000", "duyệt"])
def test_nothing_is_approved_without_its_code(setting_up: Git, monkeypatch: pytest.MonkeyPatch, words: str) -> None:
    """The agent of this checkout has no guard and may have changed the file since the person read it."""
    said = blocked(setting_up, monkeypatch, "aw-approve", words)
    assert said.startswith("aw · CHƯA duyệt: ") and code_in(said)
    assert declaration._records_at(setting_up, "HEAD") == []


def test_a_change_after_reading_changes_the_code(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    code = code_in(blocked(setting_up, monkeypatch, "aw"))
    write_declaration(setting_up, declaration_text(Production_code="- `lib/**`\n- `app/**`"))
    assert "CHƯA duyệt" in blocked(setting_up, monkeypatch, "aw-approve", code)
    assert declaration._records_at(setting_up, "HEAD") == []


def test_only_what_changed_is_shown_again(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    typed(setting_up, monkeypatch, "aw-approve", code_in(blocked(setting_up, monkeypatch, "aw")))
    write_declaration(setting_up, declaration_text(Production_code="- `app/**`"))
    said = blocked(setting_up, monkeypatch, "aw")
    assert "- `app/**`" in said and "junitxml" not in said and "Không khai" not in said


# --- the other answers ------------------------------------------------------------------------------


def test_a_declaration_that_is_not_ready_is_the_agents(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    init.run(repo)
    for name in ("aw", "aw-approve"):
        said = blocked(repo, monkeypatch, name)
        assert "TODO" in said and "/aw-setup" in said and "/aw-approve" not in said, said


def test_words_go_to_the_agent_and_are_said_not_to_be_kept(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    assert typed(setting_up, monkeypatch, "aw", "dùng semgrep cho sast") == {
        "systemMessage": "aw · chưa ghi: lời khai của repo chưa duyệt xong nên chưa giao việc được; lời này chỉ gửi cho agent."
    }


def test_there_is_nothing_to_send_back(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    assert "/aw <điều muốn đổi>" in blocked(setting_up, monkeypatch, "aw-reject", "sai")


def test_approved_and_not_merged_yet(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    typed(setting_up, monkeypatch, "aw-approve", code_in(blocked(setting_up, monkeypatch, "aw")))
    said = blocked(setting_up, monkeypatch, "aw")
    assert "aw/setup" in said and "merge" in said and "/aw-setup" in said
    assert "không có gì chờ bạn duyệt" in blocked(setting_up, monkeypatch, "aw-approve")


def with_wrapper(git: Git) -> Git:
    (git.root / "aw" / "aw.py").write_text(init.wrapper_text(), encoding="utf-8")
    git.commit(["aw/aw.py"], "wrapper")
    return git


def test_the_works_and_where_each_waits(judged_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = with_wrapper(judged_repo)
    said = blocked(repo, monkeypatch, "aw")
    assert "chưa có việc nào" in said and "/aw <việc bạn muốn>" in said
    tree = work.start(repo, NAME, "main")
    said = blocked(repo, monkeypatch, "aw")
    assert "%s · plan (1/8): tới lượt agent" % NAME in said and str(tree) in said and "/aw %s" % NAME in said, said


def test_a_finished_work_comes_with_the_command_that_clears_it(judged_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = with_wrapper(judged_repo)
    tree = work.start(repo, NAME, "main")
    monkeypatch.setattr(loop, "peek", lambda _: loop.Step("operate", "done", [], "mọi stage đã xong"))
    said = blocked(repo, monkeypatch, "aw")
    assert "1 việc đã xong" in said and "git worktree remove %s" % tree in said and "mở phiên ở" not in said, said


def test_a_cancelled_work_goes_with_the_finished_ones(judged_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = with_wrapper(judged_repo)
    tree = work.start(repo, NAME, "main")
    monkeypatch.setattr(loop, "peek", lambda _: loop.Step("require", "cancelled"))
    said = blocked(repo, monkeypatch, "aw")
    assert "đã huỷ" in said and "git worktree remove %s" % tree in said and "mở phiên ở" not in said, said
    monkeypatch.setattr(loop, "peek", lambda _: loop.Step("require", "paused"))
    said = blocked(repo, monkeypatch, "aw")
    assert "%s · require (2/8): đang tạm dừng" % NAME in said and str(tree) in said, said


def test_its_hook_is_silent_in_the_worktree_of_a_work(judged_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    """Claude Code loads the `settings.local.json` of the main checkout in every worktree of it (seen on 2.1.358), next to
    the worktree's own: with both answering, one `/aw <words>` was kept as two sources."""
    repo = with_wrapper(judged_repo)
    tree = work.start(repo, NAME, "main")
    for name, words in (("aw", ""), ("aw", "Đếm số chữ trong một câu"), ("aw-approve", ""), ("aw-approve", "\n/aw tiếp"), ("aw-reject", "sai rồi")):
        assert typed(Git(tree), monkeypatch, name, words) == {}, (name, words)
    assert not (tree / "docs" / "aw" / NAME / "sources").exists()
    # also where the work cannot be read: its own hook says so
    (tree / "docs" / "aw" / NAME / "state.json").write_text("{", encoding="utf-8")
    assert typed(Git(tree), monkeypatch, "aw") == {}


def test_only_the_hook_of_this_checkout_says_it_is_one(judged_repo: Git) -> None:
    repo = with_wrapper(judged_repo)
    tree = work.start(repo, NAME, "main")
    claude.install_home(repo)
    home, own = ((root / ".claude" / "settings.local.json").read_text(encoding="utf-8") for root in (repo.root, tree))
    assert "person --format claude --home || exit 0" in home
    assert "person --format claude ||" in own and "--home" not in own
    assert cli._parser().parse_args(["person", "--format", "claude", "--home"]).home is True


def test_a_repo_without_the_engine_is_sent_to_the_work(judged_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    assert blocked(judged_repo, monkeypatch, "aw") == claude._ELSEWHERE


def test_other_commands_of_this_checkout_cost_nothing(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "aw.person", None)  # an import of it would fail here
    assert typed(setting_up, monkeypatch, "compact") == {} and typed(setting_up, monkeypatch, "aw-setup") == {}


# --- the files --------------------------------------------------------------------------------------


def test_init_writes_the_commands_of_this_checkout(repo: Git) -> None:
    lines = init.run(repo)
    for rel in claude.HOME_FILES:
        assert (repo.root / rel).is_file(), rel
        assert "disable-model-invocation: true" in (repo.root / rel).read_text(encoding="utf-8")
        assert rel not in repo.dirty()  # of this machine only: a work writes its own over them
    assert sorted(claude.HOME_FILES) == [".claude/commands/%s.md" % n for n in ("aw-approve", "aw-reject", "aw-rule", "aw-setup", "aw")]
    assert claude.SETTINGS not in repo.dirty()
    assert any("/aw-setup" in line and "phiên" in line for line in lines), lines


def test_the_settings_of_the_person_stay(repo: Git) -> None:
    path = repo.root / claude.SETTINGS
    path.parent.mkdir(parents=True)
    mine = {"model": "opus", "permissions": {"allow": ["Bash(npm test)"]}, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "true"}]}]}}
    path.write_text(json.dumps(mine), encoding="utf-8")
    claude.install_home(repo)
    found = json.loads(path.read_text(encoding="utf-8"))
    assert found["model"] == "opus" and found["permissions"]["allow"][0] == "Bash(npm test)" and found["hooks"]["Stop"][0] == mine["hooks"]["Stop"][0]  # type: ignore[index]
    [entry] = found["hooks"]["UserPromptExpansion"]
    assert "aw.py" in entry["hooks"][0]["command"] and entry["hooks"][0]["command"].endswith("exit 0")  # other commands go on without the engine
    assert "Bash(python3 aw/aw.py person *)" in found["permissions"]["deny"]  # only the hook calls it: it writes the marks
    assert {"Bash(python3 aw/aw.py publish*)", "Bash(python3 aw/aw.py merge*)", "Bash(python3 aw/aw.py forge *)"} <= set(found["permissions"]["deny"])  # these push
    before = path.read_bytes()
    claude.install_home(repo)
    assert path.read_bytes() == before


@pytest.mark.parametrize("text", ["{không phải json", "[]", '{"hooks": []}'])
def test_settings_that_cannot_be_read_are_left_alone(repo: Git, text: str) -> None:
    path = repo.root / claude.SETTINGS
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    assert any(claude.SETTINGS in line and "chưa" in line for line in claude.install_home(repo))
    assert path.read_text(encoding="utf-8") == text


def test_files_of_the_repo_are_not_written_over(repo: Git) -> None:
    path = repo.root / ".claude" / "commands" / "aw.md"
    path.parent.mkdir(parents=True)
    path.write_text("của team\n", encoding="utf-8")
    repo.commit([".claude/commands/aw.md"], "lệnh của team")
    assert any(".claude/commands/aw.md" in line and "giữ nguyên" in line for line in claude.install_home(repo))
    assert path.read_text(encoding="utf-8") == "của team\n" and ".claude/commands/aw.md" not in repo.dirty()


def test_a_teammate_gets_them_from_the_first_work_or_the_adapter_command(judged_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = with_wrapper(judged_repo)
    monkeypatch.chdir(repo.root)
    assert cli.main(["adapter", "claude"], FakeConsole([])) == 0
    path = repo.root / ".claude" / "commands" / "aw-setup.md"
    assert path.is_file()
    path.unlink()
    assert cli.main(["start", NAME, "--target", "main"], FakeConsole([])) == 0
    assert path.is_file()
    tree = repo.root.parent / "repo.aw" / NAME
    assert "Lời của người" in (tree / ".claude" / "commands" / "aw.md").read_text(encoding="utf-8")
    assert not (tree / ".claude" / "commands" / "aw-setup.md").exists()


def test_check_says_what_is_not_approved(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    """The agent of `/aw-setup` reads here whether the mark was written: a hook that could not run says nothing."""
    monkeypatch.chdir(setting_up.root)
    console = FakeConsole([])
    assert cli.main(["declaration", "check"], console) == 0
    assert any(line.startswith("chưa duyệt: ") and "Commands" in line for line in console.output), console.output
    typed(setting_up, monkeypatch, "aw-approve", code_in(blocked(setting_up, monkeypatch, "aw")))
    console = FakeConsole([])
    assert cli.main(["declaration", "check"], console) == 0
    assert any("đã duyệt" in line for line in console.output) and not any("chưa duyệt" in line for line in console.output)


def test_the_setup_command_never_approves_for_the_person() -> None:
    text = claude.HOME_FILES[".claude/commands/aw-setup.md"]
    for wanted in ("python3 aw/aw.py declaration check", "/aw-approve", "TODO", "Worktree setup", "aw/setup", "PR"):
        assert wanted in text, wanted
    assert "approve declaration" not in text


def test_identity_is_needed_as_at_a_terminal(setting_up: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    code = code_in(blocked(setting_up, monkeypatch, "aw"))

    def nobody(git: Git) -> Dict[str, str]:
        raise Refused("chưa có `user.name`")

    monkeypatch.setattr(approvals, "identity", nobody)
    assert "CHƯA ghi" in blocked(setting_up, monkeypatch, "aw-approve", code)


def test_the_hooks_of_the_person_beside_ours_are_kept(repo: Git) -> None:
    """An older engine, or the person, may have put theirs in one entry with ours."""
    old = {"type": "command", "command": 'python3 "$CLAUDE_PROJECT_DIR/aw/aw.py" person --format claude || exit 0'}
    lint, log = {"type": "command", "command": "my-lint tools/aw/aw.py"}, {"type": "command", "command": "my-log"}
    given = {"hooks": {"PreToolUse": [{"matcher": "Edit", "hooks": [old, lint]}], "UserPromptExpansion": [{"hooks": [old, log]}, {"hooks": [old]}], "Stop": [{"hooks": [log]}]}}
    text = claude._home_settings(json.dumps(given))
    assert text is not None and claude._home_settings(text) == text
    hooks = json.loads(text)["hooks"]
    assert hooks["PreToolUse"][0] == {"matcher": "Edit", "hooks": [lint]} and len(hooks["PreToolUse"]) == 2
    assert hooks["UserPromptExpansion"][0] == {"hooks": [log]} and len(hooks["UserPromptExpansion"]) == 2
    assert hooks["Stop"][0] == {"hooks": [log]} and old not in [h for found in hooks.values() for e in found for h in e["hooks"]]
