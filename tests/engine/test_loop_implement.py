"""`implement` in the run loop (spec SP4b2 §5.3): the base run, the tasks in order, code no task owns, the
run on the change, and what is left to the checks of the stage."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import pytest

from aw import evidence
from aw.checks import registry
from aw.checks.registry import Check, Pending

from .checks_data import CHANGE_ROWS
from .flow_data import Flow
from .implement_data import PLAN, at_implement, built_flow, manual_plan  # noqa: F401


def write(flow: Flow, rel: str, text: str) -> None:
    path = flow.git.root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def evidence_of(flow: Flow, name: str) -> Dict[str, Any]:
    found: Dict[str, Any] = json.loads(flow.work.read("evidence/%s.json" % name) or "{}")
    return found


def step(flow: Flow) -> Dict[str, Any]:
    return flow.next()


def test_next_runs_base_once(at_implement: Flow) -> None:
    first = step(at_implement)
    assert first["stage"] == "implement" and first["step"] == "work"
    saved = evidence_of(at_implement, "test")["base"]
    assert saved["key"] and saved["tests"] == {"t::a": "passed"} and not saved["broken"]
    step(at_implement)
    assert evidence_of(at_implement, "test")["base"] == saved


def test_next_points_to_first_task(at_implement: Flow) -> None:
    found = step(at_implement)
    assert found["step"] == "work" and any("TSK-1" in i for i in found["items"])
    at_implement.ok("task", "start")
    found = step(at_implement)
    assert found["step"] == "work" and any("TSK-1" in i and "src/app" in i for i in found["items"])


def test_next_fix_after_failed_proof(at_implement: Flow) -> None:
    at_implement.ok("task", "start")
    write(at_implement, "status.txt", "t::a failure\n")
    assert at_implement.run("task", "done")[0] == 1
    found = step(at_implement)
    assert found["step"] == "fix" and any("TSK-1" in i for i in found["items"])


def test_stuck_after_three_failed_proofs(at_implement: Flow) -> None:
    at_implement.ok("task", "start")
    kinds: List[str] = []
    for n in range(3):
        write(at_implement, "status.txt", "t::a failure\n")
        write(at_implement, "src/app/x.py", "x = %d\n" % n)  # a new try each time
        assert at_implement.run("task", "done")[0] == 1
        kinds.append(step(at_implement)["step"])
    assert kinds == ["fix", "fix", "stuck"]


def test_next_human_for_manual_task(
    judged_template: Any, tmp_path: Any, monkeypatch: Any, capsys: Any
) -> None:
    flow = built_flow(judged_template, tmp_path, monkeypatch, capsys, manual_plan())
    flow.ok("task", "start")
    write(flow, "src/app/a.py", "a = 1\n")
    flow.ok("task", "done")
    found = step(flow)
    assert found["step"] == "human" and found["items"] == ["TSK-1"]


def test_next_fix_for_code_outside_any_task(at_implement: Flow) -> None:
    step(at_implement)
    write(at_implement, "src/app/z.py", "z = 1\n")
    found = step(at_implement)
    assert found["step"] == "fix" and any("src/app/z.py" in i for i in found["items"])
    at_implement.draft("change.md", CHANGE_ROWS(Outside_plan=[["src/app/z.py", "none", "sửa trước khi mở task"]]))
    at_implement.ok("save", "change.md")
    found = step(at_implement)
    assert found["step"] == "work" and any("aw task done" in i for i in found["items"])


def test_peek_runs_nothing(at_implement: Flow) -> None:
    before = evidence_of(at_implement, "test")
    at_implement.ok("task", "start")
    write(at_implement, "src/app/a.py", "a = 1\n")
    at_implement.ok("task", "done")
    write(at_implement, "src/lib/b.py", "b = 1\n")  # a task is left: nothing for the run on the change yet
    code, out = at_implement.run("status")
    assert code == 0 and "stage: implement" in out
    assert evidence_of(at_implement, "test") == before


def test_replanned_task_back_to_todo(at_implement: Flow) -> None:
    flow = at_implement
    for rel in ("src/app/a.py", "src/lib/b.py"):
        flow.ok("task", "start")
        write(flow, rel, "x = 1\n")
        flow.ok("task", "done")
    step(flow)
    assert evidence_of(flow, "test")["change"]
    changed = PLAN.replace("Hiện thông báo khi tài khoản bị khoá.", "Hiện thông báo khác.")
    flow.draft("task-plan.md", changed)
    assert flow.run("save", "task-plan.md")[0] == 0
    status = {t: v["status"] for t, v in flow.work.state().other["tasks"].items()}
    assert status == {"TSK-1": "done", "TSK-2": "done"}  # not looked at yet
    found = step(flow)
    status = {t: v["status"] for t, v in flow.work.state().other["tasks"].items()}
    assert status == {"TSK-1": "done"} and "change" not in evidence_of(flow, "test")
    assert found["step"] == "work" and any("TSK-2" in i for i in found["items"])


def test_all_done_then_verify_is_sp4c(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    for code, entry in list(registry.REGISTRY.items()) + list(registry.HUMAN.items()):
        if isinstance(entry, Pending) and "implement" in code or code in (
            "INV-006", "INV-008", "INV-010", "INV-012", "INV-018",
        ):
            monkeypatch.setitem(registry.REGISTRY, code, Check(("implement",)))
            monkeypatch.setitem(registry.HUMAN, code, Check(("implement",))) if code in registry.HUMAN else None
    for rel in ("src/app/a.py", "src/lib/b.py"):
        at_implement.ok("task", "start")
        write(at_implement, rel, "x = 1\n")
        at_implement.ok("task", "done")
    found = step(at_implement)
    assert found["stage"] == "implement" and found["step"] == "work"  # change.md still to write
    assert evidence.final(__import__("aw.commands", fromlist=["build"]).build(at_implement.work))


def test_package_names_the_open_task_and_the_commands(at_implement: Flow) -> None:
    at_implement.ok("task", "start")
    write(at_implement, "src/elsewhere.py", "x = 1\n")
    code, out = at_implement.run("next")
    assert code == 0 and "## Task đang mở" in out and "`TSK-1`" in out and "aw run" in out
    assert "src/elsewhere.py" in out


def sequence_section(out: str) -> str:
    return out.split("## Trình tự một task", 1)[1].split("\n## ", 1)[0]


def test_package_states_the_task_sequence(at_implement: Flow) -> None:
    code, out = at_implement.run("next")  # chưa mở task nào
    assert code == 0 and "## Trình tự một task" in out
    first = sequence_section(out)
    at_implement.ok("task", "start")
    code, out = at_implement.run("next")  # task đang mở: cùng mục, cùng chữ
    assert code == 0 and "## Trình tự một task" in out and sequence_section(out) == first
    marks = [first.find(m) for m in ("aw task start", "`Code`", "## Outside plan", "aw task done")]
    assert -1 not in marks and marks == sorted(marks)  # đúng bốn bước, đúng thứ tự nguồn ghi
    assert "`Proof`" in first and "CAP-implement-03" in first and "bộ đếm lỗi" in first


def test_show_names_the_manual_record(
    judged_template: Any, tmp_path: Any, monkeypatch: Any, capsys: Any
) -> None:
    flow = built_flow(judged_template, tmp_path, monkeypatch, capsys, manual_plan())
    flow.ok("task", "start")
    write(flow, "src/app/a.py", "a = 1\n")
    flow.ok("task", "done")
    flow.ok("next")
    out = flow.ok("show")
    assert "aw task record TSK-1" in out


def test_inv_017_rejects_a_logged_command_the_declaration_lacks(at_implement: Flow) -> None:
    from aw import commands
    from aw.checks import invariants

    log = at_implement.work.path / "evidence" / "commands.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps({"format": 1, "commands": [{"stage": "implement", "argv": ["rm", "-rf", "x"], "exit_code": 0}]}))
    found = invariants.inv_017(commands.build(at_implement.work), "implement")
    assert [f.code for f in found] == ["INV-017"] and "danh sách lệnh" in found[0].message
    log.write_text(json.dumps({"format": 1, "commands": []}))
    assert invariants.inv_017(commands.build(at_implement.work), "implement") == []
