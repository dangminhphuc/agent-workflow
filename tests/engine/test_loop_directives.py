"""The run loop and the words of the person (SP10b Task 2, spec SP10 §5.4): they come before anything else is handed out."""

from __future__ import annotations

import re
from typing import Any, Dict

import pytest

from aw import cli, commands, directives, gate, guard, home, loop
from aw.checks import approval_problem

from .checks_data import NAME
from .deploy_data import Deploy
from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401
from .test_directives import SAID, edit, finish, word
from .test_loop_deploy import at_deploy  # noqa: F401


def peek(flow: Flow) -> loop.Step:
    return loop.peek(commands.factory(flow.work))


def change(flow: Flow, *on: str, said: str = SAID) -> str:
    """The person said `said`, and the agent takes it for a change of `on`."""
    ident = "DIR-%d" % directives.add(flow.work, said)
    directives.classify(flow.work, ident, "change", list(on), "")
    return ident


@pytest.mark.parametrize("before", ["work", "fix", "human"])
def test_nothing_else_is_handed_out_before_the_words(at_implement: Flow, before: str) -> None:
    if before == "fix":
        edit(at_implement, "Sources: src:1.1, Q-1", "Sources: src:1.9")
    elif before == "human":
        edit(at_implement, "liên tiếp", "liền nhau")
    was = at_implement.next()
    assert was["step"] == before
    directives.add(at_implement.work, SAID)
    for step in (peek(at_implement), loop.next_step(commands.factory(at_implement.work))):
        assert (step.kind, step.items, step.stage) == ("directive", ["DIR-1"], was["stage"])
    directives.classify(at_implement.work, "DIR-1", "question", [], "")
    again = at_implement.next()
    assert (again["step"], again["stage"], again["items"]) == (before, was["stage"], was["items"])


def test_the_newer_words_are_read_before_the_older_are_followed(at_implement: Flow) -> None:
    change(at_implement, "REQ-1")
    directives.add(at_implement.work, "thôi giữ lại khoá theo IP")
    assert peek(at_implement).items == ["DIR-2"]


def test_changed_words_come_back_as_work_at_the_earliest_stage(at_implement: Flow) -> None:
    assert at_implement.next()["stage"] == "implement"
    change(at_implement, "REQ-1", said="bỏ khoá theo IP,\nchỉ khoá theo tài khoản")
    step = at_implement.next()
    assert (step["stage"], step["step"]) == ("require", "work")
    assert step["items"] == ["người đổi ý (DIR-1): “bỏ khoá theo IP, chỉ khoá theo tài khoản”; đụng REQ-1"]
    edit(at_implement, "liên tiếp", "liền nhau")
    step = at_implement.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["requirements"])


def test_long_words_are_cut_in_the_reason_and_say_where_the_rest_is(at_implement: Flow) -> None:
    change(at_implement, "REQ-1", said="bỏ khoá " + "x " * 900)
    said = at_implement.next()["items"][0]
    assert len(said) < 700 and "docs/aw/%s/directives.md" % NAME in said


def test_a_change_on_two_artifacts_is_done_in_order(at_implement: Flow) -> None:
    change(at_implement, "REQ-1", "DEC-1")
    step = at_implement.next()
    assert step["stage"] == "require" and step["items"][0].endswith("đụng REQ-1")
    edit(at_implement, "liên tiếp", "liền nhau")
    at_implement.next()
    at_implement.ok("approve", "requirements", answers=["yes"])
    step = at_implement.next()
    assert step["stage"] == "design" and any(i.endswith("đụng DEC-1") for i in step["items"]), step
    at_implement.draft("design.md", (at_implement.work.read("design.md") or "").rstrip("\n") + "\n\nThêm một câu.\n")
    at_implement.ok("save", "design.md")
    assert directives.opened(commands.build(at_implement.work)) is None


def test_a_change_that_undoes_finished_tasks_waits_for_the_person(at_implement: Flow) -> None:
    finish(at_implement, "TSK-1")
    change(at_implement, "REQ-1")
    step = at_implement.next()
    assert (step["step"], step["items"]) == ("human", ["DIR-1"]) and "TSK-1" in peek(at_implement).text, step
    word(at_implement, "confirm")
    assert at_implement.next()["step"] == "work"
    word(at_implement, "reject")
    assert at_implement.next()["stage"] == "implement"


