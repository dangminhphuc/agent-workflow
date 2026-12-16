"""`deploy` in the run loop (SP4c2 Task 9)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from aw import commands, merged, records
from aw.git import Git

from .deploy_data import Deploy, declare_release
from .checks_data import NAME
from .verify_flow import VerifyFlow, adopt_verify


@pytest.fixture
def at_deploy(
    deploy_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Deploy:
    return Deploy.adopt(adopt_verify(deploy_template, tmp_path, monkeypatch, capsys), Git(tmp_path / "origin.git"))


def test_delivery_frame_written(at_deploy: Deploy) -> None:
    step = at_deploy.step()
    assert (step.stage, step.kind) == ("deploy", "work") and any("delivery" in i for i in step.items), step
    assert "- Release: none" in at_deploy.flow.read_draft("delivery.md")


def test_waits_for_release_and_confirm(at_deploy: Deploy) -> None:
    at_deploy.step()
    at_deploy.write_delivery()
    step = at_deploy.step()
    assert step.kind == "human" and any("aw set head Release" in i for i in step.items), step
    at_deploy.release()
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["aw confirm rollback"], step
    at_deploy.confirm()
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["merge"], step


def _wants_release(d: Deploy, environment: str = "chính thức") -> None:
    d.step()
    d.write_delivery(environment=environment)
    d.release("yes")


def test_release_yes_needs_environment(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    declare_release(monkeypatch, tmp_path)
    _wants_release(at_deploy, "none")
    step = at_deploy.step()
    assert step.kind == "work" and "Environment" in step.text, step


def test_release_yes_needs_both_commands(at_deploy: Deploy) -> None:
    _wants_release(at_deploy)
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["declaration"], step
    assert "`release`" in step.text and "`signals`" in step.text, step


def test_release_yes_confirm_then_merge(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    declare_release(monkeypatch, tmp_path)
    _wants_release(at_deploy)
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["aw confirm rollback"], step
    at_deploy.confirm()
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["merge"], step


def test_environment_changed_after_confirm_asks_again(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    declare_release(monkeypatch, tmp_path)
    _wants_release(at_deploy)
    at_deploy.confirm()
    at_deploy.write_delivery(environment="thử nghiệm")
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["aw confirm rollback"], step


def test_rollback_changed_after_confirm_asks_again(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.write_delivery("Không phát hành; nếu cần thì revert commit merge.\n")
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["aw confirm rollback"], step


def test_version_changed_after_review_goes_back_to_verify(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    (at_deploy.flow.git.root / "src" / "app" / "đổi.py").write_text("x = 2\n", encoding="utf-8")
    at_deploy.flow.git.commit(["src/app/đổi.py"], "đổi sau khi rà")
    assert at_deploy.step().stage in ("verify", "implement")


def test_target_moved_asks_sync(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.advance_target()
    step = at_deploy.step()
    assert (step.stage, step.kind) == ("deploy", "work") and step.items == ["aw sync"], step


def test_undecided_comment_blocks_and_so_does_one_after_confirm(at_deploy: Deploy, tmp_path: Path) -> None:
    from aw import comments
    from .conftest import FakeConsole

    at_deploy.to_gate()
    note = tmp_path / "gop-y.txt"
    note.write_text("nên đặt tên khác\n", encoding="utf-8")
    comments.add(FakeConsole([]), at_deploy.flow.work, note)  # arrives after the person confirmed
    step = at_deploy.step()
    assert step.kind == "work" and step.items == ["CMT-1"], step  # the agent classifies it first
    text = (at_deploy.flow.work.read("comments.md") or "").replace("- Proposed: unknown", "- Proposed: code", 1)
    at_deploy.flow.draft("comments.md", text)
    at_deploy.flow.ok("save", "comments.md")
    step = at_deploy.step()
    assert step.kind == "human" and any("aw set CMT-1 Decision" in i for i in step.items), step
    at_deploy.flow.ok("set", "CMT-1", "Decision", "skip: không đáng", answers=["yes"])
    assert at_deploy.step().items == ["merge"]


def test_waits_for_merge_with_last_fetch(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    step = at_deploy.step()
    assert step.kind == "human" and "lần fetch cuối" in step.text and "git hay GitHub" in step.text, step


def test_merge_not_pushed_is_not_seen(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.repo.run("merge", "-q", "--ff-only", "aw/" + NAME)  # local only
    step = at_deploy.step()
    assert step.kind == "human" and step.items == ["merge"], step


def test_fast_forward_merge_finishes_work(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    code, out = at_deploy.next()
    assert code == 0 and '"stage": "operate"' in out and '"step": "done"' in out, out
    text = records.read(at_deploy.repo, NAME, "delivery-result.md") or ""
    assert "- Detected: fast-forward" in text and "- Released version: none" in text
    assert "- Merged by: Người Thử <thu@example.invalid>" in text  # the person who confirmed
    assert records.pushed(at_deploy.repo, NAME, "delivery-result.md")
    code, out = at_deploy.next()
    assert code == 0 and '"step": "done"' in out


def test_merged_by_is_confirmer_not_commit_author(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    at_deploy.next()
    text = records.read(at_deploy.repo, NAME, "delivery-result.md") or ""
    assert "- Merged by: Người Thử <thu@example.invalid>" in text and "- Commit author:" in text


def test_push_failure_retried_next_time(at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    real = Git.push

    def refusing(self: Git, local: str, remote: str, timeout: int = 120) -> Any:
        return "git push lỗi (mã 1): từ chối" if remote.endswith("aw-records") else real(self, local, remote, timeout)

    monkeypatch.setattr(Git, "push", refusing)
    step = at_deploy.step()
    assert step.kind == "human" and "aw-records" in step.text, step
    monkeypatch.setattr(Git, "push", real)
    code, out = at_deploy.next()
    assert code == 0 and records.pushed(at_deploy.repo, NAME, "delivery-result.md"), out


def test_mismatch_not_done_suggests_new_work(at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    real = merged.find

    def lying(*a: Any, **k: Any) -> Any:
        found = real(*a, **k)
        return found and merged.Merge(found.commit, found.detected, "sha256:khác", found.author, "phiên bản đã merge sha256:khác khác phiên bản đã rà")

    monkeypatch.setattr(merged, "find", lying)
    code, out = at_deploy.next()
    step = at_deploy.step()
    assert step.kind == "human" and "aw start" in step.text and "Mismatch" in (records.read(at_deploy.repo, NAME, "delivery-result.md") or ""), (step, out)


def test_agent_never_told_to_merge(at_deploy: Deploy) -> None:
    seen = [at_deploy.step()]
    at_deploy.write_delivery()
    seen.append(at_deploy.step())
    at_deploy.release()
    at_deploy.confirm()
    seen.append(at_deploy.step())
    for step in seen:
        if step.kind in ("work", "fix"):
            assert "git merge" not in step.text and "git push" not in step.text, step
    assert json.loads(at_deploy.next()[1].strip().splitlines()[-1])["step"] == "human"


def _finished(d: Deploy) -> None:
    code, out = d.next()
    assert code == 0 and '"step": "done"' in out, out
    assert records.pushed(d.repo, NAME, "delivery-result.md")


def test_squash_merge_finishes_work(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.repo.run("merge", "--squash", "aw/" + NAME)
    at_deploy.repo.run("-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "squash")
    assert at_deploy.repo.push("refs/heads/main", "refs/heads/main") is None
    _finished(at_deploy)


def test_merge_commit_finishes_work(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.repo.run("-c", "user.name=T", "-c", "user.email=t@example.invalid", "merge", "--no-ff", "-q", "-m", "merge", "aw/" + NAME)
    assert at_deploy.repo.push("refs/heads/main", "refs/heads/main") is None
    _finished(at_deploy)


def test_target_moved_after_the_merge_still_finishes(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    at_deploy.advance_target()
    _finished(at_deploy)


def test_show_offers_both_release_words(at_deploy: Deploy) -> None:
    _wants_release(at_deploy)
    code, out = at_deploy.flow.run("show")
    assert code == 0 and "aw set head Release yes" in out and "- Environment: chính thức" in out, out
