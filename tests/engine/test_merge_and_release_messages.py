"""What the engine tells the person about a merge and a release (D-191, findings 2 and 3): the warning that passes
the closed declaration gate names the merge the result of the merge names, and the commit of `aw confirm rollback`
says whether there is a release."""

from __future__ import annotations

from pathlib import Path

import pytest

from aw import loop, merged, records
from aw.git import Git

from .checks_data import NAME
from .deploy_data import Deploy, declare_release
from .test_git import commit_files
from .test_loop_deploy import _engine_moved_on, _wants_release
from .test_merged import DOCS, tip, work
from .verify_flow import adopt_verify

RELEASED = "aw: người xác nhận phát hành và đường lui"
NOT_RELEASED = "aw: người xác nhận không phát hành và đường lui"


@pytest.fixture
def at_deploy(
    deploy_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Deploy:
    return Deploy.adopt(adopt_verify(deploy_template, tmp_path, monkeypatch, capsys), Git(tmp_path / "origin.git"))


def _records_of_the_engine(d: Deploy) -> None:
    """What the engine does after the merge (`aw save`, a change of the state): a commit on the branch of the work
    that touches `docs/aw/` only, so the version of the change stays the one reviewed."""
    loop._change(d.ctx(), lambda s: s.other.update({"sau-merge": "1"}), "aw: ghi sau merge")


def _subject(git: Git) -> str:
    return git.run("log", "-1", "--format=%s").strip()


def test_the_merge_named_is_the_one_the_branch_had_when_it_was_merged(repo: Git) -> None:
    """Finding 2 of D-191. After a fast-forward the branch goes on with the records of the engine: the merge is
    still the commit the target took from it, the one `delivery-result.md` names, and stays so when the target
    moves on."""
    base, reviewed, version = work(repo)
    repo.run("checkout", "-q", "work")
    taken = commit_files(repo, DOCS, "ghi chép")
    repo.run("checkout", "-q", "main")
    repo.run("merge", "-q", "--ff-only", "work")
    assert tip(repo) == taken
    repo.run("checkout", "-q", "work")
    gone_on = commit_files(repo, {"docs/aw/%s/records.json" % NAME: b"{}\n"}, "aw: ghi sau merge")
    repo.run("checkout", "-q", "main")
    assert reviewed != taken != gone_on
    found = merged.find(repo, tip(repo), base, reviewed, version, gone_on)
    assert found is not None and (found.detected, found.commit, found.mismatch) == ("fast-forward", taken, None)
    commit_files(repo, {"nhánh-đích.txt": b"x\n"}, "nhánh đích đi tiếp")
    found = merged.find(repo, tip(repo), base, reviewed, version, gone_on)
    assert found is not None and (found.commit, found.mismatch) == (taken, None)


def test_the_warning_past_the_gate_keeps_naming_the_merge_of_the_result(
    at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Finding 2 of D-191, as the person meets it: once the engine has written its records on the branch, every
    later `aw next` still names the merge `delivery-result.md` names."""
    at_deploy.to_gate()
    at_deploy.merge_ff()
    taken = at_deploy.flow.git.head("HEAD")
    assert taken is not None
    _engine_moved_on(monkeypatch)
    step = at_deploy.step()
    assert (step.stage, step.kind) == ("operate", "done"), step
    assert "- Merge commit: %s" % taken in (records.read(at_deploy.repo, NAME, "delivery-result.md") or "")
    _records_of_the_engine(at_deploy)
    assert at_deploy.flow.git.head("HEAD") != taken
    step = at_deploy.step()
    assert step.kind == "done", step
    said = " ".join(step.warnings)
    assert taken[:12] in said, said


def test_the_merge_named_is_the_head_while_the_branch_stands(repo: Git) -> None:
    """The behaviour from before: green at the starting commit too."""
    base, reviewed, version = work(repo)
    repo.run("checkout", "-q", "work")
    taken = commit_files(repo, DOCS, "ghi chép")
    repo.run("checkout", "-q", "main")
    repo.run("merge", "-q", "--ff-only", "work")
    found = merged.find(repo, tip(repo), base, reviewed, version, taken)
    assert found is not None and (found.detected, found.commit, found.mismatch) == ("fast-forward", taken, None)


def test_the_merge_named_is_the_reviewed_commit_without_a_branch(repo: Git) -> None:
    """The behaviour from before: green at the starting commit too."""
    base, reviewed, version = work(repo)
    repo.run("merge", "-q", "--ff-only", "work")
    found = merged.find(repo, tip(repo), base, reviewed, version, None)
    assert found is not None and (found.detected, found.commit, found.mismatch) == ("fast-forward", reviewed, None)


def test_the_commit_of_confirm_rollback_says_there_is_a_release(
    at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Finding 3 of D-191."""
    declare_release(monkeypatch, tmp_path)
    _wants_release(at_deploy)
    at_deploy.confirm()
    assert _subject(at_deploy.flow.git) == RELEASED
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["merge"], step


def test_the_commit_of_confirm_rollback_says_no_release(at_deploy: Deploy) -> None:
    """The behaviour from before: green at the starting commit too."""
    at_deploy.step()
    at_deploy.write_delivery()
    at_deploy.release()
    at_deploy.confirm()
    assert _subject(at_deploy.flow.git) == NOT_RELEASED


def test_the_guide_no_longer_prints_the_reviewed_commit() -> None:
    """Finding 14 of the first review (FIND-28 of the second): the page written after D-191 still showed the warning
    with the reviewed commit, the very string this work fixes. The example names the merge of that real run."""
    page = (Path(__file__).resolve().parents[2] / "docs" / "guide" / "sau-khi-merge.md").read_text(encoding="utf-8")
    example = next(b.split("```", 1)[0] for b in page.split("```text")[1:] if "cổng lời khai đóng vì" in b)
    assert "3145d2598097" not in example and "merge 54847354bd77" in example, example
    assert "mã commit merge" in page
