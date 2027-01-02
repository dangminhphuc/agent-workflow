"""`aw gate` (spec SP14): the check a pull request runs, on a work at the gate of `deploy` and on what may be wrong with it."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from aw import gate
from aw.git import Git

from .checks_data import NAME
from .deploy_data import Deploy
from .test_git import commit_files
from .test_loop_deploy import at_deploy  # noqa: F401

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "tools" / "ci" / "aw-gate.yml"
BRANCH = "aw/" + NAME


def asked(d: Deploy, *argv: str) -> Tuple[int, Dict[str, Any]]:
    code, said = d.flow.run("gate", *argv, "--json")
    found: Dict[str, Any] = json.loads(said.strip().splitlines()[-1])
    assert (code == 0) == found["open"]
    return code, found


def test_the_gate_opens_when_only_the_merge_is_left(at_deploy: Deploy) -> None:  # noqa: F811
    code, found = asked(at_deploy)
    assert code == 1 and "việc đang ở `deploy`" in found["problems"][0]
    assert at_deploy.to_gate().items == ["merge"]
    head = at_deploy.flow.git.head("HEAD")
    code, found = asked(at_deploy)
    assert code == 0 and (found["work"], found["commit"], found["stage"], found["round"]) == (NAME, head, "deploy", 1)
    assert found["people"]["Người Thử"] >= 5
    said = at_deploy.flow.ok("gate", "--commit", str(head))
    assert said.startswith("cổng mở: ") and "lượt rà 1 đã duyệt đúng bản này" in said
    assert at_deploy.flow.git.head("HEAD") == head and not at_deploy.flow.git.dirty()  # it writes nothing


def test_a_clone_of_the_pull_request_gives_the_same_answer(at_deploy: Deploy, tmp_path: Path) -> None:  # noqa: F811
    """What a CI has: a fresh clone with the branch checked out, and none of the files git ignores."""
    at_deploy.to_gate()
    repo = at_deploy.repo
    assert repo.push("refs/heads/" + BRANCH, "refs/heads/" + BRANCH) is None
    clone = tmp_path / "ci"
    repo.run("clone", "-q", "--branch", BRANCH, str(at_deploy.origin.root), str(clone))
    at_deploy.flow.monkeypatch.chdir(clone)
    assert asked(at_deploy, "--commit", str(repo.head("refs/heads/" + BRANCH)))[0] == 0


def closed(d: Deploy, *argv: str) -> str:
    code, found = asked(d, *argv)
    assert code == 1
    return "\n".join(found["problems"])


def test_code_that_changed_after_the_review_closes_it(at_deploy: Deploy) -> None:  # noqa: F811
    at_deploy.to_gate()
    commit_files(at_deploy.flow.git, {"src/them.py": b"x = 1\n"}, "sửa lén sau khi rà")
    assert "việc đang ở `implement`" in closed(at_deploy)  # the last run of the tests is of another version


def test_the_target_that_moved_closes_it(at_deploy: Deploy) -> None:  # noqa: F811
    at_deploy.to_gate()
    at_deploy.advance_target()
    assert "aw sync" in closed(at_deploy)


def test_a_mark_taken_out_of_the_history_closes_it(at_deploy: Deploy) -> None:  # noqa: F811
    at_deploy.to_gate()
    path = at_deploy.flow.work.path / "approvals.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["records"][0]
    path.write_text(json.dumps(data), encoding="utf-8")
    at_deploy.flow.git.commit([at_deploy.flow.work.rel + "/approvals.json"], "bỏ một dấu")
    assert "mất 1 dấu duyệt đã commit" in closed(at_deploy)


def test_a_file_changed_past_the_save_closes_it(at_deploy: Deploy) -> None:  # noqa: F811
    at_deploy.to_gate()
    path = at_deploy.flow.work.path / "requirements.md"
    path.write_text(path.read_text(encoding="utf-8") + "\nthêm\n", encoding="utf-8")
    assert "chưa commit" in closed(at_deploy)
    at_deploy.flow.git.commit([at_deploy.flow.work.rel + "/requirements.md"], "sửa tay")
    assert "`requirements.md`" in closed(at_deploy)


def test_another_commit_than_the_one_of_the_pull_request_closes_it(at_deploy: Deploy) -> None:  # noqa: F811
    """A pull request from a fork may carry the name of a branch that is fine here."""
    at_deploy.to_gate()
    assert "fork" in closed(at_deploy, "--commit", "1" * 40)


def test_outside_a_work_it_is_refused(at_deploy: Deploy) -> None:  # noqa: F811
    at_deploy.flow.monkeypatch.chdir(at_deploy.repo.root)
    assert at_deploy.flow.run("gate")[0] == 1


def test_a_long_list_is_cut() -> None:
    assert gate._some([str(n) for n in range(12)]).endswith("`9` (và 2 mục khác)")


# --- the sample workflow ----------------------------------------------------------------------------


def _runs(text: str) -> List[str]:
    return re.findall(r"^\s+run: (.+)$", text, re.MULTILINE)


def test_the_sample_takes_the_engine_from_the_target_and_runs_nothing_of_the_pull_request() -> None:
    text = SAMPLE.read_text(encoding="utf-8")
    assert _runs(text) == [
        'python3 ../base/aw/aw.py gate --commit "$HEAD_SHA"',
        'echo "::notice::Nhánh này không phải của một việc aw nên không kiểm gì."',
    ]
    assert "permissions:\n  contents: read\n" in text and text.count("persist-credentials: false") == 2
    assert "ref: ${{ github.event.pull_request.base.ref }}\n          path: base" in text
    assert "fetch-depth: 0" in text  # the history of the marks, and the target to compare with
    assert not any("${{" in run for run in _runs(text))  # a branch name is somebody's words: never in a shell line
    assert "pull_request_target" not in text and "secrets." not in text


def test_the_gate_of_this_repo_is_the_sample_with_the_wrapper_of_the_target() -> None:
    """This repo has no `aw/aw.py`: it is taken from `src/` of the target branch, and nothing else differs. It runs the
    engine the target pins: the version of `src/` there moves with every release, and the pin does not (SP27 §7)."""
    sample = SAMPLE.read_text(encoding="utf-8")
    here = (REPO / ".github" / "workflows" / "aw-gate.yml").read_text(encoding="utf-8")
    step = (
        "      - name: wrapper của nhánh đích\n"
        "        if: startsWith(github.head_ref, 'aw/') && github.head_ref != 'aw/setup'\n"
        "        run: cp base/src/aw/assets/aw_wrapper.py base/aw/aw.py\n"
    )
    assert here.count(step) == 1
    as_sample = here.replace(step, "")
    assert as_sample[as_sample.index("name: aw-gate"):] == sample[sample.index("name: aw-gate"):]
