"""The test that reproduces a bug (INV-008) and the parts a change touches (INV-018); spec SP4b2 §5.7."""

from __future__ import annotations

from typing import Any

import pytest

from aw import approvals, commands, evidence
from aw.checks import implement
from aw.declaration import PATH

from .checks_data import CHANGE_ROWS
from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401

POINTER = "test:tests/repro.status::test_bug"
STATUS = "tests.repro::test_bug fixable\n"


@pytest.fixture
def bugfix(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> Flow:
    # the flow runs as a `feature` (the stages up to `implement` are the same work); only `aw repro` is told otherwise
    monkeypatch.setattr(evidence, "_job", lambda ctx: "bugfix")
    return at_implement


def write(flow: Flow, rel: str, text: str) -> None:
    path = flow.git.root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def with_new_test(flow: Flow, status: str = STATUS) -> None:
    """TSK-1 adds the test that reproduces the bug and the fix (`src/fixed.txt`), so that its proof passes."""
    rows = [["tests/repro.status", "TSK-1", "test tái hiện"], ["src/fixed.txt", "TSK-1", "sửa lỗi"]]
    flow.draft("change.md", CHANGE_ROWS(Outside_plan=rows))
    flow.ok("save", "change.md")
    flow.ok("task", "start")
    write(flow, "tests/repro.status", status)
    write(flow, "src/fixed.txt", "x\n")
    write(flow, "src/app/a.py", "a = 1\n")
    flow.ok("task", "done")


def ctx_of(flow: Flow) -> Any:
    return commands.build(flow.work)


def test_repro_red_on_base(bugfix: Flow) -> None:
    flow = bugfix
    flow.next()
    with_new_test(flow)
    said = flow.ok("repro", POINTER)
    assert "hỏng ở điểm xuất phát" in said
    saved = evidence.load(ctx_of(flow), "reproduction")
    assert saved is not None and saved["base"]["status"] == "failure"
    flow.ok("task", "start")
    write(flow, "src/lib/b.py", "b = 1\n")
    flow.ok("task", "done")
    flow.next()  # the last run on the change
    after = evidence.load(ctx_of(flow), "reproduction")
    assert after is not None and after["change"]["status"] == "passed"
    assert implement.inv_008(ctx_of(flow)) == []


def test_repro_error_not_accepted(bugfix: Flow) -> None:
    bugfix.next()
    with_new_test(bugfix, "tests.repro::test_bug brokenbase\n")
    code, out = bugfix.run("repro", POINTER)
    assert code == 1 and "`error`" in out and evidence.load(ctx_of(bugfix), "reproduction") is None


def test_repro_file_must_be_new(bugfix: Flow) -> None:
    bugfix.next()
    with_new_test(bugfix)
    code, out = bugfix.run("repro", "test:status.txt::a")
    assert code == 1 and "file mới" in out
    assert bugfix.run("repro", "test:tests/repro.status::test_missing")[0] == 1


def test_repro_only_for_bugfix(at_implement: Flow) -> None:
    at_implement.next()
    with_new_test(at_implement)
    code, out = at_implement.run("repro", POINTER)
    assert code == 1 and "bugfix" in out


def test_inv_008_needs_green_on_change(bugfix: Flow) -> None:
    flow = bugfix
    flow.next()
    assert "chưa khai test tái hiện" in implement.inv_008(ctx_of(flow))[0].message
    with_new_test(flow)
    flow.ok("repro", POINTER)
    assert "chưa có kết quả" in implement.inv_008(ctx_of(flow))[0].message
    ctx = ctx_of(flow)
    saved = evidence.load(ctx, "reproduction")
    assert saved is not None
    now = evidence.current_version(ctx)
    evidence.save(ctx, "reproduction", {**saved, "change": {"status": "failure", "change_version": now}}, "thử")
    assert "chưa `passed`" in implement.inv_008(ctx_of(flow))[0].message
    evidence.save(ctx, "reproduction", {**saved, "change": {"status": "passed", "change_version": "sha256:cũ"}}, "thử")
    assert "chưa có kết quả" in implement.inv_008(ctx_of(flow))[0].message
    evidence.save(ctx, "reproduction", {**saved, "base": {"status": "error"}, "change": None}, "thử")
    assert "không hỏng" in implement.inv_008(ctx_of(flow))[0].message


def edit_declaration(flow: Flow) -> None:
    text = (flow.git.root / PATH).read_text(encoding="utf-8")
    assert "Failure limit: default (3)" in text or "Failure limit: 3" in text
    write(flow, PATH, text.replace("Failure limit: default (3)", "Failure limit: 4").replace("Failure limit: 3", "Failure limit: 4"))
    flow.git.commit([PATH], "sửa lời khai")


def test_inv_018_warns_on_declaration_edit(at_implement: Flow) -> None:
    flow = at_implement
    flow.next()
    assert implement.inv_018_warn(ctx_of(flow)) == []
    edit_declaration(flow)
    found = implement.inv_018_warn(ctx_of(flow))
    assert found and all(f.code == "INV-018" for f in found)
    assert any("declaration:" in f.message for f in found)


def test_approve_touched_one_mark_per_part(at_implement: Flow) -> None:
    flow = at_implement
    flow.next()
    assert "không có phần nào" in flow.ok("approve", "touched")
    edit_declaration(flow)
    before = implement.unmarked(ctx_of(flow))
    assert before and all(t.startswith("declaration:") for t in before)
    assert flow.run("approve", "touched", answers=["no"])[0] == 1
    flow.ok("approve", "touched", answers=["yes"] * len(before))
    records = [r for r in approvals.load(flow.work.path / "approvals.json") if r.target in before]
    assert sorted(r.target for r in records) == sorted(before) and all(r.kind == "confirm" for r in records)
    assert implement.unmarked(ctx_of(flow)) == []
