"""The runs of the tests and `test.json` (spec SP4b2 §5.4): at the starting commit, then at the change."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import pytest

from aw import evidence, runner
from aw.git import Git

from .implement_data import RUN_TESTS, commit_tests, declared, implement_context, two_commits


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> List[Any]:
    """Every run of a command of the project (the real one still runs)."""
    seen: List[Any] = []
    real = runner.execute

    def counting(*args: Any, **kwargs: Any) -> Any:
        seen.append(args[2])
        return real(*args, **kwargs)

    monkeypatch.setattr(runner, "execute", counting)
    return seen


def saved(ctx: Any) -> Dict[str, Any]:
    found = evidence.load(ctx, "test")
    assert found is not None
    return found


def test_base_run_is_made_in_a_temporary_tree_and_kept(repo: Git, calls: List[Any]) -> None:
    base, _ = two_commits(repo, {"t::a": "passed", "t::b": "failure"}, {"t::a": "passed"})
    ctx = implement_context(repo, base)
    assert evidence.ensure_base(ctx) is None
    found = saved(ctx)["base"]
    assert found["tests"] == {"t::a": "passed", "t::b": "failure"} and found["commit"] == base
    assert found["broken"] is False and len(calls) == 1
    assert not any("aw-base-" in str(p) for p, _ in repo.worktrees())


def test_base_run_is_reused_when_the_key_is_the_same(repo: Git, calls: List[Any]) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::z": "passed"})
    ctx = implement_context(repo, base)
    assert evidence.ensure_base(ctx) is None and evidence.ensure_base(implement_context(repo, base)) is None
    assert len(calls) == 1


def test_base_run_is_redone_when_the_declaration_changes(repo: Git, calls: List[Any]) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::z": "passed"})
    assert evidence.ensure_base(implement_context(repo, base)) is None
    other = implement_context(repo, base, loaded=declared(Limits="- Max files per task: 5\n- Over-declare ratio: 10\n- Blocking severity: high\n- Failure limit: 3"))
    assert evidence.ensure_base(other) is None
    assert len(calls) == 2


def test_no_base_runs_nothing(repo: Git, calls: List[Any]) -> None:
    ctx = implement_context(repo, None)
    assert evidence.ensure_base(ctx) is None
    assert calls == [] and saved(ctx)["base"]["status"] == "none"


def test_a_broken_base_run_is_said(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"}, {"run_tests.py": "raise SystemExit(5)\n"})
    why = evidence.ensure_base(implement_context(repo, base))
    assert why is not None and "điểm xuất phát" in why
    assert saved(implement_context(repo, base))["base"]["broken"] is True


def test_final_run_is_of_the_current_version(repo: Git) -> None:
    _, change = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::b": "failure"})
    ctx = implement_context(repo, None)
    assert evidence.final(ctx) is False
    evidence.run_final_tests(ctx)
    found = saved(ctx)["change"]
    assert found["commit"] == change and found["tests"] == {"t::a": "passed", "t::b": "failure"}
    assert found["change_version"] == repo.change_version(change)
    assert evidence.final(implement_context(repo, None)) is True
    commit_tests(repo, {"t::a": "passed"}, message="sửa thêm")
    assert evidence.final(implement_context(repo, None)) is False


def test_test_json_holds_no_secret_line(repo: Git) -> None:
    script = "print('password = \"hunter2hunter2xyz\"')\n" + RUN_TESTS
    commit_tests(repo, {"t::a": "passed"}, {"run_tests.py": script})
    ctx = implement_context(repo, None)
    evidence.run_final_tests(ctx)
    assert "hunter2hunter2xyz" not in (ctx.work.read("evidence/test.json") or "")
    assert json.loads(ctx.work.read("evidence/test.json") or "")["format"] == 1