def test_a_paused_work_says_so_in_a_new_session(at_implement: Flow) -> None:
    where = at_implement.next()["stage"]
    directives.pause(at_implement.work, "dừng đã, tuần sau tính")
    for _ in range(2):  # nothing of it is kept in a session
        step = at_implement.next()
        assert (step["step"], step["stage"]) == ("paused", where) and "dừng đã, tuần sau tính" in peek(at_implement).text, step
        assert "/aw tiếp" in peek(at_implement).text
    assert "tạm dừng" in at_implement.ok("status")
    assert "tuần sau tính" in at_implement.ok("show")
    assert directives.resume(at_implement.work) and not directives.resume(at_implement.work)
    assert at_implement.next()["step"] == "work"


def test_pausing_changes_no_version_and_no_approval(at_implement: Flow) -> None:
    def stands() -> Dict[str, Any]:
        ctx = commands.build(at_implement.work)
        artifacts = ("work-item", "requirements", "design", "task-plan")
        return {a: (ctx.work.version(a), approval_problem(ctx, a) if a != "task-plan" else None) for a in artifacts}

    before = stands()
    directives.pause(at_implement.work, "dừng")
    at_implement.next()
    assert stands() == before
    directives.resume(at_implement.work)
    assert stands() == before


def test_words_come_before_the_pause_is_over(at_implement: Flow) -> None:
    """A work that rests asks nothing of anybody: the words are read once it goes on."""
    directives.add(at_implement.work, SAID)
    directives.pause(at_implement.work, "dừng")
    assert peek(at_implement).kind == "paused"
    directives.resume(at_implement.work)
    assert peek(at_implement).kind == "directive"


def cancel(flow: Flow) -> None:
    ident = "DIR-%d" % directives.add(flow.work, "huỷ việc: khách không cần nữa")
    directives.classify(flow.work, ident, "cancel", [], "")


def test_a_work_is_cancelled_by_the_person_only(at_implement: Flow) -> None:
    cancel(at_implement)
    step = at_implement.next()
    assert (step["step"], step["items"]) == ("human", ["DIR-1"]) and "huỷ" in peek(at_implement).text
    word(at_implement, "reject")
    assert at_implement.next()["step"] == "work"
    word(at_implement, "confirm")
    directives.pause(at_implement.work, "dừng")
    step = at_implement.next()
    assert step["step"] == "cancelled" and "khách không cần nữa" in peek(at_implement).text, step
    assert "đã huỷ" in at_implement.ok("status")


def closed(d: Deploy) -> str:
    found = gate.look(d.flow.work, commands.factory(d.flow.work))
    assert not found.open
    return "\n".join(found.problems)


def test_the_gate_is_closed_for_a_cancelled_work(at_deploy: Deploy) -> None:
    assert at_deploy.to_gate().items == ["merge"]  # all else is met
    work = at_deploy.flow.work
    directives.add(work, "khoan, bỏ phần khoá theo IP")
    assert "lời" in closed(at_deploy)
    directives.classify(work, "DIR-1", "question", [], "")
    assert gate.look(work, commands.factory(work)).open
    directives.pause(work, "dừng")
    assert "tạm dừng" in closed(at_deploy)
    directives.resume(work)
    directives.add(work, "huỷ việc: khách không cần nữa")
    directives.classify(work, "DIR-2", "cancel", [], "")
    assert "DIR-2" in closed(at_deploy)
    word(at_deploy.flow, "confirm", "DIR-2")
    assert "huỷ" in closed(at_deploy)


def test_words_said_before_a_merge_do_not_hold_what_follows_it(at_deploy: Deploy) -> None:
    """The person merged by hand all the same: what is on the target is watched, nothing before it is done again."""
    at_deploy.to_gate()
    at_deploy.merge_ff()
    work = at_deploy.flow.work
    change(at_deploy.flow, "REQ-1")
    directives.add(work, "à khoan")
    directives.pause(work, "dừng")
    assert at_deploy.step().kind == "done"


def test_every_kind_of_step_has_words_everywhere() -> None:
    assert set(loop.SAID) < set(loop.KINDS)
    for kind in loop.SAID:
        assert kind in home._TURNS and cli._WHO[kind] and guard.HELD[kind]
        why = gate._why(loop.Step("deploy", kind, ["DIR-1"], "x"))
        assert not re.search(r"chờ agent: ", why[0])
        assert not gate._passed(loop.Step("deploy", kind, ["merge"])) and not gate._passed(loop.Step("operate", kind))

