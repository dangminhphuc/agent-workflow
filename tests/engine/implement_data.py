"""A repo whose tests are a few lines of a file (`status.txt`), so that a test of `implement` decides the
status of each test of each commit (spec SP4b2 §5.11). The runner script writes a JUnit report."""

from __future__ import annotations

import shlex
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

import pytest

from aw.checks import Context
from aw.declaration import Loaded, approve
from aw.git import Git

from .checks_data import TASK_PLAN, context, loaded_declaration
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

PY = sys.executable
# For a declared command line, which is split as POSIX on every system: `\` in a Windows path must survive
CMD_PY = shlex.quote(PY)
REPORT = ".aw/junit.xml"

RUN_TESTS = '''import pathlib, sys

lines = pathlib.Path("status.txt").read_text().splitlines() if pathlib.Path("status.txt").exists() else []
for extra in sorted(pathlib.Path("tests").glob("*.status")) if pathlib.Path("tests").is_dir() else []:
    lines += extra.read_text().splitlines()
fixed = pathlib.Path("src/fixed.txt").exists()
cases = []
for line in lines:
    if not line.strip():
        continue
    name, status = line.split()
    if status == "fixable":
        status = "passed" if fixed else "failure"
    if status == "brokenbase":
        status = "passed" if fixed else "error"
    classname, _, test = name.partition("::")
    mark = {"passed": "", "failure": "<failure/>", "error": "<error/>", "skipped": "<skipped/>"}[status]
    cases.append('<testcase classname="%s" name="%s">%s</testcase>' % (classname, test, mark))
out = pathlib.Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("<testsuite>" + "".join(cases) + "</testsuite>")
'''

COMMANDS = "\n".join(
    [
        "| Stage | Kind | Command | Report |",
        "|---|---|---|---|",
        "| implement | test | `%s run_tests.py %s *` | `%s` |" % (CMD_PY, REPORT, REPORT),
        "| implement | other | `%s -c 'print(7)'` | none |" % CMD_PY,
        "| verify | e2e | `make e2e *` | none |",
    ]
)


def declared(**sections: str) -> Loaded:
    """The declaration of such a repo: its test command runs the script, and a command lists its Python dependencies."""
    sections.setdefault("Security_scans", SCANS_ON)
    return loaded_declaration(Commands=COMMANDS, **sections)


def status_text(statuses: Dict[str, str]) -> str:
    return "".join("%s %s\n" % pair for pair in statuses.items())


def commit_tests(git: Git, statuses: Dict[str, str], files: Optional[Dict[str, str]] = None, message: str = "mã") -> str:
    """Commit the runner, `status.txt` (what each test gives) and any `files` (path -> text)."""
    wanted = {"run_tests.py": RUN_TESTS, "status.txt": status_text(statuses), **(files or {})}
    for rel, text in wanted.items():
        path = git.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    return git.commit(sorted(wanted), message)


def implement_context(
    git: Git, base: Optional[str], *, loaded: Optional[Loaded] = None, **changes: Optional[str]
) -> Context:
    """A context over `VALID` in the repo itself (the work under `docs/aw/`), at `base`."""
    files = {name.replace("_", "-") + ".md": value for name, value in changes.items()}
    return context(git.root, files, git=git, base=base, declaration=loaded or declared())


def two_commits(git: Git, base: Dict[str, str], change: Dict[str, str]) -> Tuple[str, str]:
    """(base commit, change commit): `status.txt` holds `base` then `change`."""
    first = commit_tests(git, base, message="điểm xuất phát")
    second = commit_tests(git, change, message="thay đổi")
    return first, second


PROOF = "%s run_tests.py %s" % (CMD_PY, REPORT)
# two tasks in a row; the second has a task of its own to touch
PLAN = TASK_PLAN.replace("`src/app/**`", "`src/app/**`, status.txt").replace(
    "Proof: python -m pytest --junitxml=.aw/junit.xml", "Proof: " + PROOF
) + """
## TSK-2 — Hiện thông báo
- Serves: REQ-1
- Based on: DEC-1
- Code: `src/lib/**`, status.txt
- Proof: %s

Hiện thông báo khi tài khoản bị khoá.
""" % PROOF


