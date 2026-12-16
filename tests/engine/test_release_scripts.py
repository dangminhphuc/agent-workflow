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
            return done(json.dumps([{"conclusion": self.runs}] if self.runs else []))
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


def listing(releases: List[Dict[str, Any]], ci: List[Dict[str, Any]], issues: List[Dict[str, Any]]) -> Callable[..., Any]:
    def run(argv: List[str]) -> "subprocess.CompletedProcess[str]":
        if argv[:3] == ["gh", "issue", "list"]:
            return done(json.dumps(issues))
        assert argv[:3] == ["gh", "run", "list"], argv
        if "--status" in argv:
            return done(json.dumps(releases[:1]))
        return done(json.dumps(releases if "release.yml" in argv else ci))

    return run


def a_run(n: int, at: str, conclusion: str = "success", status: str = "completed") -> Dict[str, Any]:
    return {"databaseId": n, "createdAt": at, "conclusion": conclusion, "status": status, "displayTitle": "chore"}


def listed(tmp_path: Path, run: Callable[..., Any]) -> List[signals.Signal]:
    out = tmp_path / ".aw" / "signals.json"
    assert load("release_signals").main([str(out)], run=run) == 0
    return signals.read(out.read_bytes())


def test_signals_are_the_runs_and_issues_since_the_release(tmp_path: Path) -> None:
    mark = "2026-12-16T08:00:00Z"
    found = listed(
        tmp_path,
        listing(
            [a_run(10, mark)],
            [a_run(9, "2026-12-15T00:00:00Z"), a_run(11, "2026-12-16T09:00:00Z", "failure"), a_run(12, "2026-12-16T10:00:00Z", "", "in_progress")],
            [{"number": 7, "title": "a\nb" + "x" * 400, "createdAt": "2026-12-16T11:00:00Z"}, {"number": 1, "title": "cũ", "createdAt": "2026-01-01T00:00:00Z"}],
        ),
    )
    by = {s.id: s for s in found}
    assert sorted(by) == ["issue-7", "run-10", "run-11"]
    assert (by["run-10"].value, by["run-11"].value, by["run-11"].kind) == (1.0, 0.0, "metric")
    assert by["issue-7"].kind == "alert" and len(by["issue-7"].text) <= 300 and by["issue-7"].text.startswith("a b")


def test_a_secret_like_title_does_not_lose_the_report(tmp_path: Path) -> None:
    secret = "ghp_" + "a1B2c3D4e5" * 4
    found = listed(tmp_path, listing([a_run(10, "2026-12-16T08:00:00Z")], [], [{"number": 7, "title": secret, "createdAt": "2026-12-16T11:00:00Z"}]))
    assert secret not in " ".join(s.text for s in found) and {s.id for s in found} == {"run-10", "issue-7"}


def test_no_release_yet_is_no_signal(tmp_path: Path) -> None:
    assert listed(tmp_path, listing([], [], [])) == []


def test_signals_fail_when_gh_does(tmp_path: Path) -> None:
    out = tmp_path / "s.json"
    assert load("release_signals").main([str(out)], run=Gh(fail="gh run list")) == 1
    assert not out.exists()
