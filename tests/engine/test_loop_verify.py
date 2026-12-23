"""`verify` in the run loop (spec SP4c1 §5.2): the round, the review agent, what the machine runs, what
waits on a person, and where a report sends the work."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from aw import commands, evidence, loop, review, reviewer

from .checks_data import CHANGE_ROWS
from .verify_flow import BLOCK, IMPACT, MET, SHOULD, STRIP, VerifyFlow, adopt_verify


@pytest.fixture
def at_verify(verify_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> VerifyFlow:
    return adopt_verify(verify_template, tmp_path, monkeypatch, capsys)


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


def test_a_session_that_answered_ends_the_errors_of_the_command(at_verify: VerifyFlow) -> None:
    """D-199 (the real run of D-198): the errors kept for the report of the command that the engine refused were a
    reason to run the command again on every `aw next`, in a round a session had already judged, until the work was
    `stuck`. Once the session has answered they are gone, and the command is not asked again."""
    at_verify.say(report="# Báo cáo của tôi\n\nkhông theo khuôn\n")
    assert at_verify.next()["step"] == "fix"
    assert loop._loop_state(ctx(at_verify))[1]
    at_verify.say(mode="exit")  # the command cannot answer any more: a session is asked
    found = at_verify.next()
    assert found["step"] == "session", found
    at_verify.say()  # from now on it could answer again: it must not be asked
    folder = at_verify.flow.git.root / ".aw" / "judge" / at_verify.flow.work.name
    done = subprocess.run(
        [sys.executable, str(at_verify.folder / "fake_reviewer.py")],
        input=(folder / "verify-review.md").read_bytes(),
        capture_output=True,
        check=True,
    )
    answer = json.loads(done.stdout.decode("utf-8").strip().strip("`").lstrip("json\n"))  # the session answers as the command would have
    at_verify.flow.draft("review/1.md", answer["report"])
    at_verify.flow.ok("save", "review/1.md")
    result = folder / "verify-review.result.json"
    result.write_text(json.dumps({k: v for k, v in answer.items() if k != "report"}), encoding="utf-8")
    reviewer.accept_manual(ctx(at_verify), result)
    assert loop._loop_state(ctx(at_verify))[1] == []
    (at_verify.folder / "stdin.txt").unlink()
    found = at_verify.next()
    assert found["step"] == "human" and "aw accept" in found["items"], found
    assert not (at_verify.folder / "stdin.txt").exists()  # the command was not run again
    kept = sorted((at_verify.flow.work.path / "judgements").glob("verify-*.json"))[-1]
    assert json.loads(kept.read_text(encoding="utf-8"))["by"] == "manual"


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


def test_merge_approved_then_deploy(at_verify: VerifyFlow) -> None:
    at_verify.next()
    accept(at_verify)
    approve_report(at_verify)
    code, out = at_verify.flow.run("next")
    assert code == 0 and "stage: deploy" in out and "delivery" in out, out


def test_fix_at_verify_does_not_ask_the_worker_to_write(at_verify: VerifyFlow) -> None:
    at_verify.say(verdict="| REQ-1 | partial | none | none | none |")
    code, out = at_verify.flow.run("next")
    assert code == 0 and "step: fix" in out and "REQ-1" in out and "## Outputs" not in out, out


def to_round_two(v: VerifyFlow) -> None:
    add_fix_task(v)
    (v.flow.git.root / "src" / "app" / "c.py").write_text("c = 1\n", encoding="utf-8")
    v.flow.ok("task", "done")
    # round 2 keeps the security point of round 1: the answer leaves that row as the frame has it
    replace = [[r"Merge verdict: .*$", "Merge verdict: merge"], [r"^\| REQ-1 \|.*$", MET], [r"^## Verdicts", IMPACT + "## Verdicts"]]
    v.say(strip=STRIP[:1], replace=replace)
    if v.next()["stage"] == "implement":
        v.flow.draft("change.md", v.flow.work.read("change.md") or "")
        v.flow.ok("save", "change.md")
        v.next()
    assert v.report(2) != ""


def test_round_two_approved_goes_to_deploy_and_stays(at_verify: VerifyFlow) -> None:
    to_round_two(at_verify)
    for command in review.people(ctx(at_verify), 2):
        if command.startswith("aw set "):
            at_verify.flow.ok("set", command.split()[2], "Choice", "skip", answers=["yes"])
    accept(at_verify)
    approve_report(at_verify)
    for _ in range(2):  # the approval does not lapse by itself
        code, out = at_verify.flow.run("next")
        assert code == 0 and "stage: deploy" in out, out


def test_rejected_round_two_back_to_reviewer(at_verify: VerifyFlow) -> None:
    to_round_two(at_verify)
    at_verify.flow.ok("reject", "review-report", "chưa", "đủ", answers=["yes"])
    found = at_verify.next()
    assert found["stage"] == "verify", found


def test_rejection_that_is_not_answered_gets_stuck(at_verify: VerifyFlow) -> None:
    at_verify.say("do-not-merge", BLOCK)
    at_verify.next()
    at_verify.flow.ok("reject", "review-report", "sai", answers=["yes"])
    assert [at_verify.next()["step"] for _ in range(3)] == ["fix", "fix", "stuck"]


@pytest.mark.parametrize("commit", [True, False])
def test_reviewer_that_changes_code_stays_stopped(at_verify: VerifyFlow, commit: bool) -> None:
    at_verify.say(edit="src/app/a.py", commit=commit)
    first = at_verify.next()
    assert first["step"] == "human", first
    at_verify.say()
    for _ in range(2):
        found = at_verify.next()
        assert (found["stage"], found["step"]) == ("verify", "human"), found
    git = at_verify.flow.git
    if commit:
        git.run("revert", "--no-edit", git.run("log", "-1", "--format=%H", "--", "src/app/a.py").strip())
    else:
        git.run("checkout", "--", "src/app/a.py")
    assert at_verify.next()["step"] != "stuck"


def test_e2e_with_no_result_waits_on_person_then_runs_again(at_verify: VerifyFlow, monkeypatch: pytest.MonkeyPatch) -> None:
    """D-154: a machine run that gave no result (here: its program is not found) is not kept; the person sees
    why, and the next `aw next` runs it again."""
    from aw import runner

    real = runner.execute

    def missing(root: Path, command: Any, argv: Any, *rest: Any, **named: Any) -> Any:
        if any(str(a).endswith("e2e.py") for a in argv):
            argv = ["no-such-program-aw"]
        return real(root, command, argv, *rest, **named)

    monkeypatch.setattr(runner, "execute", missing)
    found = at_verify.next()
    assert found["step"] == "human" and "declaration" in found["items"], found
    assert machine(at_verify)["key"] is None and "PATH" in machine(at_verify)["blocking"]["e2e:1"]
    monkeypatch.setattr(runner, "execute", real)
    found = at_verify.next()
    assert (found["stage"], found["step"]) == ("verify", "human") and "aw accept" in found["items"], found
    assert machine(at_verify)["blocking"] == {}


def test_an_open_review_session_is_waited_for(at_verify: VerifyFlow) -> None:
    """D-209: as for a judge; also between the report the session saves and its result, and past the failure limit."""
    flow = at_verify.flow
    at_verify.say(mode="exit")
    assert at_verify.next()["step"] == "session"
    at_verify.say()  # the command could answer now: it must not be asked
    (at_verify.folder / "stdin.txt").unlink()
    for _ in range(4):
        found = at_verify.next()
        assert (found["stage"], found["step"]) == ("verify", "session"), found
    flow.draft("review/1.md", str(flow.work.read("review/1.md")))  # the session saves its report first
    flow.ok("save", "review/1.md")
    assert at_verify.next()["step"] == "session"
    assert not (at_verify.folder / "stdin.txt").exists()
    flow.ok("continue", answers=["yes"])
    assert at_verify.next()["step"] == "human"
    assert (at_verify.folder / "stdin.txt").exists()


def test_next_says_what_made_the_round_stale(at_verify: VerifyFlow) -> None:
    """TSK-7 (D-151 phát hiện 8): đổi `change.md` sau lượt rà → gói nêu artifact và lượt rà hết hiệu lực."""
    flow = at_verify
    found = flow.next()
    assert (found["stage"], found["step"]) == ("verify", "human"), found
    flow.flow.draft(
        "change.md",
        CHANGE_ROWS(Tests=[["REQ-1", "test:status.txt::a"]], Library_versions=[["pytest", "8.0", "8.1"]]),
    )
    flow.flow.ok("save", "change.md")
    seen: list[str] = []
    said = ""
    for _ in range(12):
        code, said = flow.flow.run("next")
        seen.append(said)
        assert code == 0, said
        if "hết hiệu lực" in said:
            break
    assert "change.md" in said and "hết hiệu lực" in said, "\n=====\n".join(seen)
    assert "change.md" in said and "hết hiệu lực" in said, said


def test_a_command_review_whose_passes_point_nowhere_is_no_verdict(at_verify: VerifyFlow) -> None:
    """D-205 (the real run of D-203): the review command answered `pass` all through, with a pointer that resolves
    nowhere and no `fail`. The engine saved that as the report and the verdict; INV-016 then blocked every stage from
    `plan` on, and no session could be opened because the round "had the command's verdict". As `judge.run` since
    D-197: it is no verdict — nothing is recorded, the round is judged again, here by a session."""
    from aw.checks import invariants as inv

    at_verify.say(pointers=["REQ-9"])
    found = at_verify.next()
    assert found["step"] == "session", found
    assert not list((at_verify.flow.work.path / "judgements").glob("verify-*.json"))
    assert inv.inv_016(ctx(at_verify)) == []  # nothing blocks any stage
    assert loop.peek(commands.factory(at_verify.flow.work)).stage == "verify"
    at_verify.say()  # a session answers as the command would have, with pointers that resolve
    folder = at_verify.flow.git.root / ".aw" / "judge" / at_verify.flow.work.name
    done = subprocess.run(
        [sys.executable, str(at_verify.folder / "fake_reviewer.py")],
        input=(folder / "verify-review.md").read_bytes(),
        capture_output=True,
        check=True,
    )
    answer = json.loads(done.stdout.decode("utf-8").strip().strip("`").lstrip("json\n"))
    at_verify.flow.draft("review/1.md", answer["report"])
    at_verify.flow.ok("save", "review/1.md")
    result = folder / "verify-review.result.json"
    result.write_text(json.dumps({k: v for k, v in answer.items() if k != "report"}), encoding="utf-8")
    reviewer.accept_manual(ctx(at_verify), result)  # not "đã có kết quả của lệnh rà"
    assert at_verify.next()["step"] == "human"
