"""A rule that approves the scope, the needs or the design of one work in the person's place (SP10c Task 4)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, List, Optional

import pytest

from aw import approvals, commands, loop, pending, ruled, rules
from aw.approvals import RULE, Record
from aw.checks import approval_problem, approved_by_rule, implement
from aw.git import Git
from aw.loop import FILE_OF
from aw.store import save_record

from .checks_data import BY, CHANGE_ROWS, NAME, QUESTIONS, REQUIREMENTS
from .flow_data import SOURCE_TEXT, Flow
from .implement_data import implement_context
from .test_checks_change import dep_repo, with_option
from .test_checks_require import ALERT
from .test_loop import BLOCKING, EDITED
from .test_loop_design import CHOOSE_A, CRITIQUE, HIGH, PRESENTED, REST, design, save, to_design
from .test_git import with_origin
from .test_people import Work
from .test_rules import add

ALL = "uỷ quyền: phạm vi, yêu cầu, thiết kế"


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def own_words(flow: Flow, text: str = SOURCE_TEXT) -> None:
    """The work item is saved, and its one source is what the person typed."""
    assert flow.next()["step"] == "work"
    flow.ok("source", "add", NAME, answers=[text.strip(), "."])
    draft = re.sub(r"- Job type: .*", "- Job type: feature", flow.read_draft("work-item.md"))
    flow.draft("work-item.md", "\n".join(line for line in draft.split("\n") if "| TODO | TODO |" not in line))
    flow.ok("save", "work-item.md")


def by_rule(flow: Flow) -> List[Record]:
    return [r for r in commands.build(flow.work).records if r.kind == RULE]


def approved_so(flow: Flow, artifact: str) -> Optional[str]:
    """Who approved `artifact` as it is now."""
    ctx = commands.build(flow.work)
    if approval_problem(ctx, artifact) is not None:
        return None
    return "rule" if approved_by_rule(ctx, artifact) is not None else "person"


def test_a_delegated_package_is_approved_by_the_rule(flow: Flow) -> None:
    add(flow.repo, ALL, NAME)
    own_words(flow)
    out = flow.ok("next")
    assert "luật 1: duyệt thay phạm vi. Người làm lại được: `/aw-reject work-item: <lý do>`" in out and "stage: require" in out
    flow.to_require_saved()
    out = flow.ok("next")
    assert "luật 1: duyệt thay yêu cầu." in out and "stage: design" in out
    flow.to_design_saved()
    out = flow.ok("next")
    assert "luật 1: duyệt thay thiết kế." in out and "stage: breakdown" in out
    assert [r.target for r in by_rule(flow)] == ["work-item", "requirements", "design"]
    assert {approved_so(flow, a) for a in FILE_OF if a in ("work-item", "requirements", "design")} == {"rule"}
    ctx = commands.build(flow.work)
    [_, _, record] = by_rule(flow)
    assert record.by == {"name": "agent, theo luật 1", "email": "none"} and record.extra["rule"]["line"] == ALL
    assert record.parts is not None and "DEC-1" in record.parts and record.digest == flow.work.version("design")
    assert all(ruled.inv_019(ctx, s) == [] for s in ("plan", "require", "design", "verify"))
    assert [line.split(",")[0] for line in ruled.lines(ctx)] == [
        "luật 1 đã duyệt thay phạm vi", "luật 1 đã duyệt thay yêu cầu", "luật 1 đã duyệt thay thiết kế",
    ]
    assert flow.git.run("status", "--porcelain", "-uno") == "" and flow.next()["stage"] == "breakdown"


def untrusted(flow: Flow) -> None:
    flow.to_plan_saved("untrusted")


def masked(flow: Flow) -> None:
    own_words(flow, "Khoá tài khoản {{pii: Nguyễn Văn A}} sau 5 lần đăng nhập sai.")


def at_require(requirements: str, questions: str = QUESTIONS) -> Callable[[Flow], None]:
    def go(flow: Flow) -> None:
        flow.to_plan_approved()
        flow.to_require_saved(requirements, questions)

    return go


@pytest.mark.parametrize(
    "go, artifact, why",
    [
        (untrusted, "work-item", "nguồn 1 do người ngoài viết (không tin cậy)"),
        (masked, "work-item", "nguồn có dữ liệu cá nhân đã che"),
        (at_require(HIGH), "requirements", "việc này rủi ro cao (agent đề xuất: high)"),
        (at_require(REQUIREMENTS, BLOCKING), "requirements", "câu hỏi chặn Q-1 chưa có lời bạn"),
        (at_require(REQUIREMENTS + ALERT), "requirements", "có lời báo ALERT-1 về nguồn đáng ngờ"),
    ],
    ids=["untrusted", "masked", "high", "question", "alert"],
)
def test_each_condition_stops_it(flow: Flow, go: Callable[[Flow], None], artifact: str, why: str) -> None:
    add(flow.repo, "uỷ quyền: phạm vi" if artifact == "work-item" else "uỷ quyền: yêu cầu", NAME)
    go(flow)
    out = flow.ok("next")
    assert "step: human" in out and "luật 1 uỷ quyền duyệt" in out and why in out
    assert by_rule(flow) == [] and approved_so(flow, artifact) is None
    assert why in (ruled.stops(commands.build(flow.work), artifact) or "")


def test_a_source_of_a_stranger_stops_every_package(flow: Flow) -> None:
    add(flow.repo, ALL, NAME)
    flow.to_plan_approved("untrusted")
    flow.to_require_saved()
    out = flow.ok("next")
    assert "step: human" in out and "do người ngoài viết" in out and by_rule(flow) == []
    package = pending.current(commands.build(flow.work), loop.peek(lambda: commands.build(flow.work)))
    assert package is not None and any("! luật 1 uỷ quyền duyệt yêu cầu, nhưng lần này vẫn cần bạn" in line for i in package.items for line in i.lines)


def test_after_a_rejection_the_person_decides(flow: Flow) -> None:
    add(flow.repo, "uỷ quyền: phạm vi, yêu cầu", NAME)
    own_words(flow)
    flow.ok("next")
    flow.to_require_saved()
    assert flow.next()["stage"] == "design" and approved_so(flow, "requirements") == "rule"
    flow.ok("reject", "requirements", "tiêu chí chưa rõ", answers=["yes"])
    assert approved_so(flow, "requirements") is None
    step = flow.next()
    assert (step["stage"], step["step"]) == ("require", "work")
    flow.draft("requirements.md", EDITED)
    flow.ok("save", "requirements.md")
    out = flow.ok("next")
    assert "step: human" in out and "bạn đã từ chối yêu cầu một lần trong việc này" in out
    flow.ok("approve", "requirements", answers=["yes"])
    assert approved_so(flow, "requirements") == "person" and flow.next()["stage"] == "design"


def test_the_first_confirmation_only(flow: Flow) -> None:
    add(flow.repo, "uỷ quyền: phạm vi", NAME)
    own_words(flow)
    assert flow.next()["stage"] == "require" and approved_so(flow, "work-item") == "rule"
    flow.draft("work-item.md", (flow.work.read("work-item.md") or "").replace("Job type: feature", "Job type: refactor"))
    flow.ok("save", "work-item.md")
    out = flow.ok("next")
    assert "step: human" in out and "chỉ thay được lần xác nhận đầu" in out and approved_so(flow, "work-item") is None


def test_the_person_may_approve_what_a_rule_approved(flow: Flow) -> None:
    add(flow.repo, "uỷ quyền: phạm vi", NAME)
    own_words(flow)
    flow.ok("next")
    flow.ok("approve", "work-item", answers=["yes"])
    assert approved_so(flow, "work-item") == "person" and ruled.lines(commands.build(flow.work)) == []


def test_it_holds_in_one_work_only(flow: Flow) -> None:
    add(flow.repo, ALL, "2026-01-01-viec-khac")
    own_words(flow)
    assert flow.next()["step"] == "human" and by_rule(flow) == []


def test_a_rule_taken_back_approves_nothing_more(flow: Flow) -> None:
    add(flow.repo, ALL, NAME)
    own_words(flow)
    flow.ok("next")
    rules.drop(flow.repo, 1, BY)
    flow.to_require_saved()
    step = flow.next()
    assert (step["stage"], step["step"]) == ("require", "human") and approved_so(flow, "work-item") == "rule"


def test_it_ends_with_the_work(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    add(flow.repo, ALL, NAME)
    own_words(flow)
    monkeypatch.setattr(ruled, "_merged", lambda ctx: True)
    assert flow.next()["step"] == "human" and by_rule(flow) == []


def test_a_high_design_is_never_approved_by_a_rule(flow: Flow) -> None:
    add(flow.repo, "uỷ quyền: thiết kế", NAME)
    to_design(flow, HIGH)
    flow.next()
    save(flow, PRESENTED)
    why = "luật 1 uỷ quyền duyệt thiết kế, nhưng lần này vẫn chờ người: việc này rủi ro cao"
    assert why in flow.ok("next")
    flow.ok("choose", "DEC-1", answers=CHOOSE_A)
    flow.next()
    save(flow, design(flow) + CRITIQUE)
    assert why in flow.ok("next")
    flow.ok("confirm", "DEC-1", answers=["yes"])
    flow.next()
    save(flow, design(flow) + REST)
    out = flow.ok("next")
    assert "step: human" in out and why in out and by_rule(flow) == [] and approved_so(flow, "design") is None


def test_an_approval_that_does_not_hold_waits_for_the_person(flow: Flow) -> None:
    """A record of a rule that could not decide this: the work waits at that stage, and the package says why."""
    rule = add(flow.repo, "uỷ quyền: yêu cầu", NAME)
    own_words(flow)
    flow.next()
    ctx = commands.build(flow.work)
    version = flow.work.version("work-item")
    assert version is not None
    assert save_record(flow.work, ruled._record(ctx, rule, "work-item", version, "work-item", {}, "không ai đọc"), "aw: thử").ok
    assert approved_so(flow, "work-item") == "rule"
    out = flow.ok("next")
    why = "luật 1 đã duyệt thay mà không có hiệu lực: luật 1 không quyết được mục này"
    assert "step: human" in out and "stage: plan" in out and "luật 1 không quyết được mục này" in out
    ctx = commands.build(flow.work)
    step = loop.peek(lambda: commands.build(flow.work))
    package = pending.current(ctx, step)
    assert step.items == ["work-item"] and package is not None and "! " + why in package.items[0].lines
    flow.ok("approve", "work-item", answers=["yes"])
    assert approved_so(flow, "work-item") == "person" and flow.next()["stage"] == "require"


def test_a_question_asked_later_takes_back_nothing(flow: Flow) -> None:
    add(flow.repo, ALL, NAME)
    own_words(flow)
    flow.ok("next")
    flow.to_require_saved()
    assert flow.next()["stage"] == "design"
    flow.draft("open-questions.md", BLOCKING)
    flow.ok("save", "open-questions.md")
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["Q-1"])
    assert ruled.inv_019(commands.build(flow.work), "require") == []


def test_the_report_lists_what_a_rule_approved(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with_origin(repo, tmp_path)
    work = Work(repo, monkeypatch)
    rule = add(repo, ALL, NAME)
    ctx = work.ctx()
    version = work.work.version("requirements")
    assert version is not None
    assert save_record(work.work, ruled._record(ctx, rule, "requirements", version, "requirements", {}, "không ai đọc"), "aw: thử").ok
    assert "bảng `Decided by rules`" in " ".join(f.message for f in ruled.inv_019(work.ctx(), "verify"))
    [row] = ruled.rows(work.ctx().records)
    assert (row["Item"], row["Decision"], row["Rule"]) == ("requirements", "approve", "1. " + ALL)


# --- a new dependency is never a rule's to agree to --------------------------------------------------------


def _by_rule(ctx_version: str) -> Record:
    extra = {"rule": {"number": 1, "line": "uỷ quyền: thiết kế"}}
    return approvals.record(RULE, "design", ctx_version, {"name": "agent, theo luật 1", "email": "none"}, extra=extra)


def test_a_new_dependency_of_a_delegated_design_waits_for_the_person(repo: Git) -> None:
    base = dep_repo(repo)
    row = CHANGE_ROWS(New_dependencies=[["requests", "==2.0", "DEC-1"]])
    ctx = implement_context(repo, base, change=row, design=with_option("- Dependencies: Requests, rich"))
    assert implement.deps_waiting(ctx) == []
    version = ctx.work.version("design")
    assert version is not None
    ctx.records = [r for r in ctx.records if r.target != "design"] + [_by_rule(version)]
    assert implement.deps_waiting(ctx) == ["requests"] and implement.implement_09(ctx) == []
    [found] = implement.implement_10(ctx)
    assert "aw confirm dep:requests" in found.message and "người đã duyệt" in found.message
    shown = pending._dependency(ctx, "dep:requests")
    assert "chưa ai đọc" in " ".join(shown.lines)
    why = implement.deps_needing_people(ctx)["requests"][1]
    ctx.records.append(approvals.record("confirm", "dep:requests", implement.dep_digest(ctx.work.name, "requests", "==2.0", why), BY))
    assert implement.deps_waiting(ctx) == [] and implement.implement_10(ctx) == []


