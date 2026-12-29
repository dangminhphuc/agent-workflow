"""`docs/guide/khi-engine-hong.md` (spec SP13 §5): what the page quotes is what the engine says, and what it tells the
person to run gets the work going again."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import List

import pytest

from aw import guard, judge, loop
from aw.checks import registry
from aw.git import Git

from .checks_data import NAME
from .flow_data import Flow

PAGE = Path(__file__).resolve().parents[2] / "docs" / "guide" / "khi-engine-hong.md"


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def quoted(phrase: str) -> str:
    """`phrase`, once the page is seen to quote it."""
    assert "`%s`" % phrase in PAGE.read_text(encoding="utf-8")
    return phrase


def commands(said: str, *starts: str) -> List[str]:
    """The `git …` commands a message quotes."""
    return [c for c in re.findall(r"`(git [^`]+)`", said) if c.startswith(starts)]


def run(flow: Flow, command: str) -> None:
    subprocess.run(command, shell=True, check=True, cwd=str(flow.tree), capture_output=True)


@pytest.mark.parametrize("name, phrase", [("state.json", "state.json hỏng"), ("approvals.json", "dấu duyệt đã commit")])
def test_a_broken_file_names_the_command_that_brings_it_back(flow: Flow, name: str, phrase: str) -> None:
    flow.to_plan_approved()
    before = flow.next()
    (flow.work.path / name).write_text("{hỏng", encoding="utf-8")
    said = flow.run("next")[1]
    assert quoted(phrase) in said
    (command,) = commands(said, "git checkout HEAD")
    assert command == "git checkout HEAD -- docs/aw/%s/%s" % (NAME, name)
    assert "git checkout HEAD -- docs/aw/<việc>/%s" % name in PAGE.read_text(encoding="utf-8")
    denied = guard.decide("write", "Edit", {"path": str(flow.tree / "src" / "a.py")}, flow.tree)
    assert isinstance(denied, guard.Deny) and (name != "state.json" or command in denied.reason), denied
    run(flow, command)
    assert flow.next() == before


def test_a_file_that_is_not_of_the_work_can_be_put_away(flow: Flow) -> None:
    flow.to_plan_approved()
    (flow.tree / "ghi chú.txt").write_text("của tôi\n", encoding="utf-8")
    step = flow.next()
    said = "\n".join(step["items"])
    assert step["step"] == "fix" and quoted("chỉ được ghi thư mục việc; file đổi ngoài nó") in said
    (command,) = commands(said, "git stash")
    assert command in PAGE.read_text(encoding="utf-8")
    run(flow, command.replace("<file>", "'ghi chú.txt'"))
    assert flow.next()["step"] == "work" and "ghi chú.txt" in flow.git.run("stash", "show", "--include-untracked", "--name-only", "-z", "stash@{0}")


def test_calling_again_for_nothing_ends_with_the_person(flow: Flow) -> None:
    """Nothing is saved between the calls, so no attempt is counted: it used to say `fix` for ever."""
    flow.to_plan_approved()
    (flow.tree / "la.txt").write_text("x\n", encoding="utf-8")
    kinds = [flow.next()["step"] for _ in range(7)]
    assert kinds == ["fix"] * 5 + ["stuck"] * 2
    said = flow.ok("next")
    assert quoted("vẫn y nguyên và không file nào của stage đổi") in said and "la.txt" in said
    commits = flow.git.run("rev-list", "--count", "HEAD")
    assert flow.next()["step"] == "stuck" and flow.git.run("rev-list", "--count", "HEAD") == commits  # nothing more to count
    (flow.tree / "la.txt").unlink()
    assert flow.next()["step"] == "work"  # the cause is gone: no `aw continue` is needed


def test_looking_does_not_count_and_new_words_start_again(flow: Flow) -> None:
    flow.to_plan_approved()
    (flow.tree / "la.txt").write_text("x\n", encoding="utf-8")
    for _ in range(5):
        assert flow.next()["step"] == "fix"
        flow.ok("status")
    assert flow.work.state().failures["INV-017"]["same"] == 5
    (flow.tree / "la-2.txt").write_text("x\n", encoding="utf-8")
    assert flow.next()["step"] == "fix"
    entry = flow.work.state().failures["INV-017"]
    assert (entry["same"], entry["count"]) == (1, 1)


def test_the_person_lets_it_go_on(flow: Flow) -> None:
    flow.to_plan_approved()
    (flow.tree / "la.txt").write_text("x\n", encoding="utf-8")
    while flow.next()["step"] != "stuck":
        pass
    flow.ok("continue", answers=["yes"])
    assert flow.next()["step"] == "fix"


def test_a_judge_that_failed_says_how_to_run_it_again(flow: Flow) -> None:
    flow.judge.broken = True
    flow.to_plan_saved()
    said = flow.ok("next")
    assert quoted("lệnh chấm thoát với mã") in said and "`aw continue`" in said
    flow.judge.broken = False
    assert flow.next()["step"] == "session"  # an answer of the command would throw away what the session does (D-209)
    flow.ok("continue", answers=["yes"])
    assert flow.next()["step"] == "human"


def test_the_other_phrases_of_the_page_are_in_the_engine() -> None:
    source = "".join(Path(m.__file__ or "").read_text(encoding="utf-8") for m in (loop, judge, registry))
    for phrase in ("lệnh chấm chạy quá", "mà vẫn không đạt (trần lỗi"):
        assert quoted(phrase) in source
