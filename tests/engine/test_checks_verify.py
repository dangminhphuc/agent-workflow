"""The checkers of `verify` (SP4c1 Task 9)."""

from __future__ import annotations

from typing import List

import pytest

from aw import review
from aw.checks import Finding, implement, invariants, registry, verify
from aw.git import Git

from .checks_data import REQUIREMENTS, WORK_ITEM, record
from .verify_data import FIND, IMPACT, MET, Verify, finding

HIGH = REQUIREMENTS.replace("Proposed risk: normal", "Proposed risk: high")


def said(found: List[Finding]) -> str:
    return " | ".join(f.message for f in found)


@pytest.fixture
def ready(repo: Git) -> Verify:
    made = Verify(repo)
    made.report()
    made.machine()
    return made


def test_a_report_that_can_merge_passes(ready: Verify) -> None:
    blocking = registry.run("verify", registry.PRE, ready.ctx())[0]
    assert [str(f) for f in blocking if f.code.startswith("CAP") or f.code == "INV-007"] == []


def test_no_pending_in_verify(ready: Verify) -> None:
    for phase in (registry.PRE, registry.POST):
        found = registry.run("verify", phase, ready.ctx())[0]
        assert "chưa làm" not in said(found) and "kiểm không chạy được" not in said(found)


def test_checkers_never_raise_on_bad_report(ready: Verify) -> None:
    (ready.work.path / "review" / "1.md").write_text("# rác\n| a |\n", encoding="utf-8")
    for phase in (registry.PRE, registry.POST):
        found = registry.run("verify", phase, ready.ctx())[0]
        assert "kiểm không chạy được" not in said(found)
    assert registry.run("verify", registry.PRE, ready.ctx())[0]


def test_01_failed_test_is_not_proof(repo: Git) -> None:
    made = Verify(repo, tests="failure")
    made.report()
    assert "REQ-1" in said(verify.verify_01(made.ctx()))


def test_01_the_name_of_a_test_may_hold_a_comma(repo: Git) -> None:
    name = "khoá sau 5 lần, kể cả quản trị"
    made = Verify(repo, files={"tests/lock.test.js": "it('%s', () => {})\n" % name}, test_name="tests/lock.test.js::" + name)
    for cell in ("test:tests/lock.test.js::%s, code:src/app/a.py#L1-L1", "code:src/app/a.py#L1-L1, test:tests/lock.test.js::%s"):
        made.report(Verdicts=[["REQ-1", "met", cell % name, "none", "none"]])
        assert verify.verify_01(made.ctx()) == []
    made.report(Verdicts=[["REQ-1", "met", "test:tests/lock.test.js::%s, và cả khách" % name, "none", "none"]])
    assert "không giải được" in said(verify.verify_01(made.ctx()))  # words that are in no test still do not resolve


def test_01_pointer_and_pending(ready: Verify) -> None:
    assert verify.verify_01(ready.ctx()) == []
    ready.report(Verdicts=[["REQ-1", "met", "code:src/app/a.py#L9-L9", "none", "none"]])
    assert "không giải được" in said(verify.verify_01(ready.ctx()))
    ready.report(merge="do-not-merge", Verdicts=[["REQ-1", "pending", "none", "Q-9", "none"]])
    assert "Q-9" in said(verify.verify_01(ready.ctx()))


def test_02_merge_with_block(ready: Verify) -> None:
    assert verify.verify_02(ready.ctx()) == []
    ready.report(finds=finding(1))
    assert "FIND-1" in said(verify.verify_02(ready.ctx()))
    ready.report(Verdicts=[["REQ-1", "partial", "none", "none", "none"]])
    assert "REQ-1" in said(verify.verify_02(ready.ctx()))


def test_02_do_not_merge_without_reason(ready: Verify) -> None:
    ready.report(merge="do-not-merge")
    assert "do-not-merge" in said(verify.verify_02(ready.ctx()))
    ready.report(merge="do-not-merge", finds=finding(1))
    assert verify.verify_02(ready.ctx()) == []


