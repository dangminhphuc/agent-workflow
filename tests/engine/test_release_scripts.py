"""The `release` and `signals` commands of this repo (spec SP6a §4.7), with `git` and `gh` replaced."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Dict, List, Optional, Sequence

import pytest

from aw import release, signals

TOOLS = Path(__file__).resolve().parents[2] / "tools"
SHA = "a" * 40
TAGGED = "b" * 40
PUSHED = "c" * 40  # the commit the bump `TAGGED` was put on


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name + "_under_test", str(TOOLS / (name + ".py")))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def done(out: str = "", code: int = 0, err: str = "") -> "subprocess.CompletedProcess[str]":
    return subprocess.CompletedProcess([], code, out, err)


NOT_FOUND = done(code=1, err="release not found")


def published(prerelease: bool = False, draft: bool = False) -> "subprocess.CompletedProcess[str]":
    return done(json.dumps({"isPrerelease": prerelease, "isDraft": draft, "publishedAt": "2026-12-16T08:00:00Z"}))


class Gh:
    """`git` and `gh` of a repo with `tags` (oldest first) that hold the commit, and what `gh` says of each."""

    def __init__(self, tags: Sequence[str] = (), views: Optional[Dict[str, "subprocess.CompletedProcess[str]"]] = None, runs: str = "", fail: Optional[str] = None) -> None:
        self.tags, self.views, self.runs, self.fail = list(tags), views or {}, runs, fail
        self.of_commit: Dict[str, str] = {}  # the run of `release.yml` a push to `main` made

    def __call__(self, argv: List[str]) -> "subprocess.CompletedProcess[str]":
        said = " ".join(argv)
        if self.fail is not None and said.startswith(self.fail):
            return done(code=4, err="HTTP 401: Bad credentials")
        if said.startswith("git fetch"):
            return done()
        if said.startswith("git tag"):
            return done("".join(t + "\n" for t in self.tags))
        if said.startswith("git rev-list"):
            return done(TAGGED + "\n")
        if said.startswith("gh release view"):
            return self.views.get(argv[3], NOT_FOUND)
        if said.startswith("gh run list"):
            asked = argv[argv.index("--commit") + 1] if "--commit" in argv else ""
            runs = self.of_commit.get(asked, "") if asked else self.runs
            return done(json.dumps([{"conclusion": runs}] if runs else []))
        if said.startswith("git rev-parse"):
            return done(PUSHED + "\n")
        raise AssertionError(said)


def status(tmp_path: Path, gh: Callable[..., Any]) -> release.Report:
    out = tmp_path / ".aw" / "release.json"
    assert load("release_status").main([str(out), SHA], run=gh) == 0
    return release.read(out.read_bytes())


def test_no_tag_is_pending(tmp_path: Path) -> None:
    assert status(tmp_path, Gh()).status == "pending"


def test_a_published_release_is_a_success(tmp_path: Path) -> None:
    found = status(tmp_path, Gh(["v2", "v3"], {"v2": published(), "v3": published()}))
    assert (found.status, found.version, found.commit, found.at) == ("success", "v2", TAGGED, "2026-12-16T08:00:00Z")


def test_a_prerelease_is_a_rollback(tmp_path: Path) -> None:
    found = status(tmp_path, Gh(["v2"], {"v2": published(prerelease=True)}))
    assert found.status == "rolled-back" and "v2" in str(found.note)


def test_a_draft_is_pending(tmp_path: Path) -> None:
    assert status(tmp_path, Gh(["v2"], {"v2": published(draft=True)})).status == "pending"


@pytest.mark.parametrize("conclusion,wanted", [("failure", "failed"), ("cancelled", "failed"), ("timed_out", "failed"), ("", "pending"), ("success", "pending")])
def test_without_a_release_the_workflow_decides(tmp_path: Path, conclusion: str, wanted: str) -> None:
    assert status(tmp_path, Gh(["v2"], runs=conclusion)).status == wanted


@pytest.mark.parametrize("conclusion,wanted", [("failure", "failed"), ("cancelled", "failed"), ("", "pending"), ("success", "pending")])
def test_with_no_tag_the_run_of_the_push_decides(tmp_path: Path, conclusion: str, wanted: str) -> None:
    """SP27: the tag comes after CI, so a run that broke before it left none."""
    gh = Gh()
    gh.of_commit[SHA] = conclusion
    found = status(tmp_path, gh)
    assert found.status == wanted and (wanted == "pending" or found.commit == SHA)


def test_a_bump_whose_release_was_not_made_is_judged_by_the_run_of_its_push(tmp_path: Path) -> None:
    gh = Gh(["v2027.01.1"])
    gh.of_commit[PUSHED] = "failure"
    found = status(tmp_path, gh)
    assert (found.status, found.version, found.commit) == ("failed", "v2027.01.1", TAGGED)
    assert status(tmp_path, Gh(["v2027.01.1"])).status == "pending"


def test_a_release_cut_again_after_a_failed_tag_counts(tmp_path: Path) -> None:
    found = status(tmp_path, Gh(["v2", "v3"], {"v3": published()}, runs="failure"))
    assert (found.status, found.version) == ("success", "v3")


@pytest.mark.parametrize("failing", ["git fetch", "git tag", "gh release view", "gh run list"])
def test_an_error_of_git_or_gh_is_not_a_result(tmp_path: Path, failing: str) -> None:
    out = tmp_path / "release.json"
    assert load("release_status").main([str(out), SHA], run=Gh(["v2"], fail=failing)) == 1
    assert not out.exists()


def test_a_missing_gh_is_not_a_result(tmp_path: Path) -> None:
    def gone(argv: List[str]) -> "subprocess.CompletedProcess[str]":
        raise FileNotFoundError(argv[0])

    assert load("release_status").main([str(tmp_path / "r.json"), SHA], run=gone) == 1


def test_wrong_arguments(tmp_path: Path) -> None:
    assert load("release_status").main([str(tmp_path / "r.json"), "HEAD"], run=Gh()) == 2
    assert load("release_signals").main([], run=Gh()) == 2


def listing(releases: List[Dict[str, Any]], ci: List[Dict[str, Any]], issues: List[Dict[str, Any]], out_at: Optional[str] = None) -> Callable[..., Any]:
    """`releases`: the runs of `release.yml`; the Release was published at `out_at`, else as the first of them was made."""
    cut = out_at or (releases[0]["createdAt"] if releases else None)
    published = [{"publishedAt": cut, "isDraft": False}] if cut else []

    def run(argv: List[str]) -> "subprocess.CompletedProcess[str]":
        if argv[:3] == ["gh", "issue", "list"]:
            return done(json.dumps(issues))
        if argv[:3] == ["gh", "release", "list"]:
            return done(json.dumps([{"publishedAt": None, "isDraft": True}, {"publishedAt": "2026-01-01T00:00:00Z", "isDraft": False}, *published]))
        assert argv[:3] == ["gh", "run", "list"], argv
        return done(json.dumps(releases if "release.yml" in argv else ci))

    return run


def a_run(n: int, at: str, conclusion: str = "success", status: str = "completed", updated: str = "") -> Dict[str, Any]:
    """A run as `gh run list` tells it: made at `at`, last updated at `updated` (so, once completed, when it ended)."""
    return {"databaseId": n, "createdAt": at, "updatedAt": updated or at, "conclusion": conclusion, "status": status, "displayTitle": "chore"}


def listed(tmp_path: Path, run: Callable[..., Any]) -> List[signals.Signal]:
    out = tmp_path / ".aw" / "signals.json"
    assert load("release_signals").main([str(out)], run=run) == 0
    return signals.read(out.read_bytes())


def test_signals_are_the_runs_that_ended_since_the_release_and_the_issues_made_since(tmp_path: Path) -> None:
    cut, done = "2026-12-16T08:00:00Z", "2026-12-16T08:14:00Z"  # the release run: when it was made, when it ended
    found = listed(
        tmp_path,
        listing(
            [a_run(10, cut, updated=done)],
            [
                a_run(8, "2026-12-16T07:50:00Z", updated="2026-12-16T08:10:00Z"),  # over before the release was out
                a_run(9, "2026-12-15T00:00:00Z", updated="2026-12-16T08:20:00Z"),  # made the day before, over after it
                a_run(11, "2026-12-16T09:00:00Z", "failure"),
                a_run(12, "2026-12-16T10:00:00Z", "", "in_progress"),
            ],
            [{"number": 7, "title": "a\nb" + "x" * 400, "createdAt": "2026-12-16T11:00:00Z"}, {"number": 1, "title": "cũ", "createdAt": "2026-01-01T00:00:00Z"}],
            out_at="2026-12-16T08:13:00Z",
        ),
    )
    by = {s.id: s for s in found}
    assert sorted(by) == ["issue-7", "run-10", "run-11", "run-9"]
    assert (by["run-9"].value, by["run-9"].at, by["run-11"].value, by["run-11"].kind) == (1.0, "2026-12-16T08:20:00Z", 0.0, "metric")
    assert by["issue-7"].kind == "alert" and len(by["issue-7"].text) <= 300 and by["issue-7"].text.startswith("a b")


def test_the_release_run_itself_is_the_first_signal(tmp_path: Path) -> None:
    """A release after which nothing else runs must still leave `operate` one signal: with none at all the stage
    never ends (`test_the_window_over_with_no_signal_at_all_is_not_done`)."""
    release = a_run(10, "2026-12-16T08:00:00Z", updated="2026-12-16T08:14:00Z")
    assert [(s.id, s.value, s.at) for s in listed(tmp_path, listing([release], [], []))] == [("run-10", 1.0, "2026-12-16T08:14:00Z")]


def test_a_run_made_before_the_release_run_and_ended_after_it_is_a_signal(tmp_path: Path) -> None:
    """D-191: the CI run of the push a tag was put on is made seconds before the release run of the tag."""
    release = a_run(86, "2026-12-21T16:35:20Z", updated="2026-12-21T16:49:19Z")
    ci = a_run(63, "2026-12-21T16:35:18Z", "failure", updated="2026-12-21T16:59:11Z")
    found = listed(tmp_path, listing([release], [ci], [], out_at="2026-12-21T16:49:10Z"))
    assert [(s.id, s.value, s.at) for s in found] == [("run-63", 0.0, "2026-12-21T16:59:11Z"), ("run-86", 1.0, "2026-12-21T16:49:19Z")]


def test_a_run_still_running_is_left_out_until_it_ends(tmp_path: Path) -> None:
    release = a_run(10, "2026-12-16T08:00:00Z", updated="2026-12-16T08:14:00Z")
    running = a_run(11, "2026-12-16T09:00:00Z", "failure", "in_progress", updated="2026-12-16T09:05:00Z")
    assert [s.id for s in listed(tmp_path, listing([release], [running], []))] == ["run-10"]
    assert [s.id for s in listed(tmp_path, listing([release], [{**running, "status": "completed"}], []))] == ["run-11", "run-10"]


def test_a_release_run_that_failed_after_the_good_one_is_a_signal(tmp_path: Path) -> None:
    release = a_run(10, "2026-12-16T08:00:00Z", updated="2026-12-16T08:14:00Z")
    again = a_run(13, "2026-12-16T09:00:00Z", "failure", updated="2026-12-16T09:10:00Z")
    found = listed(tmp_path, listing([release, again], [], []))
    assert [(s.id, s.value, s.name) for s in found] == [("run-10", 1.0, "workflow release.yml"), ("run-13", 0.0, "workflow release.yml")]


def test_a_good_run_that_released_nothing_does_not_move_the_mark(tmp_path: Path) -> None:
    """SP27: `release.yml` runs for every push to `main`, and a direct push is not released."""
    release = a_run(10, "2026-12-16T08:00:00Z", updated="2026-12-16T08:14:00Z")
    broken = a_run(11, "2026-12-16T09:00:00Z", "failure", updated="2026-12-16T09:10:00Z")
    nothing = a_run(12, "2026-12-16T10:00:00Z", updated="2026-12-16T10:30:00Z")
    found = listed(tmp_path, listing([nothing, broken, release], [], [], out_at="2026-12-16T08:13:50Z"))
    assert sorted(s.id for s in found) == ["run-10", "run-11", "run-12"]


def test_a_secret_like_title_does_not_lose_the_report(tmp_path: Path) -> None:
    secret = "ghp_" + "a1B2c3D4e5" * 4
    found = listed(tmp_path, listing([a_run(10, "2026-12-16T08:00:00Z")], [], [{"number": 7, "title": secret, "createdAt": "2026-12-16T11:00:00Z"}]))
    assert secret not in " ".join(s.text for s in found) and {s.id for s in found} == {"run-10", "issue-7"}


def test_no_release_yet_is_no_signal(tmp_path: Path) -> None:
    def run(argv: List[str]) -> "subprocess.CompletedProcess[str]":
        return done("[]")

    assert listed(tmp_path, run) == []


def test_signals_fail_when_gh_does(tmp_path: Path) -> None:
    out = tmp_path / "s.json"
    assert load("release_signals").main([str(out)], run=Gh(fail="gh release list")) == 1
    assert not out.exists()
