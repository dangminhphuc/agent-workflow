"""Ways around what a rule of the person may decide, each one closed (SP10c, the review of the whole branch)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, List, Tuple

import pytest

from aw import commands, records, review, reviewer, ruled, rules
from aw.approvals import RULE
from aw.console import Refused
from aw.git import Git
from aw.work import Busy, exclusive

from .checks_data import BY, NAME, REQUIREMENTS
from .conftest import FakeConsole
from .flow_data import SOURCE_TEXT, Flow
from .test_delegated import ALL, approved_so, by_rule, flow  # noqa: F401
from .test_git import copy_clone, with_origin
from .test_loop import EDITED
from .test_people import Work
from .test_ruled import AGENT, FIX, at_verify, choice, reported, said, verified, waiting  # noqa: F401
from .test_rules import SMALL, add
from .verify_flow import VerifyFlow

BLOCK = (
    "## FIND-3 — Khoá sai tài khoản\n- Level: block\n- Location: src/login.py:1\n- Requirement: REQ-1\n- By: agent\n"
    "- Items: none\n- Choice: none\n\nKhoá nhầm tài khoản người khác.\n\n"
)


def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Git, "push", lambda self, local, remote, timeout=120: "mạng đứt")


# --- what the agent wrote must not open a delegation ------------------------------------------------


def with_ticket(flow: Flow, job: str = "feature") -> None:  # noqa: F811
    flow.next()
    flow.draft("work-item.md", flow.item_draft("trusted", job))
    flow.draft("sources/1.md", SOURCE_TEXT)
    flow.ok("save", "work-item.md")


def test_a_label_the_agent_wrote_does_not_open_a_delegation(flow: Flow) -> None:  # noqa: F811
    add(flow.repo, ALL, NAME)
    with_ticket(flow)
    out = flow.ok("next")
    assert "step: human" in out and "luật 1 uỷ quyền duyệt phạm vi, nhưng lần này vẫn chờ người" in out and "nguồn 1" in out
    assert "nhãn tin cậy do agent ghi" in out and by_rule(flow) == []
    flow.ok("approve", "work-item", answers=["yes"])  # the person confirmed the labels: the rest of the rule holds
    flow.to_require_saved()
    assert "luật 1: duyệt thay yêu cầu." in flow.ok("next") and approved_so(flow, "requirements") == "rule"


def test_a_stage_left_out_is_for_the_person(flow: Flow) -> None:  # noqa: F811
    add(flow.repo, "uỷ quyền: yêu cầu", NAME)
    with_ticket(flow, "refactor")
    flow.next()
    flow.ok("approve", "work-item", answers=["yes"])
    skipping = REQUIREMENTS.replace("| Stage | Reason |\n|---|---|\n", "| Stage | Reason |\n|---|---|\n| design | sửa nhỏ |\n")
    assert skipping != REQUIREMENTS
    flow.to_require_saved(skipping)
    out = flow.ok("next")
    assert "step: human" in out and "xin bỏ bước design" in out and by_rule(flow) == []


def test_what_the_person_reopened_waits_for_them(flow: Flow) -> None:  # noqa: F811
    add(flow.repo, "uỷ quyền: yêu cầu", NAME)
    flow.to_plan_approved()
    flow.to_require_saved()
    assert flow.next()["stage"] == "design" and approved_so(flow, "requirements") == "rule"
    flow.ok("reopen", "require", "--because", "REQ-1", "tiêu chí sai", answers=["yes"])
    assert ruled.inv_019(commands.build(flow.work), "require") == []  # what was decided before stands until it changes
    assert flow.next()["step"] == "work"
    flow.draft("requirements.md", EDITED)
    flow.ok("save", "requirements.md")
    out = flow.ok("next")
    assert "step: human" in out and "bạn đã mở lại bước này" in out and approved_so(flow, "requirements") is None


def test_the_agent_may_mark_before_a_rule_approves(flow: Flow) -> None:  # noqa: F811
    add(flow.repo, "tự quyết: lưu bền → agent chọn")
    add(flow.repo, "uỷ quyền: yêu cầu", NAME)
    flow.to_plan_approved()
    flow.to_require_saved()
    out = flow.ok("next")
    assert "step: work" in out and "`aw rule use REQ-<n> durable: <lý do>`" in out and "luật 2 duyệt thay ngay ở lần đó" in out
    assert by_rule(flow) == []
    code, out = flow.run("rule", "use", "REQ-1", "durable:", "còn đúng", interactive=False)
    assert code == 0, out
    assert "luật 2: duyệt thay yêu cầu." in flow.ok("next")  # asked once: the marks do not start it again
    assert "- Durable: yes" in (flow.work.read("requirements.md") or "")


def test_a_delegation_alone_says_nothing_of_marks(flow: Flow) -> None:  # noqa: F811
    add(flow.repo, "uỷ quyền: yêu cầu", NAME)
    flow.to_plan_approved()
    flow.to_require_saved()
    assert "luật 1: duyệt thay yêu cầu." in flow.ok("next")


def test_the_screen_says_when_nobody_else_judges(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    from aw.declaration import Declaration

    said = "lời khai chưa có lệnh chấm: agent tự chấm bài của nó, và phần uỷ quyền thì không ai khác đọc"
    ctx = commands.build(flow.work)
    assert ctx.declaration is not None and ctx.declaration.declaration.judge is not None
    assert said not in ruled.trial(ctx, ALL)
    monkeypatch.setattr(Declaration, "judge", None)
    assert said in ruled.trial(ctx, ALL) and said not in ruled.trial(ctx, SMALL)


# --- findings ---------------------------------------------------------------------------------------


def test_a_finding_the_agent_lowered_is_not_the_agents_to_choose(verified: VerifyFlow) -> None:  # noqa: F811
    f = verified.flow
    add(f.repo, AGENT)
    verified.say(merge="do-not-merge", finds=BLOCK, verdict="| REQ-1 | not-met | code:src/app/a.py#L1-L1 | sai | none |")
    assert verified.next()["items"] == ["FIND-1", "FIND-2"]
    f.draft("review/1.md", verified.report().replace("- Level: block", "- Level: should-fix"))
    f.ok("save", "review/1.md")
    for ident in ("FIND-3", "FIND-1"):  # nothing of a report that no reviewer has read
        code, out = f.run("rule", "use", ident, "skip:", "chỉ là mẫu", interactive=False)
        assert code != 0 and "chưa ai rà" in out, out
    assert "- Choice: skip" not in verified.report() and ruled.decide(f.work, waiting()) == []


def test_choosing_takes_its_turn(at_verify: Work) -> None:  # noqa: F811
    from aw.cli import _rule_use

    add(at_verify.repo, AGENT)
    reported(at_verify, "should-fix")
    with exclusive(at_verify.work, 0.1), pytest.raises(Busy):
        _rule_use(FakeConsole([]), at_verify.work, "FIND-1 skip: nhỏ", 0.1)
    assert choice(at_verify, "FIND-1") == "none"
    assert "theo luật 1" in _rule_use(FakeConsole([]), at_verify.work, "FIND-1 skip: nhỏ", 0.1)


def test_two_rules_that_oppose_each_other_decide_nothing(at_verify: Work, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    other = copy_clone(tmp_path, "other")
    with monkeypatch.context() as patched:
        offline(patched)
        rules.add(at_verify.repo, FIX, "x", None, BY)
    rules.add(other, SMALL, "y", None, BY)
    listed = rules.listing(at_verify.repo)
    assert "luật 1 và luật 2 trái nhau, nên không luật nào quyết; thu hồi một: `/aw-rule bỏ <số>`" in listed
    reported(at_verify, "should-fix")
    assert ruled.decide(at_verify.work, waiting()) == ["luật 1 và luật 2 trái nhau, nên không luật nào quyết; thu hồi một: `/aw-rule bỏ <số>`"]
    assert choice(at_verify, "FIND-1") == "none"
    rules.drop(at_verify.repo, 1, BY)
    assert ruled.decide(at_verify.work, waiting()) == ["luật 2: FIND-1 sửa. Người đổi được: `/aw FIND-1 bỏ qua`"]


def test_a_rule_for_one_kind_goes_before_the_opposed_ones_for_all() -> None:
    def rule(number: int, line: str) -> rules.Rule:
        return rules.Rule(number, rules.DECIDE, rules.meaning(line).line, line, None, {}, "2026-12-01T00:00:00Z", None)

    found = [rule(1, SMALL), rule(2, FIX), rule(3, "tự quyết: phát hiện nên sửa “tên biến” → sửa")]
    one = rules.for_finding(found, "tên biến")
    assert one is not None and one.number == 3 and rules.opposed(found, "tên biến") is None
    assert rules.for_finding(found, "khác") is None
    pair = rules.opposed(found, "khác")
    assert pair is not None and [r.number for r in pair] == [1, 2]


def test_a_rule_dropped_elsewhere_lets_the_agent_choose_nothing(at_verify: Work, tmp_path: Path) -> None:  # noqa: F811
    add(at_verify.repo, AGENT)
    reported(at_verify, "should-fix")
    other = copy_clone(tmp_path, "other")
    records.refresh(other)
    assert rules.drop(other, 1, BY)[1] is None
    with pytest.raises(Refused, match="không có luật nào để agent chọn"):
        ruled.use(FakeConsole([]), at_verify.work, "FIND-1 skip: nhỏ")
    assert choice(at_verify, "FIND-1") == "none"


def test_next_sees_a_rule_dropped_elsewhere_after_it_decided(at_verify: Work, tmp_path: Path) -> None:  # noqa: F811
    """Nothing is left to choose, yet what was chosen after the drop does not hold."""
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    other = copy_clone(tmp_path, "other")
    records.refresh(other)
    assert rules.drop(other, 1, BY)[1] is None
    assert ruled.decide(at_verify.work, waiting()) != [] and said(at_verify.ctx()) == ""  # not heard of here
    assert ruled.renewed(at_verify.work, waiting()) is True
    assert "quyết sau khi luật 1 đã thu hồi" in said(at_verify.ctx())
    assert ruled.renewed(at_verify.work, waiting()) is False


# --- a round keeps its constraints -------------------------------------------------------------------


def test_a_round_keeps_its_constraint_when_the_numbers_change(at_verify: Work, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    other = copy_clone(tmp_path, "other")
    with monkeypatch.context() as patched:
        offline(patched)
        rules.add(at_verify.repo, "ràng buộc: không thêm thư viện mới", "x", None, BY)
    at_verify.write("src/auth/s.py", "def check():\n    return 3\n")
    number = review.open_round(at_verify.ctx())
    rules.add(other, SMALL, "y", None, BY)
    rules.listing(at_verify.repo)  # fetches: the constraint is number 2 now
    told = reviewer.package(at_verify.ctx(), number, []).partition("## Constraints of the person")[2]
    assert told.startswith("\n\n- luật 2: không thêm thư viện mới\n") and "phát hiện nên sửa" not in told.split("\n## ")[0]


# --- a repo without a rule asks nothing of the network -----------------------------------------------


def _asked(monkeypatch: pytest.MonkeyPatch) -> List[Tuple[str, int]]:
    seen: List[Tuple[str, int]] = []
    real = Git._asked

    def asked(self: Git, args: Any, timeout: int) -> Any:
        seen.append((args[0], timeout))
        return real(self, args, timeout)

    monkeypatch.setattr(Git, "_asked", asked)
    return seen


def test_a_repo_without_rules_asks_the_network_nothing_more(
    judged_repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with_origin(judged_repo, tmp_path)
    flow = Flow(judged_repo, monkeypatch, capsys)  # noqa: F811
    flow.to_plan_saved()
    seen = _asked(monkeypatch)
    assert flow.next()["step"] == "human" and seen == []
    add(flow.repo, SMALL)
    seen.clear()
    assert flow.next()["step"] == "human"
    assert seen != [] and max(timeout for _, timeout in seen) <= rules.PATIENCE  # the work is locked meanwhile


def test_the_table_that_does_not_match_says_the_way_out(at_verify: Work) -> None:  # noqa: F811
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    ruled.decide(at_verify.work, waiting())
    path = at_verify.work.path / review.path(1)
    text = path.read_text(encoding="utf-8")
    path.write_text(re.sub(r"\| FIND-1 \| skip \|.*\n", "", text), encoding="utf-8")
    found = said(at_verify.ctx())
    assert "không khớp" in found and "người chọn lại một mục: `/aw FIND-<n> sửa`, `/aw FIND-<n> bỏ qua`" in found
    assert [r.kind for r in at_verify.ctx().records if r.kind == RULE]
