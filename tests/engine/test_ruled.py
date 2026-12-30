"""What a rule of the person decides in their place: small findings and the marks of what is kept (SP10c Task 3)."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from aw import approvals, commands, gate, kept_records, lessons, loop, pending, review, reviewer, ruled, rules, stats
from aw.approvals import RULE, Record
from aw.checks import Context
from aw.checks.registry import POST, run
from aw.console import Refused
from aw.formats import REQUIREMENTS, REVIEW
from aw.formats.read import parse
from aw.formats.review import DECIDED
from aw.git import Git
from aw.loop import Step
from aw.state import dumps
from aw.store import APPROVALS_FILE, WorkDir, save_files

from .checks_data import NAME
from .conftest import FakeConsole
from .flow_data import Flow
from .test_git import with_origin
from .test_people import FIND, Work
from .test_rules import SMALL, add
from .verify_flow import VerifyFlow, adopt_verify

FIX = "tự quyết: phát hiện nên sửa → sửa"
AGENT = "tự quyết: phát hiện nên sửa → agent chọn"


@pytest.fixture
def at_verify(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Work:
    with_origin(repo, tmp_path)
    return Work(repo, monkeypatch)


def waiting() -> Step:
    return Step("verify", "human", [review.ARTIFACT], "chờ người")


def reported(work: Work, *levels: str) -> None:
    work.report("do-not-merge" if "block" in levels else "merge", *(FIND % (n, level) for n, level in enumerate(levels, 1)))
    work.judged()


def choice(work: Work, ident: str) -> str:
    doc = review.doc(work.ctx(), 1)
    item = doc.item(ident) if doc is not None else None
    assert item is not None
    return item.fields["Choice"]


def ruled_of(ctx: Context) -> List[Record]:
    return [r for r in ctx.records if r.kind == RULE]


def said(ctx: Context) -> str:
    return " | ".join(str(f) for f in ruled.inv_019(ctx, "verify"))


def put_records(work: WorkDir, records: List[Dict[str, Any]]) -> None:
    (work.path / APPROVALS_FILE).write_text(dumps({"format": approvals.FORMAT, "work": work.name, "records": records}), encoding="utf-8")


def bent(work: Work, **change: Any) -> str:
    """What INV-019 says once the newest record of a rule is changed so."""
    before = [r.to_dict() for r in work.ctx().records]
    records = json.loads(json.dumps(before))
    newest = [r for r in records if r["kind"] == RULE][-1]
    for key, value in change.items():
        (newest["rule"] if key in ("line", "words", "number") else newest)[key] = value
    put_records(work.work, records)
    found = said(work.ctx())
    put_records(work.work, before)
    return found


# --- small findings ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("line, value, told, back", [(SMALL, "skip", "bỏ qua", "sửa"), (FIX, "fix", "sửa", "bỏ qua")])
def test_a_small_finding_is_decided_and_told(at_verify: Work, line: str, value: str, told: str, back: str) -> None:
    add(at_verify.repo, line)
    reported(at_verify, "should-fix")
    [text] = ruled.decide(at_verify.work, waiting())
    assert text == "luật 1: FIND-1 %s. Người đổi được: `/aw FIND-1 %s`" % (told, back)
    ctx = at_verify.ctx()
    assert choice(at_verify, "FIND-1") == value and ruled.decide(at_verify.work, waiting()) == []
    [record] = ruled_of(ctx)
    assert record.target == "review-report:FIND-1" and record.by == {"name": "agent, theo luật 1", "email": "none"}
    assert record.extra["rule"]["line"] == line and record.extra["rule"]["words"] == "lời: " + line
    [row] = at_verify.tables()[DECIDED]
    assert (row["Item"], row["Decision"], row["Rule"], row["At"]) == ("FIND-1", value, "1. " + line, record.at)
    assert said(ctx) == "" and reviewer.evaluate(ctx, 1) == [] and at_verify.repo.run("status", "--porcelain", "-uno") == ""


def test_a_blocking_finding_never_is(at_verify: Work) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "block", "should-fix")
    assert [t.split(".")[0] for t in ruled.decide(at_verify.work, waiting())] == ["luật 1: FIND-2 bỏ qua"]
    assert choice(at_verify, "FIND-1") == "none"
    with pytest.raises(Refused, match="không phải phát hiện mức nên sửa"):
        ruled.use(FakeConsole([]), at_verify.work, "FIND-1 skip: không đáng")
    forged = bent(at_verify, target="review-report:FIND-1", digest=_digest(at_verify, "FIND-1"), values={"FIND-1.Choice": "skip"})
    assert "`FIND-1` không có hiệu lực: phát hiện mức chặn" in forged


def _digest(work: Work, ident: str) -> str:
    doc = review.doc(work.ctx(), 1)
    item = doc.item(ident) if doc is not None else None
    assert item is not None
    return review.choice_digest(item)


def test_nothing_is_decided_without_a_rule_or_away_from_the_person(at_verify: Work) -> None:
    reported(at_verify, "should-fix")
    assert ruled.decide(at_verify.work, waiting()) == []
    add(at_verify.repo, SMALL)
    assert ruled.decide(at_verify.work, Step("verify", "work", [], "")) == []
    assert ruled.decide(at_verify.work, Step("implement", "human", [], "")) == [] and choice(at_verify, "FIND-1") == "none"
    rules.drop(at_verify.repo, 1, {"name": "a", "email": "a@example.com"})
    assert ruled.decide(at_verify.work, waiting()) == [] and DECIDED not in at_verify.tables()


def test_a_rule_that_names_a_kind_only_decides_that_kind(at_verify: Work) -> None:
    add(at_verify.repo, "tự quyết: phát hiện nên sửa “loại khác” → bỏ qua")
    reported(at_verify, "should-fix")
    assert ruled.decide(at_verify.work, waiting()) == []
    add(at_verify.repo, FIX)
    assert "luật 2: FIND-1 sửa" in ruled.decide(at_verify.work, waiting())[0]
    assert "chỉ nói về loại phát hiện khác" in bent(at_verify, rule=rules.load(at_verify.repo)[0].to_dict(), values={"FIND-1.Choice": "skip"})


def test_the_word_of_the_person_wins(at_verify: Work) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix", "should-fix")
    commands.set_field(FakeConsole(["yes"]), at_verify.work, "FIND-2", "Choice", "fix")
    assert len(ruled.decide(at_verify.work, waiting())) == 1 and choice(at_verify, "FIND-2") == "fix"
    commands.set_field(FakeConsole(["yes"]), at_verify.work, "FIND-1", "Choice", "fix")
    ctx = at_verify.ctx()
    assert choice(at_verify, "FIND-1") == "fix" and at_verify.tables()[DECIDED] == [] and said(ctx) == ""
    assert ruled.standing(ctx.records) == [] and ruled.decide(at_verify.work, waiting()) == []
    # the agent writes the report again with the choice of the rule: the word of the person stays
    text = (at_verify.work.read(review.path(1)) or "").replace("- Choice: fix", "- Choice: skip", 1)
    assert not save_files(at_verify.work, {review.path(1): text}, "aw: rà lại", keep_drafts=True).ok


def test_the_agent_chooses_with_a_reason(at_verify: Work) -> None:
    add(at_verify.repo, AGENT)
    reported(at_verify, "should-fix", "should-fix")
    assert ruled.decide(at_verify.work, waiting()) == [] and ruled.choices_for_agent(at_verify.ctx()) == ["FIND-1", "FIND-2"]
    step = ruled.for_agent(waiting(), ["FIND-1", "FIND-2"])
    assert (step.kind, step.items) == ("work", ["FIND-1", "FIND-2"]) and "aw rule use <mục> skip: <lý do>" in step.text
    for typed in ("FIND-1 skip", "FIND-1 skip:  ", "FIND-1: vì nhỏ", "FIND-1 skip vì nhỏ", "PHASE-1 skip: nhỏ", "FIND-1 durable: nhỏ"):
        with pytest.raises(Refused):
            ruled.use(FakeConsole([]), at_verify.work, typed)
    assert ruled.use(FakeConsole([]), at_verify.work, "FIND-1 skip: chỉ là | tên biến") == "theo luật 1: `FIND-1` bỏ qua; agent gọi `aw next`"
    ctx = at_verify.ctx()
    assert ruled.choices_for_agent(ctx) == ["FIND-2"] and choice(at_verify, "FIND-1") == "skip" and said(ctx) == ""
    assert at_verify.tables()[DECIDED][0]["Reason"] == "chỉ là / tên biến"
    with pytest.raises(Refused, match="đang chờ chọn"):
        ruled.use(FakeConsole([]), at_verify.work, "FIND-1 fix: đổi ý")


def test_a_reason_that_holds_a_secret_is_not_kept(at_verify: Work) -> None:
    from .test_declaration import fake_secret

    add(at_verify.repo, AGENT)
    reported(at_verify, "should-fix")
    with pytest.raises(Refused, match="không ghi được"):
        ruled.use(FakeConsole([]), at_verify.work, "FIND-1 skip: khoá là " + fake_secret())
    assert choice(at_verify, "FIND-1") == "none" and ruled_of(at_verify.ctx()) == []


def test_use_without_a_rule_is_refused(at_verify: Work) -> None:
    reported(at_verify, "should-fix")
    with pytest.raises(Refused, match="không có luật nào để agent chọn `FIND-1`"):
        ruled.use(FakeConsole([]), at_verify.work, "FIND-1 skip: nhỏ")
    add(at_verify.repo, "uỷ quyền: thiết kế", at_verify.work.name)
    add(at_verify.repo, FIX)  # it decides by itself, the agent has no say
    with pytest.raises(Refused, match="không có luật nào để agent chọn `FIND-1`"):
        ruled.use(FakeConsole([]), at_verify.work, "FIND-1 skip: nhỏ")


def test_the_person_reads_what_was_decided_and_can_turn_it_round(at_verify: Work) -> None:
    add(at_verify.repo, AGENT)
    reported(at_verify, "should-fix", "should-fix")
    ruled.use(FakeConsole([]), at_verify.work, "FIND-1 skip: tên biến thôi")
    commands.set_field(FakeConsole(["yes"]), at_verify.work, "FIND-2", "Choice", "fix")
    ctx = at_verify.ctx()
    found = pending.current(ctx, Step("verify", "human", [review.ARTIFACT], ""))
    assert found is not None
    text = " ".join(" ".join(line.split()) for item in found.items for line in item.lines)
    assert "luật 1 đã chọn bỏ qua: FIND-1 tên vì tên biến thôi; đổi: `/aw FIND-1 sửa`" in text
    assert "bạn đã chọn sửa: FIND-2" in text and "bạn đã chọn bỏ qua" not in text


# --- what counts as the person ------------------------------------------------------------------------------


def test_no_rule_record_counts_as_the_person(at_verify: Work, repo: Git) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    ruled.decide(at_verify.work, waiting())
    ctx = at_verify.ctx()
    [record] = ruled_of(ctx)
    assert RULE not in approvals.KINDS and RULE not in approvals.VALUE_KINDS
    assert approvals.in_force(ctx.records, record.target) is None
    assert approvals.valid(ctx.records, record.target, record.digest) is None
    assert "agent, theo luật" not in gate.text(gate.look(at_verify.work, lambda: at_verify.ctx()))


@pytest.mark.parametrize(
    "target, artifact, values",
    [
        ("requirements", "requirements", {"requirements.Approved risk": "normal"}),
        ("requirements:REQ-1", "requirements", {"REQ-1.Durable": "yes", "REQ-2.Durable": "yes"}),
        ("requirements:REQ-1", "requirements", {"requirements.Approved risk": "normal"}),
        ("design:DEC-1", "requirements", {"REQ-1.Durable": "yes"}),
    ],
)
def test_a_rule_writes_only_the_field_it_names(target: str, artifact: str, values: Dict[str, str]) -> None:
    doc = parse(REQUIREMENTS, "", "requirements.md")[0]
    record = approvals.record(RULE, target, "0" * 64, {"name": "a", "email": "none"}, extra={"artifact": artifact, "values": values})
    assert approvals.human_values([record], doc) == ({"REQ-1.Durable": "yes"} if len(values) == 2 else {})
    by_person = approvals.record("set", target, "0" * 64, {"name": "a", "email": "a@b.c"}, extra={"artifact": "requirements", "values": {"REQ-1.Durable": "none"}})
    assert approvals.human_values([by_person, record], doc) == {"REQ-1.Durable": "none"}


# --- INV-019 ------------------------------------------------------------------------------------------------


def test_inv_019(at_verify: Work) -> None:
    rule = add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    assert said(at_verify.ctx()) == ""
    ruled.decide(at_verify.work, waiting())
    assert said(at_verify.ctx()) == ""
    how = "người quyết lại: `/aw FIND-1 sửa` hay `/aw FIND-1 bỏ qua`"
    cases: List[Tuple[Dict[str, Any], str]] = [
        ({"rule": None}, "không ghi kèm nguyên văn một luật có dấu của người duyệt"),
        ({"line": FIX}, "ở nhánh `aw-records` không có luật nào đúng như luật 1 ghi kèm"),
        ({"words": "lời khác"}, "không có luật nào đúng như"),
        ({"values": {"FIND-1.Choice": "fix"}}, "luật 1 không cho chọn `fix`"),
        ({"values": {}}, "luật 1 không cho chọn `?`"),
        ({"target": "requirements:REQ-1"}, "luật 1 không quyết được mục này"),
        ({"target": "review-report"}, "luật 1 không quyết được mục này"),
    ]
    for change, why in cases:
        found = bent(at_verify, **change)
        assert found.startswith("INV-019: ") and why in found, (change, found)
        assert "`review-report`" in found or "`REQ-1`" in found or how in found, found
    early = json.loads(json.dumps(ruled_of(at_verify.ctx())[0].to_dict()))
    early["at"] = "2020-01-01T00:00:00Z"
    before = [r.to_dict() for r in at_verify.ctx().records]
    put_records(at_verify.work, [r for r in before if r["kind"] != RULE] + [early])
    assert "quyết trước khi có luật %d" % rule.number in said(at_verify.ctx())
    put_records(at_verify.work, before)
    text = (at_verify.work.read(review.path(1)) or "").replace(SMALL, "không có gì")
    at_verify.work.path.joinpath(*review.path(1).split("/")).write_text(text, encoding="utf-8")
    assert "bảng `Decided by rules` của báo cáo không khớp" in said(at_verify.ctx())
    assert [f.code for f in run("verify", POST, at_verify.ctx())[0] if f.code == "INV-019"] == ["INV-019"]
    at_verify.repo.run("update-ref", "-d", "refs/remotes/origin/aw-records")
    at_verify.repo.run("update-ref", "-d", "refs/heads/aw-records")
    assert "không có luật nào đúng như" in said(at_verify.ctx())


def test_a_rule_that_got_another_number_is_still_the_rule(at_verify: Work, monkeypatch: pytest.MonkeyPatch) -> None:
    """As when the rules of two machines that did not know of each other are joined."""
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    ruled.decide(at_verify.work, waiting())
    [rule] = rules.load(at_verify.repo)
    monkeypatch.setattr(rules, "load", lambda git: [dataclasses.replace(rule, number=4)])
    assert said(at_verify.ctx()) == ""


def test_the_rule_of_another_work_does_not_count(at_verify: Work) -> None:
    add(at_verify.repo, SMALL)
    other = add(at_verify.repo, "uỷ quyền: yêu cầu", "2026-01-01-viec-khac")
    reported(at_verify, "should-fix")
    ruled.decide(at_verify.work, waiting())
    assert "là uỷ quyền của việc khác (`2026-01-01-viec-khac`)" in bent(at_verify, rule=other.to_dict())


def test_dropping_a_rule_keeps_what_it_decided(at_verify: Work) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    ruled.decide(at_verify.work, waiting())
    rules.drop(at_verify.repo, 1, {"name": "a", "email": "a@example.com"})
    ctx = at_verify.ctx()
    assert said(ctx) == "" and choice(at_verify, "FIND-1") == "skip" and len(ruled.standing(ctx.records)) == 1
    dropped = rules.load(at_verify.repo)[0].dropped
    assert dropped is not None
    late = approvals.moment(dropped["at"])
    assert late is not None
    assert "quyết sau khi luật 1 đã thu hồi" in bent(at_verify, at=late.replace(year=late.year + 1).strftime("%Y-%m-%dT%H:%M:%SZ"))


def test_rules_that_cannot_be_read_decide_nothing(at_verify: Work, monkeypatch: pytest.MonkeyPatch) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix", "should-fix")
    ruled.decide(at_verify.work, waiting())

    def broken(git: Git) -> List[rules.Rule]:
        raise Refused("rules.json hỏng")

    monkeypatch.setattr(rules, "load", broken)
    assert said(at_verify.ctx()) == "INV-019: rules.json hỏng" and ruled.choices_for_agent(at_verify.ctx()) == []


# --- reports ------------------------------------------------------------------------------------------------


def test_a_report_of_an_older_engine_is_still_read(at_verify: Work) -> None:
    text = at_verify.work.read(review.path(1)) or ""
    assert DECIDED not in text  # nothing was decided: no empty table
    doc, problems = parse(REVIEW, text, review.path(1))
    assert problems == [] and DECIDED not in doc.sections
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    ruled.decide(at_verify.work, waiting())
    again = at_verify.work.read(review.path(1)) or ""
    doc, problems = parse(REVIEW, again, review.path(1))
    assert problems == [] and doc.order.index(DECIDED) >= 0 and len(doc.tables[DECIDED]) == 1


def test_an_agent_cannot_write_the_table(at_verify: Work) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    ruled.decide(at_verify.work, waiting())
    text = (at_verify.work.read(review.path(1)) or "").replace("| skip |", "| fix |")
    assert not save_files(at_verify.work, {review.path(1): text}, "aw: rà lại", keep_drafts=True).ok


def test_the_next_round_lists_what_still_stands(at_verify: Work) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    ruled.decide(at_verify.work, waiting())
    at_verify.write("src/auth/s.py", "def check():\n    return 3\n")
    assert review.open_round(at_verify.ctx()) == 2
    ctx = at_verify.ctx()
    report = review.doc(ctx, 2)
    assert report is not None and [r["Item"] for r in report.tables.get(DECIDED, [])] == ["FIND-1"] and said(ctx) == ""


# --- habits -------------------------------------------------------------------------------------------------


def test_lessons_do_not_count_what_a_rule_chose(at_verify: Work) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix", "should-fix")
    commands.set_field(FakeConsole(["yes"]), at_verify.work, "FIND-2", "Choice", "skip")
    ruled.decide(at_verify.work, waiting())
    assert lessons._choices(at_verify.ctx().records) == {"FIND-2": "skip"}


# --- through the command line -------------------------------------------------------------------------------


@pytest.fixture
def flow(judged_repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    with_origin(judged_repo, tmp_path)
    return Flow(judged_repo, monkeypatch, capsys)


def test_the_agent_marks_what_is_kept_before_the_approval(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved()
    assert not any("rule use" in w for w in flow.next()["warnings"])
    code, out = flow.run("rule", "use", "REQ-1", "durable:", "còn đúng về sau", interactive=False)
    assert code == 1 and "không có luật nào để agent đặt dấu lưu bền" in out
    add(flow.repo, "tự quyết: lưu bền → agent chọn")
    step = flow.next()
    assert step["step"] == "human" and any("`aw rule use REQ-<n> durable: <lý do>`" in w for w in step["warnings"])
    code, out = flow.run("rule", "use", "REQ-1", "durable:", "còn đúng về sau", interactive=False)
    assert code == 0 and "theo luật 1: `REQ-1` lưu bền" in out
    assert "- Durable: yes" in (flow.work.read("requirements.md") or "") and flow.git.dirty() == []
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["requirements"])
    # what the agent saves again keeps it, and the person takes it off
    flow.draft("requirements.md", (flow.work.read("requirements.md") or "").replace("- Durable: yes", "- Durable: no"))
    assert flow.run("save", "requirements.md")[0] == 1
    flow.ok("set", "REQ-1", "Durable", "no", answers=["yes"])
    assert "- Durable: yes" not in (flow.work.read("requirements.md") or "")
    code, out = flow.run("rule", "use", "REQ-1", "durable:", "vẫn nên", interactive=False)
    assert code == 1 and "người đã quyết" in out
    flow.next()
    flow.ok("approve", "requirements", answers=["yes"])
    code, out = flow.run("rule", "use", "REQ-2", "durable:", "vẫn nên", interactive=False)
    assert code == 1 and "`requirements` đã được duyệt" in out


@pytest.mark.parametrize("stage", ["plan", "require", "design"])
def test_the_loop_waits_for_the_person_when_a_rule_spoke_in_their_place(
    flow: Flow, stage: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every record of the person replaced by one of a rule with the same content: nothing is approved."""
    if stage == "plan":
        flow.to_plan_approved()
    elif stage == "require":
        flow.to_require_done()
    else:
        flow.to_design_done()
    records = [r.to_dict() for r in approvals.load(flow.work.path / APPROVALS_FILE)]
    waited = {"plan": "work-item", "require": "requirements", "design": "design"}[stage]
    for record in records:
        if record["target"].startswith(waited):
            record["kind"] = RULE
    put_records(flow.work, records)
    flow.git.commit(["docs/aw/%s/approvals.json" % NAME], "đổi dấu")
    lost = flow.next()
    assert (lost["stage"], lost["step"]) == ("plan", "human") and lost["items"][0].startswith(waited), lost  # a mark is gone
    monkeypatch.setattr(kept_records, "check", lambda *a, **k: ([], None))
    beyond = flow.next()
    assert (beyond["stage"], beyond["step"]) == (stage, "human") and beyond["items"][0].startswith("INV-019: "), beyond
    monkeypatch.setattr(ruled, "inv_019", lambda ctx, stage: [])
    step = flow.next()
    assert step["stage"] == stage and step["step"] in ("human", "stuck"), step


