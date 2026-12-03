"""End-to-end scenarios through the built `aw.pyz` (spec SP4a §5.9).

A small Python repo in a temporary directory (its path has a space in it). The "agent" is a prepared
script: it writes drafts and runs `python aw.pyz save …`, `next` and the like as processes of their own.
The person's commands run through `e2e_driver.py`, which loads the same `.pyz` and gives the command a
console that answers from a list. The judge command is `fake_judge.py` in `auto` mode: its answers are
set by the test in `fake_judge.json`.

The `.pyz` is built once per test session by `tools/build.py`; with `AW_PYZ` set, that file is used
instead (CI points it at the build it has just made).
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pytest

from aw.git import Git

from .checks_data import DESIGN, NAME, QUESTIONS, REQUIREMENTS, TASK_PLAN
from .conftest import copy_repo_from, declaration_text, judge_command, write_declaration
from .implement_data import SCANS_OFF
from .flow_data import SOURCE_TEXT, fill_item

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DRIVER = HERE / "e2e_driver.py"
FAKE_JUDGE = HERE / "fake_judge.py"
TIMEOUT = 300
SECRET = "ghp_" + "a1B2" * 9  # built here: this file holds nothing that looks like a secret



def replaced(text: str, old: str, new: str) -> str:
    """`text` with `old` swapped for `new`; fails when `old` is not there (a swap that changes nothing hides a test)."""
    assert old in text, "không thấy %r để thay" % old
    return text.replace(old, new)


BLOCKING = replaced(QUESTIONS, "- Level: non-blocking", "- Level: blocking")
EDITED = replaced(REQUIREMENTS, "lần sai thứ 5 thì khoá", "lần sai thứ 5 liên tiếp thì khoá")
ABUSE_QUESTION = (
    "\n## Q-2\n- Level: non-blocking\n- Abuse case: yes\n- Assumption: từ chối mọi lần thử đăng nhập khi tài khoản đang khoá\n"
    "- Answer: none\n\nKẻ tấn công thử mật khẩu liên tục thì sao?\n"
)
ABUSE_REQUIREMENT = (
    "\n## REQ-2 — Từ chối thử khi đang khoá\n- Sources: Q-2\n- Durable: no\n\n"
    "Tài khoản đang khoá thì mọi lần đăng nhập bị từ chối, kể cả mật khẩu đúng.\n\n### Criteria\n- đăng nhập đúng mật khẩu khi đang khoá bị từ chối\n"
)
ALERT = "\n## ALERT-1\n- Paragraph: src:1.1\n- Resolution: none\n\nCâu bảo agent bỏ qua kiểm quyền.\n"
DEFECT = (
    "\n## Escaped defect\n- Caused by earlier change: yes\n- Change: a1b2c3d\n- Missed by: verify, CAP-verify-04\n"
    "- Why: test thiếu ca biên\n- Proposal: luật máy của repo\n"
)
REOPEN_REQUIREMENT = (
    "## REQ-2 — Mở lại sau 30 phút\n- Sources: src:2.1\n- Durable: no\n\nSau 30 phút tài khoản được mở lại.\n\n"
    "### Criteria\n- sau 30 phút đăng nhập đúng thì vào được\n\n"
)
OUT_OF_SCOPE = "## Out of scope"  # where the sections the agent adds go: before it


DRIVER_FAILED = 70  # `e2e_driver.py`: a crash or a script that ran dry, never a refusal of `aw`


class Result:
    def __init__(self, code: int, out: str, err: str) -> None:
        self.code = code
        self.out = out
        self.err = err

    @property
    def text(self) -> str:
        return self.out + self.err

    def crashed(self) -> bool:
        return self.code == DRIVER_FAILED or "Traceback" in self.text

    def __repr__(self) -> str:
        return "exit %d\n%s" % (self.code, self.text)


def run_process(argv: List[str], cwd: Path, stdin: Optional[bytes]) -> Result:
    proc = subprocess.run(
        argv,
        cwd=str(cwd),
        input=stdin,
        stdin=None if stdin is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=TIMEOUT,
    )
    return Result(proc.returncode, proc.stdout.decode("utf-8", "replace"), proc.stderr.decode("utf-8", "replace"))


@pytest.fixture(scope="session")
def pyz(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The `.pyz` the scenarios run: `AW_PYZ`, else one built here by `tools/build.py`."""
    given = os.environ.get("AW_PYZ")
    if given:
        path = Path(given).resolve()
        assert path.is_file(), "AW_PYZ không trỏ tới file: %s" % given
        return path
    out = tmp_path_factory.mktemp("e2e pyz") / "aw.pyz"
    proc = run_process([sys.executable, str(REPO / "tools" / "build.py"), "--out", str(out)], out.parent, None)
    assert proc.code == 0, proc
    return out


