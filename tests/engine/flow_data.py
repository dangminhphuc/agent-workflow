"""A work driven through the command line inside the test process: `aw start`, drafts, `aw save`,
`aw next`, the person's commands; the judge command's run replaced by a scripted answer."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import pytest

from aw import judge
from aw.cli import main
from aw.git import Git
from aw.store import WorkDir

from .checks_data import DESIGN, NAME, QUESTIONS, REQUIREMENTS, TASK_PLAN
from .conftest import FakeConsole, Quiet

SOURCE_TEXT = "Khoá tài khoản sau 5 lần đăng nhập sai.\n\nTài khoản quản trị không bị khoá.\n"
_CAPABILITY = re.compile(r"^### (CAP-[a-z]+-[0-9]+) — ", re.MULTILINE)
_PASS = re.compile(r"^- Stage: ([a-z]+)\n- Pass: ([a-z]+)$", re.MULTILINE)


class FakeJudge:
    """What the judge command answers: every capability `pass` unless `fail` names it (or `"*"`)."""

    def __init__(self) -> None:
        self.fail: List[str] = []
        self.findings: Dict[str, List[Dict[str, str]]] = {}  # pass key -> what it reports
        self.calls: List[str] = []
        self.broken = False  # the command fails: a session

    def __call__(self, argv: Sequence[str], cwd: Path, data: bytes, timeout: float) -> Tuple[Optional[bytes], str]:
        text = data.decode("utf-8")
        m = _PASS.search(text)
        assert m is not None
        self.calls.append("%s-%s" % m.groups())
        if self.broken:
            return None, "lệnh chấm thoát với mã 3"
        capabilities = [
            {
                "id": code,
                "verdict": "fail" if code in self.fail or "*" in self.fail else "pass",
                "pointers": ["artifact:work-item"],
                "note": "ổn" if code not in self.fail else "chưa đạt",
            }
            for code in _CAPABILITY.findall(text)
        ]
        result = {"format": 1, "capabilities": capabilities, "findings": self.findings.get(self.calls[-1], [])}
        return ("```json\n%s\n```\n" % json.dumps(result)).encode("utf-8"), ""


class HookedConsole(FakeConsole):
    """A console where something happens while the person is typing: `hooks` maps a prompt's start to
    what runs once, just after that prompt is shown and before its answer is given."""

    def __init__(self, answers: List[str], hooks: Mapping[str, Callable[[], None]], interactive: bool = True) -> None:
        super().__init__(answers, interactive)
        self.hooks = dict(hooks)

    def ask(self, prompt: str) -> str:
        self.output.append(prompt)
        for start in [k for k in self.hooks if prompt.startswith(k)]:
            self.hooks.pop(start)()
        assert self.answers, "FakeConsole hết câu trả lời: %r" % prompt
        return self.answers.pop(0)


def fill_item(text: str, trust: str = "trusted", job: str = "feature") -> str:
    """The frame `aw next` leaves for `work-item.md`, with the job type and the one source filled in."""
    text = re.sub(r"- Job type: .*", "- Job type: %s" % job, text)
    return re.sub(r"\| TODO \| TODO \| TODO \| TODO \| TODO \|", "| 1 | ticket | PROJ-42 | %s | none |" % trust, text)


class Flow:
    def __init__(
        self, repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str] | Quiet
    ) -> None:
        self.repo = repo
        self.monkeypatch = monkeypatch
        self.capsys = capsys
        self.judge = FakeJudge()
        monkeypatch.setattr(judge, "execute", self.judge)
        monkeypatch.chdir(repo.root)
        assert main(["start", NAME, "--target", "main"], FakeConsole([])) == 0
        self._bind(monkeypatch, capsys)

    @classmethod
    def adopt(
        cls, repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str] | Quiet
    ) -> "Flow":
        """A Flow of a repo where the work `aw/<name>` was started already: no `aw start`, just the binding
        (what a private copy of a template needs; replaying the way through is what a template saves)."""
        self = cls.__new__(cls)
        self.repo = repo
        self.monkeypatch = monkeypatch
        self.capsys = capsys
        self.judge = FakeJudge()
        monkeypatch.setattr(judge, "execute", self.judge)
        self._bind(monkeypatch, capsys)
        return self

    def _bind(self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str] | Quiet) -> None:
        self.tree = (self.repo.root.parent / "repo.aw" / NAME).resolve()
        monkeypatch.chdir(self.tree)
        self.git = Git(self.tree)
        self.work = WorkDir(self.git, NAME)
        capsys.readouterr()

    # -- commands --

    def run(
        self,
        *argv: str,
        answers: Sequence[str] = (),
        interactive: bool = True,
        while_typing: Optional[Mapping[str, Callable[[], None]]] = None,
    ) -> Tuple[int, str]:
        console = HookedConsole(list(answers), while_typing or {}, interactive)
        code = main(list(argv), console)
        captured = self.capsys.readouterr()
        return code, "\n".join(console.output) + captured.out + captured.err

    def ok(self, *argv: str, answers: Sequence[str] = ()) -> str:
        code, out = self.run(*argv, answers=answers)
        assert code == 0, out
        return out

    def next(self) -> Dict[str, Any]:
        code, out = self.run("next", "--json")
        assert code == 0, out
        data: Dict[str, Any] = json.loads(out.strip().splitlines()[-1])
        return data

    # -- files --

    def draft(self, rel: str, text: str) -> None:
        path = self.work.draft.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def read_draft(self, rel: str) -> str:
        return self.work.draft.joinpath(*rel.split("/")).read_text(encoding="utf-8")

    def item_draft(self, trust: str = "trusted", job: str = "feature") -> str:
        return fill_item(self.read_draft("work-item.md"), trust, job)

    # -- the way through --

    def to_plan_saved(self, trust: str = "trusted") -> None:
        assert self.next()["step"] == "work"
        self.draft("work-item.md", self.item_draft(trust))
        self.draft("sources/1.md", SOURCE_TEXT)
        self.ok("save", "work-item.md")

    def to_plan_approved(self, trust: str = "trusted") -> None:
        self.to_plan_saved(trust)
        step = self.next()
        assert step["step"] == "human" and step["items"] == ["work-item"], step
        self.ok("approve", "work-item", answers=["yes"])

    def to_require_saved(self, requirements: str = REQUIREMENTS, questions: str = QUESTIONS) -> None:
        step = self.next()
        assert (step["stage"], step["step"]) == ("require", "work"), step
        self.draft("requirements.md", requirements)
        self.draft("open-questions.md", questions)
        self.ok("save", "requirements.md")
        self.ok("save", "open-questions.md")

    def to_require_done(self) -> None:
        self.to_plan_approved()
        self.to_require_saved()
        step = self.next()
        assert step["step"] == "human" and step["items"] == ["requirements"], step
        self.ok("approve", "requirements", answers=["yes"])

    def to_design_saved(self, design: str = DESIGN) -> None:
        step = self.next()
        assert (step["stage"], step["step"]) == ("design", "work"), step
        self.draft("design.md", design)
        self.ok("save", "design.md")

    def to_breakdown_saved(self, plan: str = TASK_PLAN) -> None:
        step = self.next()
        assert (step["stage"], step["step"]) == ("breakdown", "work"), step
        self.draft("task-plan.md", plan)
        self.ok("save", "task-plan.md")

    def to_design_done(self) -> None:
        self.to_require_done()
        self.to_design_saved()
        step = self.next()
        assert (step["stage"], step["step"]) == ("design", "human"), step
        self.ok("approve", "design", answers=["yes", "yes"])

    def to_breakdown_done(self, plan: str = TASK_PLAN) -> None:
        """Through `breakdown`; `next` then is at `implement` (the step there depends on the repo)."""
        self.to_design_done()
        self.to_breakdown_saved(plan)
        code, out = self.run("next")  # runs the judge of the stage; nothing is left for a person
        assert "stage: implement" in out or "implement" in out and code == 1, out
