"""`aw lessons` (spec SP20): what the person keeps choosing, told as rules that take effect only by their own word."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import pytest

from aw import approvals, lessons, work
from aw.cli import main
from aw.git import Git
from aw.state import dumps

from .conftest import FakeConsole
from .flow_data import Flow

BY = {"name": "Người Thử", "email": "thu@example.invalid"}
DIGEST = "sha256:" + "b" * 64
SCAN = "Phát hiện quét không chặn của nhóm secret ở src/a%d.py"
FIND = "## FIND-%d — %s\n- Level: %s\n- Location: src/a.py\n- Requirement: none\n- By: %s\n- Items: none\n- Choice: none\n\nChữ.\n"
QUESTIONS = "# Open questions\n\n## Q-1\n- Level: blocking\n- Abuse case: no\n- Assumption: 30 ngày\n- Answer: 1 ngày\n\nGiữ phiên bao lâu?\n"


def mark(kind: str, target: str, at: int, note: Optional[str] = None, **extra: Any) -> Dict[str, Any]:
    found = approvals.record(kind, target, DIGEST, BY, note=note, extra=extra)
    found.at = "2026-01-01T00:00:%02d.000000Z" % at
    return found.to_dict()


def chose(n: int, choice: str, at: int) -> Dict[str, Any]:
    return mark("set", "review-report:FIND-%d" % n, at, artifact="review-report", values={"FIND-%d.Choice" % n: choice})


def add_work(git: Git, name: str, records: List[Dict[str, Any]], finds: str = "", questions: str = "") -> None:
    folder = git.root / "docs" / "aw" / name
    (folder / "review").mkdir(parents=True)
    (folder / "state.json").write_text("{}", encoding="utf-8")
    (folder / "approvals.json").write_text(dumps({"format": approvals.FORMAT, "work": name, "records": records}), encoding="utf-8")
    if finds:
        (folder / "review" / "1.md").write_text("# Review 1\n\n" + finds, encoding="utf-8")
    if questions:
        (folder / "open-questions.md").write_text(questions, encoding="utf-8")
    git.commit([p.relative_to(git.root).as_posix() for p in sorted(folder.rglob("*")) if p.is_file()], name)


def three_works(git: Git, last: str = "skip") -> None:
    for w in range(3):
        finds = "\n".join(FIND % (n, SCAN % n, "should-fix", "machine") for n in (1, 2))
        add_work(git, "2026-01-0%d-viec" % (w + 1), [chose(1, "skip", 1), chose(2, last if w == 2 else "skip", 2)], finds)


def test_a_choice_made_again_and_again_becomes_a_rule_to_propose(repo: Git) -> None:
    three_works(repo)
    found = lessons.read(repo)
    [habit] = found.habits
    assert (found.works, habit.kind, habit.times, habit.works, habit.usual, habit.steady) == (3, "Phát hiện quét không chặn của nhóm secret", 6, 3, "skip", True)
    said = lessons.text(found)
    assert "bỏ qua 6/6 lần, ở 3 việc" in said and "tự quyết: phát hiện nên sửa “Phát hiện quét không chặn của nhóm secret” → bỏ qua" in said
    assert "Chưa điều nào ở đây có hiệu lực" in said
    assert lessons.as_json(found)["habits"][0]["rule"] == lessons.rule(habit)


def test_a_choice_that_wavers_or_stays_in_one_work_is_no_rule(repo: Git) -> None:
    three_works(repo, last="fix")
    [habit] = lessons.read(repo).habits
    assert (habit.times, len(habit.chosen["skip"]), habit.steady) == (6, 5, False)
    said = lessons.text(lessons.read(repo))
    assert "luật đề xuất (tự quyết)" not in said and "khác đi: 2026-01-03-viec: FIND-2" in said


def test_one_work_with_many_findings_is_no_habit(repo: Git) -> None:
    finds = "\n".join(FIND % (n, SCAN % n, "should-fix", "machine") for n in range(1, 9))
    add_work(repo, "2026-01-01-viec", [chose(n, "skip", n) for n in range(1, 9)], finds)
    [habit] = lessons.read(repo).habits
    assert (habit.times, habit.steady) == (8, False)


def test_the_newest_choice_counts_and_what_blocks_is_never_counted(repo: Git) -> None:
    finds = "\n".join([FIND % (1, "Tên khó hiểu", "should-fix", "agent"), FIND % (2, "Mất dữ liệu", "block", "agent")])
    add_work(repo, "2026-01-01-viec", [chose(1, "skip", 9), chose(1, "fix", 3), chose(2, "skip", 4), chose(7, "skip", 5)], finds)
    [habit] = lessons.read(repo).habits
    assert (habit.kind, habit.chosen) == ("phát hiện nên sửa do agent rà nêu", {"skip": [("2026-01-01-viec", "FIND-1")]})


def test_reasons_that_are_nearly_the_same_are_told_once(repo: Git) -> None:
    add_work(repo, "2026-01-01-viec", [
        mark("reject", "work-item", 1, "kéo nhánh đích về (điểm xuất phát b448a3f); đặt Base mới"),
        mark("reject", "work-item", 2, "kéo nhánh đích về (điểm xuất phát b064bbe, bản sửa); đặt Base mới"),
        mark("reject", "design", 3, "kéo nhánh đích về (điểm xuất phát b448a3f); đặt Base mới"),
        mark("reject", "design", 4, "đừng thêm thư viện"),
        mark("reject", "design", 5),
    ])
    found = lessons.read(repo)
    assert [(r.said[:12], len(r.where)) for r in found.rejected] == [("kéo nhánh đí", 2), ("kéo nhánh đí", 1), ("đừng thêm th", 1)]
    said = lessons.text(found)
    assert "2026-01-01-viec: work-item ×2 (gần cùng một lời)" in said and said.endswith("Đặt luật: gõ `/aw-rule <dòng trên>` trong phiên của một việc.")


def test_an_answer_that_was_not_the_assumption(repo: Git) -> None:
    add_work(repo, "2026-01-01-viec", [mark("set", "Q-1", 1, differs="yes"), mark("set", "Q-2", 2, differs="yes")], questions=QUESTIONS)
    add_work(repo, "2026-01-02-viec", [mark("set", "Q-1", 1, differs="no")], questions=QUESTIONS)
    [reason] = lessons.read(repo).corrected
    assert reason.said == "Giữ phiên bao lâu? → giả định: 30 ngày; bạn trả lời: 1 ngày"


def test_what_looks_like_a_secret_is_not_printed(repo: Git) -> None:
    secret = "AKIA" + "ABCDEFGHIJKLMNOP"
    add_work(repo, "2026-01-01-viec", [mark("reject", "design", 1, "bỏ khoá %s đi" % secret)])
    assert secret not in lessons.text(lessons.read(repo)) and "giống secret" in lessons.text(lessons.read(repo))


def test_the_command(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(repo.root)
    console = FakeConsole([], interactive=False)
    assert main(["lessons"], console) == 0 and "đã đọc 0 việc" in console.output[0]
    three_works(repo)
    before = repo.head("HEAD")
    console = FakeConsole([], interactive=False)
    assert main(["lessons", "--json"], console) == 0
    data = json.loads(console.output[0])
    assert (data["format"], data["works"]) == ("aw-lessons/1", 3)
    assert repo.head("HEAD") == before and repo.dirty() == []


def test_the_end_of_a_work_points_at_it_and_never_fails(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    assert lessons.hint(repo) == []
    three_works(repo)
    assert lessons.hint(repo) == ["có 1 lựa chọn bạn lặp lại qua nhiều việc: `aw lessons` in luật đề xuất"]

    def broken(git: Git) -> lessons.Lessons:
        raise ValueError("hỏng")

    monkeypatch.setattr(lessons, "read", broken)
    assert lessons.hint(repo) == []


def test_a_work_from_the_command_line_can_be_read(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    flow = Flow(judged_repo, monkeypatch, capsys)
    flow.to_plan_approved()
    flow.to_require_saved()
    flow.next()
    flow.ok("reject", "requirements", "thiếu", "tài khoản quản trị", answers=["yes"])
    assert "“thiếu tài khoản quản trị”" in flow.ok("lessons")


def test_works_are_read_where_no_branch_is_checked_out(repo: Git) -> None:
    """The CI of a pull request stands on a commit, not on a branch."""
    three_works(repo)
    repo.run("checkout", "-q", "--detach")
    assert [s.name for s in work.status(repo)] == ["2026-01-0%d-viec" % n for n in (1, 2, 3)]
    assert lessons.read(repo).works == 3