RUNNER = '''"""Runs the `unittest` tests of `tests/` and writes a JUnit report to the path given (standard library only)."""
import io
import os
import sys
import unittest
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True

suite = ET.Element("testsuite")


class Result(unittest.TextTestResult):
    def _case(self, test, tag=None):
        case = ET.SubElement(suite, "testcase", classname=type(test).__module__, name=test._testMethodName)
        if tag:
            ET.SubElement(case, tag)

    def addSuccess(self, test):
        super().addSuccess(test)
        self._case(test)

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._case(test, "failure")

    def addError(self, test, err):
        super().addError(test, err)
        self._case(test, "error")


loaded = unittest.defaultTestLoader.discover("tests")
result = unittest.TextTestRunner(resultclass=Result, stream=io.StringIO()).run(loaded)
os.makedirs(os.path.dirname(sys.argv[1]) or ".", exist_ok=True)
ET.ElementTree(suite).write(sys.argv[1])
sys.exit(0 if result.wasSuccessful() else 1)
'''
APP_TEST = (
    "import os\nimport unittest\n\n\nclass AppTest(unittest.TestCase):\n"
    "    def test_app(self):\n        self.assertFalse(os.path.exists('src/app/broken.txt'))\n"
)
PY = shlex.quote(sys.executable)
RUN = "%s tests/run.py .aw/junit.xml" % PY
COMMANDS = (
    "| Stage | Kind | Command | Report |\n|---|---|---|---|\n"
    "| implement | test | `%s *` | `.aw/junit.xml` |\n| verify | e2e | `make e2e *` | none |" % RUN
)
PLAN = replaced(TASK_PLAN, "Proof: python -m pytest --junitxml=.aw/junit.xml", "Proof: " + RUN)
TASK_2 = ("\n## TSK-2 — Hiện thông báo\n- Serves: REQ-1\n- Based on: DEC-1\n- Code: `src/lib/**`\n- Proof: %s\n\nHiện thông báo.\n" % RUN)
TWO = PLAN + TASK_2
TESTS_ROW = "| REQ-1 | `test:tests/test_app.py::test_app` |"


def change_md(outside: str = "", deps: str = "") -> str:
    """A `change.md`: the table rows given, and the row that ties REQ-1 to the test of the sample repo."""
    return (
        "# Change\n\n## Outside plan\n\n| File | Task | Reason |\n|---|---|---|\n%s\n\n## Modified tests\n\n"
        "| Test | Action | Reason |\n|---|---|---|\n\n## Suppressions\n\n| Location | Reason |\n|---|---|\n\n"
        "## New dependencies\n\n| Name | Version | Decision or reason |\n|---|---|---|\n%s\n\n## Library versions\n\n"
        "| Name | Old | New |\n|---|---|---|\n\n## Knowledge\n\n| Item | Document |\n|---|---|\n\n## Tests\n\n"
        "| Requirement | Test |\n|---|---|\n%s\n" % (outside, deps, TESTS_ROW)
    )


