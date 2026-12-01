"""`breakdown` and skipped stages in the run loop (spec SP4b1 §5.4, §5.5)."""

from __future__ import annotations

from typing import List, Tuple

import pytest

from aw import approvals
from aw.git import Git

from .checks_data import DESIGN, REQUIREMENTS, TASK_PLAN
from .flow_data import Flow

ESCAPED = "\n## Escaped defect\n- Caused by earlier change: no\n"
SKIPS = "| Stage | Reason |\n|---|---|\n"
BUGFIX = REQUIREMENTS + ESCAPED
BUGFIX_SKIP = REQUIREMENTS.replace(SKIPS, SKIPS + "| design | sửa một dòng |\n") + ESCAPED
HIGH_SKIP = BUGFIX_SKIP.replace("- Proposed risk: normal", "- Proposed risk: high").replace(
    "## No abuse cases\n\nnone", "## No abuse cases\n\nKhông có đường lạm dụng mới."
)
UNDECIDED = TASK_PLAN.replace("- Based on: DEC-1\n", "")
WIDE = UNDECIDED.replace("`src/app/**`", "`src/**`").replace("- Code:", "- Over threshold reason: đổi tên khắp nơi\n- Code:")


@pytest.fixture
def wide_repo(judged_repo: Git) -> Git:
    """31 files under `src/` at the base: one more than the default threshold."""
    names = ["src/m%02d.py" % n for n in range(31)]
    for rel in names:
        path = judged_repo.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x\n")
    judged_repo.commit(names, "mã")
    return judged_repo


