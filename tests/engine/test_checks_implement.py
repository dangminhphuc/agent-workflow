"""The machine checks of `implement` (spec SP4b2 §5.3–5.10)."""

from __future__ import annotations

from typing import List, Optional

from aw import evidence
from aw.checks import Context, Finding, implement
from aw.git import Git

from .checks_data import CHANGE_ROWS
from .implement_data import commit_tests, declared, implement_context, two_commits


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


# --- CAP-implement-05, 06, 07, 08 ------------------------------------------------------------------

from .implement_data import SCANS_OFF, TOKEN, scanned  # noqa: E402


def secured(git: Git, base: Optional[str], **sections: str) -> Context:
    """A context after the machine scanned the head against the base."""
    ctx = scanned(git, base, **sections)
    evidence.run_final_security(ctx)
    return scanned(git, base, **sections)


def test_05_needs_the_scan(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    assert "chưa có kết quả quét" in said(implement.implement_05(scanned(repo, base)))


def test_05_a_new_secret_blocks_and_a_clean_change_passes(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    assert implement.implement_05(secured(repo, base)) == []
    commit_tests(repo, {"t::a": "passed"}, {"src/leak.py": 'TOKEN = "%s"\n' % TOKEN}, message="rò")
    found = implement.implement_05(secured(repo, base))
    assert "src/leak.py" in said(found) and TOKEN not in said(found)


def test_05_a_group_with_no_command_blocks_unless_disabled(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    nothing = declared(Security_scans="default")  # turns nothing off and declares no command
    ctx = implement_context(repo, base, loaded=nothing)
    evidence.run_final_security(ctx)
    found = said(implement.implement_05(implement_context(repo, base, loaded=nothing)))
    assert "sast" in found and "chưa khai lệnh" in found and "group:sast" in found


def test_05_old_secret_in_an_untouched_file_is_only_recorded(repo: Git) -> None:
    commit_tests(repo, {"t::a": "passed"}, {"src/old.py": 'TOKEN = "%s"\n' % TOKEN}, message="cũ")
    base = repo.head("HEAD")
    commit_tests(repo, {"t::a": "passed"}, {"src/other.py": "x = 1\n"}, message="đổi")
    assert implement.implement_05(secured(repo, base)) == []


def test_06_a_new_rule_violation_blocks_and_an_old_one_is_recorded(repo: Git) -> None:
    import shlex
    import sys

    rule = "| Name | Rule | Command |\n|---|---|---|\n| layers | không gọi ngược | `%s check.py` |" % shlex.quote(sys.executable)
    script = "import pathlib\nfor f in sorted(pathlib.Path('src').glob('*.py')):\n    for n, l in enumerate(f.read_text().splitlines(), 1):\n        if 'BAD' in l:\n            print('%s:%d: gọi ngược' % (f.as_posix(), n))\n"
    commit_tests(repo, {"t::a": "passed"}, {"check.py": script, "src/old.py": "x = 'BAD'\n"}, message="cũ")
    base = repo.head("HEAD")
    assert implement.implement_06(secured(repo, base, Repository_rules=rule)) == []
    commit_tests(repo, {"t::a": "passed"}, {"src/new.py": "y = 'BAD'\n"}, message="mới")
    found = implement.implement_06(secured(repo, base, Repository_rules=rule))
    assert "src/new.py" in said(found) and "src/old.py" not in said(found)


def test_06_a_rule_that_cannot_run_blocks(repo: Git) -> None:
    rule = "| Name | Rule | Command |\n|---|---|---|\n| layers | gì đó | `no-such-program-aw` |"
    base = commit_tests(repo, {"t::a": "passed"})
    found = implement.implement_06(secured(repo, base, Repository_rules=rule))
    assert "layers" in said(found) and "không chạy được" in said(found)


def test_07_new_suppression_needs_row(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    commit_tests(repo, {"t::a": "passed"}, {"src/q.py": "a = 1\nb = eval(x)  # nosec\n"}, message="tắt")
    assert "src/q.py" in said(implement.implement_07(implement_context(repo, base)))
    row = [["code:src/q.py#L2", "không dùng với dữ liệu ngoài"]]
    assert implement.implement_07(implement_context(repo, base, change=CHANGE_ROWS(Suppressions=row))) == []
    blank = [["code:src/q.py#L2", " "]]
    assert implement.implement_07(implement_context(repo, base, change=CHANGE_ROWS(Suppressions=blank))) != []


def test_08_reputation_with_no_commands_blocks_unless_off(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    ctx = implement_context(repo, base, loaded=declared(Security_scans="default"))  # on, and neither `list` nor `check`
    evidence.run_final_security(ctx)
    found = said(implement.implement_08(ctx))
    assert "group:reputation" in found and "chưa khai lệnh" in found
    off = scanned(repo, base)  # off with a reason
    evidence.run_final_security(off)
    assert implement.implement_08(off) == []
    assert SCANS_OFF
