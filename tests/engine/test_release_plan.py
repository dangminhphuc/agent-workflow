"""`tools/release_plan.py`: whether a push to `main` is released, and as which version (spec SP27 §3, §4)."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw.git import Git

from .conftest import init_repo
from .test_release_scripts import done, load

NOW = datetime(2027, 1, 20, 5, 0, tzinfo=timezone.utc)


def at(*when: int) -> datetime:
    return datetime(*when, tzinfo=timezone.utc)  # type: ignore[arg-type,misc]


@pytest.mark.parametrize(
    "tags,now,wanted",
    [
        ([], NOW, "2027.01.1"),
        (["v2027.01.1", "v2027.01.3"], NOW, "2027.01.4"),
        (["v2027.01.10", "v2027.01.9"], NOW, "2027.01.11"),
        (["v2027.01.9"], NOW, "2027.01.10"),
        (["v2026.12.7"], NOW, "2027.01.1"),
        (["v2.0.0.dev16", "2026.10.36", "2027.01.8", "v2027.01.x", "v2027.1.5", "v2027.01.07"], NOW, "2027.01.1"),
        ([], at(2026, 12, 31, 17, 30), "2027.01.1"),  # 00:30 of the next day in Vietnam
        ([], at(2026, 12, 31, 16, 59), "2026.12.1"),
    ],
)
def test_the_next_version(tags: List[str], now: datetime, wanted: str) -> None:
    assert load("release_plan").next_version(tags, now, "2.0.0.dev16") == wanted


@pytest.mark.parametrize("said,wanted", [("2027.01.4", "2027.01.5"), ("2027.01.2", "2027.01.4"), ("2026.12.9", "2027.01.4"), ("2027.02.1", "2027.01.4")])
def test_the_version_the_files_already_say_is_taken_too(said: str, wanted: str) -> None:
    """A pull request that set the next version itself, or a tag that was deleted: a bump to it would change nothing."""
    assert load("release_plan").next_version(["v2027.01.3"], NOW, said) == wanted


class World:
    """A real repo; `gh api` answers from `merged`: commit -> what GitHub says of the pull requests of it."""

    def __init__(self, git: Git) -> None:
        self.git = git
        self.merged: Dict[str, List[Dict[str, Any]]] = {}
        self.late: Dict[str, int] = {}  # answers of GitHub that are still empty
        self.fail: Optional[str] = None
        self.asked: List[str] = []
        self.slept: List[float] = []

    def commit(self, name: str) -> str:
        (self.git.root / name).write_text(name, encoding="utf-8")
        self.git.commit([name], name)
        return str(self.git.head("HEAD"))

    def says(self, version: str) -> str:
        """A commit whose files say `version`."""
        path = self.git.root / "src/aw/__init__.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('__version__ = "%s"\n' % version, encoding="utf-8")
        self.git.commit(["src/aw/__init__.py"], version)
        return str(self.git.head("HEAD"))

    def bump(self, version: str) -> None:
        self.says(version)
        self.git.run("tag", "v" + version)

    def pr(self, name: str, base: str = "main", merged: bool = True) -> str:
        sha = self.commit(name)
        self.merged[sha] = [{"merged_at": "2027-01-20T00:00:00Z" if merged else None, "base": {"ref": base}, "merge_commit_sha": sha}]
        return sha

    def __call__(self, argv: List[str]) -> "subprocess.CompletedProcess[str]":
        if argv[0] == "git":
            return subprocess.run(argv, cwd=str(self.git.root), capture_output=True, text=True, encoding="utf-8")
        assert argv[:2] == ["gh", "api"], argv
        sha = argv[2].split("/")[-2]
        self.asked.append(sha)
        if self.fail:
            return done(code=1, err=self.fail)
        if self.late.get(sha, 0) > 0:
            self.late[sha] -= 1
            return done("[]")
        return done(json.dumps(self.merged.get(sha, [])))


@pytest.fixture
def world(tmp_path: Path) -> World:
    made = World(init_repo(tmp_path / "r"))
    made.bump("2.0.0.dev16")
    return made


def planned(world: World, sha: str) -> List[str]:
    found = load("release_plan").plan(world, "o/r", sha, NOW, world.slept.append)
    return [found.version, str(found.resume).lower()]


def test_a_merged_pull_request_is_released(world: World) -> None:
    assert planned(world, world.pr("a")) == ["2027.01.1", "false"]
    assert world.slept == []


def test_a_direct_push_is_not(world: World) -> None:
    assert planned(world, world.commit("a")) == ["", "false"]


def test_a_direct_push_after_a_pull_request_not_yet_released_is(world: World) -> None:
    world.pr("a")
    assert planned(world, world.commit("b")) == ["2027.01.1", "false"]


def test_a_direct_push_after_the_release_of_it_is_not(world: World) -> None:
    world.pr("a")
    world.bump("2027.01.1")
    assert planned(world, world.commit("b")) == ["", "false"]
    assert planned(world, world.pr("c")) == ["2027.01.2", "false"]


@pytest.mark.parametrize("how", [{"base": "v2"}, {"merged": False}])
def test_a_pull_request_to_another_branch_or_not_merged_does_not_count(world: World, how: Dict[str, Any]) -> None:
    assert planned(world, world.pr("a", **how)) == ["", "false"]


def test_a_commit_of_a_pull_request_that_is_not_its_merge_does_not_count(world: World) -> None:
    sha = world.pr("a")
    world.merged[sha][0]["merge_commit_sha"] = "f" * 40
    assert planned(world, sha) == ["", "false"]


def test_a_tag_by_hand_that_is_not_the_version_of_its_commit_releases_nothing(world: World) -> None:
    """Its own run is red (`release_check.py`), so the pull request under it is still owed; its number is not used again."""
    sha = world.pr("a")
    world.git.run("tag", "v2027.01.1")
    assert planned(world, sha) == ["2027.01.2", "false"]


def test_a_pull_request_that_set_the_next_version_gets_the_one_after(world: World) -> None:
    sha = world.says("2027.01.1")
    world.merged[sha] = [{"merged_at": "x", "base": {"ref": "main"}, "merge_commit_sha": sha}]
    assert planned(world, sha) == ["2027.01.2", "false"]


def test_only_the_line_of_main_is_asked_about(world: World) -> None:
    """The commits a merge brings in are not pushes to `main`."""
    world.git.run("switch", "-q", "-c", "side")
    side = world.commit("s")
    world.git.run("switch", "-q", "main")
    world.git.run("merge", "-q", "--no-ff", "-m", "merge", "side")
    planned(world, str(world.git.head("HEAD")))
    assert side not in world.asked


def test_github_is_given_time_to_know_the_pull_request(world: World) -> None:
    sha = world.pr("a")
    world.late[sha] = 2
    assert planned(world, sha) == ["2027.01.1", "false"] and world.slept == [10, 10]
    world.late[sha] = 9
    world.slept.clear()
    assert planned(world, sha) == ["", "false"] and world.slept == [10, 10]  # three questions, then it is a direct push


def test_a_run_done_again_after_its_tag_takes_the_tag_up(world: World) -> None:
    sha = world.pr("a")
    world.bump("2027.01.1")
    assert planned(world, sha) == ["2027.01.1", "true"]


def test_a_tag_by_hand_on_the_next_commit_is_not_a_bump(world: World) -> None:
    sha = world.pr("a")
    world.pr("b")
    world.git.run("tag", "v3.0.0")
    assert load("release_plan").resume(world, sha) is None


def command(world: World, tmp_path: Path, *argv: str) -> int:
    code = load("release_plan").main(list(argv), run=world, sleep=world.slept.append)
    assert isinstance(code, int)
    return code


def test_the_command_says_it_for_the_workflow(world: World, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sha = world.commit("a")
    assert command(world, tmp_path, "o/r", sha) == 0
    assert capsys.readouterr().out == "version=\nresume=false\n"


def test_not_knowing_is_an_error_and_not_a_no(world: World, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sha = world.pr("a")
    world.fail = "HTTP 502"
    assert command(world, tmp_path, "o/r", sha) == 1
    said = capsys.readouterr()
    assert said.out == "" and "HTTP 502" in said.err
    assert command(world, tmp_path, "o/r", "main") == 2
