"""`tools/release_publish.py`: the bump commit and its tag, on `main` together or not at all (spec SP27 §4, §5)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List

import pytest

from aw.git import Git

from .conftest import init_repo
from .test_release_scripts import load

OLD, NEW = "2.0.0.dev16", "2027.01.1"


class World:
    """`origin`, a bare repo; `bot`, the checkout of the workflow; `person`, somebody else's clone."""

    def __init__(self, tmp: Path) -> None:
        self.files: List[str] = list(load("bump").FILES)
        self.person = init_repo(tmp / "person")
        for rel in self.files:
            path = self.person.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('__version__ = "%s"\n' % OLD, encoding="utf-8")
        self.person.commit(self.files, "first")
        self.person.run("clone", "-q", "--bare", str(self.person.root), str(tmp / "origin"))
        self.person.run("remote", "add", "origin", str(tmp / "origin"))
        self.person.run("clone", "-q", str(tmp / "origin"), str(tmp / "bot"))
        self.origin, self.bot = Git(tmp / "origin"), Git(tmp / "bot")
        self.sha = str(self.bot.head("HEAD"))

    def bump(self) -> None:
        load("bump").bump(self.bot.root, NEW)

    def push(self, name: str) -> str:
        (self.person.root / name).write_text(name, encoding="utf-8")
        self.person.commit([name], name)
        self.person.run("push", "-q", "origin", "main")
        return str(self.person.head("HEAD"))

    def push_after_pull(self, name: str) -> str:
        self.person.run("pull", "-q", "--ff-only", "origin", "main")
        return self.push(name)

    def __call__(self, argv: List[str]) -> "subprocess.CompletedProcess[str]":
        return subprocess.run(argv, cwd=str(self.bot.root), capture_output=True, text=True, encoding="utf-8")

    def publish(self) -> str:
        return str(load("release_publish").publish(self, NEW, self.sha))

    def tags(self) -> List[str]:
        return self.origin.run("tag", "--list").split()


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def test_main_and_the_tag_go_together(world: World) -> None:
    world.bump()
    (world.bot.root / "dist").mkdir()
    (world.bot.root / "dist/aw.pyz").write_text("x", encoding="utf-8")  # a build is never in the commit
    assert world.publish() == "pushed"
    main = world.origin.run("rev-parse", "refs/heads/main").strip()
    assert world.origin.run("rev-parse", main + "^", "v%s^{commit}" % NEW).split() == [world.sha, main]
    assert sorted(world.origin.run("diff", "--name-only", world.sha, main).split()) == sorted(world.files)
    assert world.origin.run("log", "-1", "--format=%an <%ae>", main).strip() == "github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>"


def test_when_main_has_moved_on_nothing_is_left(world: World) -> None:
    world.bump()
    later = world.push("later")
    assert world.publish() == "overtaken"
    assert world.tags() == [] and world.origin.run("rev-parse", "refs/heads/main").strip() == later


def test_a_refusal_for_another_reason_is_an_error(world: World) -> None:
    world.bump()
    hook = world.origin.root / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho khong cho >&2\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    with pytest.raises(RuntimeError):
        world.publish()
    assert world.tags() == []


def test_a_tag_somebody_made_meanwhile_is_not_moved(world: World) -> None:
    world.bump()
    world.person.run("tag", "v" + NEW)
    world.person.run("push", "-q", "origin", "v" + NEW)
    with pytest.raises(RuntimeError):
        world.publish()
    assert world.origin.run("rev-parse", "v%s^{commit}" % NEW, "refs/heads/main").split() == [world.sha, world.sha]


def test_done_again_after_the_push_it_pushes_nothing(world: World) -> None:
    world.bump()
    assert world.publish() == "pushed"
    main = world.origin.run("rev-parse", "refs/heads/main").strip()
    later = world.push_after_pull("later")
    world.bot.run("reset", "-q", "--hard", world.sha)
    world.bump()
    assert world.publish() == "resumed"
    assert world.origin.run("rev-parse", "v%s^{commit}" % NEW, "refs/heads/main").split() == [main, later]


def test_a_push_whose_answer_was_lost_is_a_push(world: World) -> None:
    """GitHub took it and the line dropped: `main` has moved on, but to the bump itself."""
    world.bump()

    def lossy(argv: List[str]) -> "subprocess.CompletedProcess[str]":
        proc = world(argv)
        return subprocess.CompletedProcess(argv, 128, "", "the remote end hung up") if "push" in argv else proc

    assert load("release_publish").publish(lossy, NEW, world.sha) == "pushed"
    assert world.tags() == ["v" + NEW]


def test_a_tree_that_is_not_the_bump_is_refused(world: World) -> None:
    with pytest.raises(RuntimeError, match="bump"):
        world.publish()
    assert world.tags() == []
