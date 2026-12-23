"""The run loop (spec SP4a §5.3; SP3b §5.3, §5.7, §5.8), driven through the command line."""

from __future__ import annotations

import json
import shutil

import pytest

from aw import approvals
from aw.checks import Finding, registry
from aw.git import Git
from aw.state import State

from .checks_data import DESIGN, QUESTIONS, REQUIREMENTS
from .conftest import declaration_text, write_declaration
from .flow_data import Flow

BLOCKING = QUESTIONS.replace("- Level: non-blocking", "- Level: blocking")
EDITED = REQUIREMENTS.replace("lần sai thứ 5 thì khoá", "lần sai thứ 5 liên tiếp thì khoá")


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def state(flow: Flow) -> State:
    return flow.work.state()


def test_first_next_is_plan_work(flow: Flow) -> None:
    step = flow.next()
    assert (step["stage"], step["step"]) == ("plan", "work")
    assert step["items"] == ["chưa có `work-item`"]
    assert state(flow).pending == {"plan": {}}
    out = flow.ok("next")
    assert out.splitlines()[:3] == ["step: work", "work: %s" % flow.work.name, "stage: plan"]


def test_plan_approved_then_require_work(flow: Flow) -> None:
    flow.to_plan_approved()
    step = flow.next()
    assert (step["stage"], step["step"]) == ("require", "work")
    assert state(flow).pending["require"] == {"work-item": flow.work.version("work-item")}
    # frames for the agent to fill
    assert "- Proposed risk: TODO" in flow.read_draft("requirements.md")
    assert flow.read_draft("open-questions.md").startswith("# Open questions")
    assert flow.judge.calls == ["plan-stage"]


def test_blocking_question_stops_for_human_before_approval(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved(questions=BLOCKING)
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["Q-1"])
    code, out = flow.run("approve", "requirements", answers=["yes"])
    assert code == 1 and "aw answer Q-1" in out
    assert "Q-1" in flow.ok("show")

    flow.ok("answer", "Q-1", answers=["khoá 15 phút", "no", "yes"])
    found = approvals.load(flow.work.path / "approvals.json")[-1]
    assert (found.kind, found.target, found.extra["differs"]) == ("set", "Q-1", "no")
    assert found.extra["values"] == {"Q-1.Answer": "khoá 15 phút"}
    assert "- Answer: khoá 15 phút" in (flow.work.read("open-questions.md") or "")
    step = flow.next()
    assert (step["step"], step["items"]) == ("human", ["requirements"])
    flow.ok("approve", "requirements", answers=["yes"])
    assert flow.next()["stage"] == "design"


def test_differs_answer_reopens_finished_require(flow: Flow) -> None:
    flow.to_require_done()
    flow.ok("answer", "Q-1", answers=["khoá 30 phút", "yes", "yes"])
    reopened = state(flow).reopen
    assert [(r.stage, r.because, r.by) for r in reopened] == [("require", "Q-1", "human")]
    step = flow.next()
    assert (step["stage"], step["step"]) == ("require", "work"), step
    assert any("mở lại" in i for i in step["items"])
    # the requirements change with the answer, the person approves them again
    flow.draft("requirements.md", REQUIREMENTS.replace("Sau 5 lần sai", "Sau 5 lần sai (khoá 30 phút)"))
    flow.ok("save", "requirements.md")
    assert flow.next()["items"] == ["requirements"]
    flow.ok("approve", "requirements", answers=["yes"])
    assert flow.next()["stage"] == "design"
    assert state(flow).reopen == []


def test_reopened_stage_stays_open_while_nothing_changed(flow: Flow) -> None:
    """R8: done again with the same version and no newer approval is not done."""
    flow.to_require_done()
    flow.ok("reopen", "require", "--because", "Q-1", "đổi", "ý", answers=["yes"])
    for _ in range(2):
        step = flow.next()
        assert (step["stage"], step["step"]) == ("require", "work")
    # a newer approval of the same version closes it
    flow.ok("approve", "requirements", answers=["yes"])
    assert flow.next()["stage"] == "design"
    assert state(flow).reopen == []


def test_edit_after_approval_asks_again_showing_only_changed_parts(flow: Flow) -> None:
    flow.to_require_done()
    flow.draft("requirements.md", EDITED)
    flow.ok("save", "requirements.md")
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["requirements"])
    shown = flow.ok("show")
    assert "Duyệt lại" in shown
    assert "phần `REQ-1`" in shown and "liên tiếp" in shown
    assert "phần `Out of scope`" not in shown and "`Out of scope`" in shown  # kept, listed only
    out = flow.ok("approve", "requirements", answers=["yes"])
    assert "phần `REQ-1`" in out and "phần `head`" not in out


