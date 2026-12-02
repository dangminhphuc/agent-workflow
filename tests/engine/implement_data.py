"""A repo whose tests are a few lines of a file (`status.txt`), so that a test of `implement` decides the
status of each test of each commit (spec SP4b2 §5.11). The runner script writes a JUnit report."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

from aw.checks import Context
from aw.declaration import Loaded
from aw.git import Git

from .checks_data import context, loaded_declaration

PY = sys.executable
REPORT = ".aw/junit.xml"

RUN_TESTS = '''import pathlib, sys

lines = pathlib.Path("status.txt").read_text().splitlines() if pathlib.Path("status.txt").exists() else []
cases = []
for line in lines:
    if not line.strip():
        continue
    name, status = line.split()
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
        "| implement | test | `%s run_tests.py %s *` | `%s` |" % (PY, REPORT, REPORT),
        "| verify | e2e | `make e2e *` | none |",
    ]
)


def declared(**sections: str) -> Loaded:
    """The declaration of such a repo: its test command runs the script."""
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
