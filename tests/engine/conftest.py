"""Shared fixtures: throwaway git repos cut off from the machine's git config, and a scripted console."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List

import pytest

from aw.git import Git


@pytest.fixture(autouse=True)
def isolated_git(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """No test reads or writes the user's git config, hooks or global ignore file."""
    home = tmp_path_factory.mktemp("home")
    config = home / "gitconfig"
    config.write_bytes(b"")
    for name in list(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


def init_repo(path: Path) -> Git:
    """An empty repo (unborn `main`) with a local user."""
    path.mkdir(parents=True, exist_ok=True)
    git = Git(path)
    git.run("init", "-q")
    git.run("symbolic-ref", "HEAD", "refs/heads/main")
    git.run("config", "user.name", "Người Thử")
    git.run("config", "user.email", "thu@example.invalid")
    return git


@pytest.fixture
def repo(tmp_path: Path) -> Git:
    git = init_repo(tmp_path / "repo")
    (git.root / "README.md").write_bytes(b"repo\n")
    git.commit(["README.md"], "init")
    return git


class FakeConsole:
    """A console that answers from a list; everything shown, prompts included, goes to `output`."""

    def __init__(self, answers: List[str], interactive: bool = True) -> None:
        self.answers = list(answers)
        self.output: List[str] = []
        self._interactive = interactive

    def interactive(self) -> bool:
        return self._interactive

    def write(self, text: str) -> None:
        self.output.append(text)

    def ask(self, prompt: str) -> str:
        self.output.append(prompt)
        assert self.answers, "FakeConsole hết câu trả lời: %r" % prompt
        return self.answers.pop(0)