def test_02_pending_non_blocking_may_merge(ready: Verify) -> None:
    question = "# Open questions\n\n## Q-1 — hỏi\n- Level: non-blocking\n- Assumption: a\n- Answer: none\n\nCâu hỏi?\n"
    (ready.work.path / "open-questions.md").write_text(question, encoding="utf-8")
    ready.report(Verdicts=[["REQ-1", "pending", "none", "Q-1", "none"]])
    assert verify.verify_02(ready.ctx()) == []


def test_02_change_version_must_match(ready: Verify) -> None:
    ready.write("src/app/a.py", "def lock():\n    return 2\n")
    assert "phiên bản" in said(verify.verify_02(ready.ctx()))


def test_04_skipped_for_do_not_merge(repo: Git) -> None:
    made = Verify(repo)
    made.report(merge="do-not-merge", finds=finding(1))
    for check in (verify.verify_04, verify.verify_05, verify.verify_14):
        assert check(made.ctx()) == []
    made.report()
    assert "chưa có kết quả máy" in said(verify.verify_04(made.ctx()))
    made.machine({"e2e:1": "hỏng", "measure:REQ-1": "chậm"})
    assert "e2e:1" in said(verify.verify_04(made.ctx()))
    assert "measure:REQ-1" in said(verify.verify_05(made.ctx()))


def test_05_no_target_needs_reason_and_code(ready: Verify) -> None:
    assert verify.verify_05(ready.ctx()) == []
    for impact in (None, "none", "none — không ảnh hưởng", "có ảnh hưởng code:src/app/a.py#L1-L1"):
        ready.report(impact=impact)
        ready.machine()
        assert "Performance impact" in said(verify.verify_05(ready.ctx()))
    ready.report(impact=IMPACT)


def test_14_dast_needs_find_or_exception(repo: Git) -> None:
    made = Verify(repo, requirements=HIGH)
    made.report()
    made.machine({"dast:R1:/a": "high R1"})
    assert "dast:R1:/a" in said(verify.verify_14(made.ctx()))
    made.report(finds="## EXC-1\n- Item: dast:R1:/a\n- Reason: biết rồi\n")
    made.machine({"dast:R1:/a": "high R1"})
    assert verify.verify_14(made.ctx()) == []
    assert "EXC-1" in said(verify.verify_17(made.ctx()))


def test_17_confirmed_exception_passes(repo: Git) -> None:
    from aw import exceptions

    made = Verify(repo, requirements=HIGH)
    made.report(finds="## EXC-1\n- Item: dast:R1:/a\n- Reason: biết rồi\n")
    made.machine({"dast:R1:/a": "high R1"})
    ctx = made.ctx()
    key = exceptions.blocking(ctx)["dast:R1:/a"]
    made.records.append(record("confirm", "EXC-1", exceptions.sign(made.work.name, "dast:R1:/a", key, "biết rồi")))
    assert verify.verify_17(made.ctx()) == [] and verify.verify_16(made.ctx()) == []
    made.report(finds="## EXC-1\n- Item: group:sast\n- Reason: biết rồi\n")
    assert "group:sast" in said(verify.verify_17(made.ctx()))


def test_11_bugfix_and_chore(repo: Git) -> None:
    made = Verify(repo, work_item=WORK_ITEM.replace("Job type: feature", "Job type: bugfix"))
    made.report(Behaviour_changes=[["khoá sớm hơn", "none", "none"]])
    assert "khoá sớm hơn" in said(verify.verify_11(made.ctx()))
    made.report(Behaviour_changes=[["khoá sớm hơn", "code:src/app/a.py#L1-L1", "none"]])
    assert verify.verify_11(made.ctx()) == []


def test_11_chore_dependency(repo: Git) -> None:
    made = Verify(repo, work_item=WORK_ITEM.replace("Job type: feature", "Job type: chore"), files={"requirements.txt": "requests==3.0.0\n"})
    made.report()
    assert "requests" in said(verify.verify_11(made.ctx()))
    made.report(finds="## EXC-1\n- Item: notes:requests\n- Reason: không có ghi chú\n")
    assert verify.verify_11(made.ctx()) == []


