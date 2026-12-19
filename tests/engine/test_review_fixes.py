"""What the whole-branch review of SP4b2 found (ledger `Final:` lines): each case failed before its fix."""

from __future__ import annotations

import os
import shlex
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from aw import basetree, evidence, junit, runner, scan, tasks
from aw.checks import implement
from aw.declaration import Command
from aw.git import Git
from aw.text import digest

from .checks_data import DESIGN
from .flow_data import Flow
from .implement_data import PLAN, at_implement, commit_tests, implement_context, two_commits  # noqa: F401

PY = sys.executable
OFF: Tuple[bool, List[str]] = (False, [])
SECRET = "ghp_" + "a1B2" * 9


# 1. a test name that looks like a secret must not stop the run ---------------------------------------


def test_junit_hides_a_test_name_that_looks_like_a_secret(tmp_path: Path) -> None:
    path = tmp_path / "r.xml"
    path.write_text('<testsuite><testcase classname="t" name="test_scan[token=%s]"/></testsuite>' % SECRET, encoding="utf-8")
    found = junit.read(path)
    assert len(found) == 1 and SECRET not in "".join(found)
    assert junit.read(path) == found  # stable: base and change name it the same


# 2. a report left in the tree must not make the tree dirty -----------------------------------------


def test_execute_removes_an_untracked_report_after_reading_it(tmp_path: Path) -> None:
    (tmp_path / "s.py").write_text("import pathlib;pathlib.Path('r.xml').write_text('<testsuite><testcase classname=\"t\" name=\"a\"/></testsuite>')", encoding="utf-8")
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), [PY, "s.py"], OFF)
    assert ran.ok and not (tmp_path / "r.xml").exists()


# 3. a broken base run is not kept -----------------------------------------------------------------


def test_a_broken_base_run_is_tried_again(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::b": "passed"})
    ctx = implement_context(repo, base)
    real = evidence.run_tests
    calls: List[int] = []

    def flaky(c: Any, root: Path, decl: Any = None) -> Dict[str, Any]:
        calls.append(1)
        if len(calls) == 1:
            return {"commands": [], "tests": {}, "broken": True, "problem": "chạy quá 1 giây"}
        return real(c, root, decl=decl)

    monkeypatch.setattr(evidence, "run_tests", flaky)
    assert "hỏng" in str(evidence.ensure_base(ctx))
    assert evidence.ensure_base(implement_context(repo, base)) is None


def test_no_tests_yet_is_not_a_broken_run(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    base, _ = two_commits(repo, {}, {"t::b": "passed"})
    ctx = implement_context(repo, base)
    empty = runner.Ran([PY], "test", 5, {}, None, "no tests ran", "2026-12-02T00:00:00Z")  # pytest exit 5, empty report
    monkeypatch.setattr(runner, "execute", lambda *a, **k: empty)
    assert evidence.run_tests(ctx, repo.root)["broken"] is False


# 4. a sweep must not remove the tree of a run that is alive ---------------------------------------


def test_sweep_leaves_a_live_tree_alone(repo: Git) -> None:
    base = repo.head("HEAD")
    assert base is not None
    with basetree.checkout(repo, base) as mine:
        with basetree.checkout(repo, base) as other:
            assert mine.exists() and other.exists()
        assert mine.exists()


# 5. the counter counts attempts of the proof, not calls of `next` --------------------------------


def test_next_does_not_count_a_proof_that_did_not_run_again(at_implement: Flow) -> None:
    flow = at_implement
    flow.next()
    flow.ok("task", "start")
    (flow.git.root / "status.txt").write_text("t::a failure\n", encoding="utf-8")
    assert flow.run("task", "done")[0] == 1
    kinds = []
    for n in range(4):
        path = flow.git.root / "src" / "app" / ("x%d.py" % n)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = %d\n" % n, encoding="utf-8")
        kinds.append(flow.next()["step"])
    assert kinds == ["fix"] * 4


# 6. a decision the task rests on changed ----------------------------------------------------------


def test_a_task_digest_follows_the_blocks_it_serves_and_is_based_on(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::b": "passed"})
    before = tasks.plan_digests(implement_context(repo, base, task_plan=PLAN))
    other = DESIGN.replace("- Chosen: A", "- Chosen: B")
    assert other != DESIGN
    after = tasks.plan_digests(implement_context(repo, base, task_plan=PLAN, design=other))
    assert before["TSK-1"] != after["TSK-1"]


# 7. a rule that hangs with children is stopped ------------------------------------------------


def test_a_rule_timeout_stops_its_children_too(tmp_path: Path) -> None:
    (tmp_path / "rule.py").write_text("import subprocess, sys\nsubprocess.run([sys.executable, '-c', 'import time; time.sleep(30)'])\n", encoding="utf-8")
    started = time.time()
    hits, why = scan.rule_hits(tmp_path, "r", "%s rule.py" % shlex.quote(PY), 1)
    assert hits == [] and why is not None and "quá" in why
    assert time.time() - started < 10


# 8. what the person approves is shown in full ----------------------------------------------------


def test_approve_touched_shows_all_of_a_long_text(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    flow = at_implement
    flow.next()
    text = "a\n" * 3000 + "PAYLOAD-AFTER-4000"
    monkeypatch.setattr(implement, "touched", lambda ctx: [("fence:ci.yml", digest(text), text)])
    monkeypatch.setattr(implement, "unmarked", lambda ctx: ["fence:ci.yml"])
    code, out = flow.run("approve", "touched", answers=["yes"])
    assert code == 0 and "PAYLOAD-AFTER-4000" in out


# 9. an entry nobody changed must not block --------------------------------------------------------


def test_an_unreadable_dependency_that_was_already_there_does_not_block(repo: Git) -> None:
    files = {"requirements.txt": "git+https://example.com/x.git\n"}
    base = commit_tests(repo, {"t::a": "passed"}, files, "điểm xuất phát")
    commit_tests(repo, {"t::a": "passed", "t::b": "passed"}, {"notes.txt": "đổi\n"}, "thay đổi")
    ctx = implement_context(repo, base)
    assert implement.new_deps(ctx)[1] == []


# 10. tests of a class are the tests of their file -------------------------------------------------


@pytest.mark.parametrize("declared", ["tests/test_a.py", "tests/test_a.py::test_y"])
def test_a_file_covers_the_tests_of_its_classes(declared: str) -> None:
    assert implement.covers(declared, "tests.test_a.TestX::test_y")
