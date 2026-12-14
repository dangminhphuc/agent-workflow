"""The target branch and the gate before a review round (SP4c2 Task 4)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from aw import commands, loop, review, target
from aw.git import Git

from .test_git import commit_files, with_origin
from .verify_flow import VerifyFlow, adopt_verify


@pytest.fixture
def at_verify(verify_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> VerifyFlow:
    return adopt_verify(verify_template, tmp_path, monkeypatch, capsys)


def ctx(v: VerifyFlow) -> Any:
    return commands.build(v.flow.work)


def advance_main(v: VerifyFlow, name: str = "nhánh-đích.txt") -> str:
    """The main repo's `main` goes on by one commit."""
    return commit_files(v.flow.repo, {name: b"x\n"}, "nhánh đích đi tiếp")


def test_name_is_target_of_work_item(at_verify: VerifyFlow) -> None:
    assert target.name(ctx(at_verify)) == "main"


def test_refresh_reads_local_branch_without_origin(at_verify: VerifyFlow) -> None:
    found = target.refresh(ctx(at_verify))
    assert found.head == at_verify.flow.repo.head("main") and found.fetched is False and found.error is None


def test_refresh_without_origin_and_without_branch(at_verify: VerifyFlow) -> None:
    at_verify.flow.repo.run("branch", "-m", "main", "khác")
    found = target.refresh(ctx(at_verify))
    assert found.head is None and "main" in (found.error or "")


def test_refresh_reads_origin_after_fetch(at_verify: VerifyFlow, tmp_path: Path) -> None:
    with_origin(at_verify.flow.repo, tmp_path)
    new = advance_main(at_verify)
    assert at_verify.flow.repo.push("refs/heads/main", "refs/heads/main") is None
    found = target.refresh(ctx(at_verify))
    assert found.fetched is True and found.head == new and found.last_fetch is not None


def test_refresh_offline_uses_old_ref_and_says_when(at_verify: VerifyFlow, tmp_path: Path) -> None:
    with_origin(at_verify.flow.repo, tmp_path)
    assert at_verify.flow.repo.fetch("main") is None
    old = at_verify.flow.repo.head("refs/remotes/origin/main")
    subprocess.run(["git", "-C", str(tmp_path / "origin.git"), "update-ref", "-d", "refs/heads/main"], check=True)
    found = target.refresh(ctx(at_verify))
    assert found.head == old and found.fetched is False and found.error and found.last_fetch is not None


def test_behind_true_when_target_moved(at_verify: VerifyFlow) -> None:
    assert target.behind(ctx(at_verify), target.refresh(ctx(at_verify))) is False
    advance_main(at_verify)
    assert target.behind(ctx(at_verify), target.refresh(ctx(at_verify))) is True


def test_verify_asks_sync_before_opening_round(at_verify: VerifyFlow) -> None:
    advance_main(at_verify)
    step = loop.next_step(commands.factory(at_verify.flow.work))
    assert (step.stage, step.kind) == ("verify", "work") and "aw sync" in step.text, step
    assert review.numbers(ctx(at_verify)) == [] and at_verify.report() == ""


def test_verify_opens_round_when_up_to_date(at_verify: VerifyFlow) -> None:
    found = at_verify.next()
    assert (found["stage"], found["step"]) == ("verify", "human"), found
    assert review.numbers(ctx(at_verify)) == [1]


def test_peek_does_not_fetch(at_verify: VerifyFlow, tmp_path: Path) -> None:
    with_origin(at_verify.flow.repo, tmp_path)
    advance_main(at_verify)
    assert at_verify.flow.repo.push("refs/heads/main", "refs/heads/main") is None
    before = at_verify.flow.repo.head("refs/remotes/origin/main")
    loop.peek(commands.factory(at_verify.flow.work))
    assert at_verify.flow.repo.head("refs/remotes/origin/main") == before
