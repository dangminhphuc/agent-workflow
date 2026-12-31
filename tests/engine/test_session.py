"""One session from the words of the person to the end of the work (spec SP10 §7 q. 5): a session opened in the checkout
the works start from is tied to a work by its id, and from then on judged as that work, wherever the agent stands."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import cli, loop, session, work
from aw.adapters import claude, claude_agent
from aw.console import Refused
from aw.git import Git

from .conftest import FakeConsole
from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401 — a fixture
from .test_home import NAME, code_in, with_wrapper

WORDS = "Thêm bộ lọc theo ngày cho trang đơn hàng"
OTHER = "2026-12-29-khac"


class Home:
    """The main checkout, its hooks as Claude Code calls them, and `aw` as the agent runs it."""

    def __init__(self, git: Git, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
        self.git, self.root, self.monkeypatch, self.capsys = git, git.root, monkeypatch, capsys
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(git.root))
        monkeypatch.chdir(git.root)
        claude.install_home(git)

    def hook(self, event: str, sid: str = "s1", home: bool = True, **more: Any) -> Dict[str, Any]:
        said = claude.person(json.dumps({"hook_event_name": event, "session_id": sid, "cwd": str(self.root), **more}), home=home)
        out: Dict[str, Any] = json.loads(said)
        return out

    def type(self, name: str, words: str = "", sid: str = "s1", home: bool = True) -> Dict[str, Any]:
        return self.hook("UserPromptExpansion", sid, home, command_name=name, command_args=words, prompt=("/%s %s" % (name, words)).strip())

    def tool(self, tool: str, sid: str = "s1", cwd: Any = None, home: bool = True, **given: Any) -> Dict[str, Any]:
        event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": given, "cwd": str(cwd or self.root), "session_id": sid}
        out: Dict[str, Any] = json.loads(claude.handle(json.dumps(event), home=home))
        return dict(out.get("hookSpecificOutput", {}))

    def bash(self, command: str, sid: str = "s1", cwd: Any = None) -> Dict[str, Any]:
        """The command through the hook, then run as the hook left it."""
        said = self.tool("Bash", sid, cwd, command=command)
        if said.get("permissionDecision") == "deny":
            return said
        command = said.get("updatedInput", {}).get("command", command)
        console = FakeConsole([])
        code = cli.main(command.split()[2:], console)
        return {"code": code, "said": "\n".join(console.output) + self.capsys.readouterr().err}

    def begin(self, name: str = NAME, sid: str = "s1", words: str = WORDS) -> Path:
        assert "decision" not in self.type("aw", words, sid)
        assert self.bash("python3 aw/aw.py start %s --asked" % name, sid)["code"] == 0
        tree = session.bound(self.root, sid)
        assert tree is not None
        return tree


@pytest.fixture
def home(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Home:
    monkeypatch.setattr(claude_agent, "declared", lambda: {})
    return Home(with_wrapper(judged_repo), monkeypatch, capsys)


@pytest.fixture
def coding(at_implement: Flow,  # noqa: F811
           monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Any:
    """A session of the main checkout on a work that is at `implement`; (home, tree)."""
    repo, tree = at_implement.repo, at_implement.tree
    (repo.root / "aw" / "aw.py").write_text("", encoding="utf-8")
    session.bind(repo.root, "s1", at_implement.work.name, tree)
    return Home(repo, monkeypatch, capsys), tree


def denied(said: Dict[str, Any]) -> str:
    assert said.get("permissionDecision") == "deny", said
    return str(said["permissionDecisionReason"])


# --- the files --------------------------------------------------------------------------------------


def test_a_session_is_tied_until_it_leaves_or_the_work_is_over(tmp_path: Path) -> None:
    session.bind(tmp_path, "a", NAME, tmp_path)
    session.bind(tmp_path, "b", OTHER, tmp_path)
    assert session.bound(tmp_path, "a") == tmp_path and session.bound(tmp_path, "c") is None
    session.release(tmp_path, NAME)
    assert session.bound(tmp_path, "a") is None and session.bound(tmp_path, "b") == tmp_path
    session.leave(tmp_path, "b")
    session.leave(tmp_path, "b")
    assert not session.tied(tmp_path, "b")


@pytest.mark.parametrize("sid", ["", "../x", "a/b", "a.b", "x" * 65, "a\n"])
def test_an_odd_session_id_names_no_file(tmp_path: Path, sid: str) -> None:
    with pytest.raises(ValueError):
        session.bind(tmp_path, sid, NAME, tmp_path)
    assert session.bound(tmp_path, sid) is None and not session.tied(tmp_path, sid) and session.asked(tmp_path, sid) is None


def test_a_work_whose_worktree_is_gone_holds_no_session(tmp_path: Path) -> None:
    session.bind(tmp_path, "a", NAME, tmp_path / "gone")
    assert session.bound(tmp_path, "a") is None


# --- from the words to the work ----------------------------------------------------------------------


def test_words_at_home_become_a_work_with_the_person_as_source(home: Home) -> None:
    said = home.type("aw", WORDS)
    assert "decision" not in said and "\n" not in said["systemMessage"]
    told = denied(home.tool("Bash", command="python3 aw/aw.py next"))
    assert "start <YYYY-MM-DD-tên-ngắn> --asked" in told
    done = home.bash("python3 aw/aw.py start %s --asked" % NAME)
    tree = home.root.parent / "repo.aw" / NAME
    assert done["code"] == 0 and "EnterWorktree" in done["said"] and str(tree) in done["said"], done
    assert session.bound(home.root, "s1") == tree and session.asked(home.root, "s1") is None
    item = work.current(Git(tree))
    assert item.state().person_sources and "> " + WORDS in str(item.read("sources/1.md"))
    assert item.state().other["target"] == "main"  # the branch the checkout is on
    assert home.git.dirty() == []


@pytest.mark.parametrize("words", ["Việc này làm tới đâu rồi?", "vì sao chưa có việc nào"])
def test_a_question_at_home_starts_nothing(home: Home, words: str) -> None:
    assert "decision" not in home.type("aw", words)
    assert session.asked(home.root, "s1") is None
    done = home.bash("python3 aw/aw.py start %s --asked" % NAME)
    assert done["code"] == 1 and "/aw <" in done["said"]


def test_a_word_or_two_are_not_a_work(home: Home) -> None:
    assert home.type("aw", "ừ được")["decision"] == "block"
    assert session.asked(home.root, "s1") is None
    assert "decision" not in home.type("aw", "sửa lỗi.") and session.asked(home.root, "s1") is not None


def test_a_code_of_a_work_is_not_taken_for_a_new_one(home: Home) -> None:
    assert "/aw <tên việc>" in home.type("aw", "Q-1 chọn cách đầu tiên")["reason"]
    assert session.asked(home.root, "s1") is None


def test_words_while_the_declaration_waits_start_nothing(home: Home) -> None:
    path = home.root / "aw" / "repo.md"
    path.write_text(path.read_text(encoding="utf-8").replace("python -m pytest", "python -m  pytest", 1), encoding="utf-8")
    assert "chỉ gửi cho agent" in home.type("aw", WORDS)["systemMessage"]
    assert session.asked(home.root, "s1") is None
    code_in(home.type("aw")["reason"])


def test_the_agent_cannot_say_whose_words_they_are(home: Home) -> None:
    home.type("aw", WORDS, sid="s2")
    denied(home.tool("Bash", command="python3 aw/aw.py start %s --asked --session s2" % NAME))
    assert home.bash("python3 aw/aw.py start %s --asked" % NAME)["code"] == 1
    assert cli.main(["start", NAME, "--asked"], FakeConsole([])) == 1  # past the hook there is no session at all
    denied(home.tool("Write", file_path=str(home.root / ".aw" / "session" / "s1.asked"), content="{}"))
    denied(home.tool("Bash", command="cp x .aw/session/s1.asked"))
    denied(home.tool("Bash", command="python3 aw/aw.py start %s --asked && true" % NAME))


@pytest.mark.parametrize("command", [
    "echo e | python3 ./aw/aw.py person --format claude",
    "echo e | CLAUDE_PROJECT_DIR=../repo.aw/x python3 aw/aw.py person --format claude",
    "python3 ./aw/aw.py say x",
    "cd aw && python3 aw.py merge",
    "python3 'aw/aw.py' forge github",
])
def test_a_free_session_cannot_speak_for_the_person(home: Home, command: str) -> None:
    assert "chỉ người" in denied(home.tool("Bash", command=command))
    assert "aw.py" in command and shell(home, claude.HOME_GUARD, {"tool_name": "Bash", "tool_input": {"command": command}, "session_id": "s1"}).returncode == 0
    for harmless in ("grep -rn merge aw/aw.py", "git merge main", "python3 aw/aw.py status"):
        assert home.tool("Bash", command=harmless) == {}


@pytest.mark.parametrize("flags", ["--ask --sess s2", "--asked --sess s2", "--ask''ed --sess''ion s2", "--asked --session=s2"])
def test_the_words_of_another_session_are_not_taken(home: Home, flags: str) -> None:
    home.type("aw", WORDS, sid="s2")
    command = "python3 aw/aw.py start %s %s" % (NAME, flags)
    said = home.tool("Bash", command=command)
    if said.get("permissionDecision") != "deny":
        command = said.get("updatedInput", {}).get("command", command)
        assert cli.main(shlex.split(command)[2:], FakeConsole([])) != 0
    assert session.bound(home.root, "s2") is None and session.asked(home.root, "s2") == session.Asked(words=WORDS)


def test_a_tied_session_cannot_take_them_either(coding: Any) -> None:
    home, tree = coding
    assert "--session" in denied(home.tool("Bash", cwd=tree, command="python3 aw/aw.py start %s --asked --session s2" % OTHER))


def test_a_start_that_is_refused_keeps_the_words(home: Home) -> None:
    home.type("aw", WORDS)
    assert home.bash("python3 aw/aw.py start tên-sai --asked")["code"] == 1
    assert session.asked(home.root, "s1") == session.Asked(words=WORDS)


def test_the_name_of_a_work_ties_the_session_to_it(home: Home) -> None:
    tree = work.start(home.git, NAME, "main")
    assert "/aw %s" % NAME in home.type("aw")["reason"]
    assert NAME in home.type("aw", NAME)["systemMessage"]
    assert str(tree) in denied(home.tool("Bash", command="python3 aw/aw.py next"))
    assert session.bound(home.root, "s1") == tree
    assert session.asked(home.root, "s1") is None


def test_the_name_of_another_work_is_no_source_of_this_one(home: Home) -> None:
    tree = home.begin()
    work.start(home.git, OTHER, "main")
    held = home.type("aw", OTHER)
    assert held["decision"] == "block" and "/aw %s" % OTHER in held["reason"] and "phiên khác" in held["reason"], held
    assert home.type("aw", NAME) == home.type("aw")  # its own name asks where it is
    assert session.bound(home.root, "s1") == tree


def test_a_session_with_a_new_id_stays_on_the_work_it_stands_in(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    """`/clear` gives another id and leaves the session where it was."""
    tree = home.begin()
    home.hook("UserPromptSubmit", "new", cwd=str(tree), prompt="làm tiếp đi")
    assert session.bound(home.root, "new") == tree
    assert home.tool("Edit", "new", cwd=tree, file_path=str(home.root / "src/app/x.py"))["permissionDecision"] == "deny"
    home.hook("UserPromptSubmit", "free", prompt="xin chào")
    assert session.bound(home.root, "free") is None
    monkeypatch.setattr(loop, "peek", lambda _: loop.Step("operate", "done", [], ""))
    home.hook("UserPromptSubmit", "late", cwd=str(tree), prompt="việc khác")
    assert session.bound(home.root, "late") is None


# --- a session that is on no work ---------------------------------------------------------------------


def test_a_session_that_is_not_bound_is_left_alone(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    home.begin(sid="s2")
    calls: List[Dict[str, Any]] = [{"tool": "Edit", "file_path": "lib/app.py"}, {"tool": "Bash", "command": "rm -r build && make"}, {"tool": "mcp__x__y"}, {"tool": "WebFetch", "url": "https://x"}]
    for given in calls:
        assert home.tool(**given) == {}, given
    monkeypatch.setattr(claude, "_at_home", lambda *_: 1 / 0)
    assert home.tool("Edit", file_path="lib/app.py") == {}
    assert claude.handle("không phải json", home=True) == "{}"


def shell(home: Home, command: str, given: Dict[str, Any]) -> "subprocess.CompletedProcess[str]":
    sh = shutil.which("sh")
    if sh is None or shutil.which("python3") is None:
        pytest.skip("needs sh and python3")
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(home.root)}
    return subprocess.run([sh, "-c", command], input=json.dumps(given), env=env, capture_output=True, encoding="utf-8")


@pytest.mark.parametrize("wrapper", ["import sys\nsys.exit(1)\n", None])
def test_a_bound_session_stops_when_the_engine_cannot_start(home: Home, wrapper: Any) -> None:
    path = home.root / "aw" / "aw.py"
    path.unlink()
    if wrapper is not None:
        path.write_text(wrapper, encoding="utf-8")
    session.bind(home.root, "s1", NAME, home.root)
    event = {"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {"file_path": "x"}}
    held = shell(home, claude.HOME_GUARD, {**event, "session_id": "s1"})
    assert held.returncode == 2 and "aw" in held.stderr
    for text in ("x", "aw/aw.py", "*", "s1"):  # also when the engine is asked and fails
        free = shell(home, claude.HOME_GUARD, {**event, "session_id": "s2", "tool_input": {"file_path": text}})
        assert free.returncode == 0 and free.stdout == "", free
    session.leave(home.root, "s1")  # no file at all: the pattern of the shell stays as it is written
    assert shell(home, claude.HOME_GUARD, {**event, "session_id": "s2", "tool_input": {"pattern": "*"}}).returncode == 0
    session.bind(home.root, "s1", NAME, home.root)
    for hook in (claude.HOME_PERSON, claude.HOME_ENDS):
        assert shell(home, hook, {"hook_event_name": "Stop", "session_id": "s1"}).returncode == 0
    for sid in ("s1", "s2"):  # what the person typed for the engine is never lost without a word
        for name, code in (("aw", 2), ("aw-approve", 2), ("compact", 0), ("awesome", 0)):
            lost = shell(home, claude.HOME_PERSON, {"hook_event_name": "UserPromptExpansion", "session_id": sid, "command_name": name})
            assert (lost.returncode, "CHƯA ghi gì: engine không chạy được. Chạy `python3 aw/aw.py --version`" in lost.stderr) == (code, code == 2), (name, lost)


def test_a_free_session_does_not_even_start_the_engine(home: Home) -> None:
    ran = home.root / "ran"
    (home.root / "aw" / "aw.py").write_text("import sys\nopen(%r, 'w').close()\nprint(sys.stdin.read())\n" % str(ran), encoding="utf-8")
    event = {"tool_name": "Edit", "tool_input": {"file_path": "x \\n %s ' \"đ"}, "session_id": "s1"}
    assert shell(home, claude.HOME_GUARD, event).stdout == "" and shell(home, claude.HOME_ENDS, event).stdout == ""
    assert not ran.exists()
    session.bind(home.root, "s1", NAME, home.root)
    for hook in (claude.HOME_GUARD, claude.HOME_ENDS):
        assert json.loads(shell(home, hook, event).stdout) == event  # as it came, whatever it holds
    session.leave(home.root, "s1")
    assert shell(home, claude.HOME_GUARD, {**event, "tool_input": {"command": "python3 aw/aw.py next"}}).stdout


# --- a session on a work ------------------------------------------------------------------------------


def test_a_bound_session_is_guarded_from_any_directory(coding: Any) -> None:
    home, tree = coding
    for cwd in (home.root, tree):
        assert home.tool("Edit", cwd=cwd, file_path=str(tree / "lib" / "export.py")) == {}, cwd
        assert "engine giữ" in denied(home.tool("Write", cwd=cwd, file_path=str(tree / "docs" / "aw" / "x.md")))
        assert "ngoài worktree" in denied(home.tool("Edit", cwd=cwd, file_path=str(home.root / "lib" / "export.py")))
        denied(home.tool("Bash", cwd=cwd, command="rm -r lib"))
        denied(home.tool("mcp__x__y", cwd=cwd))
        assert home.tool("Read", cwd=cwd, file_path="/etc/hosts") == {}
        assert home.tool("Bash", cwd=cwd, command="ls") == {}
    denied(home.tool("Edit", file_path="lib/export.py"))  # of the main checkout, by a relative path
    # a command runs where the agent stands: in the main checkout it is told the way in
    told = denied(home.tool("Bash", command="python3 aw/aw.py next"))
    assert "EnterWorktree" in told and str(tree) in told
    said = home.tool("Bash", cwd=tree, command="python3 aw/aw.py next")
    assert said["updatedInput"]["timeout"] == 5400000  # a step may run the tests of the project
    assert home.tool("Edit", sid="s2", file_path="lib/export.py") == {}


def test_the_only_way_in_is_the_worktree_of_the_work(coding: Any) -> None:
    home, tree = coding
    assert home.tool("EnterWorktree", path=str(tree)) == {}
    assert str(tree) in denied(home.tool("EnterWorktree", path=str(home.root)))
    denied(home.tool("EnterWorktree", name="x"))
    assert home.tool("ExitWorktree", cwd=tree, action="keep") == {}
    denied(home.tool("ExitWorktree", cwd=tree, action="remove"))


def test_a_binding_that_cannot_be_read_holds(coding: Any) -> None:
    home, tree = coding
    (home.root / ".aw" / "session" / "s1.json").write_text("{", encoding="utf-8")
    assert "không chạy được" in denied(home.tool("Edit", file_path=str(tree / "lib" / "export.py")))


def test_the_package_and_the_code_work_from_a_bound_session(home: Home) -> None:
    tree = home.begin()
    said = home.type("aw")
    assert "plan" in said["systemMessage"], said  # of the work, not the list of works
    assert "decision" not in home.type("aw", "Chỉ cần lọc theo ngày đặt hàng thôi")
    assert work.current(Git(tree)).read("sources/2.md") is not None
    assert "aw" in home.type("aw-reject", "sai rồi")["reason"]
    assert home.hook("Stop", last_assistant_message="", stop_hook_active=False) == {}


def test_two_sessions_two_works(home: Home) -> None:
    one, two = home.begin(), home.begin(OTHER, "s2", "Sửa lỗi tính thuế ở giỏ hàng")
    assert one != two
    assert "ngoài worktree" in denied(home.tool("Write", sid="s2", cwd=two, file_path=str(one / ".aw" / "draft" / NAME / "x.md"), content="x"))
    home.type("aw", "Tính cả thuế của phí giao hàng", sid="s2")
    assert work.current(Git(one)).read("sources/2.md") is None and work.current(Git(two)).read("sources/2.md") is not None


def test_a_done_work_lets_the_session_go(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    tree = home.begin()
    done = loop.Step("operate", "done", [], "mọi stage đã xong")
    monkeypatch.setattr(loop, "peek", lambda _: done)
    assert "đã xong" in home.type("aw")["reason"] and session.bound(home.root, "s1") == tree
    assert "decision" not in home.type("aw", "Sửa lỗi tính thuế ở giỏ hàng")  # the next work, in the same session
    assert session.bound(home.root, "s1") is None and session.asked(home.root, "s1") is not None
    assert "--asked" in denied(home.tool("Bash", cwd=tree, command="python3 aw/aw.py next"))  # the agent still stands there
    monkeypatch.undo()
    home.monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(home.root))
    monkeypatch.chdir(tree)
    said = home.bash("python3 aw/aw.py start %s --asked" % OTHER, cwd=tree)
    assert said["code"] == 0 and "ExitWorktree" in said["said"], said
    assert session.bound(home.root, "s1") == home.root.parent / "repo.aw" / OTHER


def test_the_last_step_lets_the_session_go(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    tree = home.begin()
    monkeypatch.setattr(loop, "next_step", lambda _: loop.Step("operate", "done", [], "mọi stage đã xong"))
    monkeypatch.chdir(tree)
    assert home.bash("python3 aw/aw.py next", cwd=tree)["code"] == 0
    assert session.bound(home.root, "s1") is None


def test_a_cancelled_work_can_be_taken_up_or_left(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    tree = home.begin()
    monkeypatch.setattr(loop, "peek", lambda _: loop.Step("plan", "cancelled"))
    home.type("aw", "tiếp")
    assert session.bound(home.root, "s1") == tree
    home.type("aw", "Sửa lỗi tính thuế ở giỏ hàng")
    assert session.bound(home.root, "s1") is None


def test_two_hooks_answer_once(home: Home) -> None:
    """The hooks of the worktree did not run beside those of the main checkout in the trial (D-257); a version of Claude
    Code that runs both must not keep the same words twice."""
    tree = home.begin()
    words = "Chỉ cần lọc theo ngày đặt hàng thôi"
    assert home.type("aw", words, home=False) == {} and home.type("aw", words) != {}
    assert work.current(Git(tree)).read("sources/3.md") is None
    assert home.tool("Edit", home=False, file_path="x") == {}
    # and a session opened in the worktree has its own
    home.monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tree))
    assert home.tool("Edit", cwd=tree, file_path="x") == {} and home.type("aw") == {}


# --- the files of the checkout ------------------------------------------------------------------------


def test_the_checkout_has_every_command_a_work_asks_for(home: Home) -> None:
    said: List[str] = [(home.root / ".claude" / "commands" / ("%s.md" % name)).read_text(encoding="utf-8") for name in ("aw", "aw-approve", "aw-reject", "aw-rule")]
    for text in said:
        assert "python3 aw/aw.py next" in text and "EnterWorktree" in text
    settings = json.loads((home.root / claude.SETTINGS).read_text(encoding="utf-8"))
    assert {e: v[0]["hooks"][0]["command"] for e, v in settings["hooks"].items()} == {
        "PreToolUse": claude.HOME_GUARD, "UserPromptExpansion": claude.HOME_PERSON, "UserPromptSubmit": claude.HOME_ENDS, "Stop": claude.HOME_ENDS,
    }
    assert "EnterWorktree" in settings["permissions"]["allow"] and settings["env"]["BASH_MAX_TIMEOUT_MS"] == "5400000"


def test_only_the_main_checkout_ties_sessions(home: Home, tmp_path: Path) -> None:
    other = tmp_path / "other"
    home.git.run("worktree", "add", "-q", "-b", "khac", str(other), "main")
    home.monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(other))
    assert str(home.root) in home.type("aw", WORDS)["reason"]


def test_start_without_words_still_needs_a_target(home: Home) -> None:
    assert cli.main(["start", NAME], FakeConsole([])) == 2
    assert "--target" in home.capsys.readouterr().err
    with pytest.raises(Refused):
        work.current(home.git)