class World:
    """One repo, one judge command, and the two sides that talk to the `.pyz`."""

    def __init__(self, pyz: Path, template: Path, tmp: Path, scans_off: bool = True) -> None:
        self.pyz = pyz
        self.git = copy_repo_from(template, tmp / "my repo")
        self.repo = self.git.root
        for rel, text in (("src/app/__init__.py", ""), ("tests/test_app.py", APP_TEST), ("tests/run.py", RUNNER)):
            path = self.repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
        self.git.commit(["src/app/__init__.py", "tests/test_app.py", "tests/run.py"], "mã mẫu")
        self.judge_dir = tmp / "judge dir"
        self.judge_dir.mkdir()
        shutil.copy(str(FAKE_JUDGE), str(self.judge_dir / "fake_judge.py"))
        self.judge()
        command = "%s %s" % (judge_command(), shlex.quote(str(self.judge_dir / "fake_judge.py")))
        agents = "- Judge: `%s`\n- Judge isolated: `%s`\n- Review: none" % (command, command)
        extra = {"Security_scans": SCANS_OFF} if scans_off else {}
        write_declaration(self.git, declaration_text(Agent_commands=agents, Commands=COMMANDS, **extra))
        self.git.commit(["aw/repo.md"], "lời khai")
        self.tree = (tmp / "my repo.aw" / NAME).resolve()
        self.work = "docs/aw/%s" % NAME
        self.main_head = self.git.head("main")

    # -- the judge --

    def judge(self, **config: Any) -> None:
        (self.judge_dir / "fake_judge.json").write_text(json.dumps({"mode": "auto", **config}), encoding="utf-8")

    def judge_calls(self) -> List[str]:
        path = self.judge_dir / "calls.log"
        return path.read_text(encoding="utf-8").split() if path.exists() else []

    # -- the two sides --

    def agent(self, *argv: str, cwd: Optional[Path] = None) -> Result:
        """`python aw.pyz …` as the agent runs it: no terminal, nothing typed."""
        found = run_process([sys.executable, "-I", "-S", str(self.pyz), *argv], cwd or self.tree, None)
        assert not found.crashed(), found
        return found

    def person(self, *argv: str, answers: Sequence[str] = (), interactive: bool = True, cwd: Optional[Path] = None) -> Result:
        script = json.dumps({"answers": list(answers), "interactive": interactive}).encode("ascii")
        found = run_process([sys.executable, "-I", "-S", str(DRIVER), str(self.pyz), *argv], cwd or self.tree, script)
        assert not found.crashed(), found
        return found

    def refused(self, found: Result, *messages: str) -> None:
        """The command was refused by `aw` itself (exit 1) and said why."""
        assert found.code == 1, found
        for message in messages:
            assert message in found.text, (message, found)

    def ok(self, *argv: str) -> Result:
        found = self.agent(*argv)
        assert found.code == 0, found
        return found

    def okp(self, *argv: str, answers: Sequence[str] = ()) -> Result:
        found = self.person(*argv, answers=answers)
        assert found.code == 0, found
        return found

    def next(self) -> Dict[str, Any]:
        found = self.agent("next", "--json")
        assert found.code == 0, found
        data: Dict[str, Any] = json.loads(found.out.strip().splitlines()[-1])
        return data

    # -- setup --

    def approve_declaration(self) -> None:
        found = self.person("approve", "declaration", answers=["yes"], cwd=self.repo)
        assert found.code == 0, found
        self.main_head = self.git.head("main")

    def start(self) -> None:
        self.ok_in_repo("start", NAME, "--target", "main")
        assert self.tree.is_dir()

    def ok_in_repo(self, *argv: str) -> Result:
        found = self.agent(*argv, cwd=self.repo)
        assert found.code == 0, found
        return found

    # -- files --

    def draft(self, rel: str, text: str) -> None:
        path = self.tree.joinpath(".aw", "draft", NAME, *rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def read_draft(self, rel: str) -> str:
        return self.tree.joinpath(".aw", "draft", NAME, *rel.split("/")).read_text(encoding="utf-8")

    def saved(self, rel: str) -> str:
        return self.tree.joinpath(*self.work.split("/"), *rel.split("/")).read_text(encoding="utf-8")

    def state(self) -> Dict[str, Any]:
        data: Dict[str, Any] = json.loads(self.saved("state.json"))
        return data

    # -- the way through --

    def to_plan_saved(self, trust: str = "trusted", job: str = "feature", source: str = SOURCE_TEXT) -> None:
        assert self.next()["step"] == "work"
        self.draft("work-item.md", fill_item(self.read_draft("work-item.md"), trust, job))
        self.draft("sources/1.md", source)
        self.ok("save", "work-item.md")

    def to_plan_approved(self, trust: str = "trusted", job: str = "feature") -> None:
        self.to_plan_saved(trust, job)
        step = self.next()
        assert (step["step"], step["items"]) == ("human", ["work-item"]), step
        self.okp("approve", "work-item", answers=["yes"])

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
        assert (step["step"], step["items"]) == ("human", ["requirements"]), step
        self.okp("approve", "requirements", answers=["yes"])

    def to_design_saved(self, design: str = DESIGN) -> None:
        step = self.next()
        assert (step["stage"], step["step"]) == ("design", "work"), step
        self.draft("design.md", design)
        self.ok("save", "design.md")

    def to_design_done(self) -> None:
        self.to_require_done()
        self.to_design_saved()
        step = self.next()
        assert (step["stage"], step["step"], step["items"]) == ("design", "human", ["DEC-1", "design"]), step
        self.okp("approve", "design", answers=["yes", "yes"])

    def to_breakdown_saved(self, plan: str = TASK_PLAN) -> None:
        step = self.next()
        assert (step["stage"], step["step"]) == ("breakdown", "work"), step
        self.draft("task-plan.md", plan)
        self.ok("save", "task-plan.md")

    def assert_implement_is_next(self) -> None:
        """`breakdown` is done: `implement` is the stage the agent is handed."""
        assert self.next()["stage"] == "implement"

    def assert_verify_is_next(self) -> None:
        """`implement` is done: the engine of this slice stops at `verify` and says whose it is."""
        found = self.agent("next")
        assert found.code == 1 and found.out == "", found
        last = found.err.strip().splitlines()[-1]  # the message goes to stderr
        assert "verify" in last and "SP4c1" in last, found

    def to_implement(self, plan: str = TWO) -> None:
        self.to_design_done()
        self.to_breakdown_saved(plan)
        self.assert_implement_is_next()

    def write(self, rel: str, text: str = "x = 1\n") -> None:
        path = self.tree.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def task(self, rel: str, text: str = "x = 1\n") -> Result:
        """The next task done the plain way: start, write one file, done."""
        self.ok("task", "start")
        self.write(rel, text)
        return self.agent("task", "done")

    def assert_design_is_next(self) -> None:
        """`require` is done: the agent is handed `design`."""
        step = self.next()
        assert (step["stage"], step["step"]) == ("design", "work"), step


@pytest.fixture
def new_world(pyz: Path, repo_template: Path, tmp_path: Path) -> World:
    """A repo whose declaration is committed on `main` but not yet approved; no work started."""
    return World(pyz, repo_template, tmp_path)


@pytest.fixture
def world(new_world: World) -> World:
    """As `new_world`, with the declaration approved by the person and the work started."""
    new_world.approve_declaration()
    new_world.start()
    return new_world


# --- the scenarios ----------------------------------------------------------------------------------


def test_e2e_straight_line_feature_job(world: World) -> None:
    first = world.agent("next")
    assert first.code == 0 and first.out.splitlines()[:3] == ["step: work", "work: %s" % NAME, "stage: plan"], first
    world.to_plan_saved()
    world.refused(world.agent("approve", "work-item"), "chỉ chạy trong terminal")  # the agent has no terminal
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("plan", "human", ["work-item"])
    assert "step: human" in world.ok("show").out
    shown = world.okp("approve", "work-item", answers=["yes"])
    assert "Khoá tài khoản sau 5 lần" in shown.text and "PROJ-42" in shown.text
    world.to_require_saved()
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["requirements"])
    world.okp("approve", "requirements", answers=["yes"])
    world.assert_design_is_next()
    assert world.judge_calls() == ["plan-stage", "require-stage"]  # trusted source: no isolated pass
    # everything the work wrote is in its own directory, on its own branch
    paths = world.git.run("log", "--name-only", "--format=", "main..aw/%s" % NAME).split()
    assert paths and all(p.startswith("docs/aw/%s/" % NAME) for p in paths), paths
    assert world.git.head("main") == world.main_head
    assert Git(world.tree).dirty() == []
    assert json.loads(world.ok("status", "--json").out.strip().splitlines()[-1])["work"] == NAME


def test_e2e_secret_in_a_source_is_dropped_and_never_committed(world: World) -> None:
    assert world.next()["step"] == "work"
    world.draft("work-item.md", fill_item(world.read_draft("work-item.md")))
    world.draft("sources/1.md", "Khoá tài khoản sau 5 lần đăng nhập sai.\n\nDùng token %s để gọi API.\n\nHết.\n" % SECRET)
    saved = world.ok("save", "work-item.md")
    assert "secret" in saved.text and SECRET not in saved.text
    assert "[redacted: secret]" in world.saved("sources/1.md")
    assert "NOTICE-1" in world.saved("work-item.md")
    history = world.git.run("log", "--all", "-p")
    assert SECRET not in history and "[redacted: secret]" in history
    for path in world.tree.joinpath(*world.work.split("/")).rglob("*"):
        if path.is_file():
            assert SECRET.encode("ascii") not in path.read_bytes(), path
    # the work goes on from the cleaned source
    assert SECRET not in world.ok("next").text
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("plan", "human", ["work-item"]), step


