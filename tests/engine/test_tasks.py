"""Tasks of `implement` (spec SP4b2 §5.3): start, done (commit and proof), manual record; and the checks
that every task is done by the machine and every file is inside a task or declared."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import pytest

from aw import commands, evidence
from aw.checks import breakdown, implement
from aw.git import Git

from .checks_data import CHANGE_ROWS
from .flow_data import Flow
from .implement_data import PLAN, PROOF, at_implement, built_flow, manual_plan  # noqa: F401


def write(flow: Flow, rel: str, text: str) -> None:
    path = flow.git.root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def tasks_state(flow: Flow) -> Dict[str, Any]:
    found: Dict[str, Any] = flow.work.state().other.get("tasks", {})
    return found


def task_json(flow: Flow) -> Dict[str, Any]:
    found: Dict[str, Any] = json.loads(flow.work.read("evidence/task.json") or "{}")
    return found


def subjects(git: Git) -> List[str]:
    return git.run("log", "--format=%s", "-6").splitlines()


def start(flow: Flow, *which: str) -> str:
    return flow.ok("task", "start", *which)


def test_start_takes_the_first_todo_task(at_implement: Flow) -> None:
    said = start(at_implement)
    assert "TSK-1" in said and "src/app/**" in said
    assert tasks_state(at_implement)["TSK-1"]["status"] == "open"


def test_start_refuses_while_a_task_is_open(at_implement: Flow) -> None:
    start(at_implement)
    code, out = at_implement.run("task", "start")
    assert code == 1 and "TSK-1" in out and "còn mở" in out


def test_done_commits_the_code_and_runs_the_proof(at_implement: Flow) -> None:
    start(at_implement)
    write(at_implement, "src/app/lock.py", "LIMIT = 5\n")
    said = at_implement.ok("task", "done")
    assert "TSK-1" in said and "đạt" in said
    assert subjects(at_implement.git)[0].startswith("aw: TSK-1")
    commit = [c for c, s in at_implement.git.log_since(None) if s.startswith("aw: TSK-1")][0]
    assert at_implement.git.run("show", "--name-only", "--format=", commit).split() == ["src/app/lock.py"]
    assert tasks_state(at_implement)["TSK-1"]["status"] == "done"
    saved = task_json(at_implement)["tasks"]["TSK-1"]
    assert saved["commit"] == commit and saved["proof"]["exit_code"] == 0
    assert "TSK-2" in start(at_implement)


def test_a_failing_test_keeps_the_task_open(at_implement: Flow) -> None:
    start(at_implement)
    write(at_implement, "status.txt", "t::a failure\n")
    code, out = at_implement.run("task", "done")
    assert code == 1 and "chứng minh" in out
    assert tasks_state(at_implement)["TSK-1"]["status"] == "open"
    write(at_implement, "status.txt", "t::a passed\n")
    assert at_implement.run("task", "done")[0] == 0


def test_done_refuses_a_hand_edit_of_the_work_files(at_implement: Flow) -> None:
    start(at_implement)
    head = at_implement.git.head("HEAD")
    write(at_implement, "src/app/lock.py", "x = 1\n")
    path = at_implement.work.path / "requirements.md"
    path.write_text(path.read_text(encoding="utf-8") + "\nsửa tay\n", encoding="utf-8")
    code, out = at_implement.run("task", "done")
    assert code == 1 and "aw save" in out and at_implement.git.head("HEAD") == head


def test_a_file_outside_code_must_be_declared_first(at_implement: Flow) -> None:
    start(at_implement)
    head = at_implement.git.head("HEAD")
    write(at_implement, "src/other/x.py", "x = 1\n")
    code, out = at_implement.run("task", "done")
    assert code == 1 and "src/other/x.py" in out and "src/other/x.py" in at_implement.git.dirty()
    assert not [c for c, s in at_implement.git.log_since(head) if s.startswith("aw: TSK-1 — ")]
    at_implement.draft("change.md", CHANGE_ROWS(Outside_plan=[["src/other/x.py", "TSK-1", "cấu hình dùng chung"]]))
    at_implement.ok("save", "change.md")
    assert at_implement.run("task", "done")[0] == 0


PROSE = PLAN.replace("Proof: " + PROOF, "Proof: chạy bộ test và thấy đạt hết", 1)


def test_a_proof_in_prose_is_sent_back_to_the_agent_at_breakdown(
    judged_template: Any, tmp_path: Any, monkeypatch: Any, capsys: Any
) -> None:
    """In the trial of 2026-12-29 the plan passed `breakdown` and the work stopped for a person at `implement`."""
    seen: List[Dict[str, Any]] = []

    def then_right(self: Flow, plan: str) -> None:
        said = self.run("next")[1]
        told = said.split("## `Proof` của mỗi task")[1].split("\n## ")[0]
        assert "- `%s *`" % PROOF in told and "- `manual`" in told and "make e2e" not in told  # a line of `verify`
        for text in (PROSE, plan):
            self.draft("task-plan.md", text)
            self.ok("save", "task-plan.md")
            seen.append(self.next())

    monkeypatch.setattr(Flow, "to_breakdown_saved", then_right)
    flow = built_flow(judged_template, tmp_path, monkeypatch, capsys, PLAN)
    first, second = seen
    assert (first["stage"], first["step"]) == ("breakdown", "fix"), first
    assert len(first["items"]) == 1 and "TSK-1" in first["items"][0] and "`%s *`" % PROOF in first["items"][0], first["items"]
    assert (second["stage"], second["step"]) == ("implement", "work"), second  # no person was needed
    start(flow)
    assert "đạt" in flow.ok("task", "done")


def test_a_proof_found_wrong_in_the_middle_of_a_task_keeps_the_code_and_goes_back(
    judged_template: Any, tmp_path: Any, monkeypatch: Any, capsys: Any
) -> None:
    """The declaration may drop a command while a task is open: the agent commits, mends the plan and goes on."""
    with pytest.MonkeyPatch.context() as before:
        before.setattr(breakdown, "_provable", lambda ctx, task: True)  # the line was right when the task was opened
        flow = built_flow(judged_template, tmp_path, monkeypatch, capsys, PROSE)
        start(flow)
    write(flow, "src/app/a.py", "a = 1\n")
    step = flow.next()
    assert (step["stage"], step["step"]) == ("implement", "work"), step  # not held while the code is in the tree
    code, out = flow.run("task", "done")
    assert code == 1 and "danh sách lệnh" in out and "`aw next`" in out
    assert flow.git.dirty() == [] and tasks_state(flow)["TSK-1"]["last"] == "unknown-proof"
    step = flow.next()
    assert (step["stage"], step["step"]) == ("breakdown", "fix") and "TSK-1" in step["items"][0], step
    flow.draft("task-plan.md", PLAN)
    flow.ok("save", "task-plan.md")
    step = flow.next()
    assert (step["stage"], step["step"]) == ("implement", "work"), step
    start(flow)
    assert "đạt" in flow.ok("task", "done")


def test_a_manual_task_waits_for_the_person(
    judged_template: Any, tmp_path: Any, monkeypatch: Any, capsys: Any
) -> None:
    flow = built_flow(judged_template, tmp_path, monkeypatch, capsys, manual_plan())
    start(flow)
    write(flow, "src/app/a.py", "a = 1\n")
    said = flow.ok("task", "done")
    assert "task record" in said and tasks_state(flow)["TSK-1"]["status"] == "waiting"
    code, out = flow.run("task", "start")
    assert code == 1 and "TSK-1" in out
    code, out = flow.run("task", "record", "TSK-1", interactive=False)
    assert code == 1 and "terminal" in out
    code, out = flow.run("task", "record", "TSK-1", answers=["", "", ""])
    assert code == 1 and tasks_state(flow)["TSK-1"]["status"] == "waiting"
    answers = ["mở trang đăng nhập", "", "thấy khoá sau 5 lần", "", "giao diện, không có test", ""]
    flow.ok("task", "record", "TSK-1", answers=answers)
    assert tasks_state(flow)["TSK-1"]["status"] == "done"
    manual = task_json(flow)["tasks"]["TSK-1"]["manual"]
    assert manual["checked"] == "mở trang đăng nhập" and manual["why_no_test"] == "giao diện, không có test"
    assert manual["change_version"] == flow.git.change_version(flow.git.head("HEAD") or "")


def test_a_done_task_can_be_reopened_when_all_before_it_are_done(at_implement: Flow) -> None:
    flow = at_implement
    start(flow)
    write(flow, "src/app/a.py", "a = 1\n")
    flow.ok("task", "done")
    start(flow)
    write(flow, "src/lib/b.py", "b = 1\n")
    flow.ok("task", "done")
    code, out = flow.run("task", "start", "TSK-9")
    assert code == 1 and "TSK-9" in out
    said = start(flow, "TSK-1")
    assert "TSK-1" in said and tasks_state(flow)["TSK-1"]["status"] == "open"
    assert tasks_state(flow)["TSK-2"]["status"] == "done"


def test_code_changed_with_no_task_open_is_committed_when_declared(at_implement: Flow) -> None:
    flow = at_implement
    assert evidence.ensure_base(commands.build(flow.work)) is None  # what `aw next` does on entering `implement`
    write(flow, "src/app/z.py", "z = 1\n")
    code, out = flow.run("task", "done")
    assert code == 1 and "src/app/z.py" in out
    flow.draft("change.md", CHANGE_ROWS(Outside_plan=[["src/app/z.py", "none", "sửa tay trước khi mở task"]]))
    flow.ok("save", "change.md")
    flow.ok("task", "done")
    assert subjects(flow.git)[0].startswith("aw: ngoài task")


# --- CAP-implement-01 and 03 -------------------------------------------------------------------------


def ctx_of(flow: Flow) -> Any:
    return commands.build(flow.work)


def finish_both(flow: Flow) -> None:
    for rel in ("src/app/a.py", "src/lib/b.py"):
        start(flow)
        write(flow, rel, "x = 1\n")
        flow.ok("task", "done")


def test_01_needs_every_task_done(at_implement: Flow) -> None:
    start(at_implement)
    write(at_implement, "src/app/a.py", "a = 1\n")
    at_implement.ok("task", "done")
    assert "TSK-2" in " ".join(f.message for f in implement.implement_01(ctx_of(at_implement)))
    start(at_implement)
    write(at_implement, "src/lib/b.py", "b = 1\n")
    at_implement.ok("task", "done")
    assert implement.implement_01(ctx_of(at_implement)) == []


def test_01_a_proof_the_machine_did_not_see_pass_is_not_taken(at_implement: Flow) -> None:
    finish_both(at_implement)
    saved = task_json(at_implement)
    saved["tasks"]["TSK-2"]["proof"]["exit_code"] = 1
    (at_implement.work.path / "evidence" / "task.json").write_text(json.dumps(saved), encoding="utf-8")
    assert "TSK-2" in " ".join(f.message for f in implement.implement_01(ctx_of(at_implement)))


def test_03_a_file_inside_the_code_of_its_task_is_fine(at_implement: Flow) -> None:
    finish_both(at_implement)
    assert implement.implement_03(ctx_of(at_implement)) == []
    assert evidence.TASK_FILE == "evidence/task.json"


def test_03_a_file_of_another_task_is_outside(at_implement: Flow) -> None:
    flow = at_implement
    start(flow)
    write(flow, "src/lib/b.py", "b = 1\n")  # the code of TSK-2, done during TSK-1
    flow.draft("change.md", CHANGE_ROWS(Outside_plan=[["src/lib/b.py", "TSK-1", "đi trước một bước"]]))
    flow.ok("save", "change.md")
    flow.ok("task", "done")
    assert implement.implement_03(ctx_of(flow)) == []
    flow.draft("change.md", CHANGE_ROWS())
    flow.ok("save", "change.md")
    assert "src/lib/b.py" in " ".join(f.message for f in implement.implement_03(ctx_of(flow)))


def test_03_file_names_with_spaces_and_accents(at_implement: Flow) -> None:
    flow = at_implement
    start(flow)
    write(flow, "src/app/tệp có dấu.py", "x = 1\n")
    flow.ok("task", "done")
    assert implement.implement_03(ctx_of(flow)) == []
