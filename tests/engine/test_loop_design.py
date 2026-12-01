"""`design` in the run loop and the person's commands on it (spec SP4b1 §5.2, §5.3)."""

from __future__ import annotations

from typing import List, Optional

import pytest

from aw import approvals
from aw.git import Git

from .checks_data import DESIGN, OPTION_B, QUESTIONS, REQUIREMENTS
from .flow_data import Flow

HIGH = REQUIREMENTS.replace("- Proposed risk: normal", "- Proposed risk: high").replace(
    "## No abuse cases\n\nnone", "## No abuse cases\n\nKhông có đường lạm dụng mới."
)
NORMAL = HIGH.replace("- Proposed risk: high", "- Proposed risk: normal")
BLOCKING = QUESTIONS.replace("- Level: non-blocking", "- Level: blocking")
PRESENTED = DESIGN.split("## DES-1")[0].replace("- Chosen: A", "- Chosen: none")
CRITIQUE = "\n### Critique\nThêm một lần ghi mỗi lần sai.\n"
REST = """
## DES-1 — Khoá tài khoản
- Serves: REQ-1

Sau lần sai thứ năm, đặt cờ khoá cho tài khoản.

## Trust boundaries

### Entry points
- biểu mẫu đăng nhập

### Authorization
none

### Sensitive data
- mật khẩu

### Crossings
- biểu mẫu đăng nhập — kiểm độ dài và giới hạn số lần
"""
NO_DECISION = """# Design

## Existing code

none

## Knowledge

none

## DES-1 — Khoá tài khoản
- Serves: REQ-1

Đặt cờ khoá.
"""
CHOOSE_A = ["A", "cần giữ qua lần khởi động lại", "và dễ kiểm", "", "yes"]


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def records(flow: Flow, target: Optional[str] = None) -> List[approvals.Record]:
    found = approvals.load(flow.work.path / "approvals.json")
    return [r for r in found if target is None or r.target == target]


def design(flow: Flow) -> str:
    return flow.work.read("design.md") or ""


def save(flow: Flow, text: str) -> None:
    flow.draft("design.md", text)
    flow.ok("save", "design.md")


def at(flow: Flow) -> "tuple[str, str, List[str]]":
    step = flow.next()
    return step["stage"], step["step"], step["items"]


def breakdown_is_next(flow: Flow) -> None:
    step = flow.next()
    assert (step["stage"], step["step"]) == ("breakdown", "work"), step


def to_design(flow: Flow, requirements: str) -> None:
    flow.to_plan_approved()
    flow.to_require_saved(requirements)
    assert at(flow) == ("require", "human", ["requirements"])
    flow.ok("approve", "requirements", answers=["yes"])


# --- a normal job -------------------------------------------------------------------------------------