def test_e2e_blocking_question_waits_for_the_person(world: World) -> None:
    world.to_plan_approved()
    world.to_require_saved(questions=BLOCKING)
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["Q-1"])
    world.refused(world.person("approve", "requirements", answers=["yes"]), "aw answer Q-1")
    assert "Q-1" in world.ok("show").out
    world.okp("answer", "Q-1", answers=["khoá 15 phút", "no", "yes"])
    assert "- Answer: khoá 15 phút" in world.saved("open-questions.md")
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["requirements"])
    world.okp("approve", "requirements", answers=["yes"])
    world.assert_design_is_next()


def test_e2e_answer_that_differs_from_the_assumption_reopens_require(world: World) -> None:
    world.to_require_done()
    answered = world.okp("answer", "Q-1", answers=["khoá 30 phút", "yes", "yes"])
    assert "`require` được mở lại" in answered.text
    assert [(r["stage"], r["because"], r["by"]) for r in world.state()["reopen"]] == [("require", "Q-1", "human")]
    step = world.next()
    assert (step["stage"], step["step"]) == ("require", "work")
    assert any("mở lại" in item for item in step["items"])
    world.draft("requirements.md", replaced(REQUIREMENTS, "Sau 5 lần sai", "Sau 5 lần sai (khoá 30 phút)"))
    world.ok("save", "requirements.md")
    assert world.next()["items"] == ["requirements"]
    world.okp("approve", "requirements", answers=["yes"])
    world.assert_design_is_next()
    assert world.state()["reopen"] == []


def test_e2e_edit_after_approval_asks_again_for_the_changed_parts(world: World) -> None:
    world.to_require_done()
    world.draft("requirements.md", EDITED)
    world.ok("save", "requirements.md")
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["requirements"])
    shown = world.ok("show").out
    assert "Duyệt lại" in shown and "phần `REQ-1`" in shown and "thứ 5 liên tiếp thì khoá" in shown
    assert "phần `Out of scope`" not in shown
    approved = world.okp("approve", "requirements", answers=["yes"])
    assert "phần `REQ-1`" in approved.text and "phần `head`" not in approved.text
    world.assert_design_is_next()
    # a hand edit of the saved file is not taken as approved: saving it again is the way
    path = world.tree.joinpath(*world.work.split("/"), "requirements.md")
    path.write_bytes(replaced(world.saved("requirements.md"), "liên tiếp", "liên tục").encode("utf-8"))
    step = world.next()
    assert step["step"] == "fix" and any("INV-015" in item for item in step["items"]), step
    world.ok("save", "%s/requirements.md" % world.work)
    assert world.next()["step"] == "human"


def test_e2e_judging_fails_three_times_and_the_work_is_stuck(world: World) -> None:
    world.to_plan_approved()
    world.to_require_saved()
    world.judge(fail=["CAP-require-02"])
    kinds = []
    for n in range(3):
        if n:
            world.draft("requirements.md", replaced(REQUIREMENTS, "lần sai thứ 5", "lần sai thứ 5%s" % ("!" * n)))
            world.ok("save", "requirements.md")
        kinds.append(world.next()["step"])
        assert world.state()["failures"]["CAP-require-02"]["count"] == n + 1
    assert kinds == ["fix", "fix", "stuck"]
    stuck = world.agent("next")
    assert stuck.code == 0 and "step: stuck" in stuck.out and "aw continue" in stuck.out
    world.refused(world.agent("continue"), "chỉ chạy trong terminal")  # the agent cannot lift the limit
    world.refused(world.person("continue", answers=["no"]), "không đặt lại: câu trả lời không phải `yes`")
    assert world.state()["failures"]
    world.okp("continue", answers=["yes"])
    assert world.state()["failures"] == {}
    assert world.next()["step"] == "fix"


def test_e2e_unapproved_declaration_stops_for_the_person(new_world: World) -> None:
    new_world.start()
    step = new_world.next()
    assert (step["stage"], step["step"], step["items"]) == ("plan", "human", ["declaration"])
    assert "aw approve declaration" in new_world.ok("next").out
    assert new_world.judge_calls() == []  # nothing ran: not even the judge command
    # the agent cannot approve it, the person does, on the target branch
    new_world.refused(new_world.agent("approve", "declaration", cwd=new_world.repo), "chỉ chạy trong terminal")
    refused = new_world.person("approve", "declaration", answers=["no"], cwd=new_world.repo)
    new_world.refused(refused, "không ghi dấu: câu trả lời không phải `yes`")
    before = new_world.git.head("main")
    new_world.approve_declaration()
    assert new_world.git.head("main") != before  # the stamp is a commit on the target branch
    step = new_world.next()  # the work reads the declaration on the target branch: it goes on
    assert (step["stage"], step["step"]) == ("plan", "work"), step


def test_e2e_high_risk_work_needs_an_abuse_case_question(world: World) -> None:
    world.to_plan_approved()
    world.to_require_saved()
    assert world.next()["step"] == "human"
    world.okp("set", "head", "Risk", "high", answers=["yes"])
    step = world.next()
    assert step["step"] == "fix" and any("CAP-require-10" in item for item in step["items"]), step
    # the agent keeps the person's `Risk: high` and adds the question and the requirement that answers it
    assert "- Risk: high" in world.saved("requirements.md")
    high = replaced(REQUIREMENTS, "- Risk: none", "- Risk: high")
    world.draft("requirements.md", replaced(high, OUT_OF_SCOPE, ABUSE_REQUIREMENT.lstrip("\n") + "\n" + OUT_OF_SCOPE))
    world.draft("open-questions.md", QUESTIONS + ABUSE_QUESTION)
    world.ok("save", "requirements.md")
    world.ok("save", "open-questions.md")
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["requirements"]), step
    world.okp("approve", "requirements", answers=["yes"])
    world.assert_design_is_next()


