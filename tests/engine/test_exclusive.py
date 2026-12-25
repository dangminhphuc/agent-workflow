"""One command at a time writes a work: the person typing in a session and the agent running (spec SP10 §5.2)."""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
from pathlib import Path
from typing import Iterator

import pytest

import aw
from aw import person, work
from aw.git import Git
from aw.store import WorkDir

from .checks_data import NAME
from .flow_data import Flow

HOLD = """
import sys, time
from pathlib import Path
from aw.git import Git
from aw.store import WorkDir
from aw.work import exclusive
with exclusive(WorkDir(Git(Path(sys.argv[1])), sys.argv[2]), 5):
    print("held", flush=True)
    time.sleep(120)
"""


@contextlib.contextmanager
def held_by_a_child(item: WorkDir) -> Iterator["subprocess.Popen[bytes]"]:
    env = dict(os.environ, PYTHONPATH=str(Path(aw.__file__).parents[1]))
    child = subprocess.Popen([sys.executable, "-c", HOLD, str(item.git.root), item.name], stdout=subprocess.PIPE, env=env)
    try:
        assert child.stdout is not None and child.stdout.readline().strip() == b"held"
        yield child
    finally:
        child.kill()
        child.communicate()


@pytest.fixture
def item(repo: Git) -> WorkDir:
    return WorkDir(repo, NAME)


def test_the_second_waits_then_gives_up(item: WorkDir) -> None:
    with held_by_a_child(item), pytest.raises(work.Busy, match="đang có một lệnh `aw` khác"):
        with work.exclusive(item, 0.2):
            pass


def test_a_killed_holder_leaves_no_lock(item: WorkDir) -> None:
    with held_by_a_child(item) as child:
        child.kill()
        child.wait()
        with work.exclusive(item, 5):
            pass
    with work.exclusive(item, 0), pytest.raises(work.Busy):  # held once: the same process cannot take it again
        with work.exclusive(item, 0):
            pass


def test_a_person_typing_while_the_agent_works_is_told_so(item: WorkDir, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(person, "WAIT", 0.2)
    with held_by_a_child(item):
        found = person.command(item, "aw", "Q-1 30 phút", "/aw Q-1 30 phút", "s1")
        assert found == person.Answer(False, "aw · CHƯA ghi: agent đang chạy một lệnh. Bấm Esc rồi gõ lại: /aw Q-1 30 phút")
        key = "ghp_" + "a1B2c3D4e5" * 4
        found = person.command(item, "aw", "Q-1 " + key, "/aw Q-1 " + key, "s1")
        assert not found.go_on and key not in found.text


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


@pytest.mark.parametrize(
    "argv",
    [
        ("next",),
        ("save", "work-item.md"),
        ("task", "start"),
        ("task", "done"),
        ("task", "record", "TSK-1"),
        ("sync",),
        ("redo", "add", "REQ-1", "lý do"),
        ("reopen", "require", "--because", "REQ-1", "lý do"),
        ("repro", "test:a.py::b"),
        ("exception", "add", "REQ-1", "lý do"),
        ("approve", "work-item"),
        ("confirm", "DEC-1"),
        ("reject", "work-item", "lý do"),
        ("set", "head", "Risk", "high"),
        ("answer", "Q-1"),
        ("accept",),
        ("continue",),
        ("source", "add", "2026-11-30-khoa-tai-khoan"),
    ],
    ids=lambda argv: " ".join(argv[:2]),
)
def test_what_writes_waits(flow: Flow, monkeypatch: pytest.MonkeyPatch, argv: "tuple[str, ...]") -> None:
    monkeypatch.setattr(work, "LOCK_WAIT", 0)
    with held_by_a_child(flow.work):
        code, out = flow.run(*argv)
    assert code == 1 and "đang có một lệnh `aw` khác" in out, out


@pytest.mark.parametrize("argv", [("show",), ("status",), ("knowledge", "README.md")], ids=lambda argv: argv[0])
def test_reading_does_not_wait(flow: Flow, monkeypatch: pytest.MonkeyPatch, argv: "tuple[str, ...]") -> None:
    monkeypatch.setattr(work, "LOCK_WAIT", 60)
    with held_by_a_child(flow.work):
        code, out = flow.run(*argv)
    assert code == 0, out


# --- the person at a terminal: the lock is not held while they type ----------------------------------


def test_after_typing_the_lock_is_taken_again(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    """While a person reads and types the agent goes on (test_cli.py: what it saved meanwhile is not
    written over). What they typed is then checked and written under the lock."""
    monkeypatch.setattr(work, "LOCK_WAIT", 0)
    flow.to_plan_saved()
    assert flow.next()["step"] == "human"
    with contextlib.ExitStack() as stack:  # a holder that starts while the person types and stays
        def hold() -> None:
            stack.enter_context(held_by_a_child(flow.work))

        code, out = flow.run("approve", "work-item", answers=["yes"], while_typing={"Gõ yes": hold})
    assert code == 1 and "đang có một lệnh `aw` khác" in out, out
    assert not (flow.work.path / "approvals.json").exists()
    flow.ok("approve", "work-item", answers=["yes"])  # the holder is gone
