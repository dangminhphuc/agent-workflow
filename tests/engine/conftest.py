"""Shared fixtures: throwaway git repos cut off from the machine's git config, and a scripted console."""

from __future__ import annotations

import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List

import pytest

import aw
from aw.declaration import approve
from aw.formats.declaration import LIMITS, SECTIONS
from aw.git import Git


@contextmanager
def no_git_config(tmp: Path) -> Iterator[None]:
    """No git call reads or writes the user's git config, hooks or global ignore file; `tmp` stands in for home."""
    with pytest.MonkeyPatch.context() as mp:
        config = tmp / "gitconfig"
        config.write_bytes(b"")
        for name in list(os.environ):
            if name.startswith("GIT_"):
                mp.delenv(name)
        for name in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME"):
            mp.setenv(name, str(tmp))
        mp.setenv("GIT_CONFIG_GLOBAL", str(config))
        mp.setenv("GIT_CONFIG_NOSYSTEM", "1")
        yield


@pytest.fixture(autouse=True)
def isolated_git(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Every test runs under `no_git_config`."""
    with no_git_config(tmp_path_factory.mktemp("home")):
        yield


def init_repo(path: Path) -> Git:
    """An empty repo (unborn `main`) with a local user."""
    path.mkdir(parents=True, exist_ok=True)
    git = Git(path)
    git.run("init", "-q")
    git.run("symbolic-ref", "HEAD", "refs/heads/main")
    git.run("config", "user.name", "Người Thử")
    git.run("config", "user.email", "thu@example.invalid")
    return git


def copy_repo_from(template: Path, dest: Path) -> Git:
    """A private copy of a template repo (one without linked worktrees: those hold absolute paths).

    Starting git is slow, on Windows most of all: building a repo once and copying it saves the calls.
    """
    shutil.copytree(template, dest, symlinks=True)
    return Git(dest)


@pytest.fixture(scope="session")
def repo_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """What `repo` is a copy of. No test works in it."""
    tmp = tmp_path_factory.mktemp("repo-template")
    with no_git_config(tmp):
        git = init_repo(tmp / "repo")
        (git.root / "README.md").write_bytes(b"repo\n")
        git.commit(["README.md"], "init")
    # git never runs them; fewer files to copy
    for sample in (git.root / ".git" / "hooks").glob("*.sample"):
        sample.unlink()
    return git.root


@pytest.fixture
def repo(repo_template: Path, tmp_path: Path) -> Git:
    """A repo of its own with one commit on `main`: `README.md`."""
    return copy_repo_from(repo_template, tmp_path / "repo")


class FakeConsole:
    """A console that answers from a list; everything shown, prompts included, goes to `output`."""

    def __init__(self, answers: List[str], interactive: bool = True) -> None:
        self.answers = list(answers)
        self.output: List[str] = []
        self.prompts: List[str] = []  # what `ask` / `read_all` were asked, in order
        self._interactive = interactive

    def interactive(self) -> bool:
        return self._interactive

    def write(self, text: str) -> None:
        self.output.append(text)

    def ask(self, prompt: str) -> str:
        self.output.append(prompt)
        self.prompts.append(prompt)
        assert self.answers, "FakeConsole hết câu trả lời: %r" % prompt
        return self.answers.pop(0)

    def read_all(self, prompt: str) -> str:
        self.output.append(prompt)
        self.prompts.append(prompt)
        text = "\n".join(self.answers)
        self.answers.clear()
        return text


def declaration_text(**sections: str) -> str:
    """A valid `aw/repo.md`; a keyword (`Limits`, `Agent_commands`…) replaces the body of that section."""
    bodies = {
        "Production code": "- `src/**`",
        "Sensitive code": "none",
        "Fence files": "- `.github/workflows/**`",
        "Commands": "\n".join(
            [
                "| Stage | Kind | Command | Report |",
                "|---|---|---|---|",
                "| implement | test | `python -m pytest --junitxml=.aw/junit.xml` | `.aw/junit.xml` |",
                "| verify | e2e | `make e2e *` | none |",
            ]
        ),
        "Agent commands": "- Judge: `judge --json`\n- Judge isolated: none\n- Review: none",
        "Limits": "\n".join("- %s: default (%s)" % pair for pair in LIMITS.items()),
        "Inline suppressions": "default",
        "PII masking": "default",
        "Security scans": "default",
        "Security catalogue": "default",
        "Signature": "- Required: no",
    }
    for key, body in sections.items():
        name = key.replace("_", " ")
        assert name in SECTIONS, name
        bodies[name] = body
    head = "# Repository declaration\n- Format: 1\n- Engine: %s sha256:%s" % (aw.__version__, "0" * 64)
    return "\n\n".join([head] + ["## %s\n%s" % (name, bodies.get(name, "none")) for name in SECTIONS]) + "\n"


def write_declaration(git: Git, text: str) -> None:
    path = git.root / "aw" / "repo.md"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


@pytest.fixture(scope="session")
def declared_template(repo_template: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """What `declared_repo` is a copy of. No test works in it."""
    tmp = tmp_path_factory.mktemp("declared-template")
    with no_git_config(tmp):
        git = copy_repo_from(repo_template, tmp / "repo")
        write_declaration(git, declaration_text())
        approve(FakeConsole(["yes"]), git)
    return git.root


@pytest.fixture
def declared_repo(declared_template: Path, tmp_path: Path) -> Git:
    """A repo as `repo`, plus a valid declaration, every part approved and committed.

    It lives where `repo` would: a test asks for one of the two.
    """
    return copy_repo_from(declared_template, tmp_path / "repo")


def judge_command() -> str:
    """A Judge command that resolves on this machine; tests replace what running it gives."""
    import shlex
    import sys

    return shlex.quote(sys.executable)


@pytest.fixture(scope="session")
def judged_template(repo_template: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """What `judged_repo` is a copy of: as `declared_repo`, with both judge commands declared."""
    tmp = tmp_path_factory.mktemp("judged-template")
    with no_git_config(tmp):
        git = copy_repo_from(repo_template, tmp / "repo")
        agents = "- Judge: `%s`\n- Judge isolated: `%s`\n- Review: none" % (judge_command(), judge_command())
        write_declaration(git, declaration_text(Agent_commands=agents))
        approve(FakeConsole(["yes"]), git)
    return git.root


@pytest.fixture
def judged_repo(judged_template: Path, tmp_path: Path) -> Git:
    """A repo as `declared_repo` whose declaration names a judge command for both passes."""
    return copy_repo_from(judged_template, tmp_path / "repo")
