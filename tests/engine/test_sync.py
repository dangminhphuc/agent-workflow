"""`aw sync` (SP4c2 Task 5)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from aw import commands, loop, sync
from aw.console import Refused
from aw.git import Git
from aw.state import State

from .checks_data import CHANGE_ROWS
from .deploy_data import Deploy
from .test_git import commit_files, with_origin
from .test_loop_deploy import at_deploy  # noqa: F401  (the fixture)
from .verify_flow import VerifyFlow, adopt_verify

CONFLICT = "src/app/a.py"  # the flow's task wrote `x = 1` here


@pytest.fixture
def at_verify(verify_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> VerifyFlow:
    return adopt_verify(verify_template, tmp_path, monkeypatch, capsys)


@pytest.fixture
def synced(at_verify: VerifyFlow, tmp_path: Path) -> VerifyFlow:
    """`origin` exists and has `main`."""
    with_origin(at_verify.flow.repo, tmp_path)
    return at_verify


# a file of the code the plan and the design name: the person confirms the new starting point (spec SP17)
NEAR = {"src/app/mới.py": b"y = 1\n"}


def move_target(v: Any, files: dict[str, bytes]) -> str:
    """`main` goes on, here and on `origin`."""
    head = commit_files(v.flow.repo, files, "nhánh đích đi tiếp")
    assert v.flow.repo.push("refs/heads/main", "refs/heads/main") is None
    return head


def ctx(v: VerifyFlow) -> Any:
    return commands.build(v.flow.work)


def declare(v: VerifyFlow, *files: str) -> None:
    rows = [[f, "TSK-2", "giải xung đột khi sync"] for f in files]
    v.flow.draft("change.md", CHANGE_ROWS(Outside_plan=rows, Tests=[["REQ-1", "test:status.txt::a"]]))


def resolve(v: VerifyFlow, name: str = CONFLICT, text: str = "x = 3\n") -> None:
    (v.flow.git.root / name).write_text(text, encoding="utf-8")


def test_sync_refuses_without_origin(at_verify: VerifyFlow) -> None:
    with pytest.raises(Refused, match="origin"):
        sync.start(at_verify.flow.work)


def test_sync_refuses_dirty_tree(synced: VerifyFlow) -> None:
    move_target(synced, NEAR)
    (synced.flow.git.root / "lạ.txt").write_text("x\n", encoding="utf-8")
    with pytest.raises(Refused, match="lạ.txt"):
        sync.start(synced.flow.work)


def test_sync_when_up_to_date_says_so(synced: VerifyFlow) -> None:
    assert "không cần sync" in sync.start(synced.flow.work)


def test_sync_clean_merge_reopens_plan_with_new_base(synced: VerifyFlow) -> None:
    new = move_target(synced, NEAR)
    said = sync.start(synced.flow.work)
    assert "plan" in said
    git = synced.flow.git
    state = ctx(synced).state
    assert len(git.parents(state.other["sync"]["merge"])) == 2
    assert state.proposed_base == new and state.other["sync"]["target_head"] == new
    assert [(r.stage, r.because, r.by) for r in state.reopen] == [("plan", "SYNC", "machine")]
    assert git.is_ancestor(new, "HEAD")
    step = loop.peek(commands.factory(synced.flow.work))
    assert step.stage == "plan", step


def test_after_a_sync_the_work_is_read_at_the_new_starting_point(synced: VerifyFlow) -> None:
    """D-225: the work item keeps its approval at the old base, and the declaration gate was read there until the
    person rejected it by hand (D-183, finding 3). The open request of the sync says the base moved."""
    new = move_target(synced, NEAR)
    assert ctx(synced).base != new
    sync.start(synced.flow.work)
    assert ctx(synced).base == new


def test_a_sync_asks_nothing_of_the_person_first(synced: VerifyFlow) -> None:
    move_target(synced, NEAR)
    said = sync.start(synced.flow.work)
    reason = ctx(synced).state.reopen[0].reason
    for text in (said, reason):
        assert "reject" not in text and "`Base`" in text


def test_a_sync_past_a_declaration_the_engine_refuses_lets_the_agent_save(synced: VerifyFlow) -> None:
    """The case D-183 met: the old base holds a declaration this engine does not read, the new one holds a good one."""
    from aw.store import WORK_ITEM_FILE

    v = synced
    head = move_target(v, NEAR)
    old = v.flow.work.read(WORK_ITEM_FILE) or ""
    before = ctx(v).base
    assert before is not None and before in old
    sync.start(v.flow.work)
    v.flow.draft(WORK_ITEM_FILE, old.replace(before, head))
    v.flow.ok("save", WORK_ITEM_FILE)
    assert ctx(v).base == head and "declaration" not in ctx(v).problems


def test_sync_conflict_lists_files(synced: VerifyFlow) -> None:
    move_target(synced, {CONFLICT: b"x = 2\n"})
    said = sync.start(synced.flow.work)
    assert CONFLICT in said and "--continue" in said
    assert synced.flow.git.merging() and (synced.flow.work.draft / "change.md").exists()


def test_next_refused_while_merging(synced: VerifyFlow) -> None:
    move_target(synced, {CONFLICT: b"x = 2\n"})
    sync.start(synced.flow.work)
    for argv in (["next"], ["save", "change.md"], ["task", "done"], ["set", "head", "Risk", "low"]):
        code, out = synced.flow.run(*argv)
        assert code == 1 and "aw sync --continue" in out, (argv, out)


def test_continue_refuses_unmerged_marker_and_undeclared(synced: VerifyFlow) -> None:
    move_target(synced, {CONFLICT: b"x = 2\n"})
    sync.start(synced.flow.work)
    with pytest.raises(Refused, match="dấu xung đột"):
        sync.continue_(synced.flow.work)  # the file still holds the markers
    resolve(synced)
    with pytest.raises(Refused, match="Outside plan"):
        sync.continue_(synced.flow.work)  # settled but not declared
    assert synced.flow.git.merging()


def test_continue_finishes_when_declared(synced: VerifyFlow) -> None:
    new = move_target(synced, {CONFLICT: b"x = 2\n"})
    sync.start(synced.flow.work)
    resolve(synced)
    declare(synced, CONFLICT)
    said = sync.continue_(synced.flow.work)
    git = synced.flow.git
    assert "plan" in said and not git.merging() and git.is_ancestor(new, "HEAD")
    assert CONFLICT in (synced.flow.work.read("change.md") or "")
    assert ctx(synced).state.proposed_base == new and git.dirty() == []


def test_abort_restores_branch(synced: VerifyFlow) -> None:
    before = synced.flow.git.head("HEAD")
    move_target(synced, {CONFLICT: b"x = 2\n"})
    sync.start(synced.flow.work)
    assert "bỏ" in sync.abort(synced.flow.work)
    assert not synced.flow.git.merging() and synced.flow.git.head("HEAD") == before and synced.flow.git.dirty() == []


def test_plan_01_wants_synced_base(synced: VerifyFlow) -> None:
    from aw.checks import plan

    new = move_target(synced, NEAR)
    sync.start(synced.flow.work)
    found = plan.plan_01(ctx(synced))
    assert any(new in f.message for f in found), [str(f) for f in found]


def test_files_from_target_are_not_agent_edits(synced: VerifyFlow) -> None:
    old_base = ctx(synced).state.proposed_base
    new = move_target(synced, NEAR)
    sync.start(synced.flow.work)
    git = synced.flow.git
    assert "src/app/mới.py" in [p for _, p in git.changed(old_base, "HEAD")]
    assert "src/app/mới.py" not in [p for _, p in git.changed(new, "HEAD")]


def test_sync_killed_between_merge_and_state_is_finished_by_the_next_sync(synced: VerifyFlow, monkeypatch: pytest.MonkeyPatch) -> None:
    new = move_target(synced, NEAR)
    real = sync.save_state  # type: ignore[attr-defined]
    monkeypatch.setattr(sync, "save_state", lambda *a, **k: (_ for _ in ()).throw(Refused("chết giữa chừng")))
    with pytest.raises(Refused):
        sync.start(synced.flow.work)
    monkeypatch.setattr(sync, "save_state", real)
    said = sync.start(synced.flow.work)
    state = ctx(synced).state
    assert "hoàn tất" in said and state.proposed_base == new and state.other["sync"]["target_head"] == new
    assert [(r.stage, r.because) for r in state.reopen] == [("plan", "SYNC")]


def test_sync_refreshes_the_pending_of_visited_stages(at_deploy: Deploy) -> None:
    """(run cũ, INV-005) sau sync, pending của các stage đã đi được được ghi lại theo phiên bản
    input lúc sync — `delivery` lưu lại ở verify khi đó ghi `built_from` mà INV-005 chấp nhận."""
    from aw import loop
    from aw.store import save_state

    work = at_deploy.flow.work

    def stale(state: State) -> None:
        state.pending["deploy"] = {"change": "sha256:" + "0" * 64}

    saved = save_state(work, stale, "aw: pending cũ của test")
    assert saved.ok, saved.messages()
    move_target(at_deploy, NEAR)
    sync.start(work)
    state = at_deploy.ctx().state
    assert state.pending["deploy"] == loop.input_versions(at_deploy.ctx(), "deploy")
