"""`deploy` in the run loop (SP4c2 Task 9)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

import aw
from aw import commands, declaration, enginepin, loop, merged, records, release, sync
from aw.checks import deploy as deploy_checks
from aw.git import Git

from .deploy_data import Deploy, declare_release
from .checks_data import NAME
from .test_merged import tip as merged_tip, work as merged_work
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


def test_done_says_what_is_left_to_the_person(at_deploy: Deploy) -> None:
    """Merged elsewhere (a pull request): the checkout the person works in does not have it yet."""
    at_deploy.to_gate()
    main, tree = at_deploy.repo.root, at_deploy.flow.git.root
    assert at_deploy.repo.push("refs/heads/aw/" + NAME, "refs/heads/main") is None
    out = at_deploy.flow.ok("next")
    assert "step: done" in out and "mọi stage đã xong" in out and "báo người là đã xong" in out, out
    assert "checkout chính (`%s`)" % main in out and "chạy `git pull`" in out, out
    assert "`git worktree remove %s`" % tree in out and "`aw/%s`" % NAME in out, out
    shown = at_deploy.flow.ok("show")
    assert "`git worktree remove %s`" % tree in shown and "chạy `git pull`" in shown, shown
    at_deploy.repo.run("switch", "-q", "-c", "khac")
    assert "`git switch main` rồi `git pull`" in at_deploy.flow.ok("next")
    at_deploy.repo.run("switch", "-q", "main")
    at_deploy.repo.run("pull", "-q", "origin", "main")
    out = at_deploy.flow.ok("next")
    assert "git pull" not in out and "git worktree remove" in out, out
    at_deploy.repo.run("worktree", "remove", str(tree))  # the command does what it says, and the records stay
    assert at_deploy.repo.head("refs/heads/aw/" + NAME) is not None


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


def _engine_moved_on(monkeypatch: pytest.MonkeyPatch) -> str:
    """The target bumped the engine after the merge (D-185): the engine running is no longer the declared one.
    Returns the version the starting commit still declares: the real one, the one the fixture wrote."""
    declared = aw.__version__
    other = "9.0.0"
    monkeypatch.setattr(aw, "__version__", other)
    monkeypatch.setattr(declaration, "__version__", other)
    return declared


def test_merged_work_finishes_though_the_target_moved_the_engine_on(
    at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch
) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    declared = _engine_moved_on(monkeypatch)
    step = at_deploy.step()
    assert (step.stage, step.kind) == ("operate", "done"), step
    text = records.read(at_deploy.repo, NAME, "delivery-result.md") or ""
    assert "- Detected: fast-forward" in text and "- Released version: none" in text
    assert records.pushed(at_deploy.repo, NAME, "delivery-result.md")
    said = " ".join(step.warnings)
    merge = at_deploy.flow.git.head("HEAD") or ""
    # both versions, each on its own side of the sentence: a reason naming the running one twice does not pass
    assert "khai engine %s, khác bản đang chạy %s" % (declared, aw.__version__) in said, said
    assert merge[:12] in said
    assert "`deploy`" in said and "`operate`" in said and "điểm xuất phát" in said
    assert at_deploy.step().kind == "done"


def test_the_gate_stands_until_the_change_is_on_the_target(
    at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The behaviour from before D-185: green at the starting commit too."""
    at_deploy.to_gate()
    _engine_moved_on(monkeypatch)
    step = at_deploy.step()
    assert (step.stage, step.kind, step.items) == ("plan", "human", ["declaration"]), step
    assert step.warnings == []


def test_the_gate_stands_when_the_declaration_at_base_has_a_part_not_approved(
    at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch
) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    _engine_moved_on(monkeypatch)
    monkeypatch.setattr(declaration, "unapproved", lambda job, current: ["Limits"])
    step = at_deploy.step()
    assert (step.stage, step.kind, step.items) == ("plan", "human", ["declaration"]), step