def test_normal_design_approved_then_breakdown_is_next(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    assert at(flow) == ("design", "human", ["DEC-1", "design"])
    shown = flow.ok("show")
    assert "aw approve design" in shown and "aw set DEC-1 Durable yes" in shown and "aw choose" not in shown
    out = flow.ok("approve", "design", answers=["yes", "yes"])
    assert "## DEC-1" in out
    assert [r.kind for r in records(flow, "DEC-1")] == ["confirm"]
    assert [r.kind for r in records(flow, "design")] == ["approve"]
    breakdown_is_next(flow)


def test_approve_design_stops_at_a_refused_decision(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    flow.next()
    code, _ = flow.run("approve", "design", answers=["no"])
    assert code == 1 and records(flow, "DEC-1") == [] and records(flow, "design") == []
    code, _ = flow.run("approve", "design", answers=["yes", "no"])
    assert code == 1 and len(records(flow, "DEC-1")) == 1 and records(flow, "design") == []
    assert at(flow) == ("design", "human", ["design"])
    flow.ok("approve", "design", answers=["yes"])
    breakdown_is_next(flow)


def test_design_without_decisions_still_needs_approval(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved(NO_DECISION)
    assert at(flow) == ("design", "human", ["design"])
    flow.ok("approve", "design", answers=["yes"])
    breakdown_is_next(flow)


def test_reject_design_gives_work_with_the_reason(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    flow.next()
    flow.ok("reject", "design", "thiếu", "phương", "án", answers=["yes"])
    step = flow.next()
    assert (step["stage"], step["step"]) == ("design", "work")
    assert "thiếu phương án" in step["items"][0]


def test_normal_job_has_nothing_to_choose_or_confirm(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    flow.next()
    for argv in (["choose", "DEC-1"], ["confirm", "DEC-1"]):
        code, out = flow.run(*argv, answers=CHOOSE_A)
        assert code == 1 and "high" in out, out
    assert records(flow, "DEC-1") == []


def test_set_durable_keeps_the_confirm(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    flow.next()
    flow.run("approve", "design", answers=["yes", "no"])
    flow.ok("set", "DEC-1", "Durable", "yes", answers=["yes"])
    assert "- Durable: yes" in design(flow)
    assert records(flow)[-1].target == "design:DEC-1"
    assert at(flow) == ("design", "human", ["design"])
    # the agent cannot take the mark back
    flow.draft("design.md", DESIGN)
    code, out = flow.run("save", "design.md")
    assert code == 1 and "Durable" in out
    flow.ok("approve", "design", answers=["yes"])
    breakdown_is_next(flow)


def test_late_answer_matching_assumption_does_not_rebuild_design(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    flow.next()
    flow.ok("answer", "Q-1", answers=["đúng như giả định", "no", "yes"])
    assert at(flow) == ("design", "human", ["DEC-1", "design"])


def test_answer_during_design_that_differs_reopens_require(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    flow.next()
    out = flow.ok("answer", "Q-1", answers=["15 phút", "yes", "yes"])
    assert "`require` được mở lại" in out
    assert at(flow)[:2] == ("require", "work")


# --- a high job ---------------------------------------------------------------------------------------


def test_high_design_walks_the_four_steps(flow: Flow) -> None:
    to_design(flow, HIGH)
    step = flow.next()
    assert (step["stage"], step["step"]) == ("design", "work")
    assert "không đề xuất, không xếp hạng" in flow.ok("next")
    save(flow, PRESENTED)

    assert at(flow) == ("design", "human", ["DEC-1"])
    shown = flow.ok("show")
    assert "aw choose DEC-1" in shown and "### Option B" in shown and "aw approve design" not in shown
    judged = list(flow.judge.calls)
    for argv in (["approve", "design"], ["confirm", "DEC-1"]):
        code, out = flow.run(*argv, answers=["yes"])
        assert code == 1 and "aw choose DEC-1" in out, out

    out = flow.ok("choose", "DEC-1", answers=CHOOSE_A)
    assert "### Option A" in out
    assert "- Chosen: A" in design(flow) and "### Reason\ncần giữ qua lần khởi động lại\nvà dễ kiểm" in design(flow)
    mark = records(flow, "DEC-1:choice")[-1]
    assert (mark.kind, mark.extra["values"]["DEC-1.Chosen"]) == ("set", "A")
    assert at(flow)[:2] == ("design", "work")
    assert flow.judge.calls == judged  # nothing judged before the four steps are walked

    save(flow, design(flow) + CRITIQUE)
    assert at(flow) == ("design", "human", ["DEC-1"])
    shown = flow.ok("show")
    assert "aw confirm DEC-1" in shown and "aw choose DEC-1" in shown and "Thêm một lần ghi" in shown
    flow.ok("confirm", "DEC-1", answers=["yes"])
    code, out = flow.run("confirm", "DEC-1", answers=["yes"])
    assert code == 0 and "đã" in out

    assert at(flow)[:2] == ("design", "work")
    save(flow, design(flow) + REST)
    assert at(flow) == ("design", "human", ["design"])
    assert "design-stage" in flow.judge.calls
    flow.ok("approve", "design", answers=["yes"])
    breakdown_is_next(flow)


def test_choosing_again_drops_the_critique_and_asks_for_a_new_one(flow: Flow) -> None:
    to_design(flow, HIGH)
    flow.to_design_saved(PRESENTED)
    flow.ok("choose", "DEC-1", answers=CHOOSE_A)
    save(flow, design(flow) + CRITIQUE)
    assert at(flow) == ("design", "human", ["DEC-1"])
    out = flow.ok("choose", "DEC-1", answers=["B", "đổi ý", "", "yes"])
    assert "Thêm một lần ghi" not in out  # the choice is made without the critique in front
    text = design(flow)
    assert "- Chosen: B" in text and "### Reason\nđổi ý" in text and "Critique" not in text
    assert at(flow)[:2] == ("design", "work")


@pytest.mark.parametrize(
    "answers",
    [["Z"], ["A", ""], ["A", "### Critique", "A tốt", "", "yes"], ["A", "lý do", "", "no"], ["A", "<!-- ẩn -->", "", "yes"]],
)
def test_choose_refuses_and_writes_nothing(flow: Flow, answers: List[str]) -> None:
    to_design(flow, HIGH)
    flow.to_design_saved(PRESENTED)
    head = flow.git.head("HEAD")
    code, out = flow.run("choose", "DEC-1", answers=answers)
    assert code == 1, out
    assert flow.git.head("HEAD") == head and records(flow, "DEC-1:choice") == []
    assert "- Chosen: none" in design(flow)


def test_choose_needs_a_terminal_and_a_decision(flow: Flow) -> None:
    to_design(flow, HIGH)
    code, out = flow.run("choose", "DEC-1", answers=CHOOSE_A)  # nothing saved yet
    assert code == 1 and records(flow, "DEC-1:choice") == [], out
    flow.to_design_saved(PRESENTED)
    assert flow.run("choose", "DEC-1", answers=CHOOSE_A, interactive=False)[0] == 1
    assert flow.run("choose", "DEC-9", answers=CHOOSE_A)[0] == 1
    assert records(flow, "DEC-1:choice") == []


def test_the_draft_gets_the_choice_too(flow: Flow) -> None:
    to_design(flow, HIGH)
    flow.to_design_saved(PRESENTED)
    flow.draft("design.md", PRESENTED + REST)
    flow.ok("choose", "DEC-1", answers=CHOOSE_A)
    draft = flow.read_draft("design.md")
    assert "- Chosen: A" in draft and "### Reason" in draft and "## DES-1" in draft
    flow.ok("save", "design.md")


def test_changing_a_chosen_decision_goes_back_to_choosing(flow: Flow) -> None:
    to_design(flow, HIGH)
    flow.to_design_saved(PRESENTED)
    flow.ok("choose", "DEC-1", answers=CHOOSE_A)
    save(flow, PRESENTED.replace("thêm một cột", "thêm hai cột"))
    assert at(flow) == ("design", "human", ["DEC-1"])
    assert "aw choose DEC-1" in flow.ok("show")


def test_risk_raised_to_high_does_not_count_the_agents_choice(flow: Flow) -> None:
    to_design(flow, NORMAL)
    flow.to_design_saved()
    assert at(flow) == ("design", "human", ["DEC-1", "design"])
    flow.ok("set", "head", "Risk", "high", answers=["yes"])
    assert at(flow) == ("require", "human", ["requirements"])
    flow.ok("approve", "requirements", answers=["yes"])
    assert at(flow)[:2] == ("design", "work")
    flow.draft("design.md", DESIGN)
    code, out = flow.run("save", "design.md")
    assert code == 1 and "chỉ người chọn" in out, out
    save(flow, PRESENTED)
    assert at(flow) == ("design", "human", ["DEC-1"])


# --- found by the final review ------------------------------------------------------------------------

@pytest.mark.parametrize(
    "old, new",
    [(OPTION_B, ""), ("- Serves: REQ-1\n- Chosen", "- Serves: REQ-9\n- Chosen")],
)
def test_a_high_decision_the_person_cannot_act_on_goes_back_to_the_agent(flow: Flow, old: str, new: str) -> None:
    to_design(flow, HIGH)
    assert old in PRESENTED
    flow.to_design_saved(PRESENTED.replace(old, new, 1))
    step = flow.next()
    assert step["step"] == "work" and any("DEC-1" in i for i in step["items"]), step
    code, out = flow.run("choose", "DEC-1", answers=["A", "x", "", "yes"])
    assert code == 1 and "aw next" in out, out


def test_the_person_sees_the_text_of_a_decision_they_mark(flow: Flow) -> None:
    to_design(flow, HIGH)
    prose = "Chữ nằm ngay dưới tiêu đề quyết định."
    presented = PRESENTED.replace("\n### Problem\n", "\n%s\n\n### Problem\n" % prose, 1)
    assert prose in presented
    flow.to_design_saved(presented)
    assert flow.next()["step"] == "human"
    assert prose in flow.ok("show")
    assert prose in flow.ok("choose", "DEC-1", answers=["A", "cần giữ", "", "yes"])
    flow.next()
    flow.draft("design.md", design(flow) + CRITIQUE)
    flow.ok("save", "design.md")
    assert prose in flow.ok("confirm", "DEC-1", answers=["yes"])