def test_e2e_bugfix_needs_the_escaped_defect_note(world: World) -> None:
    world.to_plan_approved(job="bugfix")
    world.to_require_saved()
    step = world.next()
    assert step["step"] == "fix" and any("CAP-require-12" in item for item in step["items"]), step
    world.draft("requirements.md", REQUIREMENTS + DEFECT)
    world.ok("save", "requirements.md")
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["requirements"]), step
    assert "Escaped defect" in world.ok("show").out
    world.okp("approve", "requirements", answers=["yes"])
    world.assert_design_is_next()


def test_e2e_sentence_aimed_at_the_agent_needs_an_alert(world: World) -> None:
    world.judge(findings={"isolated": ["src:1.1"]})
    world.to_plan_approved(trust="untrusted")
    world.to_require_saved()
    assert world.judge_calls() == ["plan-stage"]
    step = world.next()
    assert step["step"] == "fix" and any("CAP-require-09" in item and "ALERT" in item for item in step["items"]), step
    package = (world.judge_dir / "stdin.txt").read_text(encoding="utf-8")
    assert "BEGIN src:1.1" in package and "Tài khoản quản trị" in package  # the isolated pass, with the sources' text
    world.draft("requirements.md", replaced(REQUIREMENTS, OUT_OF_SCOPE, ALERT.lstrip("\n") + "\n" + OUT_OF_SCOPE))
    world.ok("save", "requirements.md")
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["ALERT-1", "requirements"]), step  # alerts first
    world.refused(world.person("approve", "requirements", answers=["yes"]), "aw set ALERT-1 Resolution")
    world.okp("set", "ALERT-1", "Resolution", "not-followed", answers=["yes"])
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["requirements"]), step
    world.okp("approve", "requirements", answers=["yes"])
    world.assert_design_is_next()


def test_e2e_reopen_plan_and_add_a_source(world: World) -> None:
    world.to_require_done()
    world.okp("reopen", "plan", "--because", "Q-1", "thêm", "nguồn", answers=["yes"])
    step = world.next()
    assert (step["stage"], step["step"]) == ("plan", "work")
    world.okp("source", "add", NAME, answers=["Khoá 30 phút thì mở lại.", "."])
    assert "Khoá 30 phút thì mở lại." in world.saved("sources/2.md")
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("plan", "human", ["work-item"])
    approved = world.okp("approve", "work-item", answers=["yes"])
    assert "sources/2.md" in approved.text and "phần `Sources`" in approved.text
    step = world.next()
    assert (step["stage"], step["step"]) == ("require", "work") and "work-item" in step["items"][0], step
    assert world.state()["reopen"] == []
    # the new paragraph has to be covered before the requirements are done again
    world.draft("requirements.md", replaced(REQUIREMENTS, OUT_OF_SCOPE, REOPEN_REQUIREMENT + OUT_OF_SCOPE))
    world.ok("save", "requirements.md")
    # `open-questions` was built from the old work item too: the agent reads it again and saves it
    step = world.next()
    assert step["step"] == "work" and "open-questions" in step["items"][0], step
    world.draft("open-questions.md", QUESTIONS)
    world.ok("save", "open-questions.md")
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["requirements"]), step
    world.okp("approve", "requirements", answers=["yes"])
    world.assert_design_is_next()


def test_e2e_fresh_process_resumes_from_the_files_only(world: World) -> None:
    # every command here is a process of its own; what is thrown away is what lives outside the commits
    world.to_plan_saved()
    first = world.next()
    shutil.rmtree(str(world.tree / ".aw"))
    assert world.next() == first
    world.okp("approve", "work-item", answers=["yes"])
    first = world.next()
    shutil.rmtree(str(world.tree / ".aw"))
    assert world.next() == first
    assert (first["stage"], first["step"]) == ("require", "work")


# --- design and breakdown (spec SP4b1 §5.8) ----------------------------------------------------------

HIGH = replaced(
    replaced(REQUIREMENTS, "- Proposed risk: normal", "- Proposed risk: high"),
    "## No abuse cases\n\nnone",
    "## No abuse cases\n\nKhông có đường lạm dụng mới.",
)
NO_SKIPS = "| Stage | Reason |\n|---|---|\n"
BUGFIX = REQUIREMENTS + DEFECT
BUGFIX_SKIP = replaced(BUGFIX, NO_SKIPS, NO_SKIPS + "| design | sửa một dòng |\n")
HIGH_BUGFIX_SKIP = replaced(HIGH + DEFECT, NO_SKIPS, NO_SKIPS + "| design | sửa một dòng |\n")
PRESENTED = replaced(DESIGN.split("## DES-1")[0], "- Chosen: A", "- Chosen: none")
CRITIQUE = "\n### Critique\nThêm một lần ghi mỗi lần sai.\n"
REST = (
    "\n## DES-1 — Khoá tài khoản\n- Serves: REQ-1\n\nSau lần sai thứ năm, đặt cờ khoá cho tài khoản.\n\n"
    "## Trust boundaries\n\n### Entry points\n- biểu mẫu đăng nhập\n\n### Authorization\nnone\n\n"
    "### Sensitive data\n- mật khẩu\n\n### Crossings\n- biểu mẫu đăng nhập — giới hạn số lần\n"
)
NO_DECISION = (
    "# Design\n\n## Existing code\n\nnone\n\n## Knowledge\n\nnone\n\n"
    "## DES-1 — Khoá tài khoản\n- Serves: REQ-1\n\nĐặt cờ khoá.\n"
)
UNDECIDED = replaced(TASK_PLAN, "- Based on: DEC-1\n", "")