def test_a_decision_that_does_not_hold_waits_for_the_person_not_the_agent(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    flow.to_plan_approved()
    flow.to_require_saved()
    add(flow.repo, "tự quyết: lưu bền → agent chọn")
    flow.next()
    assert flow.run("rule", "use", "REQ-1", "durable:", "còn đúng", interactive=False)[0] == 0
    [rule] = rules.load(flow.repo)
    monkeypatch.setattr(rules, "load", lambda git: [dataclasses.replace(rule, words="lời khác")])  # the branch was edited by hand
    for _ in range(4):  # never counted as a try of the agent
        step = flow.next()
        assert step["step"] == "human" and "người quyết lại: `/aw REQ-1 lưu bền` hay `/aw REQ-1 không lưu bền`" in step["items"][0]
    seen = flow.ok("show", "--package")
    assert "CẦN BẠN LÀM" in seen and "/aw REQ-1 không lưu bền" in seen, seen
    flow.ok("set", "REQ-1", "Durable", "yes", answers=["yes"])
    step = flow.next()
    assert (step["stage"], step["items"]) == ("require", ["requirements"])


@pytest.fixture
def verified(verify_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> VerifyFlow:
    v = adopt_verify(verify_template, tmp_path, monkeypatch, capsys)
    if not v.flow.git.has_origin():
        with_origin(v.flow.repo, tmp_path)
    return v


def test_next_decides_and_tells_then_waits_for_the_report(verified: VerifyFlow) -> None:
    """`FIND-1`, `FIND-2` are of the machine (the scans of the template), `FIND-3` of the review agent."""
    add(verified.flow.repo, SMALL)
    verified.say(finds=FIND % (3, "should-fix") + "\n")
    step = verified.next()
    assert (step["stage"], step["step"]) == ("verify", "human") and not any(i.startswith("aw set FIND") for i in step["items"]), step
    told = ["luật 1: FIND-%d bỏ qua. Người đổi được: `/aw FIND-%d sửa`" % (n, n) for n in (1, 2, 3)]
    assert "review-report" in step["items"] and [w for w in step["warnings"] if w.startswith("luật")] == told
    assert verified.report().count("- Choice: skip") == 3 and verified.flow.git.dirty() == []
    assert not any(w.startswith("luật") for w in verified.next()["warnings"])  # told once; the package keeps telling
    seen = " ".join(verified.flow.ok("show", "--package").split())
    assert "luật 1 đã chọn bỏ qua: FIND-1" in seen and "luật 1 đã chọn bỏ qua: FIND-3" in seen


def test_next_hands_the_agent_what_a_rule_leaves_to_it(verified: VerifyFlow) -> None:
    add(verified.flow.repo, AGENT)
    for _ in range(2):  # asked again, it says the same
        step = verified.next()
        assert (step["stage"], step["step"], step["items"]) == ("verify", "work", ["FIND-1", "FIND-2"]), step
    out = verified.flow.ok("next")
    assert "`aw rule use <mục> skip: <lý do>`" in out and "FIND-1" in out and "FIND-2" in out, out
    for ident in ("FIND-1", "FIND-2"):
        code, out = verified.flow.run("rule", "use", ident, "skip:", "chỉ là mẫu quét", interactive=False)
        assert code == 0, out
    step = verified.next()
    assert step["step"] == "human" and "review-report" in step["items"], step


def test_stats_count_a_rule_apart_from_the_person(at_verify: Work) -> None:
    add(at_verify.repo, SMALL)
    reported(at_verify, "should-fix")
    before = stats.of(at_verify.repo, at_verify.work.name)
    ruled.decide(at_verify.work, waiting())
    after = stats.of(at_verify.repo, at_verify.work.name)
    assert before.ruled == 0 and "luật đã quyết" not in stats.text(before) and "ruled" not in stats.as_json(before)
    assert after.ruled == 1 and after.marks == before.marks and "luật đã quyết 1" in stats.text(after)
    assert stats.as_json(after)["ruled"] == 1
