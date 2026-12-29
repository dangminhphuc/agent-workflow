"""The machine moves the starting point after a clean `aw sync` (spec SP17, `CAP-plan-03`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import commands, evidence, judge, loop, moves, sync
from aw.checks import approval_problem, invariants, plan
from aw.console import Refused
from aw.pointers import section
from aw.store import BASE_FILE, WORK_ITEM_FILE

from .conftest import declaration_text
from .test_sync import CONFLICT, at_verify, ctx, declare, move_target, resolve, synced  # noqa: F401
from .verify_flow import VerifyFlow

FAR = {"tài-liệu.txt": b"x\n"}


def item(v: VerifyFlow) -> str:
    return v.flow.work.read(WORK_ITEM_FILE) or ""


def moved(v: VerifyFlow, files: Dict[str, bytes]) -> str:
    """The target goes on with `files` and the machine moves the work there; the new starting point."""
    head = move_target(v, files)
    said = sync.start(v.flow.work)
    assert "máy đã dời điểm xuất phát" in said, said
    return head


def stopped(v: VerifyFlow, files: Dict[str, bytes], why: str) -> None:
    move_target(v, files)
    said = sync.start(v.flow.work)
    found = ctx(v)
    assert why in said, said
    assert [(r.stage, r.because) for r in found.state.reopen] == [("plan", "SYNC")]
    assert v.flow.work.read(BASE_FILE) is None and loop.peek(commands.factory(v.flow.work)).stage == "plan"


def test_the_machine_moves_the_starting_point(synced: VerifyFlow) -> None:  # noqa: F811
    old = ctx(synced).base
    version = synced.flow.work.version("work-item")
    head = moved(synced, FAR)
    found = ctx(synced)
    assert found.base == head and found.state.reopen == [] and found.state.proposed_base == head
    assert "- Base: %s\n" % head in item(synced)
    assert synced.flow.work.version("work-item") == version and approval_problem(found, "work-item") is None
    assert plan.plan_01(found) == [] and invariants.inv_015(found) == []
    assert loop.peek(commands.factory(synced.flow.work)).stage not in ("plan", "require", "design", "breakdown")
    (move,) = evidence.base_moves(found)
    assert (move["from"], move["to"]) == (old, head) and move["dropped"] == []
    assert {Path(p).name.rpartition("-")[0] for p in move["kept"]} == {"plan", "require", "design", "breakdown"}
    assert synced.flow.git.dirty() == []
    assert str(old)[:7] in moves.lines(found)[0] and "judgements/plan-1.json" in moves.lines(found)[0]


@pytest.mark.parametrize(
    "files, why",
    [
        ({"src/app/mới.py": b"y = 1\n"}, "phần mã của `TSK-"),
        ({"aw/repo.md": declaration_text().encode("utf-8") + b"\n"}, "lời khai của repo"),
        ({"aw/knowledge/khoa.md": "# Khoá\n- Kind: module\n- Covers: `src/app/**`\n- From: việc cũ\n\nx\n".encode("utf-8")}, "tài liệu tri thức"),
    ],
)
def test_what_the_work_rests_on_changed(synced: VerifyFlow, files: Dict[str, bytes], why: str) -> None:  # noqa: F811
    stopped(synced, files, why)


def test_a_document_about_other_code_stops_nothing(synced: VerifyFlow) -> None:  # noqa: F811
    text = "# Khác\n- Kind: module\n- Covers: `src/other/**`\n- From: việc cũ\n\nx\n"
    moved(synced, {"aw/knowledge/khac.md": text.encode("utf-8")})


def test_a_fence_file_stops_the_move(synced: VerifyFlow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    from aw.declaration import Declaration

    monkeypatch.setattr(Declaration, "fence_files", lambda self: ["ci/**"])
    stopped(synced, {"ci/chạy.yml": b"x\n"}, "file hàng rào")


def test_a_document_of_a_stage_stops_the_move(synced: VerifyFlow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr("aw.packages.stage_documents", lambda ctx, stage: ["luật.md"])
    stopped(synced, {"luật.md": b"x\n"}, "tài liệu lời khai giao cho stage")


def test_code_only_the_design_names_stops_the_move(synced: VerifyFlow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(moves, "existing_code", lambda doc: ["lib/**"])
    stopped(synced, {"lib/a.py": b"x\n"}, "mã hiện có mà thiết kế nêu")


def test_a_file_of_the_change_stops_the_move(synced: VerifyFlow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(moves, "_rests_on", lambda ctx, head: ([], None))
    stopped(synced, {CONFLICT.replace("a.py", "b.py"): b"x\n", **_same_edit(synced)}, "file của thay đổi")


def _same_edit(v: VerifyFlow) -> Dict[str, bytes]:
    """The target makes the edit the work made: git merges it without a word."""
    return {CONFLICT: v.flow.git.show("HEAD", CONFLICT) or b""}


def test_a_conflict_goes_the_long_way(synced: VerifyFlow) -> None:  # noqa: F811
    move_target(synced, {CONFLICT: b"x = 2\n"})
    sync.start(synced.flow.work)
    resolve(synced)
    declare(synced, CONFLICT)
    assert "xung đột" in sync.continue_(synced.flow.work)
    assert [r.stage for r in ctx(synced).state.reopen] == ["plan"] and synced.flow.work.read(BASE_FILE) is None


def test_an_unconfirmed_work_item_goes_the_long_way(synced: VerifyFlow) -> None:  # noqa: F811
    synced.flow.ok("reject", "work-item", "sai nhánh", answers=["yes"])
    stopped(synced, FAR, "chưa được người xác nhận")


def test_a_sync_the_person_has_not_confirmed_is_not_jumped_over(synced: VerifyFlow) -> None:  # noqa: F811
    stopped(synced, {"src/app/mới.py": b"y = 1\n"}, "phần mã")
    stopped_again = move_target(synced, FAR)
    assert "còn chờ người xác nhận" in sync.start(synced.flow.work)
    assert ctx(synced).base == stopped_again and approval_problem(ctx(synced), "work-item") is None
    assert loop.peek(commands.factory(synced.flow.work)).stage == "plan"


def test_an_edit_by_hand_still_needs_the_person(synced: VerifyFlow) -> None:  # noqa: F811
    old = str(ctx(synced).base)
    head = moved(synced, FAR)
    other = move_target(synced, {"nữa.txt": b"x\n"})
    for text in (item(synced).replace(head, other), item(synced).replace("- Job type: feature", "- Job type: chore")):
        synced.flow.draft(WORK_ITEM_FILE, text)
        synced.flow.ok("save", WORK_ITEM_FILE)
        assert approval_problem(ctx(synced), "work-item") is not None
        synced.flow.draft(WORK_ITEM_FILE, text.replace(other, head).replace("chore", "feature"))
        synced.flow.ok("save", WORK_ITEM_FILE)
        assert approval_problem(ctx(synced), "work-item") is None
    synced.flow.draft(WORK_ITEM_FILE, item(synced).replace(head, old))  # back to where the person confirmed it
    synced.flow.ok("save", WORK_ITEM_FILE)
    assert any(head in f.message for f in plan.plan_01(ctx(synced)))


def test_a_second_move_counts_from_what_the_person_confirmed(synced: VerifyFlow) -> None:  # noqa: F811
    old = ctx(synced).base
    moved(synced, FAR)
    head = moved(synced, {"nữa.txt": b"x\n"})
    found = ctx(synced)
    record = evidence.load(found, "base") or {}
    assert (record["confirmed"], record["now"], len(record["moves"])) == (old, head, 2)
    assert approval_problem(found, "work-item") is None and found.base == head


def test_killed_before_the_move_is_recorded(synced: VerifyFlow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    head = move_target(synced, FAR)
    with monkeypatch.context() as patched:
        patched.setattr(moves, "save_files", lambda *a, **k: (_ for _ in ()).throw(Refused("chết giữa chừng")))
        with pytest.raises(Refused):
            sync.start(synced.flow.work)
    assert "hoàn tất" in sync.start(synced.flow.work)
    assert ctx(synced).base == head and ctx(synced).state.reopen == []


def test_the_record_of_the_moves_is_the_machines(synced: VerifyFlow) -> None:  # noqa: F811
    moved(synced, FAR)
    path = synced.flow.work.path / "evidence" / "base.json"
    path.write_text(path.read_text(encoding="utf-8").replace('"kept"', '"giữ"'), encoding="utf-8")
    assert any(f.path == BASE_FILE for f in invariants.inv_015(ctx(synced)))


# --- the judgements ---------------------------------------------------------------------------------

NOTES = "# Ghi\n\n## Một\n%s\n\n## Hai\n%s\n"


def judged(v: VerifyFlow, pointers: List[str], verdict: str = "pass") -> str:
    found = ctx(v)
    (p,) = judge.passes(found, "plan")
    said = [{"id": c, "verdict": verdict, "pointers": pointers, "note": "ổn"} for c in p.capabilities]
    return judge.record(found, p, {"format": 1, "capabilities": said, "findings": []}, judge.COMMAND)


def in_force(v: VerifyFlow) -> bool:
    found = ctx(v)
    return judge.current(found, judge.passes(found, "plan")[0]) is not None


def test_a_judgement_stands_while_the_section_it_points_at_does(synced: VerifyFlow) -> None:  # noqa: F811
    moved(synced, {"ghi.md": (NOTES % ("a", "b")).encode("utf-8")})
    path = judged(synced, ["doc:ghi.md#một"])
    moved(synced, {"ghi.md": (NOTES % ("a", "b2")).encode("utf-8")})  # another section of the same file
    assert in_force(synced) and path in evidence.base_moves(ctx(synced))[-1]["kept"]
    moved(synced, {"ghi.md": (NOTES % ("a2", "b2")).encode("utf-8")})
    assert not in_force(synced) and path in evidence.base_moves(ctx(synced))[-1]["dropped"]
    synced.flow.judge.calls.clear()
    loop.next_step(commands.factory(synced.flow.work))
    assert "plan-stage" in synced.flow.judge.calls and in_force(synced)
    moved(synced, FAR)  # the one dropped before stays out of force, the new one stays in
    assert in_force(synced)


def test_a_judgement_that_failed_is_made_again(synced: VerifyFlow) -> None:  # noqa: F811
    path = judged(synced, ["artifact:work-item"], "fail")
    moved(synced, FAR)
    found = ctx(synced)
    assert path in evidence.base_moves(found)[-1]["dropped"] and not in_force(synced)
    assert judge._standing(found, judge.passes(found, "plan")[0]) is None


def test_the_place_of_a_pointer(synced: VerifyFlow) -> None:  # noqa: F811
    head = move_target(synced, {"m.py": b"a\nb\nc\n", "ghi.md": (NOTES % ("a", "b")).encode("utf-8")})
    found: Any = ctx(synced)
    assert moves._place(found, head, "code:m.py#L2-L3") == "b\nc"
    assert moves._place(found, head, "test:m.py::b") == "a\nb\nc\n"
    assert moves._place(found, head, "doc:ghi.md#Hai") == "## Hai\nb\n"
    for wrong in ("code:m.py#L9", "code:m.py", "code:không.py#L1", "doc:ghi.md#ba"):
        assert moves._place(found, head, wrong) is None


def test_a_section_ends_at_the_next_heading_of_its_level() -> None:
    text = "# A\n\n## B\nb\n### C\nc\n```\n## không phải\n```\n## D\nd\n"
    assert section(text, "b") == "## B\nb\n### C\nc\n```\n## không phải\n```"
    assert section(text, "c") == "### C\nc\n```\n## không phải\n```"
    assert section(text, "a") == text and section(text, "không-phải") is None


def test_the_record_can_be_read(synced: VerifyFlow) -> None:  # noqa: F811
    moved(synced, FAR)
    found = json.loads(synced.flow.work.read(BASE_FILE) or "")
    assert sorted(found) == ["confirmed", "format", "moves", "now", "work"]