def test_three_failing_versions_give_stuck_and_continue_resets(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved()
    flow.judge.fail = ["CAP-require-02"]
    kinds = []
    for n in range(3):
        if n:
            flow.draft("requirements.md", REQUIREMENTS.replace("lần sai thứ 5", "lần sai thứ 5%s" % ("!" * n)))
            flow.ok("save", "requirements.md")
        step = flow.next()
        kinds.append(step["step"])
        assert state(flow).failures["CAP-require-02"]["count"] == n + 1
    assert kinds == ["fix", "fix", "stuck"]
    assert flow.next()["step"] == "stuck"
    code, out = flow.run("continue", answers=["no"])
    assert code == 1 and state(flow).failures
    assert flow.run("continue", answers=[], interactive=False)[0] == 1
    flow.ok("continue", answers=["yes"])
    assert flow.next()["step"] == "fix"
    assert state(flow).failures["CAP-require-02"]["count"] == 1


def test_repeated_next_without_change_does_not_count(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved()
    flow.judge.fail = ["CAP-require-05"]
    for _ in range(4):
        assert flow.next()["step"] == "fix"
    assert state(flow).failures["CAP-require-05"]["count"] == 1
    # the judgement in force is not asked for again
    assert flow.judge.calls == ["plan-stage", "require-stage"]


def test_fixed_finding_forgets_its_count(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved()
    flow.judge.fail = ["CAP-require-05"]
    assert flow.next()["step"] == "fix"
    flow.judge.fail = []
    flow.draft("requirements.md", EDITED)
    flow.ok("save", "requirements.md")
    assert flow.next()["step"] == "human"
    assert state(flow).failures == {}


def test_waiting_for_the_person_never_counts(flow: Flow) -> None:
    flow.to_plan_saved()
    for _ in range(4):
        assert flow.next()["step"] == "human"
    assert state(flow).failures == {}


def test_agent_cannot_reopen_forward(flow: Flow) -> None:
    code, out = flow.run("reopen", "require", "--because", "Q-1", "lý", "do", interactive=False)
    assert code == 1 and "stage đứng trước" in out
    assert flow.run("reopen", "plan", "--because", "Q-1", "x", interactive=False)[0] == 1
    flow.to_plan_approved()
    # a console where nobody types `yes` is the agent too
    assert flow.run("reopen", "require", "--because", "Q-1", "x", answers=["no"])[0] == 1
    flow.ok("reopen", "plan", "--because", "Q-1", "nguồn", "thiếu", answers=["no"])
    assert [(r.stage, r.by) for r in state(flow).reopen] == [("plan", "agent")]
    assert flow.next()["stage"] == "plan"


def test_reopen_plan_new_source_makes_require_work_again(flow: Flow) -> None:
    flow.to_require_done()
    flow.ok("reopen", "plan", "--because", "Q-1", "thêm", "nguồn", answers=["yes"])
    step = flow.next()
    assert (step["stage"], step["step"]) == ("plan", "work")
    flow.ok("source", "add", flow.work.name, answers=["Khoá 30 phút thì mở lại.", "."])
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("plan", "human", ["work-item"])
    out = flow.ok("approve", "work-item", answers=["yes"])
    assert "sources/2.md" in out and "phần `Sources`" in out and "sources/1.md`" in out.split("giữ nguyên")[1]
    step = flow.next()
    assert (step["stage"], step["step"]) == ("require", "work"), step
    assert "work-item" in step["items"][0]
    assert state(flow).reopen == []


def test_after_require_next_hands_out_design(flow: Flow) -> None:
    flow.to_require_done()
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("design", "work", ["chưa có `design`"])
    assert "## Existing code" in flow.read_draft("design.md")
    assert state(flow).pending["design"]["requirements"] == flow.work.version("requirements")
    out = flow.ok("next")
    assert "CAP-design-01" in out and "## Việc rủi ro cao" not in out


def test_unapproved_declaration_stops_for_human(
    repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_declaration(repo, declaration_text())
    repo.commit(["aw/repo.md"], "lời khai chưa duyệt")
    flow = Flow(repo, monkeypatch, capsys)
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("plan", "human", ["declaration"])
    assert "aw approve declaration" in flow.ok("next")


def test_fresh_process_resumes_from_files_only(flow: Flow) -> None:
    flow.to_plan_saved()
    first = flow.next()
    shutil.rmtree(str(flow.tree / ".aw"))
    assert flow.next() == first
    flow.ok("approve", "work-item", answers=["yes"])
    first = flow.next()
    shutil.rmtree(str(flow.tree / ".aw"))
    assert flow.next() == first
    assert (first["stage"], first["step"]) == ("require", "work")


def test_judge_without_command_result_is_a_session(flow: Flow) -> None:
    flow.judge.broken = True
    flow.to_plan_saved()
    step = flow.next()
    assert (step["step"], step["items"]) == ("session", ["plan-stage"])
    out = flow.ok("next")
    assert "plan-stage.result.json" in out and "aw save" in out


def test_an_open_session_is_waited_for_until_the_person_says_go_on(flow: Flow) -> None:
    """D-209 (seen in D-206): with a session asked for, every `aw next` ran the command again, and an answer of it
    threw away what the session was doing. Now the step stays `session`; `aw continue` gives the pass back."""
    flow.judge.broken = True
    flow.to_plan_saved()
    assert flow.next()["step"] == "session"
    flow.judge.broken = False  # from now on the command could answer
    asked = list(flow.judge.calls)
    for _ in range(2):
        step = flow.next()
        assert (step["step"], step["items"]) == ("session", ["plan-stage"]), step
    assert flow.judge.calls == asked
    out = flow.ok("next")
    assert "plan-stage.result.json" in out and "aw continue" in out
    assert flow.run("continue", answers=[], interactive=False)[0] == 1  # only the person
    assert flow.run("continue", answers=["no"])[0] == 1
    assert flow.next()["step"] == "session"
    flow.ok("continue", answers=["yes"])
    assert (flow.next()["step"], len(flow.judge.calls)) == ("human", len(asked) + 1)


def test_a_session_asked_about_an_older_version_is_not_waited_for(flow: Flow) -> None:
    flow.judge.broken = True
    flow.to_plan_saved()
    assert flow.next()["step"] == "session"
    flow.judge.broken = False
    flow.draft("work-item.md", str(flow.work.read("work-item.md")).replace("- Job type: feature", "- Job type: docs"))
    flow.ok("save", "work-item.md")
    assert flow.next()["step"] != "session"


def test_approve_refused_when_checks_fail(flow: Flow) -> None:
    assert flow.next()["step"] == "work"
    good = flow.item_draft()
    flow.draft("work-item.md", flow.item_draft(job="khác"))
    flow.draft("sources/1.md", "Một câu.\n")
    flow.ok("save", "work-item.md")
    code, out = flow.run("approve", "work-item", answers=["yes"])
    assert code == 1 and "CAP-plan-01" in out
    assert not (flow.work.path / "approvals.json").exists()
    assert flow.next()["step"] == "fix"
    # a judge that fails stops it too
    flow.draft("work-item.md", good)
    flow.ok("save", "work-item.md")
    flow.judge.fail = ["CAP-plan-02"]
    assert flow.next()["step"] == "fix"
    code, out = flow.run("approve", "work-item", answers=["yes"])
    assert code == 1 and "CAP-plan-02" in out


def test_next_json_shape(flow: Flow) -> None:
    code, out = flow.run("next", "--json")
    assert code == 0
    data = json.loads(out)
    assert sorted(data) == ["format", "items", "stage", "step", "warnings", "work"]
    assert data["format"] == 1 and data["work"] == flow.work.name
    assert isinstance(data["warnings"], list)  # what the text prints under "Báo sớm (chưa chặn)"
    code, out = flow.run("status", "--json")
    assert code == 0
    assert [json.loads(line) for line in out.splitlines()] == [{k: v for k, v in data.items() if k != "warnings"}]


def test_post_findings_that_are_not_person_items_give_stuck(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    """A post checker the agent must satisfy counts like a pre check or a judge: `Failure limit` tries
    on new versions end in `stuck`, and the person's waiting between them does not reset the count."""
    flow.to_plan_saved()
    real = registry.run

    def run(stage: str, phase: str, ctx: object) -> object:
        blocking, warned = real(stage, phase, ctx)  # type: ignore[arg-type]
        if stage == "plan" and phase == registry.POST:
            blocking = [*blocking, Finding("INV-999", "một lỗi chỉ lộ ra sau khi người duyệt")]
        return blocking, warned

    monkeypatch.setattr(registry, "run", run)
    kinds = []
    for n in range(3):
        if n:
            flow.ok("source", "add", flow.work.name, answers=["Thêm lần %d." % n, "."])
        assert flow.next()["step"] == "human"
        flow.ok("approve", "work-item", answers=["yes"])
        step = flow.next()
        kinds.append(step["step"])
        assert state(flow).failures["INV-999"]["count"] == n + 1
        assert step["items"] == ["INV-999: một lỗi chỉ lộ ra sau khi người duyệt"] or "INV-999" in step["items"][0]
    assert kinds == ["fix", "fix", "stuck"]
    assert flow.next()["step"] == "stuck"
    flow.ok("continue", answers=["yes"])
    assert flow.next()["step"] == "fix"
    assert state(flow).failures["INV-999"]["count"] == 1


def commits_since(flow: Flow, before: str) -> int:
    return len(flow.git.run("rev-list", "%s..HEAD" % before).split())


def test_answer_and_its_reopen_land_in_one_commit(flow: Flow) -> None:
    flow.to_require_done()
    before = flow.git.head("HEAD") or ""
    flow.ok("answer", "Q-1", answers=["khoá 30 phút", "yes", "yes"])
    assert commits_since(flow, before) == 1
    changed = flow.git.run("show", "--name-only", "--format=", "HEAD").split()
    assert sorted(p.rsplit("/", 1)[1] for p in changed) == ["approvals.json", "open-questions.md", "state.json"]
    assert [(r.stage, r.because, r.by) for r in state(flow).reopen] == [("require", "Q-1", "human")]
    assert flow.git.dirty() == []


def test_answer_that_does_not_differ_does_not_reopen_finished_require(flow: Flow) -> None:
    flow.to_require_done()
    before = flow.git.head("HEAD") or ""
    flow.ok("answer", "Q-1", answers=["khoá 15 phút", "no", "yes"])
    assert commits_since(flow, before) == 1
    assert state(flow).reopen == []