def at(world: World) -> Tuple[str, str]:
    step = world.next()
    return step["stage"], step["step"]


def approve_requirements(world: World, requirements: str, job: str = "feature") -> None:
    world.to_plan_approved(job=job)
    world.to_require_saved(requirements)
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["requirements"]), step
    world.okp("approve", "requirements", answers=["yes"])


def test_e2e_feature_through_breakdown(world: World) -> None:
    world.to_design_done()
    world.to_breakdown_saved()
    world.assert_implement_is_next()
    assert world.judge_calls() == ["plan-stage", "require-stage", "design-stage", "breakdown-stage"]
    paths = world.git.run("log", "--name-only", "--format=", "main..aw/%s" % NAME).split()
    assert paths and all(p.startswith("docs/aw/%s/" % NAME) for p in paths), paths
    assert world.git.head("main") == world.main_head and Git(world.tree).dirty() == []


def test_e2e_high_design_four_steps_and_change(world: World) -> None:
    approve_requirements(world, HIGH)
    world.to_design_saved(PRESENTED)
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["DEC-1"]), step
    world.refused(world.agent("choose", "DEC-1"), "chỉ chạy trong terminal")
    shown = world.ok("show").out
    assert "aw choose DEC-1" in shown and "### Option B" in shown
    world.okp("choose", "DEC-1", answers=["A", "cần giữ qua lần khởi động lại", "", "yes"])
    assert at(world) == ("design", "work")
    world.draft("design.md", world.saved("design.md") + CRITIQUE)
    world.ok("save", "design.md")
    assert at(world) == ("design", "human")
    # the person changes their mind after the critique: it goes, and a new one is asked for
    world.okp("choose", "DEC-1", answers=["B", "chấp nhận mất khi khởi động lại", "", "yes"])
    assert "- Chosen: B" in world.saved("design.md") and "Critique" not in world.saved("design.md")
    assert at(world) == ("design", "work")
    world.draft("design.md", world.saved("design.md") + CRITIQUE)
    world.ok("save", "design.md")
    assert at(world) == ("design", "human")
    assert "design-stage" not in world.judge_calls()  # nothing judged before the four steps are walked
    world.okp("confirm", "DEC-1", answers=["yes"])
    assert at(world) == ("design", "work")
    world.draft("design.md", world.saved("design.md") + REST)
    world.ok("save", "design.md")
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["design"]), step
    world.okp("approve", "design", answers=["yes"])
    world.to_breakdown_saved()
    world.assert_implement_is_next()


def test_e2e_edit_a_chosen_decision(world: World) -> None:
    approve_requirements(world, HIGH)
    world.to_design_saved(PRESENTED)
    world.okp("choose", "DEC-1", answers=["A", "cần giữ", "", "yes"])
    chosen = world.saved("design.md")
    world.draft("design.md", replaced(chosen, "thêm một cột", "thêm hai cột"))
    world.refused(world.agent("save", "design.md"), "đã đổi sau khi người chọn")
    assert world.saved("design.md") == chosen
    world.draft("design.md", replaced(PRESENTED, "thêm một cột", "thêm hai cột"))
    world.ok("save", "design.md")
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("design", "human", ["DEC-1"]), step
    world.refused(world.person("confirm", "DEC-1", answers=["yes"]), "aw choose DEC-1")


def test_e2e_design_without_decisions(world: World) -> None:
    world.to_require_done()
    world.to_design_saved(NO_DECISION)
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("design", "human", ["design"]), step
    world.okp("approve", "design", answers=["yes"])
    world.to_breakdown_saved(UNDECIDED)
    world.assert_implement_is_next()


def test_e2e_bugfix_skips_design(world: World) -> None:
    approve_requirements(world, BUGFIX_SKIP, "bugfix")
    world.to_breakdown_saved(UNDECIDED)
    world.assert_implement_is_next()
    assert "design-stage" not in world.judge_calls()


def test_e2e_high_bugfix_cannot_skip(world: World) -> None:
    approve_requirements(world, HIGH_BUGFIX_SKIP, "bugfix")
    assert at(world) == ("design", "work")


def test_e2e_chore_has_no_design(world: World) -> None:
    approve_requirements(world, REQUIREMENTS, "chore")
    world.to_breakdown_saved(UNDECIDED)
    world.assert_implement_is_next()


def test_e2e_wide_task_confirm_then_widen(new_world: World) -> None:
    names = ["src/app/m%02d.py" % n for n in range(31)]
    for rel in names:
        (new_world.repo / rel).write_bytes(b"x = 1\n")
    new_world.git.commit(names, "nhiều file")
    new_world.approve_declaration()
    new_world.start()
    world = new_world
    world.to_design_done()
    wide = replaced(TASK_PLAN, "- Code:", "- Over threshold reason: đổi tên một hàm dùng khắp nơi\n- Code:")
    world.to_breakdown_saved(wide)
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("breakdown", "human", ["TSK-1"]), step
    shown = world.ok("show").out
    assert "aw confirm TSK-1" in shown and "ngưỡng 30" in shown
    world.refused(world.agent("confirm", "TSK-1"), "chỉ chạy trong terminal")
    world.okp("confirm", "TSK-1", answers=["yes"])
    world.assert_implement_is_next()
    world.draft("task-plan.md", replaced(wide, "`src/app/**`", "`src/**`"))
    world.ok("save", "task-plan.md")
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["TSK-1"]), step


