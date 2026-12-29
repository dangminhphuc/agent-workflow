"""INV-008 once the starting point of the work has moved (`aw sync`): the reproduction must have been run at the
starting point the work has now (D-198 finding 29). Spec SP4b2 §5.7, SP4c2 §5.3."""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path
from typing import Any, List

import pytest

from aw import commands, evidence
from aw.checks import implement, registry

from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401
from .test_git import commit_files, with_origin
from .test_repro import POINTER, bugfix, ctx_of, with_new_test, write  # noqa: F401

REPO = Path(__file__).resolve().parents[2]
MOVED = "e" * 40  # another starting point than the one the record names

def standing(bugfix: Flow) -> Any:
    """A `bugfix` at `implement` whose reproduction stands: red at the base, green on the change, INV-008 met."""
    flow = bugfix
    flow.next()
    with_new_test(flow)
    flow.ok("repro", POINTER)
    flow.ok("task", "start")
    write(flow, "src/lib/b.py", "b = 1\n")
    flow.ok("task", "done")
    flow.next()  # the last run on the change
    ctx = ctx_of(flow)
    assert implement.inv_008(ctx) == []
    return ctx

def test_after_the_starting_point_moved_the_reproduction_is_asked_again(bugfix: Flow) -> None:
    """The bug: `reproduction.json` says the base it was run at, and INV-008 read only the statuses, so after `aw sync`
    a reproduction that had never run at the new starting point still counted."""
    ctx = standing(bugfix)
    saved = evidence.load(ctx, "reproduction")
    assert saved is not None and ctx.base is not None
    assert saved["base"] == {"status": "failure", "commit": ctx.base} and saved["change"]["status"] == "passed"
    found = implement.inv_008(dataclasses.replace(ctx, base=MOVED))
    assert len(found) == 1 and found[0].code == "INV-008", found
    said = found[0].message
    assert ctx.base[:12] in said and MOVED[:12] in said, said
    assert "aw repro %s" % POINTER in said, said

def test_at_the_new_starting_point_a_fresh_reproduction_is_met(bugfix: Flow) -> None:
    """What the finding asks for: `aw repro` again, at the starting point the work has now."""
    ctx = standing(bugfix)
    assert ctx.base is not None
    saved = evidence.load(ctx, "reproduction")
    assert saved is not None
    evidence.save(ctx, "reproduction", {**saved, "base": {"status": "failure", "commit": MOVED}}, "thử: chạy lại ở điểm xuất phát mới")
    assert implement.inv_008(dataclasses.replace(ctx, base=MOVED)) == []

def _refused(bugfix: Flow, change: str) -> Any:
    """The context of a `bugfix` whose reproduction was spoiled in one of the four old ways."""
    ctx = standing(bugfix)
    assert ctx.base is not None
    saved = evidence.load(ctx, "reproduction")
    assert saved is not None
    if change == "gone":
        (ctx.work.path / "evidence" / "reproduction.json").unlink()
    elif change == "status":
        evidence.save(ctx, "reproduction", {**saved, "base": {"status": "error", "commit": ctx.base}}, "thử")
    elif change == "no change":
        evidence.save(ctx, "reproduction", {**saved, "change": None}, "thử")
    else:
        now = evidence.current_version(ctx)
        evidence.save(ctx, "reproduction", {**saved, "change": {"status": "failure", "change_version": now}}, "thử")
    found = implement.inv_008(ctx)
    assert len(found) == 1 and found[0].code == "INV-008", found
    return found[0].message


def test_without_a_record_the_test_is_asked_for(bugfix: Flow) -> None:
    """The behaviour from before, green at the starting point too (one test per refusal: a pointer to a test must
    name one test, which a parametrised one does not)."""
    assert "chưa khai test tái hiện" in _refused(bugfix, "gone")


def test_when_the_base_did_not_fail_the_record_is_refused(bugfix: Flow) -> None:
    assert "không hỏng" in _refused(bugfix, "status")


def test_without_a_result_on_the_change_the_record_is_refused(bugfix: Flow) -> None:
    assert "chưa có kết quả" in _refused(bugfix, "no change")


def test_when_the_change_did_not_pass_the_record_is_refused(bugfix: Flow) -> None:
    assert "chưa `passed`" in _refused(bugfix, "failed")


def test_a_record_without_a_commit_is_asked_again(bugfix: Flow) -> None:
    """The edge of the same comparison, on purpose: a record that says no commit it was run at cannot be the one of
    the starting point the work has now."""
    ctx = standing(bugfix)
    assert ctx.base is not None
    saved = evidence.load(ctx, "reproduction")
    assert saved is not None
    evidence.save(ctx, "reproduction", {**saved, "base": {"status": "failure"}}, "thử: bản ghi không có commit")
    found = implement.inv_008(ctx)
    assert len(found) == 1 and "không rõ" in found[0].message and "aw repro %s" % POINTER in found[0].message, found


