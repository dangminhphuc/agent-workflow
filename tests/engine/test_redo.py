"""The redo list: what has to be done again after an input changed (spec SP4b1 §5.6)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import redo
from aw.checks import Context
from aw.git import Git
from aw.state import State
from aw.store import _parts

from .checks_data import DESIGN, REQUIREMENTS, TASK_PLAN, context
from .flow_data import Flow

SECOND = "\n## REQ-2 — Mở khoá\n- Sources: src:1.1\n- Durable: no\n\nMở khoá sau 15 phút.\n\n### Criteria\n- mở được\n"
TWO_REQS = REQUIREMENTS + SECOND
TWO_DES = DESIGN + "\n## DES-2 — Mở khoá\n- Serves: REQ-2\n\nHết 15 phút thì bỏ cờ.\n"
TWO_TASKS = TASK_PLAN + (
    "\n## TSK-2 — Mở khoá\n- Serves: REQ-2\n- Code: `src/app/unlock.py`\n- Proof: manual\n\nBỏ cờ khoá.\n"
)


def built(ctx: Context, artifact: str, *inputs: str) -> None:
    """Record `artifact` as built from these inputs as they are now."""
    state = State(ctx.work.path)
    texts = ctx.work.texts()
    state.artifacts = {artifact: {"built_parts": {name: _parts(texts, name) for name in inputs}}}
    ctx.state = state


def change(ctx: Context, rel: str, text: str) -> None:
    (ctx.work.path / rel).write_bytes(text.encode("utf-8"))
    ctx._parsed.clear()


def ids(found: redo.Redo) -> List[str]:
    return [i for i, _ in found.marked]


def test_nothing_changed_nothing_to_redo(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"requirements.md": TWO_REQS, "design.md": TWO_DES})
    built(ctx, "design", "requirements")
    found = redo.compute(ctx, "design")
    assert (found.marked, found.added, found.removed) == ([], [], [])
    assert found.kept == ["DEC-1", "DES-1", "DES-2"]
    assert redo.compute(ctx, "require") == redo.Redo([], [], [], [])


def test_changed_requirement_marks_what_serves_it(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"requirements.md": TWO_REQS, "design.md": TWO_DES})
    built(ctx, "design", "requirements")
    change(ctx, "requirements.md", TWO_REQS.replace("Sau 5 lần sai", "Sau 3 lần sai"))
    found = redo.compute(ctx, "design")
    assert ids(found) == ["DEC-1", "DES-1"] and found.kept == ["DES-2"]
    assert all("`REQ-1`" in why for _, why in found.marked)


def test_new_and_removed_items_are_named(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"requirements.md": TWO_REQS, "design.md": TWO_DES})
    built(ctx, "design", "requirements")
    change(ctx, "requirements.md", REQUIREMENTS + SECOND.replace("REQ-2", "REQ-3"))
    found = redo.compute(ctx, "design")
    assert (found.added, found.removed) == (["REQ-3"], ["REQ-2"])
    assert ids(found) == ["DES-2"] and "bị bỏ" in found.marked[0][1]


def test_changed_decision_marks_tasks_based_on_it(tmp_path: Path) -> None:
    files = {"requirements.md": TWO_REQS, "design.md": TWO_DES, "task-plan.md": TWO_TASKS}
    ctx = context(tmp_path, dict(files))
    built(ctx, "task-plan", "requirements", "design")
    change(ctx, "design.md", TWO_DES.replace("thêm một cột", "thêm hai cột"))
    found = redo.compute(ctx, "breakdown")
    assert ids(found) == ["TSK-1"] and found.kept == ["TSK-2"] and "`DEC-1`" in found.marked[0][1]


def test_without_a_record_of_the_build_nothing_is_guessed(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"design.md": DESIGN})
    assert redo.compute(ctx, "design").marked == []
    ctx.state.artifacts = {"design": {"built_parts": "hỏng"}}
    assert redo.compute(ctx, "design").marked == []


# --- through the command line -------------------------------------------------------------------------


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def entries(flow: Flow) -> List[Dict[str, Any]]:
    return list(flow.work.state().redo)


def test_agent_adds_but_cannot_remove(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved(TWO_DES.split("\n## DES-2")[0])
    assert flow.work.state().artifacts["design"]["built_parts"]["requirements"]["REQ-1"]
    flow.ok("redo", "add", "DES-1", "cờ", "khoá", "đổi")
    assert entries(flow) == [{"stage": "design", "id": "DES-1", "reason": "cờ khoá đổi", "by": "agent"}]
    code, out = flow.run("redo", "add", "DES-1", "lần nữa")
    assert code == 0 and len(entries(flow)) == 1, out
    for argv in (["redo", "add", "DES-9", "x"], ["redo", "add", "REQ-1", "x"], ["redo", "add", "TSK-1", "x"]):
        code, out = flow.run(*argv)
        assert code == 1, (argv, out)
    assert flow.run("redo", "remove", "DES-1")[0] != 0
    assert len(entries(flow)) == 1


def test_reopened_require_shows_the_list_to_agent_and_person_then_clears(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    flow.next()
    flow.ok("approve", "design", answers=["yes", "yes"])
    assert flow.next()["stage"] == "breakdown"
    flow.ok("reopen", "require", "--because", "Q-1", "đổi", "số", "lần", answers=["yes"])
    assert flow.next()["stage"] == "require"
    flow.draft("requirements.md", TWO_REQS.replace("Sau 5 lần sai", "Sau 3 lần sai"))
    flow.ok("save", "requirements.md")
    assert flow.next()["items"] == ["requirements"]
    flow.ok("approve", "requirements", answers=["yes"])

    out = flow.ok("next")
    assert "stage: design" in out
    section = out.split("## Redo")[1].split("\n## ")[0]
    assert "DEC-1" in section and "DES-1" in section and "REQ-2" in section  # new item
    assert [(e["stage"], e["id"], e["by"]) for e in entries(flow)] == [
        ("design", "DEC-1", "machine"),
        ("design", "DES-1", "machine"),
    ]
    flow.ok("next")
    assert len(entries(flow)) == 2  # not twice

    flow.draft("design.md", DESIGN + "\n## DES-2 — Mở khoá\n- Serves: REQ-2\n\nHết 15 phút thì bỏ cờ.\n")
    flow.ok("save", "design.md")
    assert flow.next()["step"] == "human"
    shown = flow.ok("show")
    part = shown.split("## Làm lại")[1].split("## Duyệt")[0]
    assert "DEC-1" in part and "DES-1" in part and "giữ nguyên: `DES-2`" in part
    flow.ok("approve", "design", answers=["yes"] * 2)
    assert flow.next()["stage"] == "breakdown"
    assert [e for e in entries(flow) if e["stage"] == "design"] == []


def test_a_high_design_shows_the_list_while_the_person_chooses_again(flow: Flow) -> None:
    high = REQUIREMENTS.replace("- Proposed risk: normal", "- Proposed risk: high").replace(
        "## No abuse cases\n\nnone", "## No abuse cases\n\nKhông có đường lạm dụng mới."
    )
    presented = DESIGN.split("## DES-1")[0].replace("- Chosen: A", "- Chosen: none")
    flow.to_plan_approved()
    flow.to_require_saved(high)
    flow.next()
    flow.ok("approve", "requirements", answers=["yes"])
    flow.to_design_saved(presented)
    flow.ok("reopen", "require", "--because", "Q-1", "đổi", answers=["yes"])
    flow.next()
    flow.draft("requirements.md", high.replace("Sau 5 lần sai", "Sau 3 lần sai"))
    flow.ok("save", "requirements.md")
    flow.next()
    flow.ok("approve", "requirements", answers=["yes"])
    assert flow.next()["stage"] == "design"
    changed = presented.replace("thêm một cột", "thêm hai cột")
    flow.draft("design.md", changed)
    flow.ok("save", "design.md")
    assert flow.next()["step"] == "human"
    shown = flow.ok("show")
    assert "## Làm lại" in shown and "aw choose DEC-1" in shown


def test_a_save_before_next_keeps_the_list(flow: Flow) -> None:
    flow.to_require_done()
    flow.to_design_saved()
    flow.next()
    flow.ok("approve", "design", answers=["yes", "yes"])
    flow.next()
    flow.ok("reopen", "require", "--because", "Q-1", "đổi", answers=["yes"])
    flow.next()
    flow.draft("requirements.md", REQUIREMENTS.replace("Sau 5 lần sai", "Sau 3 lần sai"))
    flow.ok("save", "requirements.md")
    flow.next()
    flow.ok("approve", "requirements", answers=["yes"])
    # the agent saves the design before asking for its next step
    flow.draft("design.md", DESIGN.replace("Sau lần sai thứ năm", "Sau lần sai thứ ba"))
    flow.ok("save", "design.md")
    out = flow.ok("next")
    assert "## Redo" in out and "DEC-1" in out.split("## Redo")[1]
    assert [e["id"] for e in entries(flow) if e["stage"] == "design"] == ["DEC-1", "DES-1"]