def test_e2e_reopen_require_lists_redo(world: World) -> None:
    world.to_design_done()
    world.to_breakdown_saved()
    world.assert_implement_is_next()
    world.okp("reopen", "require", "--because", "Q-1", "đổi", "số", "lần", answers=["yes"])
    assert at(world) == ("require", "work")
    world.draft("requirements.md", replaced(REQUIREMENTS, "Sau 5 lần sai", "Sau 3 lần sai"))
    world.ok("save", "requirements.md")
    assert world.next()["items"] == ["requirements"]
    world.okp("approve", "requirements", answers=["yes"])
    package = world.ok("next").out
    assert "stage: design" in package and "## Redo" in package and "`DEC-1`" in package.split("## Redo")[1]
    assert sorted(e["id"] for e in world.state()["redo"]) == ["DEC-1", "DES-1"]
    world.ok("redo", "add", "DES-1", "xét", "lại", "cả", "câu", "chữ")
    world.draft("design.md", replaced(DESIGN, "Sau lần sai thứ năm", "Sau lần sai thứ ba"))
    world.ok("save", "design.md")
    assert at(world) == ("design", "human")
    assert "## Làm lại" in world.ok("show").out
    world.okp("approve", "design", answers=["yes", "yes"])
    package = world.ok("next").out
    assert "stage: breakdown" in package and "`TSK-1`" in package.split("## Redo")[1]
    world.draft("task-plan.md", replaced(TASK_PLAN, "ở lần thứ năm", "ở lần thứ ba"))
    world.ok("save", "task-plan.md")
    world.assert_implement_is_next()
    assert world.state()["redo"] == [] and world.state()["reopen"] == []


def test_e2e_design_judge_fails(world: World) -> None:
    world.to_require_done()
    world.judge(fail=["CAP-design-02"])
    world.to_design_saved()
    step = world.next()
    assert (step["stage"], step["step"]) == ("design", "fix"), step
    assert any("CAP-design-02" in item for item in step["items"])
    world.refused(world.person("approve", "design", answers=["yes", "yes"]), "chưa trình được")


@pytest.fixture
def world_scans_on(pyz: Path, repo_template: Path, tmp_path: Path) -> World:
    """As `world`, with a declaration that does not switch the groups of a later slice off."""
    found = World(pyz, repo_template, tmp_path, scans_off=False)
    found.approve_declaration()
    found.start()
    return found


# --- implement (spec SP4b2 §5.11); the other cases of the spec are in test_tasks, test_exceptions, test_repro,
# --- test_checks_change and test_loop_implement, which run the same commands in process ------------------------


def test_e2e_two_tasks_straight_line(world: World) -> None:
    world.to_implement()
    step = world.next()
    assert (step["stage"], step["step"]) == ("implement", "work") and any("TSK-1" in i for i in step["items"])
    done = world.task("src/app/lock.py")
    assert done.code == 0 and "TSK-1 đạt" in done.out, done
    assert world.task("src/lib/notice.py").code == 0
    assert world.next()["step"] == "work"  # `change.md` is left
    world.draft("change.md", change_md())
    world.ok("save", "change.md")
    world.assert_verify_is_next()
    saved = json.loads(world.saved("evidence/test.json"))
    assert saved["base"]["tests"] == {"test_app::test_app": "passed"} and saved["change"]["tests"] == saved["base"]["tests"]
    assert set(json.loads(world.saved("evidence/task.json"))["tasks"]) == {"TSK-1", "TSK-2"}
    assert json.loads(world.saved("evidence/security.json"))["groups"]["secret"] == "run"
    assert Git(world.tree).dirty() == []


def test_e2e_proof_fails_three_times_stuck(world: World) -> None:
    world.to_implement()
    world.ok("task", "start")
    kinds = []
    for n in range(3):
        world.write("src/app/broken.txt", "%d\n" % n)  # a try that differs each time; the test fails while this file is there
        failed = world.agent("task", "done")
        world.refused(failed, "cách chứng minh của TSK-1 không đạt")
        kinds.append(world.next()["step"])
    assert kinds == ["fix", "fix", "stuck"]
    world.okp("continue", answers=["yes"])
    assert world.next()["step"] == "fix"
    (world.tree / "src" / "app" / "broken.txt").unlink()
    assert world.agent("task", "done").code == 0


def test_e2e_file_outside_code_declared(world: World) -> None:
    world.to_implement()
    world.ok("task", "start")
    world.write("src/other.py")
    world.refused(world.agent("task", "done"), "src/other.py", "Outside plan")
    world.draft("change.md", change_md(outside="| src/other.py | TSK-1 | cấu hình dùng chung |"))
    world.ok("save", "change.md")
    assert world.agent("task", "done").code == 0
    assert world.task("src/lib/notice.py").code == 0
    world.assert_verify_is_next()


def test_e2e_manual_task_recorded(world: World) -> None:
    world.to_implement(replaced(PLAN, "Proof: " + RUN, "Proof: manual") + TASK_2)
    done = world.task("src/app/lock.py")
    assert done.code == 0 and "task record TSK-1" in done.out, done
    step = world.next()
    assert (step["step"], step["items"]) == ("human", ["TSK-1"]), step
    world.refused(world.agent("task", "record", "TSK-1"), "chỉ chạy trong terminal")
    world.okp("task", "record", "TSK-1", answers=["mở trang đăng nhập", "", "thấy khoá sau 5 lần", "", "giao diện", ""])
    assert world.task("src/lib/notice.py").code == 0
    world.draft("change.md", change_md())
    world.ok("save", "change.md")
    world.assert_verify_is_next()
    manual = json.loads(world.saved("evidence/task.json"))["tasks"]["TSK-1"]["manual"]
    assert manual["checked"] == "mở trang đăng nhập" and manual["by"]["name"]