def _synced_to_fix(bugfix: Flow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, by_hand: bool) -> Any:
    """A `bugfix` whose starting point moved by a real `aw sync`, run on to `implement` `fix` (where INV-008 is asked).
    `by_hand`: the target touched the code of a task, so the person confirms the new starting point; else the machine
    moves it (SP17). Returns (flow, found, the context before, the new starting point)."""
    from aw import sync

    flow = bugfix
    ctx = standing(flow)
    assert ctx.base is not None
    with_origin(flow.repo, tmp_path)
    moved = commit_files(flow.repo, {"src/app/đích.py" if by_hand else "nhánh-đích.txt": b"x = 1\n"}, "nhánh đích đi tiếp")
    assert flow.repo.push("refs/heads/main", "refs/heads/main") is None
    real_applies = registry._applies
    monkeypatch.setattr(registry, "_applies", lambda c, code: True if code == "INV-008" else real_applies(c, code))
    assert ("`plan` mở lại" if by_hand else "máy đã dời điểm xuất phát") in sync.start(flow.work)
    if by_hand:
        flow.ok("reject", "work-item", "điểm xuất phát mới sau sync", answers=["yes"])
    seen: List[Any] = []
    for _ in range(16):
        found = flow.next()
        seen.append((found["stage"], found["step"], [str(i)[:40] for i in found["items"]][:3]))
        if found["step"] == "fix":
            break
        if found["step"] == "human" and "work-item" in found["items"]:
            flow.ok("approve", "work-item", answers=["yes"])
        elif found["stage"] == "plan" and found["step"] == "work":  # the work item, with the starting point set again
            item = flow.work.read("work-item.md")
            assert item is not None
            flow.draft("work-item.md", re.sub(r"(?m)^- Base: .*$", "- Base: %s" % moved, item))
            flow.ok("save", "work-item.md")
        elif found["step"] == "work":  # an artifact built from the old work item, saved again as it is; or a run of the machine
            for name in ("requirements.md", "open-questions.md", "design.md", "task-plan.md", "change.md"):
                if any(name[:-3] in str(i) for i in found["items"]) and flow.work.read(name) is not None:  # said without `.md`
                    flow.draft(name, str(flow.work.read(name)))
                    flow.ok("save", name)
    assert (found["stage"], found["step"]) == ("implement", "fix"), seen
    return flow, found, ctx, moved


@pytest.mark.parametrize("by_hand", [True, False])
def test_after_a_real_sync_the_reproduction_is_asked_again(by_hand: bool, bugfix: Flow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The path the bug slipped through (finding 14 of the first review): the target goes on, the person syncs the
    work, the starting point is set again by hand and approved, or moved by the machine, the machine runs at the new starting point and on
    the change; at `implement` INV-008 asks for the test to be run at the starting point the work has now."""
    _, found, ctx, moved = _synced_to_fix(bugfix, tmp_path, monkeypatch, by_hand)
    mine = [i for i in found["items"] if str(i).startswith("INV-008: evidence/reproduction.json")]
    assert len(mine) == 1, found["items"]
    said = str(mine[0])
    assert ctx.base[:12] in said and moved[:12] in said and "aw repro %s" % POINTER in said, said


def test_aw_repro_at_the_new_starting_point_meets_inv_008(bugfix: Flow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """FIND-21 of D-206: the real `aw repro` at the starting point the work has now, not a record written by hand. The
    record must name the new commit, and INV-008 must then be met."""
    flow, _, _, moved = _synced_to_fix(bugfix, tmp_path, monkeypatch, by_hand=True)
    flow.ok("repro", POINTER)
    saved = evidence.load(commands.build(flow.work), "reproduction")
    assert saved is not None and saved["base"] == {"status": "failure", "commit": moved}, saved
    assert implement.inv_008(commands.build(flow.work)) == []


def _rule() -> str:
    page = (REPO / "interface" / "invariants.md").read_text(encoding="utf-8")
    found = re.search(r"(?ms)^### INV-008 — .*?(?=^### INV-009)", page)
    assert found is not None
    return found.group(0)

def test_the_rule_names_the_starting_point_the_work_has_now() -> None:
    line = next(l for l in _rule().split("\n") if l.startswith("- Rule:"))
    assert "điểm xuất phát hiện thời" in line and "aw repro" in line, line

def _spec_section(path: str, number: str) -> str:
    page = (REPO / path).read_text(encoding="utf-8")
    found = re.search(r"(?ms)^### %s (?:(?!^### ).)*$" % re.escape(number), page)
    assert found is not None, (path, number)
    return found.group(0)

def test_the_specs_say_it_too() -> None:
    sp4b2 = _spec_section("docs/specs/SP4b2-implement.md", "5.7")
    assert any("INV-008" in s and "điểm xuất phát hiện thời" in s for s in sp4b2.split("\n")), sp4b2[:400]
    sp4c2 = _spec_section("docs/specs/SP4c2-deploy-sync-comment-import.md", "5.3")
    assert any("aw repro" in s and "điểm xuất phát hiện thời" in s for s in sp4c2.split("\n")), sp4c2[:400]
