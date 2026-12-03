"""`verify` in the run loop (spec SP4c1 §5.2): the round, the review agent, what the machine runs, what
waits on a person, and where a report sends the work."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from aw import commands, evidence, loop, review

from .verify_flow import BLOCK, SHOULD, VerifyFlow, build


@pytest.fixture
def at_verify(judged_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> VerifyFlow:
    return build(judged_template, tmp_path, monkeypatch, capsys)


def ctx(v: VerifyFlow) -> Any:
    return commands.build(v.flow.work)


def machine(v: VerifyFlow, n: int = 1) -> Any:
    return review.rounds(ctx(v))[str(n)].get("machine")


def accept(v: VerifyFlow) -> None:
    v.flow.ok("accept", answers=["Lan", "đạt", "", "yes"])


def approve_report(v: VerifyFlow) -> None:
    """The person's last word, after a `skip` for each `should-fix` still open."""
    for command in review.people(ctx(v), 1):
        if command.startswith("aw set "):
            v.flow.ok("set", command.split()[2], "Choice", "skip", answers=["yes"])
    v.flow.ok("approve", "review-report", answers=["yes"])


def test_next_opens_round_and_reviews(at_verify: VerifyFlow) -> None:
    found = at_verify.next()
    assert (found["stage"], found["step"]) == ("verify", "human"), found
    assert "Merge verdict: merge" in at_verify.report()
    assert "aw accept" in found["items"] and "review-report" in found["items"]
    assert machine(at_verify)["blocking"] == {}


def test_peek_runs_and_writes_nothing(at_verify: VerifyFlow) -> None:
    head = at_verify.flow.git.head("HEAD")
    step = loop.peek(commands.factory(at_verify.flow.work))
    assert step.stage == "verify" and step.kind == "work", step
    assert at_verify.flow.git.head("HEAD") == head and at_verify.report() == ""


def test_bad_report_goes_back_to_reviewer(at_verify: VerifyFlow) -> None:
    at_verify.say(verdict="| REQ-1 | partial | none | none | none |")
    found = at_verify.next()
    assert found["step"] == "fix" and any("REQ-1" in i for i in found["items"]), found
    assert machine(at_verify) is None
    at_verify.say()
    assert at_verify.next()["step"] == "human"
    assert "## Errors to fix" in (at_verify.folder / "stdin.txt").read_text(encoding="utf-8")


def test_stuck_after_three_bad_reports(at_verify: VerifyFlow) -> None:
    at_verify.say(verdict="| REQ-1 | partial | none | none | none |")
    assert [at_verify.next()["step"] for _ in range(3)] == ["fix", "fix", "stuck"]
    (at_verify.folder / "stdin.txt").unlink()
    assert at_verify.next()["step"] == "stuck"
    assert not (at_verify.folder / "stdin.txt").exists()


def test_machine_runs_only_for_merge(at_verify: VerifyFlow) -> None:
    at_verify.say("do-not-merge", BLOCK)
    found = at_verify.next()
    assert found["step"] == "human" and "review-report" in found["items"] and "aw accept" not in found["items"], found
    assert machine(at_verify) is None


def test_failed_e2e_back_to_reviewer(at_verify: VerifyFlow) -> None:
    at_verify.broken_e2e.write_text("x")
    found = at_verify.next()
    assert found["step"] == "fix" and any("e2e:1" in i for i in found["items"]), found
    at_verify.say("do-not-merge", BLOCK)
    found = at_verify.next()
    assert found["step"] == "human", found
    assert "e2e:1" in (at_verify.folder / "stdin.txt").read_text(encoding="utf-8")


def test_do_not_merge_goes_to_breakdown(at_verify: VerifyFlow) -> None:
    at_verify.say("do-not-merge", BLOCK)
    at_verify.next()
    approve_report(at_verify)
    found = at_verify.next()
    assert (found["stage"], found["step"]) == ("breakdown", "work") and any("FIND-3" in i for i in found["items"]), found


