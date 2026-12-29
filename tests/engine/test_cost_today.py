"""What two things cost today: one commit on the target that has nothing to do with the work (draft spec SP17 §2), and the
smallest work there is (draft spec SP18 §2). A record of the present, not a wish: the slices that make them cheaper change
these numbers on purpose."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, List

import pytest

from aw import loop, review, runner, sync
from aw.declaration import Command

from .deploy_data import Deploy
from .test_loop_deploy import at_deploy  # noqa: F401
from .verify_flow import IMPACT

FILES = {
    "work-item": "work-item.md", "requirements": "requirements.md", "open-questions": "open-questions.md", "design": "design.md",
    "task-plan": "task-plan.md", "change": "change.md", "delivery": "delivery.md",
}


class Again:
    """Takes a synced work back to the gate, changing no word of it but `Base`, and counts what that takes."""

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
    # the agent looks at every artifact again and saves it, word for word the same but for `Base`
    assert again.saved == ["work-item", "requirements", "open-questions", "design", "task-plan", "change", "delivery"]
    # every judge says again what it said; the marks of `requirements`, `design` and the way back hold (same digest)
    assert at_deploy.flow.judge.calls == ["plan-stage", "require-stage", "design-stage", "breakdown-stage"]
    assert again.typed == ["approve work-item", "approve review-report"]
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
