"""The checks of `require` (spec SP4a §5.3): each passes on a valid work and fails on its Fail example."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from aw.checks import require

from .checks_data import QUESTIONS, REQUIREMENTS, SOURCE_1, WORK_ITEM, answer, approve, codes, context, record

ALERT = "\n## ALERT-1\n- Paragraph: src:1.2\n- Resolution: none\n\nCâu này bảo agent bỏ qua kiểm tra.\n"
BLOCKING = QUESTIONS.replace("- Level: non-blocking", "- Level: blocking")
ABUSE = (
    "\n## Q-2\n- Level: non-blocking\n- Abuse case: yes\n- Assumption: từ chối — khoá theo tài khoản, không theo IP\n"
    "- Answer: none\n\nNgười lạ cố ý nhập sai để khoá tài khoản người khác?\n"
)
HIGH = REQUIREMENTS.replace("- Proposed risk: normal", "- Proposed risk: high")


def req(old: str, new: str, text: str = REQUIREMENTS) -> str:
    assert old in text, old
    return text.replace(old, new, 1)


# --- CAP-require-01 --------------------------------------------------------------------------------


def test_require_01_valid(tmp_path: Path) -> None:
    assert require.require_01(context(tmp_path)) == []


def test_require_01_points_only_at_the_ticket(tmp_path: Path) -> None:
    found = require.require_01(context(tmp_path, {"requirements.md": req("src:1.1, Q-1", "src:1")}))
    assert codes(found) == ["CAP-require-01"] and "chỉ được trỏ tới một đoạn" in found[0].message


def test_require_01_pointers_that_do_not_resolve_or_are_empty(tmp_path: Path) -> None:
    for sources, said in [("src:1.9", "không giải được"), ("Q-7", "không giải được"), ("src:1.1,", "rỗng"), ("none", "không trỏ tới")]:
        found = require.require_01(context(tmp_path, {"requirements.md": req("src:1.1, Q-1", sources)}))
        assert "CAP-require-01" in codes(found) and said in " ".join(f.message for f in found), sources


def test_require_01_needs_a_criterion(tmp_path: Path) -> None:
    found = require.require_01(context(tmp_path, {"requirements.md": req("- lần sai thứ 5 thì khoá", "- none")}))
    assert codes(found) == ["CAP-require-01"] and "tiêu chí" in found[0].message


# --- CAP-require-03 --------------------------------------------------------------------------------


def test_require_03_valid(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    assert require.require_03(ctx) == [] and require.require_03_answered(ctx) == []


def test_require_03_question_without_assumption_or_level(tmp_path: Path) -> None:
    # "Có cần đăng nhập bằng Google không?" with no assumption and no level
    bare = "# Open questions\n\n## Q-1\n- Abuse case: no\n- Answer: none\n\nCó cần đăng nhập bằng Google không?\n"
    found = require.require_03(context(tmp_path, {"open-questions.md": bare}))
    assert codes(found) == ["CAP-require-03"] and "sai khuôn" in found[0].message
    loose = QUESTIONS.replace("- Assumption: khoá 15 phút", "- Assumption: none").replace("non-blocking", "blocking — gấp")
    found = require.require_03(context(tmp_path, {"open-questions.md": loose}))
    assert [f.message.split(" ")[0] for f in found] == ["`Q-1`", "`Q-1`"]


def test_require_03_no_questions_file_is_a_finding(tmp_path: Path) -> None:
    assert codes(require.require_03(context(tmp_path, {"open-questions.md": None}))) == ["CAP-require-03"]


def test_require_03_blocking_needs_an_answer(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"open-questions.md": BLOCKING})
    assert require.require_03(ctx) == []
    assert codes(require.require_03_answered(ctx)) == ["CAP-require-03"]
    answer(ctx, "Q-1", "15 phút")
    assert require.require_03_answered(ctx) == []


# --- CAP-require-04 --------------------------------------------------------------------------------


def test_require_04_all_the_person_did(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"open-questions.md": BLOCKING, "requirements.md": REQUIREMENTS + ALERT})
    assert require.require_04_alerts(ctx) == []
    messages = " ".join(f.message for f in require.require_04(ctx))
    assert "`Q-1` không có câu trả lời" in messages and "`ALERT-1`" in messages and "chưa được người duyệt" in messages
    answer(ctx, "Q-1", "15 phút")
    path = ctx.work.path / "requirements.md"
    path.write_bytes(path.read_bytes().replace(b"- Resolution: none", b"- Resolution: not-followed"))
    ctx._parsed.clear()
    ctx.records.append(record("set", "requirements", "-", artifact="requirements", values={"ALERT-1.Resolution": "not-followed"}))
    approve(ctx, "requirements", at="2026-11-30T11:00:00Z")
    assert require.require_04(ctx) == []


def test_require_04_an_answer_the_agent_wrote_itself(tmp_path: Path) -> None:
    # the agent fills in the answer to the blocking "how long does a session last?" itself
    answered = BLOCKING.replace("- Answer: none", "- Answer: 30 ngày")
    ctx = context(tmp_path, {"open-questions.md": answered})
    approve(ctx, "requirements")
    messages = [f.message for f in require.require_04(ctx)]
    assert any("không có câu trả lời của người còn hiệu lực" in m for m in messages)
    assert any("khác giá trị người đã ghi" in m for m in messages)


def test_require_04_an_answer_whose_question_changed_no_longer_holds(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"open-questions.md": BLOCKING})
    answer(ctx, "Q-1", "15 phút")
    approve(ctx, "requirements")
    assert require.require_04(ctx) == []
    path = ctx.work.path / "open-questions.md"
    path.write_bytes(path.read_bytes().replace("khoá 15 phút".encode(), "khoá 1 giờ".encode()))
    ctx._parsed.clear()
    assert "không có câu trả lời" in require.require_04(ctx)[0].message


def test_require_04_alert_points_at_a_paragraph_that_is_there(tmp_path: Path) -> None:
    bad = REQUIREMENTS + ALERT.replace("src:1.2", "src:1.7")
    assert codes(require.require_04_alerts(context(tmp_path, {"requirements.md": bad}))) == ["CAP-require-04"]


def test_require_04_deleting_an_answered_question(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"open-questions.md": BLOCKING})
    answer(ctx, "Q-1", "15 phút")
    (ctx.work.path / "open-questions.md").write_bytes(b"# Open questions\n")
    ctx._parsed.clear()
    assert any("đã bị xoá" in f.message for f in require.require_04(ctx))


# --- CAP-require-06 --------------------------------------------------------------------------------


def test_require_06_valid(tmp_path: Path) -> None:
    assert require.require_06(context(tmp_path)) == []


def test_require_06_paragraph_nobody_points_at(tmp_path: Path) -> None:
    # "tài khoản quản trị không bị khoá" has no requirement and is not out of scope
    text = req("| src:1.2 | việc khác lo tài khoản quản trị |\n", "")
    found = require.require_06(context(tmp_path, {"requirements.md": text}))
    assert codes(found) == ["CAP-require-06"] and "src:1.2" in found[0].message


def test_require_06_out_of_scope_needs_a_reason_and_a_paragraph(tmp_path: Path) -> None:
    for row in ("| src:1.2 | none |", "| src:1.9 | lý do |", "| PROJ-42 | lý do |"):
        text = req("| src:1.2 | việc khác lo tài khoản quản trị |", row)
        assert "CAP-require-06" in codes(require.require_06(context(tmp_path, {"requirements.md": text}))), row


def test_require_06_a_replaced_source_is_history_not_checked(tmp_path: Path) -> None:
    """FIND-29-style slip found in D-206 (backlog): source 2 replaces source 1 (`Replaces`), so the words of source 1
    are history (CAP-plan-09). Its paragraphs nobody points at must not fail CAP-require-06, and the requirements
    point at source 2 only."""
    item = WORK_ITEM.replace("| 1 | ticket | PROJ-42 | untrusted | none |", "| 1 | ticket | PROJ-42 | untrusted | none |\n| 2 | ticket | PROJ-42 | untrusted | 1 |")
    assert item != WORK_ITEM
    text = req("- Sources: src:1.1, Q-1", "- Sources: src:2.1, Q-1")
    text = req("| src:1.2 | việc khác lo tài khoản quản trị |", "| src:2.2 | việc khác lo tài khoản quản trị |", text)
    changes: Dict[str, Optional[str]] = {"work-item.md": item, "requirements.md": text, "sources/2.md": SOURCE_1.replace("# Source 1", "# Source 2")}
    assert require.require_06(context(tmp_path, changes)) == []


# --- CAP-require-07 --------------------------------------------------------------------------------


def test_require_07_valid(tmp_path: Path) -> None:
    assert require.require_07(context(tmp_path)) == []


def test_require_07_risk_medium_without_reason(tmp_path: Path) -> None:
    text = req("- Proposed risk: normal\n- Risk reason: chỉ đổi luồng đăng nhập", "- Proposed risk: trung bình\n- Risk reason: none")
    assert codes(require.require_07(context(tmp_path, {"requirements.md": text}))) == ["CAP-require-07"]
    text = req("- Proposed risk: normal\n- Risk reason: chỉ đổi luồng đăng nhập", "- Proposed risk: high cao\n- Risk reason: none")
    messages = " ".join(f.message for f in require.require_07(context(tmp_path, {"requirements.md": text})))
    assert "`Proposed risk`" in messages and "`Risk reason`" in messages


# --- CAP-require-10 --------------------------------------------------------------------------------


def test_require_10_high_work_without_abuse_case(tmp_path: Path) -> None:
    found = require.require_10(context(tmp_path, {"requirements.md": HIGH}))
    assert codes(found) == ["CAP-require-10"] and "Abuse case: yes" in found[0].message
    # the person raised the risk: the same holds
    raised = REQUIREMENTS.replace("- Risk: none", "- Risk: high")
    assert codes(require.require_10(context(tmp_path, {"requirements.md": raised}))) == ["CAP-require-10"]
    assert require.require_10(context(tmp_path)) == []


def test_require_10_pass_example(tmp_path: Path) -> None:
    # "người lạ cố ý nhập sai để khoá tài khoản người khác?", assumed refused, and a requirement points at it
    text = req("src:1.1, Q-1", "src:1.1, Q-1, Q-2", HIGH)
    assert require.require_10(context(tmp_path, {"requirements.md": text, "open-questions.md": QUESTIONS + ABUSE})) == []
    english = ABUSE.replace("từ chối — khoá theo tài khoản, không theo IP", "refuse")
    assert require.require_10(context(tmp_path, {"requirements.md": text, "open-questions.md": QUESTIONS + english})) == []


def test_require_10_abuse_case_not_refused_or_not_pointed_at(tmp_path: Path) -> None:
    allowed = ABUSE.replace("từ chối — khoá theo tài khoản, không theo IP", "cho phép")
    text = req("src:1.1, Q-1", "src:1.1, Q-1, Q-2", HIGH)
    found = require.require_10(context(tmp_path, {"requirements.md": text, "open-questions.md": QUESTIONS + allowed}))
    assert codes(found) == ["CAP-require-10"] and "từ chối" in found[0].message
    found = require.require_10(context(tmp_path, {"requirements.md": HIGH, "open-questions.md": QUESTIONS + ABUSE}))
    assert codes(found) == ["CAP-require-10"] and "không có yêu cầu nào trỏ tới" in found[0].message


def test_require_10_no_abuse_cases_with_reason(tmp_path: Path) -> None:
    text = req("## No abuse cases\n\nnone", "## No abuse cases\n\nChỉ đổi chữ hiển thị, không có đầu vào mới.", HIGH)
    assert require.require_10(context(tmp_path, {"requirements.md": text})) == []


# --- CAP-require-11 --------------------------------------------------------------------------------


def test_require_11_only_the_person_sets_durable(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    assert require.require_11(ctx) == []
    ctx.records.append(record("set", "requirements", "-", artifact="requirements", values={"REQ-1.Durable": "yes"}))
    # the agent removes the mark the person set
    found = require.require_11(ctx)
    assert codes(found) == ["CAP-require-11"] and "`Durable` của `REQ-1`" in found[0].message
    durable = req("- Durable: no", "- Durable: yes")
    assert require.require_11(context(tmp_path, {"requirements.md": durable}, records=ctx.records)) == []


def test_require_11_deleting_a_durable_requirement(tmp_path: Path) -> None:
    marked = record("set", "requirements", "-", artifact="requirements", values={"REQ-2.Durable": "yes"})
    found = require.require_11(context(tmp_path, records=[marked]))
    assert codes(found) == ["CAP-require-11"] and "`REQ-2`" in found[0].message


# --- CAP-require-12 --------------------------------------------------------------------------------

BUGFIX = WORK_ITEM.replace("- Job type: feature", "- Job type: bugfix")
DEFECT = "\n## Escaped defect\n- Caused by earlier change: yes\n- Change: a1b2c3d\n- Why: test thiếu ca biên\n- Proposal: luật máy của repo\n"


def test_require_12_bugfix_record_misses_the_stage_that_should_have_caught_it(tmp_path: Path) -> None:
    found = require.require_12(context(tmp_path, {"work-item.md": BUGFIX, "requirements.md": REQUIREMENTS + DEFECT}))
    assert codes(found) == ["CAP-require-12"] and "`Missed by`" in found[0].message
    full = DEFECT.replace("- Why:", "- Missed by: verify, CAP-verify-04\n- Why:")
    assert require.require_12(context(tmp_path, {"work-item.md": BUGFIX, "requirements.md": REQUIREMENTS + full})) == []


def test_require_12_only_for_bugfix_and_answered(tmp_path: Path) -> None:
    assert require.require_12(context(tmp_path)) == []
    assert codes(require.require_12(context(tmp_path, {"work-item.md": BUGFIX}))) == ["CAP-require-12"]
    for answer_ in ("no", "unknown — chưa đọc lịch sử commit"):
        text = REQUIREMENTS + "\n## Escaped defect\n- Caused by earlier change: %s\n" % answer_
        assert require.require_12(context(tmp_path, {"work-item.md": BUGFIX, "requirements.md": text})) == [], answer_
    text = REQUIREMENTS + "\n## Escaped defect\n- Caused by earlier change: unknown\n"
    assert codes(require.require_12(context(tmp_path, {"work-item.md": BUGFIX, "requirements.md": text}))) == ["CAP-require-12"]


# --- INV-009 ---------------------------------------------------------------------------------------


def test_inv_009_refactor_requirement_without_kind(tmp_path: Path) -> None:
    refactor = WORK_ITEM.replace("- Job type: feature", "- Job type: refactor")
    found = require.inv_009(context(tmp_path, {"work-item.md": refactor}))
    assert codes(found) == ["INV-009"]
    kinded = req("- Durable: no", "- Kind: preserve\n- Durable: no")
    assert require.inv_009(context(tmp_path, {"work-item.md": refactor, "requirements.md": kinded})) == []
    performance = req("- Durable: no", "- Kind: performance\n- Durable: no")
    assert codes(require.inv_009(context(tmp_path, {"work-item.md": refactor, "requirements.md": performance}))) == ["INV-009"]
    assert require.inv_009(context(tmp_path)) == []


def test_require_10_abuse_case_must_be_exactly_yes_or_no(tmp_path: Path) -> None:
    vague = ABUSE.replace("- Abuse case: yes", "- Abuse case: yes, có thể")
    text = req("src:1.1, Q-1", "src:1.1, Q-1, Q-2", HIGH)
    found = require.require_10(context(tmp_path, {"requirements.md": text, "open-questions.md": QUESTIONS + vague}))
    assert "CAP-require-10" in codes(found) and any("`Abuse case`" in f.message for f in found)