def test_choice_fix_on_merge_goes_to_breakdown(at_verify: VerifyFlow) -> None:
    at_verify.say(finds=SHOULD)
    assert "aw set FIND-3 Choice fix|skip" in at_verify.next()["items"]
    at_verify.flow.ok("set", "FIND-3", "Choice", "fix", answers=["yes"])
    accept(at_verify)
    approve_report(at_verify)
    found = at_verify.next()
    assert (found["stage"], found["step"]) == ("breakdown", "work"), found


def add_fix_task(v: VerifyFlow) -> None:
    from .implement_data import PLAN, PROOF

    at_verify = v
    at_verify.say("do-not-merge", BLOCK)
    at_verify.next()
    approve_report(at_verify)
    assert at_verify.next()["stage"] == "breakdown"
    task = "\n## TSK-3 — Sửa kiểm\n- Serves: REQ-1\n- Based on: DEC-1\n- Fixes: FIND-3\n- Code: `src/app/**`, status.txt\n- Proof: %s\n\nSửa.\n"
    v.flow.draft("task-plan.md", PLAN + task % PROOF)
    v.flow.ok("save", "task-plan.md")
    found = v.next()
    if found["stage"] == "breakdown" and found["step"] == "human":
        v.flow.ok("approve", "task-plan", answers=["yes"])
        found = v.next()
    assert found["stage"] == "implement", found
    v.flow.ok("task", "start")


def test_round_two_after_fix(at_verify: VerifyFlow) -> None:
    add_fix_task(at_verify)
    (at_verify.flow.git.root / "src" / "app" / "c.py").write_text("c = 1\n", encoding="utf-8")
    at_verify.flow.ok("task", "done")
    at_verify.say()
    found = at_verify.next()
    if found["stage"] == "implement":
        at_verify.flow.draft("change.md", at_verify.flow.work.read("change.md") or "")
        at_verify.flow.ok("save", "change.md")
        found = at_verify.next()
    assert found["stage"] == "verify" and at_verify.report(2) != "", found


def test_fix_task_without_code_change(at_verify: VerifyFlow) -> None:
    add_fix_task(at_verify)
    at_verify.flow.ok("task", "done")
    found = at_verify.next()
    if found["stage"] == "implement":
        at_verify.flow.draft("change.md", at_verify.flow.work.read("change.md") or "")
        at_verify.flow.ok("save", "change.md")
        found = at_verify.next()
    assert (found["stage"], found["step"]) == ("verify", "fix"), found
    assert "chưa được sửa" in " ".join(found["items"]) and at_verify.report(2) == ""


def test_pending_question_asks_person(at_verify: VerifyFlow) -> None:
    questions = at_verify.flow.work.read("open-questions.md") or ""
    ids = [i.id for i in (ctx(at_verify).parsed("open-questions.md").doc.items) if i.fields.get("Answer") == "none"]
    assert ids, questions
    at_verify.say("do-not-merge", verdict="| REQ-1 | pending | none | %s | none |" % ids[0])
    found = at_verify.next()
    assert found["step"] == "human" and "aw answer %s" % ids[0] in found["items"], found


def test_rejected_report_back_to_reviewer(at_verify: VerifyFlow) -> None:
    at_verify.say("do-not-merge", BLOCK)
    at_verify.next()
    at_verify.flow.ok("reject", "review-report", "mức", "quá", "nặng", answers=["yes"])
    at_verify.say("do-not-merge", BLOCK.replace("Mô tả.", "Mô tả rõ hơn."))
    found = at_verify.next()
    assert found["step"] == "human", found
    assert "quá nặng" in (at_verify.folder / "stdin.txt").read_text(encoding="utf-8")


def test_merge_approved_then_deploy_is_sp4c2(at_verify: VerifyFlow) -> None:
    at_verify.next()
    accept(at_verify)
    approve_report(at_verify)
    code, out = at_verify.flow.run("next")
    assert code == 1 and "deploy chưa làm, thuộc lát SP4c2" in out, out


def test_fix_at_verify_does_not_ask_the_worker_to_write(at_verify: VerifyFlow) -> None:
    at_verify.say(verdict="| REQ-1 | partial | none | none | none |")
    code, out = at_verify.flow.run("next")
    assert code == 0 and "step: fix" in out and "REQ-1" in out and "## Outputs" not in out, out
