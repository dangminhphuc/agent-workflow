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

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Sequence, Tuple

import pytest

from aw.git import Git

from .checks_data import DESIGN, NAME, QUESTIONS, REQUIREMENTS, TASK_PLAN
from .conftest import copy_repo_from, declaration_text, init_repo, judge_command, write_declaration
from .implement_data import SCANS_OFF, SCANS_ON
from .flow_data import SOURCE_TEXT, fill_item
from .signals_server import FakeServer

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


WORLDS: List["World"] = []  # those of the test that runs


@pytest.fixture(autouse=True)
def the_log_is_clean(no_log: None, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Whatever a scenario does, its diagnostic log (spec SP11) holds whole lines, no secret, no word the person
    typed as a source and no error of the engine, and git sees nothing of it."""
    monkeypatch.delenv("AW_LOG")
    WORLDS.clear()
    yield
    for world in WORLDS:
        folder = world.repo / ".aw" / "log"
        assert folder.is_dir()
        for path in folder.glob("*.jsonl"):
            text = path.read_text(encoding="utf-8")
            assert SECRET not in text and SOURCE_TEXT.split("\n")[0] not in text
            for line in map(json.loads, text.splitlines()):
                assert line["kind"] != "crash", line
        assert not [x for x in world.git.dirty() if x.startswith(".aw/log")]


class World:
    """One repo, one judge command, and the two sides that talk to the `.pyz`."""

    def __init__(
        self, pyz: Path, template: Path, tmp: Path, scans_off: bool = True,
        review: str = "none", commands: str = "", sections: Optional[Dict[str, str]] = None,
    ) -> None:
        WORLDS.append(self)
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
        agents = "- Judge: `%s`\n- Judge isolated: `%s`\n- Review: %s" % (command, command, review)
        extra = {"Security_scans": SCANS_OFF if scans_off else SCANS_ON}
        extra.update(sections or {})
        # `Engine` must pin the `.pyz` these scenarios run (spec SP4d4 §5), not the placeholder of `declaration_text`.
        pinned = declaration_text(Agent_commands=agents, Commands=commands or COMMANDS, **extra)
        pinned = pinned.replace("sha256:" + "0" * 64, "sha256:" + hashlib.sha256(pyz.read_bytes()).hexdigest(), 1)
        write_declaration(self.git, pinned)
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

    def to_breakdown_saved(self, plan: str = PLAN) -> None:
        step = self.next()
        assert (step["stage"], step["step"]) == ("breakdown", "work"), step
        self.draft("task-plan.md", plan)
        self.ok("save", "task-plan.md")

    def assert_implement_is_next(self) -> None:
        """`breakdown` is done: `implement` is the stage the agent is handed."""
        assert self.next()["stage"] == "implement"

    def assert_verify_is_next(self) -> None:
        """`implement` is done: the work is at `verify` (no review command here, so it asks for a session)."""
        found = self.agent("next")
        assert found.code == 0 and "stage: verify" in found.out, found
        assert "step: session" in found.out, found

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


def test_e2e_a_deleted_approval_record_stops_the_work_until_it_is_back(world: World) -> None:
    tree = Git(world.tree)
    record = tree.ls("HEAD", "docs/aw/repo/approvals")[0]
    (world.tree / record).unlink()
    deleted = tree.commit([record], "xoá dấu")
    found = world.agent("next")
    assert found.code == 0 and "step: human" in found.out and record.rsplit("/", 1)[1] in found.out, found
    assert world.next()["step"] == "human"
    tree.run("revert", "--no-edit", deleted)
    step = world.next()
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
UNDECIDED = replaced(PLAN, "- Based on: DEC-1\n", "")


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
    world.to_breakdown_saved(TASK_PLAN)  # its `Proof` is no command of this repo: the agent is told which are (D-243)
    step = world.next()
    assert (step["stage"], step["step"]) == ("breakdown", "fix") and "`%s *`" % RUN in step["items"][0], step
    world.draft("task-plan.md", PLAN)
    world.ok("save", "task-plan.md")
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
    wide = replaced(PLAN, "- Code:", "- Over threshold reason: đổi tên một hàm dùng khắp nơi\n- Code:")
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
    world.draft("task-plan.md", replaced(PLAN, "ở lần thứ năm", "ở lần thứ ba"))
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
    assert step["step"] == "fix" and any("sast" in i and "chưa khai lệnh" in i for i in step["items"]), step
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


# --- verify (spec SP4c1 §5.10) ----------------------------------------------------------------------

CONTROL = {
    "e2e.py": "import pathlib, sys\nsys.exit(1 if (pathlib.Path(__file__).parent / 'e2e.fail').exists() else 0)\n",
    "perf.py": (
        "import pathlib, sys\nhere = pathlib.Path(__file__).parent\nout = pathlib.Path(sys.argv[1])\n"
        "out.parent.mkdir(parents=True, exist_ok=True)\nout.write_bytes((here / 'perf.json').read_bytes())\n"
    ),
    "release.py": (
        "import datetime, json, pathlib, sys\nhere = pathlib.Path(__file__).parent\nsaid = here / 'release.status'\n"
        "status = said.read_text(encoding='utf-8') if said.exists() else 'pending'\n"
        "now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')\n"
        "found = {'format': 'aw-release/1', 'status': status, 'commit': sys.argv[-1], 'version': 'v1', 'at': now, 'note': 'login fails'}\n"
        "out = pathlib.Path(sys.argv[1])\nout.parent.mkdir(parents=True, exist_ok=True)\nout.write_text(json.dumps(found), encoding='utf-8')\n"
    ),
    "signals.py": (
        "import pathlib, sys\nhere = pathlib.Path(__file__).parent\nout = pathlib.Path(sys.argv[1])\n"
        "out.parent.mkdir(parents=True, exist_ok=True)\nsource = here / 'signals.out'\n"
        "out.write_bytes(source.read_bytes() if source.exists() else b'')\n"
    ),
    "dast.py": (
        "import pathlib, sys\nhere = pathlib.Path(__file__).parent\nif (here / 'dast.fail').exists():\n    sys.exit(3)\n"
        "changed = pathlib.Path('src/app/lock.py').exists()\nsource = here / ('change.sarif' if changed else 'base.sarif')\n"
        "out = pathlib.Path(sys.argv[1])\nout.parent.mkdir(parents=True, exist_ok=True)\nout.write_bytes(source.read_bytes())\n"
    ),
}
AGENT_FIND = (
    "## FIND-{n} — thiếu kiểm\n- Level: {level}\n- Location: src/app/lock.py\n- Requirement: REQ-1\n- By: agent\n"
    "- Items: none\n- Choice: none\n\nThiếu một nhánh.\n\n"
)
CODE = "code:src/app/lock.py#L1-L1"
TEST_POINTER = "test:tests/test_app.py::test_app"
MET_ROW = "| REQ-1 | met | %s, %s | none | none |" % (CODE, TEST_POINTER)
IMPACT_NONE = "## Performance impact\n\nnone — chỉ thêm một hằng số, không có vòng lặp. %s\n\n" % CODE


def sarif_of(*rules: str) -> str:
    results = [
        {
            "ruleId": rule, "level": "error", "message": {"text": "phát hiện " + rule},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": "src/app/x.py"}, "region": {"startLine": 1}}}],
        }
        for rule in rules
    ]
    return json.dumps({"version": "2.1.0", "runs": [{"tool": {"driver": {"name": "fake", "version": "1"}}, "results": results}]})


class Verifying(World):
    """A repo with a review command, e2e, measurement and dynamic scan commands the test controls."""

    def __init__(
        self, pyz: Path, template: Path, tmp: Path, review: bool = True, e2e: bool = True,
        files: Optional[Dict[str, str]] = None, signals_command: Optional[str] = None, **sections: str,
    ) -> None:
        self.ctl = tmp / "ctl dir"
        self.ctl.mkdir()
        for name, text in CONTROL.items():
            (self.ctl / name).write_text(text, encoding="utf-8")
        shutil.copy(str(HERE / "fake_reviewer.py"), str(self.ctl / "fake_reviewer.py"))
        self.measure(10)
        self.scan()

        def line(stage: str, kind: str, script: str, report: str = "") -> str:
            command = "%s %s" % (PY, shlex.quote(str(self.ctl / script)))
            return "| %s | %s | `%s%s` | %s |" % (stage, kind, command, " " + report if report else "", "`%s`" % report if report else "none")

        rows = [
            "| Stage | Kind | Command | Report |", "|---|---|---|---|", "| implement | test | `%s *` | `.aw/junit.xml` |" % RUN,
            line("implement", "performance", "perf.py", ".aw/perf.json"),
            line("verify", "performance", "perf.py", ".aw/perf.json"),
            line("verify", "dast", "dast.py", ".aw/dast.sarif"),
            line("deploy", "release", "release.py", ".aw/release.json"),
            line("operate", "signals", "signals.py", ".aw/signals.json"),
        ]
        if signals_command is not None:  # a real sample command in place of the script that copies a file (SP6b)
            rows[-1] = "| operate | signals | `%s .aw/signals.json` | `.aw/signals.json` |" % signals_command
        rows.append(line("verify", "e2e", "e2e.py") if e2e else "| verify | e2e | `make e2e *` | none |")
        reviewer = "`%s %s`" % (PY, shlex.quote(str(self.ctl / "fake_reviewer.py"))) if review else "none"
        super().__init__(pyz, template, tmp, review=reviewer, commands="\n".join(rows), sections=sections)
        self.say()
        for rel, text in (files or {}).items():
            (self.repo / rel).write_text(text, encoding="utf-8")
            self.git.commit([rel], "thêm " + rel)
        self.approve_declaration()
        self.start()

    # -- what the commands answer --

    def measure(self, value: float, metric: str = "p95") -> None:
        (self.ctl / "perf.json").write_text(json.dumps([{"metric": metric, "value": value, "unit": "ms"}]), encoding="utf-8")

    def scan(self, change: Sequence[str] = (), base: Sequence[str] = ()) -> None:
        (self.ctl / "change.sarif").write_text(sarif_of(*change), encoding="utf-8")
        (self.ctl / "base.sarif").write_text(sarif_of(*base), encoding="utf-8")

    def say(
        self, merge: str = "merge", finds: Sequence[str] = (), verdicts: Sequence[str] = (MET_ROW,),
        impact: str = IMPACT_NONE, tables: Optional[Mapping[str, Sequence[str]]] = None, extra: str = "", **config: Any,
    ) -> None:
        """What the review command answers from now on. `finds`: levels; each gets the next free number."""
        replace: List[List[str]] = [[r"Merge verdict: .*$", "Merge verdict: " + merge]]
        rows = {"Verdicts": list(verdicts), "Security points": ["| điểm vào | %s | none |" % CODE]}
        rows.update({k: list(v) for k, v in (tables or {}).items()})
        strip = [r"^## (?:Performance impact)\b[^\n]*\n(?:(?!## ).*\n)*", r"^## (?:FIND|EXC)-\d+ — (?:thiếu kiểm|ngoại lệ)\n(?:(?!## ).*\n)*"]
        added = "".join(AGENT_FIND.format(n="{next}", level=level) for level in finds) + extra + impact
        (self.ctl / "fake_reviewer.json").write_text(
            json.dumps({"strip": strip, "replace": replace, "rows": rows, "add": added, "pointers": ["artifact:work-item"], **config}), encoding="utf-8"
        )

    # -- the way to `verify` --

    def built(self, requirements: str = REQUIREMENTS, job: str = "feature", plan: str = "", outside: str = "", design: str = "") -> None:
        if job == "feature" and requirements == REQUIREMENTS:
            self.to_design_done()
            self.to_breakdown_saved(plan or PLAN)
        else:
            approve_requirements(self, requirements, job)
            if design:
                self.to_design_saved(design)
                step = self.next()
                assert step["step"] == "human", step
                self.okp("approve", "design", answers=["yes"])
            self.to_breakdown_saved(plan or replaced(PLAN, "- Based on: DEC-1\n", ""))
        self.assert_implement_is_next()
        assert self.task("src/app/lock.py").code == 0

    def finish_implement(self, outside: str = "", deps: str = "") -> None:
        self.draft("change.md", change_md(outside, deps))
        self.ok("save", "change.md")

    def at_verify(self, **kwargs: Any) -> None:
        self.built(**kwargs)
        self.finish_implement()

    # -- the person --

    def skip_open_choices(self, items: Sequence[str]) -> None:
        for item in items:
            if item.startswith("aw set "):
                self.okp("set", item.split()[2], "Choice", "skip", answers=["yes"])

    def accept(self) -> None:
        self.okp("accept", answers=["Lan", "đạt", "", "yes"])

    def approve_report(self) -> None:
        self.okp("approve", "review-report", answers=["yes"])

    def report(self, n: int = 1) -> str:
        return self.saved("review/%d.md" % n)

    def human_items(self) -> List[str]:
        step = self.next()
        assert (step["stage"], step["step"]) == ("verify", "human"), step
        items: List[str] = step["items"]
        return items

    def git_tree_restore(self, rel: str) -> None:
        Git(self.tree).run("checkout", "--", rel)

    def assert_deploy_is_next(self) -> None:
        found = self.ok("next", "--json")
        assert '"stage": "deploy"' in found.text, found

    def merge_through(self) -> None:
        """The person's steps of a report that says `merge` and has nothing special."""
        self.skip_open_choices(self.human_items())
        self.accept()
        self.approve_report()
        self.assert_deploy_is_next()

    def fixing(self) -> List[str]:
        step = self.next()
        assert (step["stage"], step["step"]) == ("verify", "fix"), step
        items: List[str] = step["items"]
        return items


@pytest.fixture
def verifying(pyz: Path, repo_template: Path, tmp_path: Path) -> Callable[..., Verifying]:
    return lambda **kwargs: Verifying(pyz, repo_template, tmp_path, **kwargs)


def test_e2e_verify_1_merge_straight_and_by_hand(verifying: Callable[..., Verifying]) -> None:
    world = verifying()
    world.at_verify()
    world.say(edit="src/app/lock.py")  # a review command that changes the code: its answer is dropped
    step = world.next()
    assert step["step"] == "human" and "agent rà đã sửa cây việc" in " ".join(step["items"]), step
    assert "agent rà sửa" in (world.tree / "src" / "app" / "lock.py").read_text(encoding="utf-8")  # not undone by the engine
    world.git_tree_restore("src/app/lock.py")
    world.say(mode="prose")  # no usable answer: a session started by hand
    step = world.next()
    assert (step["stage"], step["step"]) == ("verify", "session"), step
    report = world.report()
    report = report.replace("Merge verdict: do-not-merge", "Merge verdict: merge")
    report = re.sub(r"(?m)^\| REQ-1 \|.*$", MET_ROW, report)
    report = re.sub(r"(?m)(^## Security points\n\n\|.*\n\|[-| ]*\|\n)", lambda m: m.group(1) + "| điểm vào | %s | none |\n" % CODE, report)
    report = report.replace("## Verdicts", IMPACT_NONE + "## Verdicts")
    world.draft("review/1.md", report)
    world.ok("save", "review/1.md")
    package = (world.tree / ".aw" / "judge" / NAME).glob("*.md")
    asked = re.findall(r"(?m)^### (CAP-verify-\d+) — ", "".join(p.read_text(encoding="utf-8") for p in package))
    assert asked
    result = {"format": 1, "capabilities": [{"id": c, "verdict": "pass", "pointers": ["artifact:work-item"], "note": "ổn"} for c in sorted(set(asked))], "findings": []}
    path = world.tree / ".aw" / "judge" / NAME / "verify-review.result.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    world.ok("save", str(path))
    world.skip_open_choices(world.human_items())
    assert "CẢNH BÁO" in world.ok("show").out
    world.accept()
    world.approve_report()
    world.assert_deploy_is_next()


@pytest.mark.parametrize(
    "said, wanted",
    [
        ({"finds": ["block"]}, "block"),
        ({"verdicts": ["| REQ-1 | partial | none | none | none |"]}, "REQ-1"),
        ({"verdicts": ["| REQ-1 | met | code:src/app/lock.py#L9-L9, %s | none | none |" % TEST_POINTER]}, "dòng 9"),
    ],
)
def test_e2e_verify_2_merge_that_cannot_stand(verifying: Callable[..., Verifying], said: Dict[str, Any], wanted: str) -> None:
    world = verifying()
    world.at_verify()
    world.say(**said)
    assert wanted in " ".join(world.fixing())
    world.say()
    world.merge_through()


def test_e2e_verify_3_e2e_failing(verifying: Callable[..., Verifying]) -> None:
    world = verifying()
    world.at_verify()
    (world.ctl / "e2e.fail").write_text("x")
    assert "e2e:1" in " ".join(world.fixing())
    world.say("do-not-merge", finds=["block"])
    assert "review-report" in world.human_items()


def test_e2e_verify_3_e2e_missing_and_not_run_for_do_not_merge(verifying: Callable[..., Verifying]) -> None:
    world = verifying(e2e=False)
    world.at_verify()
    world.say("do-not-merge", finds=["block"])
    assert "review-report" in world.human_items()
    assert "| e2e |" not in world.report()
    world.say()
    world.okp("reject", "review-report", "nhầm", answers=["yes"])
    assert "e2e:1" in " ".join(world.fixing())


def with_target(text: str = "p95 <= 20 ms") -> str:
    return replaced(REQUIREMENTS, "- Durable: no\n", "- Durable: no\n- Target: %s\n" % text)


@pytest.mark.parametrize("value, metric, passes", [(10, "p95", True), (30, "p95", False), (10, "p50", False)])
def test_e2e_verify_4_target(verifying: Callable[..., Verifying], value: int, metric: str, passes: bool) -> None:
    world = verifying()
    world.at_verify(requirements=with_target(), design=NO_DECISION, plan=UNDECIDED_RUN)
    world.measure(value, metric)
    world.say(impact="")
    if passes:
        world.merge_through()
    else:
        assert "measure:REQ-1" in " ".join(world.fixing())


def test_e2e_verify_4_no_target_needs_a_reason(verifying: Callable[..., Verifying]) -> None:
    world = verifying()
    world.at_verify()
    world.say(impact="## Performance impact\n\nnone\n\n")
    assert "Performance impact" in " ".join(world.fixing())
    world.say()
    world.merge_through()


def test_e2e_verify_4_perf_job(verifying: Callable[..., Verifying]) -> None:
    world = verifying()
    kept = replaced(with_target(), "- Durable: no\n", "- Durable: no\n- Kind: performance\n")
    world.at_verify(requirements=kept, job="perf", design=NO_DECISION, plan=UNDECIDED_RUN)
    world.say(impact="")
    world.merge_through()
    assert json.loads(world.saved("evidence/performance.json"))


def test_e2e_verify_5_high_dynamic_scan(verifying: Callable[..., Verifying]) -> None:
    from aw.formats.declaration import SECURITY_CATALOGUE

    world = verifying()
    world.at_verify(requirements=HIGH, design=HIGH_DESIGN, plan=UNDECIDED_RUN)
    catalogue = {"Security catalogue": ["| %s | not-applicable | không có mặt này | none |" % name for name, _ in SECURITY_CATALOGUE]}
    world.scan(change=["R-new", "R-old"], base=["R-old"])
    world.say(tables=catalogue)
    said = " ".join(world.fixing())
    assert "dast:R-new" in said and "dast:R-old" not in said
    world.say(tables=catalogue, extra="## EXC-1 — ngoại lệ\n- Item: dast:R-new:src/app/x.py#L1\n- Reason: báo nhầm\n\n")
    world.skip_open_choices(world.human_items())
    items = world.human_items()
    assert "aw confirm EXC-1" in items, items
    world.okp("confirm", "EXC-1", answers=["yes"])
    world.accept()
    world.approve_report()
    world.assert_deploy_is_next()


def test_e2e_verify_5_scan_that_does_not_run(verifying: Callable[..., Verifying]) -> None:
    from aw.formats.declaration import SECURITY_CATALOGUE

    world = verifying()
    world.at_verify(requirements=HIGH, design=HIGH_DESIGN, plan=UNDECIDED_RUN)
    (world.ctl / "dast.fail").write_text("x")
    world.say(tables={"Security catalogue": ["| %s | not-applicable | không có | none |" % n for n, _ in SECURITY_CATALOGUE]})
    # D-154: a machine run with no result is never kept; `aw next` answers `human` (`declaration`) and
    # names the code in the text, so the person sees which command gave nothing.
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("verify", "human", ["declaration"]), step
    found = world.ok("next")
    assert "dast:not-run" in found.text, found


UNDECIDED_RUN = replaced(PLAN, "- Based on: DEC-1\n", "")

HIGH_DESIGN = NO_DECISION + "\n## Trust boundaries" + REST.split("## Trust boundaries")[1]

FIX_TASK = "\n## TSK-2 — Sửa kiểm\n- Serves: REQ-1\n- Fixes: %s\n- Code: `%s`\n- Proof: %s\n\nSửa.\n"


def agent_find(report: str) -> str:
    return next(m.group(1) for m in re.finditer(r"(?m)^## (FIND-\d+) — thiếu kiểm", report))


def to_second_round(world: Verifying, code: str, rel: str) -> str:
    """Round 1 says `do-not-merge` and is approved; a task fixes it by writing `rel`. Returns the finding."""
    world.say("do-not-merge", finds=["block"])
    world.skip_open_choices(world.human_items())
    world.approve_report()
    step = world.next()
    found = agent_find(world.report())
    assert (step["stage"], step["step"]) == ("breakdown", "work") and found in " ".join(step["items"]), step
    fix_and_review(world, found, code, rel)
    return found


def fix_and_review(world: Verifying, found: str, code: str, rel: str) -> None:
    """A task that fixes `found` by writing `rel`, and the second round of review, which finds nothing."""
    world.draft("task-plan.md", world.saved("task-plan.md") + FIX_TASK % (found, code, RUN))
    world.ok("save", "task-plan.md")
    step = world.next()
    if step["stage"] == "breakdown":
        assert step["step"] == "human", step
        for item in step["items"]:
            world.okp("approve" if item == "task-plan" else "confirm", item, answers=["yes"])
        step = world.next()
    assert step["stage"] == "implement", step
    assert world.task(rel, "y = 2\n").code == 0
    world.say()
    if world.next()["stage"] == "implement":
        world.finish_implement()
        world.next()
    assert world.report(2), "chưa mở lượt 2"


@pytest.mark.parametrize("code, rel, kept", [("src/lib/**", "src/lib/n.py", True), ("src/app/**", "src/app/lock.py", False)])
def test_e2e_verify_6_second_round_keeps_what_did_not_change(
    verifying: Callable[..., Verifying], code: str, rel: str, kept: bool
) -> None:
    world = verifying()
    world.at_verify()
    to_second_round(world, code, rel)
    row = re.search(r"(?m)^\| điểm vào \|.*$", world.report(2))
    assert row is not None
    assert row.group(0).rstrip().endswith("| 1 |") == kept, world.report(2)


def test_e2e_verify_6_agent_cannot_claim_a_row_is_kept(verifying: Callable[..., Verifying]) -> None:
    world = verifying()
    world.at_verify()
    world.say(tables={"Security points": ["| điểm vào | %s | 7 |" % CODE]})
    assert "giữ" in " ".join(world.fixing())


def test_e2e_verify_7_choice_fix_and_edit_after_approval(verifying: Callable[..., Verifying]) -> None:
    world = verifying()
    world.at_verify()
    world.say(finds=["should-fix"])
    items = world.human_items()
    found = agent_find(world.report())
    world.skip_open_choices([i for i in items if found not in i])
    world.okp("set", found, "Choice", "skip", answers=["yes"])
    world.accept()
    world.approve_report()
    world.okp("set", found, "Choice", "fix", answers=["yes"])  # after the approval: it no longer covers the report
    assert "review-report" in world.human_items()
    world.approve_report()
    step = world.next()
    assert (step["stage"], step["step"]) == ("breakdown", "work"), step


def test_e2e_verify_7_rejected_touched_part(verifying: Callable[..., Verifying]) -> None:
    world = verifying()
    world.built()
    world.write(".github/workflows/ci.yml", "on: push\n")
    world.draft("change.md", change_md(outside="| .github/workflows/ci.yml | none | CI |"))
    world.ok("save", "change.md")
    assert world.agent("task", "done").code == 0
    items = world.human_items()
    assert "aw approve touched" in items, items
    world.okp("approve", "touched", answers=["no", "không cần"])
    world.say("do-not-merge", finds=["block"])
    assert "review-report" in world.human_items()


def test_e2e_verify_8_sensitive_code_acceptance_and_question(verifying: Callable[..., Verifying]) -> None:
    world = verifying(Sensitive_code="- `src/app/**`")
    world.to_plan_approved()
    world.to_require_saved(questions=replaced(QUESTIONS, "- Level: non-blocking", "- Level: review-blocking"))
    assert world.next()["step"] == "human"
    world.okp("approve", "requirements", answers=["yes"])
    world.to_design_saved()
    assert world.next()["step"] == "human"
    world.okp("approve", "design", answers=["yes", "yes"])
    world.to_breakdown_saved(PLAN)
    world.assert_implement_is_next()
    assert world.task("src/app/lock.py").code == 0
    world.finish_implement()
    items = world.human_items()
    assert {"aw answer Q-1", "aw read-sensitive", "aw accept"} <= set(items), items
    world.skip_open_choices(items)
    world.refused(world.person("approve", "review-report", answers=["yes"]), "aw read-sensitive")
    world.okp("read-sensitive", answers=["Minh", "yes"])
    world.accept()
    world.refused(world.person("approve", "review-report", answers=["yes"]), "aw answer Q-1")


def test_e2e_verify_9_bugfix_needs_where_behaviour_was_defined(verifying: Callable[..., Verifying]) -> None:
    world = verifying()
    approve_requirements(world, BUGFIX_SKIP, "bugfix")
    world.to_breakdown_saved(UNDECIDED_RUN)
    world.assert_implement_is_next()
    outside = "| tests/test_bug.py | TSK-1 | test tái hiện |"
    world.draft("change.md", change_md(outside=outside))
    world.ok("save", "change.md")
    world.ok("task", "start")
    world.write(
        "tests/test_bug.py",
        "import os\nimport unittest\n\n\nclass Bug(unittest.TestCase):\n    def test_bug(self):\n"
        "        self.assertTrue(os.path.exists('src/app/lock.py'))\n",
    )
    world.write("src/app/lock.py")
    assert world.agent("task", "done").code == 0
    world.ok("repro", "test:tests/test_bug.py::test_bug")
    world.say(tables={"Behaviour changes": ["| khoá sớm hơn | none | none |"]})
    assert "khoá sớm hơn" in " ".join(world.fixing())


def test_e2e_verify_9_chore_needs_release_notes(verifying: Callable[..., Verifying]) -> None:
    world = verifying(files={"requirements.txt": "requests==2.0\n"})
    approve_requirements(world, REQUIREMENTS, "chore")
    world.to_breakdown_saved(replaced(UNDECIDED_RUN, "`src/app/**`", "requirements.txt"))
    world.assert_implement_is_next()
    assert world.task("requirements.txt", "requests==3.0\n").code == 0
    world.draft("change.md", replaced(change_md(), "| Name | Old | New |\n|---|---|---|\n", "| Name | Old | New |\n|---|---|---|\n| requests | ==2.0 | ==3.0 |\n"))
    world.ok("save", "change.md")
    assert "requests" in " ".join(world.fixing())


# --- deploy, sync, comment, import (SP4c2 Task 11) -----------------------------------------------------


def at_deploy(world: Verifying, tmp_path: Path) -> Path:
    """To the gate of `deploy`, with an `origin` that is a bare repo; returns the bare repo."""
    from .test_git import with_origin

    world.at_verify()
    world.say()
    world.merge_through()
    with_origin(world.git, tmp_path)
    return tmp_path / "origin.git"


def confirm_delivery(world: Verifying, release: str = "no: không cần phát hành", environment: str = "none") -> None:
    step = world.next()
    assert (step["stage"], step["step"]) == ("deploy", "work"), step
    frame = world.read_draft("delivery.md")
    head = frame.partition("## Rollback")[0].replace("TODO (tuỳ chọn)", "none")
    head = head.replace("- Environment: none", "- Environment: " + environment)
    world.draft("delivery.md", head + "## Rollback\n\nKhông phát hành: thay đổi chỉ nằm trong nhánh đích.\n")
    world.ok("save", "delivery.md")
    world.okp("set", "head", "Release", release, answers=["yes"])
    world.okp("confirm", "rollback", answers=["yes"])
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("deploy", "human", ["merge"]), step


def test_e2e_deploy_1_no_release_fast_forward(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    world = verifying()
    bare = at_deploy(world, tmp_path)
    confirm_delivery(world)
    world.git.run("merge", "-q", "--ff-only", "aw/" + NAME)
    assert world.git.push("refs/heads/main", "refs/heads/main") is None
    found = world.ok("next")
    assert "mọi stage đã xong" in found.out, found  # `Release: no`: `operate` has nothing to watch
    records = Git(bare).run("ls-tree", "-r", "--name-only", "aw-records")
    assert "delivery-result.md" in records
    result = Git(bare).run("show", "aw-records:%s" % [p for p in records.split() if p.endswith("delivery-result.md")][0])
    assert "- Detected: fast-forward" in result and "- Released version: none" in result and "- Merged by:" in result


def merged_release(world: Verifying, tmp_path: Path) -> Path:
    """Merged with `Release: yes`; the bare repo of `origin`."""
    bare = at_deploy(world, tmp_path)
    confirm_delivery(world, release="yes", environment="chính thức")
    world.git.run("merge", "-q", "--ff-only", "aw/" + NAME)
    assert world.git.push("refs/heads/main", "refs/heads/main") is None
    return bare


def released_result(bare: Path) -> str:
    found = Git(bare).run("ls-tree", "-r", "--name-only", "aw-records")
    return Git(bare).run("show", "aw-records:%s" % [p for p in found.split() if p.endswith("delivery-result.md")][0])


def test_e2e_deploy_7_release_yes_pending_success_operate(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    """A release through the `.pyz`: the merge, the wait for the deployment system, its success; then `operate`:
    the person sets the window, the machine takes a signal, the agent writes an item, the person decides, and
    `aw start --ops` opens the new work."""
    from datetime import datetime, timezone

    world = verifying()
    bare = merged_release(world, tmp_path)
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("deploy", "human", ["phát hành"]), step
    (world.ctl / "release.status").write_text("success", encoding="utf-8")
    step = world.next()
    assert (step["stage"], step["step"]) == ("operate", "work"), step
    assert "- Released version: v1" in released_result(bare)
    world.draft("operational-feedback.md", "# Operational feedback\n\n- Window: none\n")
    world.ok("save", "operational-feedback.md")
    step = world.next()
    assert (step["stage"], step["step"]) == ("operate", "human") and any("Window" in i for i in step["items"]), step
    world.okp("set", "head", "Window", "2d", answers=["yes"])
    released = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    signal = {"id": "s1", "kind": "metric", "name": "login_failures", "at": released, "text": "tăng gấp ba", "value": 3.0}
    (world.ctl / "signals.out").write_text(json.dumps({"format": "aw-signals/1", "signals": [signal]}), encoding="utf-8")
    step = world.next()  # the machine takes the signal; the agent is asked to read it
    assert (step["stage"], step["step"]) == ("operate", "work"), step
    item = "\n## OPS-1\n- Source: sig:1.s1\n- Requirement: none\n- Rollback: none\n- Decision: none\n\nĐăng nhập thất bại tăng gấp ba.\n"
    world.draft("operational-feedback.md", "# Operational feedback\n\n- Window: 2d\n" + item)
    world.ok("save", "operational-feedback.md")
    step = world.next()
    assert (step["stage"], step["step"]) == ("operate", "human") and any("OPS-1" in i for i in step["items"]), step
    world.okp("set", "OPS-1", "Decision", "new-work", answers=["yes"])
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("operate", "human", ["theo dõi"]), step
    found = world.person("start", "2026-12-11-sua-dang-nhap", "--target", "main", "--ops", "%s:OPS-1" % NAME, cwd=world.repo)
    assert found.code == 0, found
    new = "2026-12-11-sua-dang-nhap"
    drafted = world.tree.parent / new / ".aw" / "draft" / new / "work-item.md"
    assert "| 1 | operate | %s:OPS-1 | untrusted | none |" % NAME in drafted.read_text(encoding="utf-8")


def test_e2e_deploy_9_operate_with_prometheus_signals(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    """`operate` with the sample `prometheus.py` against a local fake server (SP6b): nothing firing is no round;
    an alert that fires becomes one round the agent reads; the same alert on the next look adds nothing."""
    from .test_signals_tools import DAY, RANGE, T_0800, T_0930, firing, load, matrix

    tool = Path(__file__).resolve().parents[2] / "tools" / "signals" / "prometheus.py"
    with FakeServer() as server:
        server.routes[RANGE] = (200, matrix())
        world = verifying(signals_command="%s %s --url %s" % (PY, shlex.quote(str(tool)), server.url))
        merged_release(world, tmp_path)
        (world.ctl / "release.status").write_text("success", encoding="utf-8")
        assert world.next()["stage"] == "operate"
        world.draft("operational-feedback.md", "# Operational feedback\n\n- Window: none\n")
        world.ok("save", "operational-feedback.md")
        world.okp("set", "head", "Window", "2d", answers=["yes"])
        step = world.next()  # nothing firing: no round, the agent has nothing to read
        assert (step["stage"], step["step"], step["items"]) == ("operate", "human", ["theo dõi"]), step
        server.routes[RANGE] = (200, matrix(firing(T_0800, T_0930, alertname="HighErrors")))
        step = world.next()
        assert (step["stage"], step["step"]) == ("operate", "work"), step
        signal = load("common").stable_id("alert-HighErrors", "alertname=HighErrors", DAY)
        item = "\n## OPS-1\n- Source: sig:1.%s\n- Requirement: none\n- Rollback: none\n- Decision: none\n\nHighErrors đang bật.\n" % signal
        world.draft("operational-feedback.md", "# Operational feedback\n\n- Window: 2d\n" + item)
        world.ok("save", "operational-feedback.md")
        step = world.next()
        assert (step["stage"], step["step"]) == ("operate", "human") and any("OPS-1" in i for i in step["items"]), step
        world.okp("set", "OPS-1", "Decision", "new-work", answers=["yes"])
        for _ in range(2):  # the alert still firing: the same signal, so no new round and nothing new to read
            step = world.next()
            assert (step["stage"], step["step"], step["items"]) == ("operate", "human", ["theo dõi"]), step


def test_e2e_deploy_10_the_after_merge_page_quotes_the_engine(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    """Spec SP9 §5, on the `.pyz`: what `docs/guide/sau-khi-merge.md` quotes is what the engine prints from the gate of
    `deploy` to the first signal of `operate` (the other points: `tests/engine/test_guide_after_merge.py`)."""
    from .after_merge_data import (
        CONFIRM,
        CONFIRM_YES,
        GATE_OPEN,
        NEW_SIGNALS,
        NO_RELEASE_YET,
        NOT_SET,
        OPERATE_BEGINS,
        SET_RELEASE,
        UNDECIDED,
        WATCHING,
        WINDOW,
        WINDOW_SET,
        said,
        written,
    )

    written(
        NOT_SET, SET_RELEASE, CONFIRM_YES, CONFIRM, GATE_OPEN, NO_RELEASE_YET, OPERATE_BEGINS, WINDOW, WINDOW_SET,
        WATCHING, NEW_SIGNALS, UNDECIDED,
    )
    world = verifying()
    at_deploy(world, tmp_path)
    step = world.next()
    assert (step["stage"], step["step"]) == ("deploy", "work"), step
    frame = world.read_draft("delivery.md")
    head = frame.partition("## Rollback")[0].replace("TODO (tuỳ chọn)", "none").replace("- Environment: none", "- Environment: chính thức")
    world.draft("delivery.md", head + "## Rollback\n\nBản phát hành chỉ là thẻ; đánh dấu pre-release là hoàn tác.\n")
    world.ok("save", "delivery.md")
    said(world.ok("next").out, NOT_SET, SET_RELEASE)
    world.okp("set", "head", "Release", "yes", answers=["yes"])
    said(world.ok("next").out, CONFIRM_YES, CONFIRM)
    world.okp("confirm", "rollback", answers=["yes"])
    said(world.ok("next").out, GATE_OPEN)
    world.git.run("merge", "-q", "--ff-only", "aw/" + NAME)
    assert world.git.push("refs/heads/main", "refs/heads/main") is None
    said(world.ok("next").out, NO_RELEASE_YET)
    (world.ctl / "release.status").write_text("success", encoding="utf-8")
    said(world.ok("next").out, OPERATE_BEGINS)
    world.draft("operational-feedback.md", "# Operational feedback\n\n- Window: none\n")
    world.ok("save", "operational-feedback.md")
    said(world.ok("next").out, WINDOW, WINDOW_SET)
    world.okp("set", "head", "Window", "2d", answers=["yes"])
    report = json.dumps({"format": "aw-signals/1", "signals": []})
    (world.ctl / "signals.out").write_text(report, encoding="utf-8")
    said(world.ok("next").out, WATCHING)
    signal = {"id": "s1", "kind": "metric", "name": "login_failures", "at": "2026-12-10T08:30:00Z", "text": "tăng gấp ba", "value": 3.0}
    (world.ctl / "signals.out").write_text(json.dumps({"format": "aw-signals/1", "signals": [signal]}), encoding="utf-8")
    said(world.ok("next").out, NEW_SIGNALS)
    item = "\n## OPS-1\n- Source: sig:1.s1\n- Requirement: none\n- Rollback: none\n- Decision: none\n\nĐăng nhập thất bại tăng gấp ba.\n"
    world.draft("operational-feedback.md", "# Operational feedback\n\n- Window: 2d" + item)
    world.ok("save", "operational-feedback.md")
    said(world.ok("next").out, UNDECIDED)


def test_e2e_deploy_11_the_approval_pushes_and_opens(verifying: Callable[..., Verifying], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Spec SP25: the code typed for the package of `deploy` puts the branch on `origin` and opens its pull request; a
    comment on it that is to be fixed sends the work round once more, and `/aw tiếp` gives the same pull request the rest."""
    from .publish_data import URL, Opener

    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    opener = Opener(tmp_path / "opener")
    world = verifying(Pull_request="- Open: `%s`" % opener.command)
    origin, branch = Git(at_deploy(world, tmp_path)), "refs/heads/aw/" + NAME
    tree, person = Git(world.tree), Typing(world)

    step = world.next()
    assert (step["stage"], step["step"]) == ("deploy", "work"), step
    head = world.read_draft("delivery.md").partition("## Rollback")[0].replace("TODO (tuỳ chọn)", "none")
    world.draft("delivery.md", head + "## Rollback\n\nKhông phát hành: thay đổi chỉ nằm trong nhánh đích.\n")
    world.ok("save", "delivery.md")
    assert world.next()["step"] == "human"
    assert person.types("aw", "phát hành không: chưa cần")["systemMessage"].startswith("aw · ")
    assert world.next()["items"] == ["aw confirm rollback"] and origin.head(branch) is None
    opener.say(code=1, err="chưa đăng nhập\n")
    text = person.types("aw")["reason"]
    assert "đẩy, mở PR" in text and "duyệt gói này là đẩy nhánh aw/%s lên " % NAME in text, text
    code = person.package_code(text)
    said = person.types("aw-approve", code)["systemMessage"]
    assert said == "aw · đã duyệt gói %s. Đã đẩy nhánh, CHƯA mở được PR: chưa đăng nhập" % code
    assert origin.head(branch) == tree.head("HEAD")
    found = world.ok("next")
    assert "CHƯA mở được PR: chưa đăng nhập" in found.out and "`aw publish`" in found.out, found
    opener.opens()
    assert person.types("aw", "tiếp")["systemMessage"] == "aw · Đã đẩy nhánh, đã mở PR: " + URL
    assert world.next()["items"] == ["merge"]
    package = world.ok("show", "--package").out
    assert "PR đã mở: " + URL in package and "Merge PR đó xong thì gõ `/aw tiếp`." in package
    assert person.ends("Chờ bạn merge.\n\n```text\n%s```" % package) == {}
    calls = len(opener.asked())
    assert "PR đang mở: %s; chưa thấy merge." % URL in person.types("aw", "tiếp")["systemMessage"] and len(opener.asked()) == calls

    # a comment on the pull request, to be fixed: reviewed again, approved again
    first = origin.head(branch)
    assert first is not None
    note = tmp_path / "góp ý.md"
    note.write_text("nên kiểm cả số âm\n", encoding="utf-8")
    world.okp("comment", str(note))
    assert world.next()["items"] == ["CMT-1"]
    world.draft("comments.md", replaced(world.saved("comments.md"), "- Proposed: unknown", "- Proposed: code"))
    world.ok("save", "comments.md")
    assert "CMT-1" in person.types("aw", "CMT-1 sửa")["systemMessage"]
    step = world.next()
    assert (step["stage"], step["step"]) == ("verify", "work") and "CMT-1" in step["items"][0], step
    report = replaced(world.report(), "- Merge verdict: merge", "- Merge verdict: do-not-merge")
    find = "FIND-%d" % (1 + max([int(n) for n in re.findall(r"(?m)^## FIND-(\d+)", report)] or [0]))
    block = AGENT_FIND.format(n=find[5:], level="block").replace("thiếu kiểm", "thiếu kiểm số âm (CMT-1)")
    world.draft("review/1.md", report.replace("## Verdicts", block + "## Verdicts", 1))
    world.say("do-not-merge")
    world.ok("save", "review/1.md")
    world.skip_open_choices(world.human_items())
    world.approve_report()
    step = world.next()
    assert (step["stage"], step["step"]) == ("breakdown", "work") and find in " ".join(step["items"]), step
    fix_and_review(world, find, "src/app/**", "src/app/lock.py")
    world.merge_through()
    world.draft("delivery.md", world.saved("delivery.md"))  # the same words, for the report of the second round
    world.ok("save", "delivery.md")
    # the way back is the one already confirmed: there is no package, and nothing goes out by itself
    assert "PR đang mở (%s) chưa có phần mới sửa" % URL in world.ok("next").out and origin.head(branch) == first
    assert person.types("aw", "tiếp")["systemMessage"] == "aw · Đã đẩy nhánh, đã mở PR: " + URL
    assert origin.head(branch) == tree.head("HEAD") != first and tree.is_ancestor(first, "HEAD")
    asked = opener.asked()
    assert len(asked) == calls + 1 and {(a["base"], a["head"]) for a in asked} == {("main", "aw/" + NAME)}
    assert "REQ-1" in asked[-1]["body"] and "/2.md" in asked[-1]["body"]

    # the person merges it on the web: a fast-forward of the target on `origin`
    origin.run("update-ref", "refs/heads/main", tree.head("HEAD") or "")
    assert "mọi stage đã xong" in world.ok("next").out
    assert len(opener.asked()) == len(asked)


def test_e2e_deploy_12_the_code_merges(verifying: Callable[..., Verifying], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Spec SP10 §5.6: with `Merge: git`, one code typed in the session decides the release and the way back and merges what
    was reviewed; one typed for an older target merges nothing. Nobody touches git by hand, up to `done`."""
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    world = verifying(Pull_request="- Open: none\n- Merge: git")
    origin, main = Git(at_deploy(world, tmp_path)), "refs/heads/main"
    tree, person = Git(world.tree), Typing(world)
    assert (world.next()["stage"], world.next()["step"]) == ("deploy", "work")
    head = world.read_draft("delivery.md").partition("## Rollback")[0].replace("TODO (tuỳ chọn)", "none")
    world.draft("delivery.md", head + "## Rollback\n\nKhông phát hành: thay đổi chỉ nằm trong nhánh đích.\n")
    world.ok("save", "delivery.md")
    assert world.next()["step"] == "human"
    assert person.types("aw", "phát hành không: chưa cần")["systemMessage"].startswith("aw · ")
    before = origin.head(main)
    text = person.types("aw")["reason"]
    assert "CHỜ BẠN DUYỆT · duyệt là merge ngay, dưới tên bạn" in text and "Không phát hành: thay đổi chỉ nằm trong nhánh đích." in text, text
    code = person.package_code(text)
    person.types("aw-approve")
    person.types("aw", "tiếp")
    agent = run_process([sys.executable, "-I", "-S", str(world.pyz), "merge"], world.tree, b"")
    assert agent.code != 0 and origin.head(main) == before  # no code, no terminal: nothing is merged
    said = person.types("aw-approve", code)["systemMessage"]
    assert said == "aw · đã duyệt gói %s. Đã merge vào `main`. Agent ghi kết quả." % code
    there = origin.head(main)
    assert there is not None and there != before and origin.run("rev-parse", there + "^{tree}") == tree.run("rev-parse", "HEAD^{tree}")
    assert origin.run("rev-parse", there + "^1").strip() == before
    assert world.next()["step"] == "done"
    result = world.git.run("show", "aw-records:docs/aw/%s/delivery-result.md" % NAME)
    assert "- Merged with: engine, mã %s\n" % code in result and "- Merge commit: %s" % there in result, result


def test_e2e_deploy_8_release_rolled_back(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    world = verifying()
    bare = merged_release(world, tmp_path)
    (world.ctl / "release.status").write_text("rolled-back", encoding="utf-8")
    step = world.next()
    assert (step["stage"], step["step"]) == ("operate", "work"), step
    assert "- Rolled back: login fails" in released_result(bare)
    world.draft("operational-feedback.md", "# Operational feedback\n\n- Window: none\n")
    world.ok("save", "operational-feedback.md")
    step = world.next()
    assert (step["stage"], step["step"]) == ("operate", "fix") and any("delivery-result" in i for i in step["items"]), step
    item = "\n## OPS-1\n- Source: delivery-result\n- Requirement: none\n- Rollback: none\n- Decision: none\n\nPhát hành bị hoàn tác.\n"
    world.draft("operational-feedback.md", "# Operational feedback\n\n- Window: none\n" + item)
    world.ok("save", "operational-feedback.md")
    step = world.next()
    assert (step["stage"], step["step"]) == ("operate", "human") and any("OPS-1" in i for i in step["items"]), step
    world.okp("set", "OPS-1", "Decision", "new-work", answers=["yes"])
    found = world.ok("next")
    assert "mọi stage đã xong" in found.out, found


def test_e2e_deploy_4_comment_secret_refused_and_later_comment_blocks(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    world = verifying()
    at_deploy(world, tmp_path)
    confirm_delivery(world)
    note = tmp_path / "gop-y.txt"
    note.write_text("lộ token ghp_" + "a1B2c3D4e5" * 4 + "\n", encoding="utf-8")
    world.refused(world.person("comment", str(note)), "secret")
    note.write_text("nên đặt tên khác\n", encoding="utf-8")
    world.okp("comment", str(note))
    step = world.next()
    assert (step["stage"], step["step"]) == ("deploy", "work") and step["items"] == ["CMT-1"], step


def test_e2e_deploy_5_import_requirements_and_refusals(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    world = verifying()
    doc = tmp_path / "tài liệu.md"
    doc.write_text("# Yêu cầu\n\nKhoá sau 5 lần.\n", encoding="utf-8")
    world.refused(world.person("import", "review-report", str(doc)), "không nhập")
    assert "imports/requirements.md" in world.okp("import", "requirements", str(doc)).text
    world.refused(world.person("import", "requirements", str(doc)), "đã có")  # never over an earlier one
    world.refused(world.agent("import", "requirements", str(doc)), "terminal")


def test_e2e_deploy_6_start_from(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    world = verifying()
    git = world.git
    fork = git.head("main") or ""
    git.run("checkout", "-q", "-b", "việc-dở")
    (world.repo / "dở.py").write_text("x = 1\n", encoding="utf-8")
    git.commit(["dở.py"], "làm dở")
    git.run("checkout", "-q", "main")
    found = world.person("start", "2026-12-01-tiep-viec", "--target", "main", "--from", "việc-dở", cwd=world.repo)
    assert found.code == 0 and fork in found.text, found
    world.refused(world.person("start", "2026-12-02-khong-co", "--target", "main", "--from", "không-có", cwd=world.repo), "--from")


def _identity(git: Git, *args: str) -> None:
    git.run("-c", "user.name=T", "-c", "user.email=t@example.invalid", *args)


def test_e2e_deploy_2_squash_then_the_same_file_goes_on(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    world = verifying()
    bare = at_deploy(world, tmp_path)
    confirm_delivery(world)
    _identity(world.git, "merge", "--squash", "aw/" + NAME)
    _identity(world.git, "commit", "-q", "-m", "squash")
    lock = world.repo / "src" / "app" / "lock.py"
    lock.write_text(lock.read_text(encoding="utf-8") + "# ai đó sửa tiếp\n", encoding="utf-8")
    world.git.commit(["src/app/lock.py"], "sửa tiếp cùng file")
    assert world.git.push("refs/heads/main", "refs/heads/main") is None
    found = world.ok("next")
    assert "mọi stage đã xong" in found.out, found  # `Release: no`: `operate` has nothing to watch
    assert "delivery-result.md" in Git(bare).run("ls-tree", "-r", "--name-only", "aw-records")


def test_e2e_deploy_3_sync_clean_and_conflict(verifying: Callable[..., Verifying], tmp_path: Path) -> None:
    from .test_git import commit_files, with_origin

    world = verifying()
    world.at_verify()
    with_origin(world.git, tmp_path)
    commit_files(world.git, {"mới.txt": b"x\n"}, "nhánh đích đi tiếp")
    assert world.git.push("refs/heads/main", "refs/heads/main") is None
    assert "máy đã dời điểm xuất phát" in world.ok("sync").out  # it touches nothing of the work (SP17)
    commit_files(world.git, {"src/app/khac.py": b"y = 1\n"}, "đích thêm mã ở chỗ của task")
    assert world.git.push("refs/heads/main", "refs/heads/main") is None
    assert "`plan` mở lại" in world.ok("sync").out
    assert world.next()["stage"] == "plan"
    # a conflict: the target writes the file the work wrote
    commit_files(world.git, {"src/app/lock.py": b"khac = 1\n"}, "đích sửa cùng file")
    assert world.git.push("refs/heads/main", "refs/heads/main") is None
    world.git.run("checkout", "-q", "main")
    found = world.ok("sync")
    assert "src/app/lock.py" in found.out and "--continue" in found.out, found
    world.refused(world.agent("next"), "aw sync --continue")
    world.refused(world.agent("sync", "--continue"), "xung đột")
    world.ok("sync", "--abort")
    assert world.ok("next").out


def test_e2e_deploy_13_sync_before_implement_goes_on(world: World, tmp_path: Path) -> None:
    """A work at `require` takes a new declaration of the target (as a new `Engine` pin would be) and gets to `implement`."""
    from .test_git import commit_files, with_origin

    world.to_plan_approved()
    world.to_require_saved()
    with_origin(world.git, tmp_path)
    commit_files(world.git, {"src/lib/khac.py": b"y = 1\n"}, "đích đi tiếp")
    path = world.repo / "aw" / "repo.md"
    path.write_text(replaced(path.read_text(encoding="utf-8"), "- `.github/workflows/**`", "- `.github/workflows/**`\n- `ci/**`"), encoding="utf-8")
    world.git.commit(["aw/repo.md"], "đổi lời khai")
    world.approve_declaration()
    assert world.git.push("refs/heads/main", "refs/heads/main") is None
    assert "`plan` mở lại" in world.ok("sync").out
    base = world.git.head("main") or ""
    world.draft("work-item.md", re.sub(r"(?m)^- Base: .*$", "- Base: " + base, world.saved("work-item.md")))
    world.ok("save", "work-item.md")
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("plan", "human", ["work-item"]), step
    world.okp("approve", "work-item", answers=["yes"])
    world.to_require_saved()
    step = world.next()
    if step["step"] == "human":
        world.okp("approve", "requirements", answers=["yes"])
    world.to_design_saved()
    assert world.next()["step"] == "human"
    world.okp("approve", "design", answers=["yes", "yes"])
    world.to_breakdown_saved(PLAN)
    world.assert_implement_is_next()
    assert world.task("src/app/lock.py").code == 0


# --- the groups and the reputation check with tools of the repo, two ecosystems (SP4d1) -------------------------

FAKE_SCAN = """\
import json, pathlib
found = []
for n, line in enumerate(pathlib.Path("src/app/lock.py").read_text().splitlines(), 1):
    if "danger()" in line:
        found.append({"ruleId": "R1", "level": "error", "message": {"text": "gọi nguy hiểm"}, "locations": [{"physicalLocation": {"artifactLocation": {"uri": "src/app/lock.py"}, "region": {"startLine": n}}}]})
doc = {"runs": [{"tool": {"driver": {"name": "fake-scan", "version": "1"}}, "results": found}]}
pathlib.Path("out-sast.sarif").write_text(json.dumps(doc))
raise SystemExit(1 if found else 0)
"""
FAKE_LIST = """\
import json, pathlib, sys
rows = []
manifest = pathlib.Path("src/app/manifest.txt")
for line in (manifest.read_text().splitlines() if manifest.exists() else []):
    name, version = line.split()
    rows.append({"ecosystem": sys.argv[1], "name": name, "version": version, "direct": True, "pinned": True})
pathlib.Path("list.json").write_text(json.dumps({"format": "aw-deps/1", "dependencies": rows}))
"""
FAKE_CHECK = """\
import datetime, json, pathlib, sys
request = json.loads(pathlib.Path(sys.argv[1]).read_text())
today = datetime.date.today().isoformat()
results = [{"ecosystem": p["ecosystem"], "name": p["name"], "version": p["version"], "exists": True, "package_first_published": today, "version_published": "2020-01-01", "malicious": False} for p in request["packages"]]
pathlib.Path("check-out.json").write_text(json.dumps({"format": "aw-reputation/1", "results": results}))
"""


def tool_scans(tools: Path, ecosystem: str) -> str:
    for name, text in (("scan.py", FAKE_SCAN), ("lister.py", FAKE_LIST), ("check.py", FAKE_CHECK)):
        (tools / name).write_text(text, encoding="utf-8")

    def run(name: str, *more: str) -> str:
        return " ".join([PY, shlex.quote(str(tools / name)), *more])

    return (
        "- Dependency reputation: on\n\n### Disabled groups\n| Group | Reason |\n|---|---|\n| sca | không dùng |\n| iac | không có |\n"
        "| container | không có |\n\n### Added groups\nnone\n\n### Group commands\n| Group | Command | Report |\n|---|---|---|\n"
        "| sast | `%s` | `out-sast.sarif` |\n\n### Dependency commands\n| Role | Command | Report |\n|---|---|---|\n"
        "| list | `%s` | `list.json` |\n| check | `%s *` | `check-out.json` |" % (run("scan.py"), run("lister.py", ecosystem), run("check.py"))
    )


@pytest.mark.parametrize("ecosystem", ["npm", "cargo"])
def test_e2e_scan_and_reputation_with_the_tools_of_the_repo(pyz: Path, repo_template: Path, tmp_path: Path, ecosystem: str) -> None:
    tools = tmp_path / "tools"
    tools.mkdir()
    place = tmp_path / "place"
    place.mkdir()
    world = World(pyz, repo_template, place, scans_off=False, sections={"Security_scans": tool_scans(tools, ecosystem)})
    world.approve_declaration()
    world.start()
    world.to_implement(PLAN)
    world.draft("change.md", change_md(deps="| fresh | 1.0 | cần cho việc này |"))
    world.ok("save", "change.md")
    world.ok("task", "start")
    world.write("src/app/lock.py", "danger()\n")
    world.write("src/app/manifest.txt", "fresh 1.0\n")
    assert world.agent("task", "done").code == 0
    step = world.next()
    text = " ".join(step["items"])
    assert step["step"] == "fix" and "sast:src/app/lock.py#L1:R1" in text, step
    assert "dep:%s:fresh@1.0:age" % ecosystem in text, step
    # the finding goes by fixing the code; the young package by the exception a person confirms
    world.ok("task", "start", "TSK-1")
    world.write("src/app/lock.py", "ok()\n")
    assert world.agent("task", "done").code == 0
    step = world.next()
    text = " ".join(step["items"])
    assert "sast:" not in text and "dep:%s:fresh@1.0:age" % ecosystem in text, step
    world.ok("exception", "add", "dep:%s:fresh@1.0:age" % ecosystem, "gói do đội mình xuất bản hôm nay")
    world.ok("exception", "add", "dep:%s:fresh@1.0:fresh" % ecosystem, "gói do đội mình xuất bản hôm nay") if "dep:%s:fresh@1.0:fresh" % ecosystem in text else None
    step = world.next()
    assert step["step"] == "human", step
    for item in step["items"]:
        if item.startswith("aw confirm"):
            world.okp(*item.split()[1:], answers=["yes"])
    world.assert_verify_is_next()


def test_e2e_wrapper_runs_the_pinned_pyz(pyz: Path, tmp_path: Path) -> None:
    """`aw init` writes `aw/aw.py`; with `Engine` pinned it fetches (file://), caches, verifies and runs that very `.pyz`."""
    import hashlib

    from .conftest import init_repo

    repo = init_repo(tmp_path / "target repo").root
    version = subprocess.run([sys.executable, str(pyz), "--version"], capture_output=True, encoding="utf-8").stdout.strip()
    assert version
    init = run_process([sys.executable, str(pyz), "init"], repo, None)
    assert init.code == 0, init
    wrapper = repo / "aw" / "aw.py"
    assert wrapper.is_file()
    plain = re.search(r"\d[0-9A-Za-z.+-]*", version)
    assert plain is not None
    ver = plain.group(0)
    sha = hashlib.sha256(pyz.read_bytes()).hexdigest()
    repo_md = repo / "aw" / "repo.md"
    repo_md.write_text(re.sub(r"- Engine: .*", "- Engine: %s sha256:%s" % (ver, sha), repo_md.read_text(encoding="utf-8")), encoding="utf-8")
    release = tmp_path / "rel"
    (release / ("v" + ver)).mkdir(parents=True)
    shutil.copyfile(pyz, release / ("v" + ver) / "aw.pyz")
    cache = tmp_path / "cache"
    env = {**os.environ, "AW_CACHE": str(cache), "AW_RELEASE_BASE": release.as_uri()}

    def wrap(*args: str, extra: Optional[Dict[str, str]] = None) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([sys.executable, str(wrapper), *args], cwd=str(repo), env={**env, **(extra or {})}, capture_output=True, encoding="utf-8")

    first = wrap("--version")
    assert first.returncode == 0 and ver in first.stdout, first
    cached = cache / ("aw-%s-%s.pyz" % (ver, sha))
    assert cached.is_file()
    # a second run needs no release at all
    assert wrap("--version", extra={"AW_RELEASE_BASE": (tmp_path / "gone").as_uri()}).returncode == 0
    # a changed cache file is not run: it is dropped, and with no good release the wrapper stops
    cached.write_bytes(cached.read_bytes() + b"x")
    bad = wrap("--version", extra={"AW_RELEASE_BASE": (tmp_path / "gone").as_uri()})
    assert bad.returncode == 1 and bad.stderr.startswith("aw.py: ") and not cached.exists(), bad


# --- aw guard on the built .pyz (SP5a) --------------------------------------------------------------


def guard_of(world: World, tool: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    event = json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input, "cwd": str(world.tree)})
    found = run_process([sys.executable, "-I", "-S", str(world.pyz), "guard", "--format", "claude"], world.tree, event.encode("utf-8"))
    assert found.code == 0 and not found.crashed(), found
    answer: Dict[str, Any] = json.loads(found.out.strip().splitlines()[-1])
    out: Dict[str, Any] = answer.get("hookSpecificOutput", {})  # I4: a plain `Allow` prints `{}` — no decision
    return out


def test_e2e_guard_denies_rewrites_and_allows(world: World) -> None:
    denied = guard_of(world, "Bash", {"command": "rm x"})
    assert denied["permissionDecision"] == "deny" and "aw run -- " in denied["permissionDecisionReason"]
    rewritten = guard_of(world, "Bash", {"command": "git diff"})
    assert rewritten["permissionDecision"] == "allow"
    assert rewritten["updatedInput"]["command"] == "git diff --no-textconv --no-ext-diff"
    assert guard_of(world, "Bash", {"command": "aw next"}) == {}  # I4: no decision, Claude Code's own rules apply
    assert guard_of(world, "Read", {"file_path": "README.md"}) == {}
    code = guard_of(world, "Edit", {"file_path": str(world.tree / "src" / "app" / "x.py")})
    assert code["permissionDecision"] == "deny"  # at `plan`, only drafts
    draft = guard_of(world, "Write", {"file_path": str(world.tree / ".aw" / "draft" / NAME / "requirements.md")})
    assert draft == {}


def test_e2e_the_log_of_a_work_can_be_taken_home(world: World) -> None:
    world.to_plan_saved()
    world.judge(fail=["CAP-plan-02"])
    for _ in range(3):
        world.next()
    world.refused(world.agent("save", "khong-co.md"))
    guard_of(world, "Bash", {"command": "rm x"})
    out = world.ok("log", "export").out
    path = next(x.strip() for x in out.splitlines() if x.strip().endswith(".jsonl"))
    head = json.loads(Path(path).read_text(encoding="utf-8").splitlines()[0])
    assert head["sha256"] == hashlib.sha256(world.pyz.read_bytes()).hexdigest()
    told = run_process([sys.executable, str(REPO / "tools" / "log_report.py"), path], REPO, None)
    assert told.code == 0, told
    flat = " ".join(told.out.split())
    assert "w1 plan CAP-plan-02 3 lần, cùng một nội dung 3" in flat and "judge plan-stage" in flat
    assert "1 Bash aw/guard.py:" in flat and "1 save aw/commands.py:" in flat
    assert NAME not in told.out and str(world.repo) not in Path(path).read_text(encoding="utf-8")
    assert world.git.dirty() == [] and Git(world.tree).dirty() == []


def test_e2e_guard_time(world: World) -> None:
    import statistics
    import time

    spent = []
    for _ in range(20):
        began = time.perf_counter()
        guard_of(world, "Bash", {"command": "aw next"})
        spent.append(time.perf_counter() - began)
    print("aw guard: trung vị %.3fs, lớn nhất %.3fs (20 lần, .pyz, -I -S)" % (statistics.median(spent), max(spent)))


# --- the person of a session: only the two hooks (spec SP10 §5.2) ----------------------------------


class Typing:
    """The person of a session on `world`: what they type reaches the engine as the `UserPromptExpansion`
    hook sends it, the end of the agent's turn as the `Stop` hook. No terminal, nothing answered."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.said: List[str] = []  # the session as it reads, for the guide

    def _hook(self, event: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps({"session_id": "s1", "cwd": str(self.world.tree), **event}).encode("utf-8")
        argv = [sys.executable, "-I", "-S", str(self.world.pyz), "person", "--format", "claude"]
        found = run_process(argv, self.world.tree, data)
        assert found.code == 0 and not found.crashed(), found
        out: Dict[str, Any] = json.loads(found.out.strip().splitlines()[-1])
        return out

    def types(self, name: str, words: str = "") -> Dict[str, Any]:
        typed = ("/%s %s" % (name, words)).strip()
        out = self._hook({"hook_event_name": "UserPromptExpansion", "command_name": name, "command_args": words, "prompt": typed})
        self.said.append("> %s\n%s" % (typed, out.get("reason") or out.get("systemMessage") or ""))
        return out

    def ends(self, last: str, again: bool = False) -> Dict[str, Any]:
        return self._hook({"hook_event_name": "Stop", "last_assistant_message": last, "stop_hook_active": again})

    def approves(self, words: str = "") -> None:
        code = self.package_code(self.world.ok("show", "--package").out)
        out = self.types("aw-approve", words)
        assert out == {"systemMessage": "aw · đã duyệt gói %s" % code}, out

    @staticmethod
    def package_code(text: str) -> str:
        found = re.search(r"^Mã ([0-9A-F]{4})", text, re.M)
        assert found is not None, text
        return found.group(1)


def test_e2e_person_only_by_hooks(verifying: Callable[..., Verifying], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """From `plan` to the gate of `deploy` with a person who only types in the session."""
    from .test_git import with_origin

    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    world = verifying()
    person = Typing(world)

    assert world.next()["step"] == "work"
    asked = person.types("aw")  # no source yet: said here, not at a terminal
    assert asked == {
        "decision": "block",
        "reason": "aw · việc chưa có nguồn. Gõ /aw <việc bạn muốn>: engine ghi đúng chữ bạn gõ, rồi agent làm tiếp.",
    }, asked
    out = person.types("aw", SOURCE_TEXT.strip())
    assert out == {"systemMessage": "aw · đã ghi lời bạn thành nguồn 1, đúng từng chữ."}, out
    world.draft("work-item.md", fill_item(world.read_draft("work-item.md")))
    world.ok("save", "work-item.md")
    assert world.next()["items"] == ["work-item"]
    held = person.ends("Đã viết xong phiếu việc.")
    assert held["decision"] == "block" and "CHỜ BẠN DUYỆT" in held["reason"], held
    package = world.ok("show", "--package").out
    assert person.ends("Đã viết xong.\n\n```text\n%s```" % package) == {}
    person.approves()  # without a code: it was just shown

    world.to_require_saved()
    assert world.next()["items"] == ["requirements"]
    old = person.package_code(person.types("aw")["reason"])
    held = person.types("aw", "REQ-1 khoá sau 3 lần sai, không phải 5")  # nothing is sent back the first time
    assert held["decision"] == "block" and "sẽ TRẢ LẠI requirements" in held["reason"], held
    changed = person.types("aw", "REQ-1 khoá sau 3 lần sai, không phải 5")
    assert changed["systemMessage"].startswith("aw · đã từ chối `requirements`"), changed
    step = world.next()
    assert step["stage"] == "require" and step["step"] in ("work", "fix"), step
    sooner = replaced(replaced(REQUIREMENTS, "Khoá sau 5 lần", "Khoá sau 3 lần"), "Sau 5 lần", "Sau 3 lần")
    world.draft("requirements.md", replaced(sooner, "thứ 5 thì", "thứ 3 thì"))
    world.ok("save", "requirements.md")
    assert world.next()["items"] == ["requirements"]
    stale = person.types("aw-approve", old)
    assert stale["decision"] == "block" and "không phải của gói đang chờ" in stale["reason"], stale
    person.approves(person.package_code(stale["reason"]))

    world.to_design_saved()
    assert world.next()["step"] == "human"
    person.approves(person.package_code(person.types("aw")["reason"]))

    world.to_breakdown_saved(PLAN)
    world.assert_implement_is_next()
    assert world.task("src/app/lock.py").code == 0
    world.finish_implement()
    for _ in range(4):
        step = world.next()
        if step["stage"] != "verify":
            break
        assert step["step"] == "human", step
        person.approves(person.package_code(person.types("aw")["reason"]))
    assert step["stage"] == "deploy", step

    with_origin(world.git, tmp_path)
    step = world.next()
    assert (step["stage"], step["step"]) == ("deploy", "work"), step
    head = world.read_draft("delivery.md").partition("## Rollback")[0].replace("TODO (tuỳ chọn)", "none")
    world.draft("delivery.md", head + "## Rollback\n\nKhông phát hành: thay đổi chỉ nằm trong nhánh đích.\n")
    world.ok("save", "delivery.md")
    assert world.next()["step"] == "human"
    assert person.types("aw", "phát hành không: chưa cần")["systemMessage"].startswith("aw · ")
    assert world.next()["items"] == ["aw confirm rollback"]
    person.types("aw")
    refused = person.types("aw-approve")
    assert refused["decision"] == "block" and "gói này luôn cần gõ mã" in refused["reason"], refused
    person.approves(person.package_code(refused["reason"]))
    assert world.next()["items"] == ["merge"]

    records = json.loads(world.saved("approvals.json"))["records"]
    assert records and {r["by"]["via"] for r in records} == {"claude"}, records
    assert {r["kind"] for r in records} >= {"approve", "reject", "set", "confirm"}
    (tmp_path / "phien.txt").write_text("\n\n".join(person.said) + "\n", encoding="utf-8")


def _to_the_gate(world: Verifying, person: Typing, ruled: Callable[[Verifying, Typing], None]) -> List[str]:
    """One work from the words of the person to the gate of `deploy`, by the hooks alone; `ruled` sets their rules once
    the work has its source, and may type more at `breakdown`. The stages where the person had a package to decide."""
    decided: List[str] = []

    def approve(step: Dict[str, Any]) -> None:
        decided.append(step["stage"])
        person.approves(person.package_code(person.types("aw")["reason"]))

    def until(stage: str) -> Dict[str, Any]:
        for _ in range(5):
            step = world.next()
            if step["stage"] == stage:
                return step
            assert step["step"] == "human", step
            approve(step)
        raise AssertionError(step)

    assert world.next()["step"] == "work"
    person.types("aw", SOURCE_TEXT.strip())
    ruled(world, person)
    world.draft("work-item.md", fill_item(world.read_draft("work-item.md")))
    world.ok("save", "work-item.md")
    assert until("require")["step"] == "work"
    world.to_require_saved()
    assert until("design")["step"] == "work"
    world.to_design_saved()
    assert until("breakdown")["step"] == "work"
    ruled(world, person)
    world.to_breakdown_saved(PLAN)
    world.assert_implement_is_next()
    assert world.task("src/app/lock.py").code == 0
    world.finish_implement()
    world.say(finds=["should-fix"])
    until("deploy")
    return decided


def test_e2e_rules_of_the_person_spare_them_the_small_decisions(pyz: Path, repo_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """SP10c: the same work twice, without rules and with one of each kind; one rule is taken back half way."""
    from .test_git import with_origin

    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    worlds = []
    for name in ("khong luat", "co luat"):
        (tmp_path / name).mkdir()
        worlds.append(Verifying(pyz, repo_template, tmp_path / name))
        with_origin(worlds[-1].git, tmp_path / name)
    plain, ruled = worlds
    bare = Typing(plain)
    without = _to_the_gate(plain, bare, lambda world, person: None)
    assert without == ["plan", "require", "design", "verify"], without

    typing = Typing(ruled)
    set_so_far: List[int] = []

    def approve_rule(person: Typing, shown: str, wanted: str) -> None:
        assert "luật mới, chưa có hiệu lực" in shown and wanted in shown, shown
        assert person.ends("Tôi hiểu như sau.\n\n```text\n%s\n```" % shown.strip("\n")) == {}
        out = person.types("aw-approve")["systemMessage"]
        set_so_far.append(len(set_so_far) + 1)
        assert out.startswith("aw · Đã đặt luật %d. " % set_so_far[-1]) and "chưa lên `origin`" not in out, out

    def rules(world: Verifying, person: Typing) -> None:
        if set_so_far:  # at `breakdown`: what it approved stands, and it approves nothing more
            out = person.types("aw-rule", "bỏ 3")
            assert out["decision"] == "block" and "Đã thu hồi luật 3." in out["reason"], out
            return
        approve_rule(person, person.types("aw-rule", "ràng buộc: không thêm thư viện mới")["reason"], "ràng buộc · không thêm thư viện mới")
        kept = person.types("aw-rule", "phát hiện nhỏ thì tự bỏ qua, ghi lý do")
        assert "decision" not in kept and "đã giữ nguyên văn lời bạn" in kept["systemMessage"], kept
        assert world.agent("rule", "add", "tự quyết: phát hiện nên sửa → bỏ qua").code == 1
        shown = world.ok("rule", "propose", "tự quyết: phát hiện nên sửa -> bỏ qua").out
        approve_rule(person, shown, "“phát hiện nhỏ thì tự bỏ qua, ghi lý do”")
        approve_rule(person, person.types("aw-rule", "uỷ quyền: phạm vi, yêu cầu, thiết kế")["reason"], "chỉ việc này; hết khi việc xong")

    decided = _to_the_gate(ruled, typing, rules)
    assert decided == ["verify"], decided  # the report is never a rule's to approve

    records = json.loads(ruled.saved("approvals.json"))["records"]
    by_rule = [r["target"] for r in records if r["kind"] == "rule"]
    assert by_rule[:3] == ["work-item", "requirements", "design"] and len(by_rule) > 3, by_rule
    assert all(t.startswith("review-report:FIND-") for t in by_rule[3:]), by_rule
    report = ruled.report()
    assert "## Decided by rules" in report and "| requirements | approve | 3. uỷ quyền: phạm vi, yêu cầu, thiết kế |" in report, report
    assert "| FIND-1 | skip | 2. tự quyết: phát hiện nên sửa → bỏ qua |" in report, report
    review = (ruled.ctl / "stdin.txt").read_text(encoding="utf-8")  # what the agent that reviews was given
    assert "không thêm thư viện mới" in review and "CAP-verify-20" in review, review
    shown = next(text for text in typing.said if "stage: verify" in text)
    assert "luật 3 đã duyệt thay yêu cầu, bạn chưa đọc" in shown and "luật 2 đã chọn bỏ qua: FIND-" in shown, shown
    listed = typing.types("aw-rule")["reason"]
    assert "1. ràng buộc: không thêm thư viện mới" in listed and "uỷ quyền" not in listed.partition("Thu hồi")[0], listed
    spent = [len([t for t in p.said if not t.startswith("> /aw-rule")]) for p in (bare, typing)]
    (tmp_path / "phien.txt").write_text("%s\n\n%s\n" % (spent, "\n\n".join(typing.said)), encoding="utf-8")


def test_e2e_the_person_is_asked_first_and_changes_their_mind(world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """SP10b: one question before anything is written; two tasks are done, then the person wants something else."""
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    person = Typing(world)

    def approve() -> str:
        shown: str = person.types("aw")["reason"]
        person.approves(person.package_code(shown))
        return shown

    world.to_plan_approved()
    assert "Chưa viết yêu cầu vội" in world.ok("next").out
    world.draft("open-questions.md", BLOCKING)
    world.ok("save", "open-questions.md")
    step = world.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["Q-1"]), step
    assert "/aw cứ viết đi" in person.types("aw")["reason"]
    assert "decision" not in person.types("aw", "Q-1 30 phút")
    assert "30 phút" in world.ok("next").out
    world.draft("requirements.md", REQUIREMENTS)
    world.ok("save", "requirements.md")
    assert world.next()["items"] == ["requirements"]
    approve()
    world.to_design_saved()
    assert world.next()["step"] == "human"
    approve()
    world.to_breakdown_saved(TWO)
    world.assert_implement_is_next()
    assert world.task("src/app/lock.py").code == 0 and world.task("src/lib/notice.py").code == 0

    said = "khoá sau 3 lần thôi, 5 lần là nhiều quá"
    out = person.types("aw", said)
    assert out == {"systemMessage": "aw · đã ghi lời bạn (DIR-1). Agent xem nó đụng gì rồi mới làm tiếp."}, out
    assert world.next()["step"] == "directive"
    early = person.types("aw-approve")
    assert early["decision"] == "block" and "chưa được xử lý" in early["reason"], early
    world.ok("directive", "DIR-1", "change", "--on", "REQ-1", "--but", "Người gõ nhầm sẽ bị khoá nhiều hơn.")
    step = world.next()
    assert step["step"] == "human" and "DIR-1" in " ".join(step["items"]), step
    told = person.ends("Tôi hiểu thế này.\n\n```text\n%s\n```" % world.ok("show", "--package").out.strip("\n"))
    assert "hiểu lời bạn (DIR-1) là đổi ý, đụng REQ-1" in told["systemMessage"], told
    cost = approve()
    assert "đổi ý này làm lại việc đã xong" in cost and said in cost and "TSK-1, TSK-2" in cost, cost

    step = world.next()
    assert (step["stage"], step["step"]) == ("require", "work"), step
    sooner = replaced(replaced(REQUIREMENTS, "Khoá sau 5 lần", "Khoá sau 3 lần"), "Sau 5 lần", "Sau 3 lần")
    world.draft("requirements.md", replaced(replaced(sooner, "thứ 5 thì", "thứ 3 thì"), "- Sources: ", "- Sources: DIR-1, "))
    world.ok("save", "requirements.md")
    assert world.next()["items"] == ["requirements"]
    changed = approve()
    assert "theo lời bạn" in changed and "Khoá sau 3 lần" in changed and "Khoá sau 5 lần" in changed and "Sources:" not in changed, changed
    world.to_design_saved(replaced(DESIGN, "lần sai thứ năm", "lần sai thứ ba"))
    step = world.next()
    assert step["step"] == "human", step
    approve()
    world.to_breakdown_saved(replaced(TWO, "ở lần thứ năm", "ở lần thứ ba"))
    world.assert_implement_is_next()
    assert world.task("src/app/lock.py", "x = 2\n").code == 0 and world.task("src/lib/notice.py", "x = 2\n").code == 0
    assert world.next()["step"] == "work"  # `change.md` is left
    world.draft("change.md", change_md())
    world.ok("save", "change.md")
    world.assert_verify_is_next()
    assert Git(world.tree).dirty() == []
    marks = [(r["kind"], r["target"]) for r in json.loads(world.saved("approvals.json"))["records"]]
    assert ("set", "Q-1") in marks and ("confirm", "DIR-1") in marks and marks.count(("approve", "requirements")) == 2, marks
    (tmp_path / "phien.txt").write_text("\n\n".join(person.said) + "\n", encoding="utf-8")


def test_e2e_the_person_rests_the_work_and_then_ends_it(world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    world.to_implement()
    person = Typing(world)
    assert "tạm dừng" in person.types("aw", "dừng: chờ bên bảo mật trả lời")["reason"]
    assert world.next()["step"] == "paused" and "chờ bên bảo mật trả lời" in world.ok("next").out
    assert person.ends("Việc đang nghỉ.") == {}
    assert world.agent("task", "start").code == 1
    out = person.types("aw", "tiếp")
    assert "decision" not in out and "chạy tiếp" in out["systemMessage"], out
    assert world.next()["step"] == "work"

    shown = person.types("aw", "huỷ việc: khách không cần nữa")["reason"]
    assert "huỷ việc này" in shown and "khách không cần nữa" in shown, shown
    refused = person.types("aw-approve")
    assert refused["decision"] == "block" and "cần gõ mã" in refused["reason"], refused
    out = person.types("aw-approve", person.package_code(refused["reason"]))
    assert "đã huỷ việc này" in out["reason"] and "/aw tiếp" in out["reason"], out  # answered at once: there is nothing for the agent
    assert world.next()["step"] == "cancelled" and "khách không cần nữa" in world.ok("next").out
    assert world.agent("task", "start").code == 1
    assert "CHƯA ghi" in person.types("aw", "làm thêm trang quản trị luôn")["reason"]
    assert Git(world.tree).dirty() == []
    (tmp_path / "phien.txt").write_text("\n\n".join(person.said) + "\n", encoding="utf-8")


def test_e2e_one_session_from_words_to_done(verifying: Callable[..., Verifying], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """SP10d: one session opened in the main checkout takes a work to `done`, and the next words typed in it open the next
    one. Its hooks run as its settings say, by `sh`; the wrapper is one that runs the engine under test."""
    world = verifying(Pull_request="- Open: none\n- Merge: git")
    home, asked = world.git.root, "Đếm được số chữ trong một câu tiếng Việt"
    at_deploy(world, tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(home))
    engine = [sys.executable, "-I", "-S", str(world.pyz)]
    (home / "aw" / "aw.py").write_text("import subprocess, sys\nsys.exit(subprocess.run(%r + sys.argv[1:]).returncode)\n" % engine, encoding="utf-8")
    assert run_process([*engine, "adapter", "claude"], home, None).code == 0
    settings = json.loads((home / ".claude" / "settings.local.json").read_text(encoding="utf-8"))

    def hook(name: str, cwd: Path, **given: Any) -> Dict[str, Any]:
        [entry] = settings["hooks"][name]
        event = {"hook_event_name": name, "session_id": "0c3c33a1-c710", "cwd": str(cwd), **given}
        found = run_process(["sh", "-c", entry["hooks"][0]["command"]], cwd, json.dumps(event).encode("utf-8"))
        assert found.code == 0 and not found.crashed(), found
        return dict(json.loads(found.out)) if found.out.strip() else {}

    def types(name: str, words: str = "") -> Dict[str, Any]:
        return hook("UserPromptExpansion", home, command_name=name, command_args=words, prompt=("/%s %s" % (name, words)).strip())

    def calls(cwd: Path, tool: str, **given: Any) -> Dict[str, Any]:
        return dict(hook("PreToolUse", cwd, tool_name=tool, tool_input=given).get("hookSpecificOutput", {}))

    def runs(cwd: Path, command: str) -> str:
        """What the agent gets for `command`: why it may not run, else what it printed."""
        said = calls(cwd, "Bash", command=command)
        if said.get("permissionDecision") == "deny":
            return str(said["permissionDecisionReason"])
        found = run_process([*engine, *shlex.split(said.get("updatedInput", {}).get("command", command))[2:]], cwd, None)
        assert found.code == 0, found
        return found.out

    assert calls(home, "Edit", file_path="src/app/x.py") == {}  # on no work yet
    assert "/aw %s" % NAME in types("aw")["reason"]
    assert NAME in types("aw", NAME)["systemMessage"]
    assert str(world.tree) in runs(home, "python3 aw/aw.py next") and calls(home, "EnterWorktree", path=str(world.tree)) == {}
    assert calls(home, "Edit", file_path=str(home / "src/app/x.py"))["permissionDecision"] == "deny"

    assert "step: work" in runs(world.tree, "python3 aw/aw.py next")
    head = world.read_draft("delivery.md").partition("## Rollback")[0].replace("TODO (tuỳ chọn)", "none")
    world.draft("delivery.md", head + "## Rollback\n\nKhông phát hành: thay đổi chỉ nằm trong nhánh đích.\n")
    runs(world.tree, "python3 aw/aw.py save .aw/draft/%s/delivery.md" % NAME)
    assert "step: human" in runs(world.tree, "python3 aw/aw.py next")
    assert types("aw", "phát hành không: chưa cần")["systemMessage"].startswith("aw · ")
    package = types("aw")["reason"]
    assert hook("Stop", world.tree, last_assistant_message="Xong.", stop_hook_active=False)["decision"] == "block"
    assert calls(world.tree, "Bash", command="python3 aw/aw.py merge")["permissionDecision"] == "deny"
    said = types("aw-approve", Typing.package_code(package))
    assert "Đã merge vào `main`" in said["systemMessage"], said
    assert "step: done" in runs(world.tree, "python3 aw/aw.py next")

    # the work is over: the session is back, and the next words are the next work
    assert calls(world.tree, "Edit", file_path=str(home / "src/app/x.py")) == {}
    assert "đã giữ lời bạn" in types("aw", asked)["systemMessage"]
    assert "--asked" in runs(world.tree, "python3 aw/aw.py next")
    second = home.parent / ("%s.aw" % home.name) / "2026-12-31-dem-chu"
    assert str(second) in runs(world.tree, "python3 aw/aw.py start 2026-12-31-dem-chu --asked")
    assert "> " + asked in (second / "docs/aw/2026-12-31-dem-chu/sources/1.md").read_text(encoding="utf-8")
    assert "step: work" in runs(second, "python3 aw/aw.py next")


def test_e2e_from_init_to_the_first_work_only_by_hooks(pyz: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """D-225: after `aw init` a person sets the repo up, opens a work and hands it over without a terminal. The agent's
    part (the declaration, `git merge`, `aw start`) is done here by hand; the worktree gets its dependencies from the engine."""
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.setenv("AW_CLAUDE", "")  # whatever this machine has, no judge is declared
    monkeypatch.setenv("PATH", os.pathsep.join(p for p in os.environ["PATH"].split(os.pathsep) if not (Path(p) / "claude").exists()))
    git = init_repo(tmp_path / "du an")
    files = {
        "package.json": '{"scripts": {"test": "node --test"}}\n',
        "package-lock.json": "{}\n",
        "src/a.js": "module.exports = 1\n",
        ".gitignore": "node_modules/\n.aw/\n",
        "prepare.py": "import pathlib\npathlib.Path('node_modules').mkdir(exist_ok=True)\npathlib.Path('node_modules/ok').write_text('x')\n",
    }
    for rel, text in files.items():
        path = git.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git.commit(sorted(files), "dự án")

    def aw(here: Path, *argv: str) -> str:
        found = run_process([sys.executable, "-I", "-S", str(pyz), *argv], here, None)
        assert found.code == 0 and not found.crashed(), found
        return found.out

    def types(here: Path, name: str, words: str = "") -> Dict[str, Any]:
        event = {"hook_event_name": "UserPromptExpansion", "command_name": name, "command_args": words, "prompt": ("/%s %s" % (name, words)).strip(), "session_id": "s1", "cwd": str(here)}
        # as Claude Code does it: the hooks of the main checkout run in every worktree of it too
        answers: List[Dict[str, Any]] = []
        for root in dict.fromkeys((here, git.root)):
            settings = json.loads((root / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
            for hook in (h for group in settings["hooks"]["UserPromptExpansion"] for h in group["hooks"]):
                asks = re.search(r'aw/aw\.py" (person --format claude(?: --home)?)', hook["command"])  # the engine it asks, without the shell around it
                assert asks is not None, hook
                argv = asks.group(1).split()
                found = run_process([sys.executable, "-I", "-S", str(pyz), *argv], here, json.dumps(event).encode("utf-8"))
                assert found.code == 0 and not found.crashed(), found
                answers.append(json.loads(found.out.strip().splitlines()[-1]))
        [out] = [answer for answer in answers if answer] or [{}]
        said.append("> /%s %s\n%s\n" % (name, words, out.get("reason") or out.get("systemMessage")))
        return out

    said: List[str] = []
    assert "/aw-setup" in aw(git.root, "init")
    held = types(git.root, "aw")
    assert held["decision"] == "block" and "TODO" in held["reason"] and "/aw-setup" in held["reason"], held

    declared = (git.root / "aw" / "repo.md").read_text(encoding="utf-8")
    assert "- `npm ci`" in declared and "node --test --test-reporter=junit" in declared
    declared = replaced(declared, "`npm ci`", "`%s prepare.py`" % shlex.quote(sys.executable))
    declared = replaced(declared, "| verify | e2e | TODO | none |", "| verify | e2e | `node --test e2e/smoke.test.js` | none |")
    (git.root / "aw" / "repo.md").write_text(declared, encoding="utf-8")
    shown = types(git.root, "aw")["reason"]
    assert "prepare.py" in shown and "`sast`: chưa khai lệnh" in shown, shown
    code = re.search(r"/aw-approve ([0-9A-F]{4})", shown)
    assert code is not None, shown
    done = types(git.root, "aw-approve", code.group(1))
    assert done["systemMessage"].startswith("aw · đã duyệt lời khai: "), done

    git.run("checkout", "--quiet", "main")
    git.run("merge", "--quiet", "--ff-only", "aw/setup")
    name = "2026-12-28-dem-so"
    aw(git.root, "start", name, "--target", "main")
    tree = git.root.parent / "du an.aw" / name
    listed = types(git.root, "aw")["reason"]
    assert "%s · plan (1/8): tới lượt agent" % name in listed and str(tree) in listed, listed

    asked = types(tree, "aw")
    assert "Gõ /aw <việc bạn muốn>" in asked["reason"], asked
    kept = types(tree, "aw", "Đếm được số chữ trong một câu tiếng Việt")
    assert kept == {"systemMessage": "aw · đã ghi lời bạn thành nguồn 1, đúng từng chữ."}, kept
    both = types(tree, "aw-approve", "\n/aw tiếp")
    assert both["decision"] == "block" and "2 lệnh trong một lời nhắn" in both["reason"], both
    assert "step: work" in aw(tree, "next")
    assert "tới lượt agent" in types(tree, "aw")["systemMessage"]
    print("\n".join(said))