def manual_plan(plan: str = PLAN) -> str:
    """The first task of `plan` proved by hand."""
    return plan.replace("Proof: " + PROOF, "Proof: manual", 1)


@pytest.fixture
def at_implement(
    flow_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Flow:
    """A work whose plan is done (two tasks; `plan` of `at_implement_with` for another), the next stage `implement`."""
    return adopt_flow(flow_template, tmp_path, monkeypatch, capsys)


def adopt_flow(
    template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str] | Quiet,
) -> Flow:
    """`at_implement` of a private copy of `flow_template` (D-160): no replay, the state is the template's."""
    git = copy_work_from(template, tmp_path)
    return Flow.adopt(git, monkeypatch, capsys)


def built_flow(
    judged_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str] | Quiet,  # a Quiet when the session fixture builds the template
    plan: str,
    job: Optional[str] = None,
    scans_off: bool = False,
) -> Flow:
    git = copy_repo_from(judged_template, tmp_path / "repo")
    agents = "- Judge: `%s`\n- Judge isolated: `%s`\n- Review: none" % (judge_command(), judge_command())
    extra = {"Security_scans": SCANS_OFF if scans_off else SCANS_ON}
    write_declaration(git, declaration_text(Agent_commands=agents, Commands=COMMANDS, **extra))
    approve(FakeConsole(["yes"]), git)
    commit_tests(git, {"t::a": "passed"}, {"src/app/__init__.py": "", "src/lib/__init__.py": ""}, message="mã")
    flow = Flow(git, monkeypatch, capsys)
    flow.to_breakdown_done(plan)
    return flow


# the dependencies of a Python repo as a command of the declaration lists them (`aw deplist`, SP4d1)
LISTER = (
    "### Dependency commands\n| Role | Command | Report |\n|---|---|---|\n| list | `%s -m aw deplist list.json` | `list.json` |" % CMD_PY
)
SCANS_OFF = (
    "- Dependency reputation: off — repo không có phụ thuộc\n\n### Disabled groups\n"
    "| Group | Reason |\n|---|---|\n| sast | chưa có bộ quét |\n| sca | không có phụ thuộc |\n\n### Added groups\nnone\n\n" + LISTER
)
# the groups are on and no command is declared for them (what a repo that declared nothing gets), but the lister is
SCANS_ON = "- Dependency reputation: on\n\n### Disabled groups\nnone\n\n### Added groups\nnone\n\n" + LISTER
TOKEN = "ghp_" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bD1fH3jL5"  # a GitHub token by its shape; not a real one


def scanned(git: Git, base: Optional[str], **sections: str) -> Context:
    """A context at `base` whose declaration turns the groups of a later slice off (so `pending` stays out of the way)."""
    return implement_context(git, base, loaded=declared(Security_scans=SCANS_OFF, **sections))


def settle_later_codes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the checks of `implement` that a later task of SP4b2 brings pass (a checker that finds nothing), so
    a test of one task is not stopped by the others (the real ones are tested with their own task)."""
    from aw.checks import registry

    for table in (registry.REGISTRY, registry.HUMAN):
        for code, entry in list(table.items()):
            pending = isinstance(entry, registry.Pending) and "-implement-" in code or code in (
                "INV-006", "INV-008", "INV-010", "INV-012", "INV-018",
            )
            if pending and isinstance(entry, registry.Pending):
                monkeypatch.setitem(table, code, registry.Check(("implement",)))
            elif code == "INV-009" and isinstance(entry, registry.Check):
                monkeypatch.setitem(table, code, registry.Check(entry.stages + ("implement",), pre=entry.pre))