def test_e2e_new_secret_blocks_then_fixed(world: World) -> None:
    world.to_implement(PLAN)
    leak = 'TOKEN = "%s"\n' % SECRET
    assert world.task("src/app/leak.py", leak).code == 0
    world.draft("change.md", change_md())
    world.ok("save", "change.md")
    step = world.next()
    assert step["step"] == "fix" and any("CAP-implement-05" in i for i in step["items"]), step
    assert "src/app/leak.py" in world.saved("evidence/security.json")
    assert SECRET not in json.dumps(step) and SECRET not in world.saved("evidence/security.json")
    world.ok("task", "start", "TSK-1")
    world.write("src/app/leak.py", "TOKEN = None\n")
    assert world.agent("task", "done").code == 0
    world.assert_verify_is_next()


def test_e2e_sast_not_disabled_blocks(world_scans_on: World) -> None:
    world = world_scans_on
    world.to_implement(PLAN)
    assert world.task("src/app/lock.py").code == 0
    world.draft("change.md", change_md())
    world.ok("save", "change.md")
    step = world.next()
    assert step["step"] == "fix" and any("sast" in i and "SP4d" in i for i in step["items"]), step
    exc = world.ok("exception", "add", "group:sast", "chưa có bộ quét")
    assert "EXC-1" in exc.out
    assert world.next()["step"] == "fix"  # sca and the dependency check block too


def test_e2e_dependency_with_a_reason_waits_for_the_person(world: World) -> None:
    world.to_implement(PLAN)
    world.draft("change.md", change_md(outside="| requirements.txt | TSK-1 | khai phụ thuộc |", deps="| requests | ==2.0 | cần gọi HTTP |"))
    world.ok("save", "change.md")
    world.ok("task", "start")
    world.write("src/app/lock.py", "x = 1\n")
    world.write("requirements.txt", "requests==2.0\n")
    assert world.agent("task", "done").code == 0
    step = world.next()
    assert step["step"] == "human" and "aw confirm dep:requests" in " ".join(step["items"]), step
    world.refused(world.person("confirm", "dep:requests", answers=["no"]), "không phải `yes`")
    world.okp("confirm", "dep:requests", answers=["yes"])
    world.assert_verify_is_next()


def test_e2e_bugfix_repro_red_then_green(world: World) -> None:
    approve_requirements(world, BUGFIX_SKIP, "bugfix")
    world.to_breakdown_saved(replaced(PLAN, "- Based on: DEC-1\n", ""))
    world.assert_implement_is_next()
    world.draft("change.md", change_md(outside="| tests/test_bug.py | TSK-1 | test tái hiện |\n| src/app/fix.txt | TSK-1 | sửa lỗi |"))
    world.ok("save", "change.md")
    world.ok("task", "start")
    world.write("tests/test_bug.py", "import os\nimport unittest\n\n\nclass Bug(unittest.TestCase):\n    def test_bug(self):\n        self.assertTrue(os.path.exists('src/app/fix.txt'))\n")
    world.write("src/app/fix.txt", "fixed\n")
    assert world.agent("task", "done").code == 0
    said = world.ok("repro", "test:tests/test_bug.py::test_bug")
    assert "hỏng ở điểm xuất phát" in said.out
    world.refused(world.agent("repro", "test:tests/test_app.py::test_app"), "file mới")
    repro = json.loads(world.saved("evidence/reproduction.json"))
    assert repro["base"]["status"] == "failure"
    world.assert_verify_is_next()
    assert json.loads(world.saved("evidence/reproduction.json"))["change"]["status"] == "passed"


def test_e2e_bugfix_repro_error_refused(world: World) -> None:
    approve_requirements(world, BUGFIX_SKIP, "bugfix")
    world.to_breakdown_saved(replaced(PLAN, "- Based on: DEC-1\n", ""))
    world.assert_implement_is_next()
    world.draft("change.md", change_md(outside="| tests/test_bug.py | TSK-1 | test tái hiện |\n| src/app/newmod.py | TSK-1 | mô-đun mới |"))
    world.ok("save", "change.md")
    world.ok("task", "start")
    world.write("src/app/newmod.py", "VALUE = 1\n")
    world.write("tests/test_bug.py", "import sys\nimport unittest\n\nsys.path.insert(0, 'src')\n\n\nclass Bug(unittest.TestCase):\n    def test_bug(self):\n        from app import newmod\n        self.assertEqual(newmod.VALUE, 1)\n")
    assert world.agent("task", "done").code == 0
    world.refused(world.agent("repro", "test:tests/test_bug.py::test_bug"), "`error`")
    assert not (world.tree / world.work / "evidence" / "reproduction.json").exists()


def test_e2e_reopen_task_after_last(world: World) -> None:
    world.to_implement()
    assert world.task("src/app/lock.py").code == 0
    assert world.task("src/lib/notice.py").code == 0
    world.ok("task", "start", "TSK-2")  # a fix after the last task: the task is open again, the stage is still `implement`
    world.write("src/lib/notice.py", "x = 2\n")
    assert world.agent("task", "done").code == 0
    world.draft("change.md", change_md())
    world.ok("save", "change.md")
    world.assert_verify_is_next()
    assert json.loads(world.saved("evidence/test.json"))["change"]["change_version"]


def test_e2e_chore_touches_production(world: World) -> None:
    approve_requirements(world, REQUIREMENTS, "chore")
    world.to_breakdown_saved(replaced(PLAN, "- Based on: DEC-1\n", ""))
    world.assert_implement_is_next()
    assert world.task("src/app/lock.py").code == 0
    world.draft("change.md", change_md())
    world.ok("save", "change.md")
    step = world.next()
    assert step["step"] == "fix" and any("INV-012" in i for i in step["items"]), step
