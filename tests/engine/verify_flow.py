"""A work driven to `verify` through the command line: both tasks done, `change.md` saved, a review command
that answers as `Reviewer.say` last told it, and an e2e command that passes unless `e2e.fail` exists."""

from __future__ import annotations

import json
import shlex
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import judge
from aw.declaration import approve

from .checks_data import CHANGE_ROWS
from .conftest import FakeConsole, copy_repo_from, declaration_text, judge_command, write_declaration
from .flow_data import Flow
from .implement_data import COMMANDS, PLAN, SCANS_OFF, commit_tests

FAKE = Path(__file__).with_name("fake_reviewer.py")
E2E = "import pathlib, sys\nsys.exit(1 if pathlib.Path(%r).exists() else 0)\n"
MET = "| REQ-1 | met | code:src/app/a.py#L1-L1, test:status.txt::a | none | none |"
POINT = "| điểm vào | code:src/app/a.py#L1-L1 | none |"
IMPACT = "## Performance impact\n\nnone — chỉ thêm hằng số, không thêm vòng lặp. code:src/app/a.py#L1-L1\n\n"
BLOCK = "## FIND-3 — thiếu kiểm\n- Level: block\n- Location: a\n- Requirement: REQ-1\n- By: agent\n- Items: none\n- Choice: none\n\nMô tả.\n\n"
SHOULD = BLOCK.replace("Level: block", "Level: should-fix")


# what an earlier answer (FIND-3: the machine writes FIND-1 up)  left in the report, which this one writes again
STRIP = [r"^## (?:FIND-3|Performance impact)\b[^\n]*\n(?:(?!## ).*\n)*", r"^\| điểm vào \|.*\n"]


class VerifyFlow:
    def __init__(self, flow: Flow, folder: Path) -> None:
        self.flow = flow
        self.folder = folder
        self.broken_e2e = folder / "e2e.fail"
        self.say()

    def say(
        self, merge: str = "merge", finds: str = "", verdict: str = MET, impact: str = IMPACT, **config: Any
    ) -> None:
        """What the review command answers from now on."""
        replace: List[List[str]] = [
            [r"Merge verdict: .*$", "Merge verdict: " + merge],
            [r"^\| REQ-1 \|.*$", verdict],
            [r"(^## Security points\n\n.*\n\|[-| ]*\|\n)", "SECURITY"],
            [r"^## Verdicts", finds + impact + "## Verdicts"],
        ]
        replace[2] = [r"^\| Kind \| Pointers \| Kept from \|\n\|[-|]*\|", "| Kind | Pointers | Kept from |\n|---|---|---|\n" + POINT]
        (self.folder / "fake_reviewer.json").write_text(json.dumps({"strip": STRIP, "replace": replace, **config}), encoding="utf-8")

    def next(self) -> Dict[str, Any]:
        return self.flow.next()

    def report(self, number: int = 1) -> str:
        return self.flow.work.read("review/%d.md" % number) or ""

    def runs(self) -> int:
        counted = self.folder / "count"
        return len(counted.read_text()) if counted.exists() else 0


def build(
    judged_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> VerifyFlow:
    folder = tmp_path / "reviewer"
    folder.mkdir()
    shutil.copy(str(FAKE), str(folder / "fake_reviewer.py"))
    (folder / "e2e.py").write_text(E2E % str(folder / "e2e.fail"), encoding="utf-8")
    git = copy_repo_from(judged_template, tmp_path / "repo")
    review = "%s %s" % (shlex.quote(sys.executable), shlex.quote(str(folder / "fake_reviewer.py")))
    agents = "- Judge: `%s`\n- Judge isolated: `%s`\n- Review: `%s`" % (judge_command(), judge_command(), review)
    commands = COMMANDS.replace("`make e2e *`", "`%s %s`" % (shlex.quote(sys.executable), shlex.quote(str(folder / "e2e.py"))))
    write_declaration(git, declaration_text(Agent_commands=agents, Commands=commands, Security_scans=SCANS_OFF))
    approve(FakeConsole(["yes"]), git)
    commit_tests(git, {"t::a": "passed"}, {"src/app/__init__.py": "", "src/lib/__init__.py": ""}, message="mã")
    real = judge.execute
    flow = Flow(git, monkeypatch, capsys)  # scripts the judge; the review command stays real (it is given a `limit`)
    monkeypatch.setattr(judge, "execute", lambda *a, **k: real(*a, **k) if "limit" in k else flow.judge(*a, **k))
    flow.to_breakdown_done(PLAN)
    for rel in ("src/app/a.py", "src/lib/b.py"):
        flow.ok("task", "start")
        path = flow.git.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n", encoding="utf-8")
        flow.ok("task", "done")
    flow.next()
    flow.draft("change.md", CHANGE_ROWS(Tests=[["REQ-1", "test:status.txt::a"]]))
    flow.ok("save", "change.md")
    return VerifyFlow(flow, folder)
