"""A work driven to `verify` through the command line: both tasks done, `change.md` saved, a review command
that answers as `Reviewer.say` last told it, and an e2e command that passes unless `e2e.fail` exists."""

from __future__ import annotations

import json
import shlex
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import pytest

from aw import judge
from aw.declaration import approve
from aw.git import Git

from .checks_data import CHANGE_ROWS
from .conftest import (
    FakeConsole,
    Quiet,
    copy_repo_from,
    copy_work_from,
    declaration_text,
    judge_command,
    write_declaration,
)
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


_REAL_EXECUTE = judge.execute  # the module attribute before any test patches it (`script_judge` needs the true one)


def script_judge(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every judge pass answers as `flow.judge`; the review command stays real (it is given a `limit`)."""
    monkeypatch.setattr(
        judge, "execute", lambda *a, **k: _REAL_EXECUTE(*a, **k) if "limit" in k else flow.judge(*a, **k)
    )


def build(
    judged_template: Path,
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str] | Quiet,  # a Quiet when the session fixture builds the template
) -> VerifyFlow:
    """A work driven to the gate of `verify` under `root` (`root/repo`, its worktree, `root/reviewer`).
    Also what `verify_template` (tests/engine/conftest.py) builds once per session: the review and e2e
    commands are declared by a path relative to the tree they run at (D-160), so `adopt_verify` can copy
    the whole neighbourhood and the copies keep working."""
    git, folder = ready_repo(judged_template, root)
    flow = Flow(git, monkeypatch, capsys)  # scripts the judge; the review command stays real (it is given a `limit`)
    script_judge(flow, monkeypatch)
    flow.to_breakdown_done(PLAN)
    do_tasks(flow, ("src/app/a.py", "src/lib/b.py"))
    return VerifyFlow(flow, folder)


def do_tasks(flow: Flow, files: Sequence[str]) -> None:
    """One line for each task, and `change.md`."""
    for rel in files:
        flow.ok("task", "start")
        path = flow.git.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n", encoding="utf-8")
        flow.ok("task", "done")
    flow.next()
    flow.draft("change.md", CHANGE_ROWS(Tests=[["REQ-1", "test:status.txt::a"]]))
    flow.ok("save", "change.md")


def ready_repo(judged_template: Path, root: Path) -> Tuple[Git, Path]:
    """The repo under `root` with the review and e2e commands declared, no work in it; and the folder of those commands."""
    folder = root / "reviewer"
    folder.mkdir()
    shutil.copy(str(FAKE), str(folder / "fake_reviewer.py"))
    (folder / "e2e.py").write_text(E2E % str(folder / "e2e.fail"), encoding="utf-8")
    git = copy_repo_from(judged_template, root / "repo")
    review = "%s %s" % (shlex.quote(sys.executable), shlex.quote("../../reviewer/fake_reviewer.py"))
    agents = "- Judge: `%s`\n- Judge isolated: `%s`\n- Review: `%s`" % (judge_command(), judge_command(), review)
    commands = COMMANDS.replace("`make e2e *`", "`%s ../../reviewer/e2e.py`" % shlex.quote(sys.executable))
    write_declaration(git, declaration_text(Agent_commands=agents, Commands=commands, Security_scans=SCANS_OFF))
    approve(FakeConsole(["yes"]), git)
    commit_tests(git, {"t::a": "passed"}, {"src/app/__init__.py": "", "src/lib/__init__.py": ""}, message="mã")
    return git, folder


def adopt_verify(
    template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str] | Quiet,
) -> VerifyFlow:
    """`at_verify` of a private copy of `verify_template`: no replay, the state is the template's (D-160)."""
    folder = tmp_path / "reviewer"
    git = copy_work_from(template, tmp_path)
    (folder / "e2e.py").write_text(E2E % str(folder / "e2e.fail"), encoding="utf-8")  # the `e2e.fail` of this copy
    (folder / "count").unlink(missing_ok=True)  # runs of the template's review, if any, stay out of this copy
    flow = Flow.adopt(git, monkeypatch, capsys)
    script_judge(flow, monkeypatch)
    return VerifyFlow(flow, folder)
