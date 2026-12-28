"""How a command of the engine is written for whoever is told to run it (D-225)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from aw import person, spelled
from aw.cli import main
from aw.git import Git

from .conftest import FakeConsole
from .flow_data import Flow

SAID = "chạy `aw next` rồi `aw save <file>`; `aw/repo.md` và nhánh `aw/x` giữ nguyên; aw · việc"


def test_only_commands_change(tmp_path: Path) -> None:
    assert spelled.text(SAID, tmp_path) == SAID  # a repo without the wrapper
    (tmp_path / "aw").mkdir()
    (tmp_path / "aw" / "aw.py").write_text("", encoding="utf-8")
    assert spelled.text(SAID, tmp_path) == (
        "chạy `python3 aw/aw.py next` rồi `python3 aw/aw.py save <file>`; `aw/repo.md` và nhánh `aw/x` giữ nguyên; aw · việc"
    )


def with_wrapper(root: Path) -> None:
    (root / "aw").mkdir(exist_ok=True)
    (root / "aw" / "aw.py").write_text("", encoding="utf-8")


def test_what_the_engine_prints_and_refuses(
    declared_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with_wrapper(declared_repo.root)
    monkeypatch.chdir(declared_repo.root)
    console = FakeConsole([])
    assert main(["start", "2026-12-28-thu", "--target", "main"], console) == 0
    assert any("`python3 aw/aw.py next`" in line for line in console.output), console.output
    assert not any("`aw " in line for line in console.output)
    assert main(["next"], console) == 1
    said = capsys.readouterr().err
    assert "`aw " not in said


def test_the_package_shown_is_the_package_compared(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    """The agent prints what `aw show --package` said; the end of its turn compares that text."""
    flow = Flow(judged_repo, monkeypatch, capsys)
    flow.to_plan_approved()
    flow.to_require_saved()
    with_wrapper(flow.work.git.root)
    flow.work.git.exclude("aw/aw.py")
    assert flow.next()["step"] == "human"
    shown = flow.run("show", "--package")[1].strip()
    assert person.stop(flow.work, "```text\n%s\n```" % shown, False, "s1") is None


def test_the_package_of_a_judge_names_the_pinned_engine(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    flow = Flow(judged_repo, monkeypatch, capsys)
    flow.judge.broken = True
    with_wrapper(flow.work.git.root)
    flow.work.git.exclude("aw/aw.py")
    flow.to_plan_saved()
    assert flow.next()["step"] == "session"
    package = (flow.work.git.root / ".aw" / "judge" / flow.work.name / "plan-stage.md").read_text(encoding="utf-8")
    assert "`python3 aw/aw.py save " in package and "`aw save" not in package