def test_12_points_and_catalogue(repo: Git) -> None:
    made = Verify(repo, requirements=HIGH)
    made.report(Security_points=[])
    text = said(verify.verify_12(made.ctx()))
    assert "Security points" in text and "Security catalogue" in text
    ctx = made.ctx()
    rows = [[c, "not-applicable", "không có mặt này", "none"] for c in verify.categories(ctx)]
    made.report(Security_catalogue=rows)
    assert verify.verify_12(made.ctx()) == []
    made.report(Security_catalogue=rows + rows[:1])
    assert "đúng một dòng" in said(verify.verify_12(made.ctx()))
    made.report(Security_catalogue=[[rows[0][0], "ok", "x", "none"]] + rows[1:])
    assert "not-applicable" in said(verify.verify_12(made.ctx()))


def test_13_machine_items_are_in_a_finding(repo: Git) -> None:
    from aw import evidence

    made = Verify(repo)
    made.report()
    assert verify.verify_13(made.ctx()) == []
    hit = {"group": "secret", "file": "a.py", "line": 3, "kind": "token", "line_hash": "sha256:00", "blocking": False}
    evidence.save(made.ctx(), "security", {"findings": [hit]}, "aw: quét")
    assert "a.py#L3" in said(verify.verify_13(made.ctx()))
    made.report(finds=finding(1, "should-fix", "machine", "`a.py#L3 (secret token)`"))
    assert verify.verify_13(made.ctx()) == []


def test_18_uses_the_kept_list(ready: Verify) -> None:
    assert verify.verify_18(ready.ctx()) == []
    ready.report(Security_points=[["điểm vào", "code:src/app/a.py#L1-L1", "1"]])
    assert "được giữ" in said(verify.verify_18(ready.ctx()))


def test_007_every_requirement_has_one_verdict(ready: Verify) -> None:
    assert verify.inv_007(ready.ctx()) == []
    for rows in ([], [MET, MET], [["REQ-1", "đạt", "none", "none", "none"]]):
        ready.report(Verdicts=rows)
        assert "REQ-1" in said(verify.inv_007(ready.ctx()))


def test_person_checks(repo: Git) -> None:
    made = Verify(repo, files={"src/auth/s.py": "x = 1\n", ".github/workflows/ci.yml": "on: push\n"}, Sensitive_code="- `src/auth/**`")
    made.report()
    for check in (verify.verify_06, verify.verify_07, verify.verify_08, verify.verify_15):
        assert check(made.ctx()) != []
    made.report(merge="do-not-merge", finds=finding(1))
    for check in (verify.verify_06, verify.verify_07, verify.verify_15):
        assert check(made.ctx()) == []
    made.report(Sensitive_code_readers=[["Lan", "1"]], Acceptance=[["Minh", "ổn", "1"]])
    assert verify.verify_06(made.ctx()) == [] and verify.verify_07(made.ctx()) == []


def test_inv_002_only_for_merge(ready: Verify) -> None:
    question = "# Open questions\n\n## Q-1 — hỏi\n- Level: review-blocking\n- Assumption: a\n- Answer: none\n\nCâu hỏi?\n"
    (ready.work.path / "open-questions.md").write_text(question, encoding="utf-8")
    assert "Q-1" in said(verify.inv_002(ready.ctx()))
    ready.report(merge="do-not-merge", finds=finding(1))
    assert verify.inv_002(ready.ctx()) == []


def test_inv_018_rejected_part_blocks(repo: Git) -> None:
    made = Verify(repo, files={".github/workflows/ci.yml": "on: push\n"})
    made.report()
    ctx = made.ctx()
    target, value, _ = implement.touched(ctx)[0]
    made.records.append(record("reject", target, value))
    assert target in said(implement.inv_018(made.ctx()))
    made.records.append(record("confirm", target, value, "2026-12-01T10:00:00Z"))
    assert implement.inv_018(made.ctx()) == []


def test_verify_code_edit_breaks_inv_017(ready: Verify) -> None:
    assert invariants.inv_017(ready.ctx(), "verify") == []
    (ready.repo.root / "src" / "app" / "a.py").write_text("khác\n", encoding="utf-8")
    assert "a.py" in said(invariants.inv_017(ready.ctx(), "verify"))
    ready.repo.commit(["src/app/a.py"], "sửa")
    assert said(invariants.inv_017(ready.ctx(), "verify"))
