"""The machine checks of `implement` (spec SP4b2 §5.3–5.10)."""

from __future__ import annotations

from typing import List, Optional

from aw import evidence
from aw.checks import Context, Finding, implement
from aw.git import Git

from .checks_data import CHANGE_ROWS
from .implement_data import commit_tests, implement_context, two_commits


def said(findings: List[Finding]) -> str:
    return " | ".join(f.message for f in findings)


def ran(git: Git, base: Optional[str], change: Optional[str] = None) -> Context:
    """A context after the machine ran the tests at the base and at the head (`change` the text of change.md)."""
    ctx = implement_context(git, base, change=change)
    assert evidence.ensure_base(ctx) is None
    evidence.run_final_tests(ctx)
    return implement_context(git, base, change=change)


# --- CAP-implement-02 ------------------------------------------------------------------------------


def test_02_needs_a_run_of_the_change(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::z": "passed"})
    assert "chưa có lượt chạy test" in said(implement.implement_02(implement_context(repo, base)))


def test_02_old_failure_may_stay(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed", "t::b": "failure"}, {"t::a": "passed", "t::b": "failure", "t::c": "passed"})
    assert implement.implement_02(ran(repo, base)) == []


def test_02_a_test_that_passed_and_fails_now_blocks(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "failure"})
    assert "`t::a`" in said(implement.implement_02(ran(repo, base)))


def test_02_a_new_failing_test_blocks(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::n": "error"})
    assert "`t::n`" in said(implement.implement_02(ran(repo, base)))


def test_02_a_lost_test_needs_a_row(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed", "t::b": "passed"}, {"t::a": "passed"})
    assert "`t::b`" in said(implement.implement_02(ran(repo, base)))
    row = [["t::b", "deleted", "không còn dùng"]]
    assert implement.implement_02(ran(repo, base, CHANGE_ROWS(Modified_tests=row))) == []


def test_02_a_row_naming_the_file_covers_its_tests(repo: Git) -> None:
    base, _ = two_commits(repo, {"tests.test_a::x": "passed", "tests.test_a::y": "passed"}, {"tests.test_b::z": "passed"})
    row = [["tests/test_a.py", "deleted", "gộp sang test_b"]]
    assert implement.implement_02(ran(repo, base, CHANGE_ROWS(Modified_tests=row))) == []


def test_02_a_run_before_the_last_commit_is_stale(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::z": "passed"})
    ctx = ran(repo, base)
    commit_tests(repo, {"t::a": "passed", "t::z": "passed", "t::y": "passed"}, message="sửa thêm")
    assert "không phải của phiên bản" in said(implement.implement_02(implement_context(repo, base)))
    assert ctx is not None


def test_02_a_broken_run_blocks(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::z": "passed"})
    commit_tests(repo, {"t::a": "passed"}, {"run_tests.py": "raise SystemExit(4)\n"}, message="hỏng bộ chạy")
    ctx = implement_context(repo, base)
    assert evidence.ensure_base(ctx) is None
    evidence.run_final_tests(ctx)
    assert "hỏng" in said(implement.implement_02(implement_context(repo, base)))