@pytest.fixture
def flow(wide_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(wide_repo, monkeypatch, capsys)


def at(flow: Flow) -> Tuple[str, str, List[str]]:
    step = flow.next()
    return step["stage"], step["step"], step["items"]


def implement_is_next(flow: Flow) -> None:
    code, out = flow.run("next")
    assert code == 1 and "implement chưa làm, thuộc lát SP4b2" in out, out


def records(flow: Flow, target: str) -> List[approvals.Record]:
    return [r for r in approvals.load(flow.work.path / "approvals.json") if r.target == target]


def to_require(flow: Flow, requirements: str = REQUIREMENTS, job: str = "feature") -> None:
    assert flow.next()["step"] == "work"
    flow.draft("work-item.md", flow.item_draft(job=job))
    flow.draft("sources/1.md", "Khoá tài khoản sau 5 lần đăng nhập sai.\n\nTài khoản quản trị không bị khoá.\n")
    flow.ok("save", "work-item.md")
    assert at(flow)[:2] == ("plan", "human")
    flow.ok("approve", "work-item", answers=["yes"])
    flow.to_require_saved(requirements)
    assert at(flow) == ("require", "human", ["requirements"])
    flow.ok("approve", "requirements", answers=["yes"])


def to_design_done(flow: Flow) -> None:
    to_require(flow)
    flow.to_design_saved()
    assert at(flow)[:2] == ("design", "human")
    flow.ok("approve", "design", answers=["yes", "yes"])


def test_small_plan_needs_no_person_and_implement_is_next(flow: Flow) -> None:
    to_design_done(flow)
    flow.to_breakdown_saved()
    implement_is_next(flow)
    assert "breakdown-stage" in flow.judge.calls


def test_wide_task_without_a_reason_is_the_agents_to_fix(flow: Flow) -> None:
    to_design_done(flow)
    flow.to_breakdown_saved(TASK_PLAN.replace("`src/app/**`", "`src/**`"))
    step = flow.next()
    assert (step["stage"], step["step"]) == ("breakdown", "fix") and any("CAP-breakdown-04" in i for i in step["items"])


def test_wide_task_waits_for_confirm_and_widening_asks_again(flow: Flow) -> None:
    to_design_done(flow)
    wide = WIDE.replace("- Serves: REQ-1\n", "- Serves: REQ-1\n- Based on: DEC-1\n")
    flow.to_breakdown_saved(wide)
    assert at(flow) == ("breakdown", "human", ["TSK-1"])
    shown = flow.ok("show")
    assert "aw confirm TSK-1" in shown and "31" in shown and "30" in shown and "đổi tên khắp nơi" in shown
    assert "aw reject task-plan" in shown
    code, _ = flow.run("confirm", "TSK-1", answers=["no"])
    assert code == 1 and records(flow, "TSK-1") == []
    out = flow.ok("confirm", "TSK-1", answers=["yes"])
    assert "`src/**`" in out and "31" in out
    implement_is_next(flow)
    flow.draft("task-plan.md", wide.replace("`src/**`", "`src/**`, docs/**"))
    flow.ok("save", "task-plan.md")
    assert at(flow) == ("breakdown", "human", ["TSK-1"])


def test_confirm_is_only_for_a_wide_task(flow: Flow) -> None:
    to_design_done(flow)
    flow.to_breakdown_saved()
    implement_is_next(flow)
    code, out = flow.run("confirm", "TSK-1", answers=["yes"])
    assert code == 1 and "ngưỡng" in out, out
    assert flow.run("confirm", "TSK-9", answers=["yes"])[0] == 1


def test_reject_task_plan_gives_work(flow: Flow) -> None:
    to_design_done(flow)
    flow.to_breakdown_saved(WIDE.replace("- Serves: REQ-1\n", "- Serves: REQ-1\n- Based on: DEC-1\n"))
    flow.next()
    flow.ok("reject", "task-plan", "chia", "nhỏ", "hơn", answers=["yes"])
    step = flow.next()
    assert (step["stage"], step["step"]) == ("breakdown", "work") and "chia nhỏ hơn" in step["items"][0]
    code, out = flow.run("approve", "task-plan", answers=["yes"])
    assert code != 0


def test_reopened_breakdown_closes_when_the_plan_changes(flow: Flow) -> None:
    to_design_done(flow)
    flow.to_breakdown_saved()
    implement_is_next(flow)
    flow.ok("reopen", "breakdown", "--because", "TSK-1", "chia", "lại", answers=["yes"])
    for _ in range(2):
        assert at(flow)[:2] == ("breakdown", "work")
    flow.draft("task-plan.md", TASK_PLAN.replace("Đếm số lần", "Đếm kỹ số lần"))
    flow.ok("save", "task-plan.md")
    implement_is_next(flow)
    assert flow.work.state().reopen == []


def test_bugfix_skipping_design_goes_to_breakdown(flow: Flow) -> None:
    to_require(flow, BUGFIX_SKIP, "bugfix")
    assert at(flow)[:2] == ("breakdown", "work")
    flow.to_breakdown_saved(UNDECIDED)
    implement_is_next(flow)
    code, out = flow.run("reopen", "design", "--because", "Q-1", "x", answers=["yes"])
    assert code == 1 and "require" in out


def test_bugfix_not_recording_the_skip_runs_design(flow: Flow) -> None:
    to_require(flow, BUGFIX, "bugfix")
    assert at(flow)[:2] == ("design", "work")


def test_high_bugfix_cannot_skip_design(flow: Flow) -> None:
    to_require(flow, HIGH_SKIP, "bugfix")
    assert at(flow)[:2] == ("design", "work")


def test_chore_never_runs_design(flow: Flow) -> None:
    to_require(flow, REQUIREMENTS, "chore")
    assert at(flow)[:2] == ("breakdown", "work")
    flow.to_breakdown_saved(UNDECIDED)
    implement_is_next(flow)


def test_skip_after_unapproved_design_explains_the_way_out(flow: Flow) -> None:
    to_require(flow, BUGFIX, "bugfix")
    flow.to_design_saved()
    flow.ok("reopen", "require", "--because", "DEC-1", "bỏ", "thiết", "kế", answers=["yes"])
    assert at(flow)[:2] == ("require", "work")
    flow.draft("requirements.md", BUGFIX_SKIP)
    flow.ok("save", "requirements.md")
    assert at(flow) == ("require", "human", ["requirements"])
    flow.ok("approve", "requirements", answers=["yes"])
    # only the person can clear it: the agent is told to stop, not to fix
    for _ in range(4):
        step = flow.next()
        assert (step["stage"], step["step"], step["items"]) == ("breakdown", "human", ["design"]), step
    shown = flow.ok("show")
    assert "aw approve design" in shown and "aw reopen require" in shown, shown
    out = flow.ok("approve", "design", answers=["yes", "yes"])
    assert "đã bỏ `design`" in out
    flow.to_breakdown_saved(UNDECIDED)
    implement_is_next(flow)


def test_a_skip_that_will_be_refused_is_said_before_requirements_are_approved(flow: Flow) -> None:
    assert flow.next()["step"] == "work"
    flow.draft("work-item.md", flow.item_draft(job="bugfix"))
    flow.draft("sources/1.md", "Khoá tài khoản sau 5 lần đăng nhập sai.\n\nTài khoản quản trị không bị khoá.\n")
    flow.ok("save", "work-item.md")
    flow.next()
    flow.ok("approve", "work-item", answers=["yes"])
    flow.to_require_saved(HIGH_SKIP)
    out = flow.ok("next")
    assert "step: human" in out and "INV-013" in out.split("Báo sớm")[1], out
    assert "không được bỏ `design`" in flow.ok("show")
    assert "không được bỏ `design`" in flow.ok("approve", "requirements", answers=["yes"])


def test_a_skip_that_is_allowed_is_not_warned(flow: Flow) -> None:
    assert flow.next()["step"] == "work"
    flow.draft("work-item.md", flow.item_draft(job="bugfix"))
    flow.draft("sources/1.md", "Khoá tài khoản sau 5 lần đăng nhập sai.\n\nTài khoản quản trị không bị khoá.\n")
    flow.ok("save", "work-item.md")
    flow.next()
    flow.ok("approve", "work-item", answers=["yes"])
    flow.to_require_saved(BUGFIX_SKIP)
    assert "không được bỏ" not in flow.ok("show")


def test_the_agent_is_given_the_reason_a_plan_was_rejected(flow: Flow) -> None:
    to_design_done(flow)
    flow.to_breakdown_saved(WIDE.replace("- Serves: REQ-1\n", "- Serves: REQ-1\n- Based on: DEC-1\n"))
    flow.next()
    flow.ok("reject", "task-plan", "chia", "nhỏ", "hơn", answers=["yes"])
    out = flow.ok("next")
    assert "## Rejection" in out and "chia nhỏ hơn" in out.split("## Rejection")[1].split("\n## ")[0]
    flow.draft("task-plan.md", TASK_PLAN)
    flow.ok("save", "task-plan.md")
    flow.ok("reopen", "breakdown", "--because", "TSK-1", "xem", "lại", answers=["yes"])
    assert "## Rejection" not in flow.ok("next")  # the plan the person rejected is gone