def test_the_gate_stands_again_after_a_sync_of_a_merged_work(
    at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The branch went on after the review: `aw sync` on a merged work is left to D-186, not this way."""
    at_deploy.to_gate()
    at_deploy.merge_ff()
    at_deploy.advance_target()
    sync.start(at_deploy.flow.work)
    _engine_moved_on(monkeypatch)
    step = at_deploy.step()
    assert (step.stage, step.kind, step.items) == ("plan", "human", ["declaration"]), step


def test_the_reason_names_the_hash_when_the_gate_closed_on_the_pin(
    at_deploy: Deploy, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Finding 14 of the first review: the same version in another `.pyz` closes the gate too; the reason is
    then the hash, and does not blame a version that is the same on both sides."""
    at_deploy.to_gate()
    at_deploy.merge_ff()
    # every reading with the engine check runs, as it would with another version, and meets a `.pyz` that is not
    # the pinned one: the real `check_pin` has to refuse with `PinDiffers` for the reason to name the hash
    monkeypatch.setattr(enginepin, "running_sha256", lambda archive=None: "1" * 64)
    step = at_deploy.step()
    assert (step.stage, step.kind) == ("operate", "done"), step
    said = " ".join(step.warnings)
    assert "ghim engine %s với mã băm khác mã băm của bản `.pyz` đang chạy" % aw.__version__ in said, said
    assert "khác bản đang chạy" not in said, said


def test_the_way_past_the_gate_sees_the_merge_as_deploy_does(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    """Finding 15 of the first review. A test on the paths the tip changed since the base alone said "not merged"
    after a squash merge followed by a file the tip put back as it was at the base, while `deploy` still saw the
    merge. A work that is not merged still does not pay the walk of the tip."""
    from aw.checks import _merge_on_target  # here, not at the top of the module: the tests above keep the old behaviour
    # and say so by passing at the starting point too, where this name does not exist (finding 22 of the second review)

    base, reviewed, version = merged_work(repo)
    assert base is not None
    head = repo.head("work")
    assert head is not None
    asked: List[int] = []
    real = merged.find

    def find(*args: Any, **kwargs: Any) -> Any:
        asked.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(merged, "find", find)
    tip = merged_tip(repo)
    assert tip is not None
    assert _merge_on_target(repo, base, tip, reviewed, version, head) is None  # not merged: `merged.find` not even asked
    assert asked == []
    repo.run("merge", "-q", "--squash", "work")
    repo.run("commit", "-q", "-m", "squash")
    squashed = merged_tip(repo)
    (repo.root / "src/a.py").unlink()
    repo.commit(["src/a.py"], "đích trả một file về như ở điểm xuất phát")
    now = merged_tip(repo)
    assert squashed is not None and now is not None
    assert [path for _, path in repo.changed(base, now)] == ["src/b.py"]  # the test that was here said "not merged"
    found = _merge_on_target(repo, base, now, reviewed, version, head)
    assert found is not None and (found.detected, found.commit) == ("content", squashed)
    assert len(asked) == 1


def test_show_offers_both_release_words(at_deploy: Deploy) -> None:
    _wants_release(at_deploy)
    code, out = at_deploy.flow.run("show")
    assert code == 0 and "aw set head Release yes" in out and "- Environment: chính thức" in out, out


# --- after the merge, with a release (spec SP6a §4.5) ------------------------------------------------


def _report(status: str, **more: str) -> str:
    base = {"format": "aw-release/1", "status": status}
    if status in ("success", "failed"):
        base.update({"commit": "@SHA@", "version": "v1", "at": "2026-12-16T08:00:00Z"})
    if status == "rolled-back":
        base.update({"at": "2026-12-16T09:00:00Z", "note": "lỗi đăng nhập"})
    return json.dumps({**base, **more})


def _merged_release(d: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    control = declare_release(monkeypatch, tmp_path)
    _wants_release(d)
    d.confirm()
    d.step()
    d.merge_ff()
    return control


def _result(d: Deploy) -> str:
    return records.read(d.repo, NAME, "delivery-result.md") or ""


def test_pending_waits(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _merged_release(at_deploy, tmp_path, monkeypatch)
    step = at_deploy.step()
    assert (step.stage, step.kind, step.items) == ("deploy", "human", ["phát hành"]), step


def test_success_finishes_deploy(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    control.write_text(_report("success"), encoding="utf-8")
    step = at_deploy.step()
    assert step.stage == "operate", step
    assert "- Released at: 2026-12-16T08:00:00Z" in _result(at_deploy) and "- Released version: v1" in _result(at_deploy)


def test_second_next_does_not_run_the_command_again(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    control.write_text(_report("success"), encoding="utf-8")
    at_deploy.step()
    control.write_text("rác", encoding="utf-8")
    step = at_deploy.step()
    assert step.stage == "operate", step
    assert _result(at_deploy).count("- Released at:") == 1


def test_failed_stops_and_a_later_success_replaces_it(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    control.write_text(_report("failed"), encoding="utf-8")
    step = at_deploy.step()
    assert (step.stage, step.items) == ("deploy", ["hoàn tác hoặc phát hành lại"]) and "v1" in step.text, step
    assert "- Released at" not in _result(at_deploy)
    control.write_text(_report("success"), encoding="utf-8")
    assert at_deploy.step().stage == "operate"


def test_rolled_back_finishes_deploy(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    control.write_text(_report("rolled-back"), encoding="utf-8")
    step = at_deploy.step()
    assert step.stage == "operate", step
    assert "- Rolled back: lỗi đăng nhập" in _result(at_deploy)


def test_broken_report_writes_nothing(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    control.write_text("không phải JSON", encoding="utf-8")
    step = at_deploy.step()
    assert (step.stage, step.kind) == ("deploy", "human") and "JSON" in step.items[0], step
    assert "- Released at" not in _result(at_deploy)


def test_peek_runs_nothing(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    control.write_text(_report("success"), encoding="utf-8")
    loop.peek(commands.factory(at_deploy.flow.work))
    assert release.reports(at_deploy.ctx()) == [] and "- Released at" not in _result(at_deploy)


def test_cap_deploy_04_wants_a_result_for_a_release(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    at_deploy.step()
    assert [f.code for f in deploy_checks.deploy_04(at_deploy.ctx())] == ["CAP-deploy-04"]
    control.write_text(_report("success"), encoding="utf-8")
    at_deploy.step()
    assert deploy_checks.deploy_04(at_deploy.ctx()) == []


def _network(monkeypatch: pytest.MonkeyPatch) -> Dict[str, bool]:
    """Pushes of the records branch fail while `net["down"]` is set."""
    real = Git.push
    net = {"down": True}

    def push(self: Git, local: str, remote: str, timeout: int = 120) -> Any:
        if local == "refs/heads/aw-records" and net["down"]:
            return "mạng đứt"
        return real(self, local, remote, timeout)

    monkeypatch.setattr(Git, "push", push)
    return net


def test_a_release_result_that_did_not_get_pushed_is_pushed_next_time(at_deploy: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    control.write_text(_report("success"), encoding="utf-8")
    net = _network(monkeypatch)
    step = at_deploy.step()
    assert step.kind == "human" and "mạng đứt" in step.items[0], step
    net["down"] = False
    step = at_deploy.step()
    assert step.stage == "operate", step
    remote = Git(tmp_path / "origin.git").show("refs/heads/aw-records", "docs/aw/%s/delivery-result.md" % NAME) or b""
    assert b"- Released at: 2026-12-16T08:00:00Z" in remote


@pytest.mark.parametrize("value", ["no: thôi", "yes"])
def test_release_cannot_be_changed_once_merged(at_deploy: Deploy, value: str) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    at_deploy.step()
    code, out = at_deploy.flow.run("set", "head", "Release", value, answers=["yes"])
    assert code == 1 and "đã merge" in out, out
    code, out = at_deploy.flow.run("confirm", "rollback", answers=["yes"])
    assert code == 1 and "đã merge" in out, out
