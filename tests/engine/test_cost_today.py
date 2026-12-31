"""What two things cost today: one commit on the target that has nothing to do with the work (spec SP17), and the
smallest work there is (spec SP18 §2). A record of the present, not a wish: the slices that make them cheaper change
these numbers on purpose."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from aw import commands, loop, review, runner, sync
from aw.approvals import RULE
from aw.declaration import Command

from .checks_data import NAME, REQUIREMENTS
from .deploy_data import Deploy
from .flow_data import SOURCE_TEXT, Flow
from .implement_data import PLAN
from .test_git import with_origin
from .test_loop_deploy import at_deploy  # noqa: F401
from .test_rules import SMALL, add
from .verify_flow import IMPACT, MET, VerifyFlow, do_tasks, ready_repo, script_judge

FILES = {
    "work-item": "work-item.md", "requirements": "requirements.md", "open-questions": "open-questions.md", "design": "design.md",
    "task-plan": "task-plan.md", "change": "change.md", "delivery": "delivery.md",
}


class Again:
    """Takes a synced work back to the gate and counts what that takes."""

    def __init__(self, d: Deploy, base: str) -> None:
        self.d, self.base = d, base
        self.saved: List[str] = []
        self.typed: List[str] = []
        # a reviewer that leaves the rows the engine kept as they are, and finds nothing new
        answer = [[r"Merge verdict: .*$", "Merge verdict: merge"], [r"^## Verdicts", IMPACT + "## Verdicts"]]
        (d.v.folder / "fake_reviewer.json").write_text(json.dumps({"strip": [], "replace": answer}), encoding="utf-8")
        d.flow.judge.calls.clear()

    def save(self, artifact: str) -> None:
        text = self.d.flow.work.read(FILES[artifact]) or ""
        self.d.flow.draft(FILES[artifact], re.sub(r"- Base: .*", "- Base: " + self.base, text))
        self.d.flow.ok("save", FILES[artifact])
        self.saved.append(artifact)

    def type(self, *argv: str, answers: List[str]) -> None:
        self.d.flow.ok(*argv, answers=answers)
        self.typed.append(" ".join(argv[:2]))

    def person(self, step: loop.Step) -> None:
        if step.stage == "verify":
            for command in review.people(self.d.ctx(), review.current(self.d.ctx()) or 0):
                if command.startswith("aw set "):
                    self.type("set", command.split()[2], "Choice", "skip", answers=["yes"])
                elif command.startswith("aw accept"):
                    self.type("accept", answers=["Lan", "đạt", "", "yes"])
            self.type("approve", "review-report", answers=["yes"])
            return
        for artifact in step.items:
            self.type("approve", artifact, answers=["yes", "yes"])

    def drive(self) -> loop.Step:
        for _ in range(30):
            step = self.d.step()
            if step.items == ["merge"] or step.kind not in ("work", "fix", "human"):
                return step
            if step.kind == "human":
                self.person(step)
                continue
            named = re.findall(r"^`([a-z-]+)` không dựng từ", "\n".join(step.items), re.MULTILINE)
            assert named or step.stage == "plan", step
            for artifact in named or ["work-item"]:
                self.save(artifact)
        raise AssertionError("không tới cổng")


def test_a_commit_that_touches_nothing_of_the_work(at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    at_deploy.to_gate()
    again = Again(at_deploy, at_deploy.advance_target("tài-liệu-khác.txt"))
    ran: List[str] = []
    execute = runner.execute

    def counted(root: Path, command: Command, *args: Any, **more: Any) -> runner.Ran:
        ran.append(command.kind)
        return execute(root, command, *args, **more)

    monkeypatch.setattr(runner, "execute", counted)
    sync.start(at_deploy.flow.work)
    assert again.drive().items == ["merge"]
    # the machine moved the starting point (spec SP17): no judge is asked again, and only `delivery` is saved again,
    # because it is built from the review report and that one is new
    assert again.saved == ["delivery"] and at_deploy.flow.judge.calls == []
    assert again.typed == ["approve review-report"]
    assert review.current(at_deploy.ctx()) == 2
    assert ran.count("test") == 2 and ran.count("e2e") == 1  # at the new starting point, and at the merge of the two


def test_the_smallest_work(at_deploy: Deploy) -> None:  # noqa: F811
    """One requirement, two tasks of one line each, a trusted source, nothing the reviewer found."""
    at_deploy.to_gate()
    found = at_deploy.ctx()
    marks = ["%s %s" % (r.kind, r.target) for r in found.records]
    assert marks == [
        "approve work-item",
        "approve requirements",
        "confirm DEC-1", "approve design",
        "set acceptance:1", "set review-report:FIND-1", "set review-report:FIND-2", "approve review-report",
        "set delivery:head", "confirm delivery:rollback",
    ]  # fmt: skip
    assert all(found.work.version(artifact) is not None for artifact in FILES)  # what the agent had to write
    assert at_deploy.flow.work.read("review/1.md") is not None and review.current(found) == 1
    judged = [json.loads(p.read_text(encoding="utf-8")) for p in (at_deploy.flow.work.path / "judgements").glob("*.json")]
    asked = Counter(j["stage"] for j in judged if j["by"] == "command")
    assert asked == {"plan": 1, "require": 1, "design": 1, "breakdown": 1, "verify": 1}, asked


CHORE_PLAN = PLAN.replace("- Based on: DEC-1\n", "").replace("src/app/**", "scripts/a/**").replace("src/lib/**", "scripts/b/**")


def smallest_chore(
    judged_template: Path, root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *lines: str
) -> Tuple[List[str], List[str], List[str], List[str]]:
    """The smallest work of the kind the light way is for, up to the merge: one requirement, two tasks of one line outside
    the production code. Where it stopped for the person, their marks, the marks of their rules, what was judged."""
    git, folder = ready_repo(judged_template, root)
    flow = Flow(git, monkeypatch, capsys)
    script_judge(flow, monkeypatch)
    v = VerifyFlow(flow, folder)
    v.say(verdict=MET.replace("src/app/a.py", "scripts/a/a.py"), impact=IMPACT.replace("src/app/a.py", "scripts/a/a.py"))
    with_origin(git, root)
    for line in lines:
        add(git, line, NAME if line.startswith("uỷ quyền") else None)
    stops: List[str] = []

    def go(stage: str) -> Dict[str, Any]:
        """The person decides what waits, one stop at a time, until `stage` is the turn of the agent."""
        for _ in range(5):
            step = flow.next()  # the command: that is where the rules decide
            if step["step"] != "human" or step["items"] == ["merge"]:
                assert step["stage"] == stage, step
                return step
            stops.append(step["stage"])
            if step["stage"] == "verify":
                for command in review.people(commands.build(flow.work), 1):
                    if command.startswith("aw set "):
                        flow.ok("set", command.split()[2], "Choice", "skip", answers=["yes"])
                    elif command.startswith("aw accept"):
                        flow.ok("accept", answers=["Lan", "đạt", "", "yes"])
                flow.ok("approve", "review-report", answers=["yes"])
            elif step["stage"] == "deploy":  # one package, one code (spec SP10 §5.6)
                flow.ok("set", "head", "Release", "no: không cần phát hành", answers=["yes"])
                flow.ok("confirm", "rollback", answers=["yes"])
            else:
                flow.ok("approve", step["items"][0], answers=["yes"])
        raise AssertionError(step)

    go("plan")
    flow.ok("source", "add", NAME, answers=[SOURCE_TEXT.strip(), "."])
    item = re.sub(r"- Job type: .*", "- Job type: chore", flow.read_draft("work-item.md"))
    flow.draft("work-item.md", "\n".join(line for line in item.split("\n") if "| TODO | TODO |" not in line))
    flow.ok("save", "work-item.md")
    go("require")
    flow.to_require_saved(REQUIREMENTS)
    go("breakdown")
    flow.to_breakdown_saved(CHORE_PLAN)
    go("implement")
    do_tasks(flow, ("scripts/a/a.py", "scripts/b/b.py"))
    go("deploy")
    head, _, _ = flow.read_draft("delivery.md").replace("TODO (tuỳ chọn)", "none").partition("## Rollback")
    flow.draft("delivery.md", head + "## Rollback\n\nKhông phát hành: thay đổi chỉ nằm trong nhánh đích.\n")
    flow.ok("save", "delivery.md")
    assert go("deploy")["items"] == ["merge"]
    records = commands.build(flow.work).records
    judged = [json.loads(p.read_text(encoding="utf-8")) for p in (flow.work.path / "judgements").glob("*.json")]
    return (
        stops,
        ["%s %s" % (r.kind, r.target) for r in records if r.kind != RULE],
        [r.target for r in records if r.kind == RULE],
        sorted(j["stage"] for j in judged if j["by"] == "command"),
    )


def test_the_smallest_chore_without_a_rule(
    judged_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stops, marks, by_rule, judged = smallest_chore(judged_template, tmp_path, monkeypatch, capsys)
    assert stops == ["plan", "require", "verify", "deploy"]
    assert marks == [
        "approve work-item", "approve requirements",
        "set review-report:FIND-1", "set review-report:FIND-2",
        "set acceptance:1", "approve review-report", "set delivery:head", "confirm delivery:rollback",
    ]
    assert by_rule == []
    assert judged == ["breakdown", "plan", "require", "verify"]


def test_the_smallest_chore_with_a_rule_for_small_findings(
    judged_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stops, marks, by_rule, judged = smallest_chore(judged_template, tmp_path, monkeypatch, capsys, SMALL)
    assert stops == ["plan", "require", "verify", "deploy"]
    assert marks == [
        "approve work-item", "approve requirements",
        "set acceptance:1", "approve review-report", "set delivery:head", "confirm delivery:rollback",
    ]
    assert by_rule == ["review-report:FIND-1", "review-report:FIND-2"]
    assert judged == ["breakdown", "plan", "require", "verify"]


def test_the_smallest_chore_with_a_delegation_too(
    judged_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stops, marks, by_rule, judged = smallest_chore(judged_template, tmp_path, monkeypatch, capsys, SMALL, "uỷ quyền: phạm vi, yêu cầu")
    assert stops == ["verify", "deploy"]
    assert marks == [
        "set acceptance:1", "approve review-report", "set delivery:head", "confirm delivery:rollback",
    ]
    assert by_rule == ["work-item", "requirements", "review-report:FIND-1", "review-report:FIND-2"]
    assert judged == ["breakdown", "plan", "require", "verify"]
