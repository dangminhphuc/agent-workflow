"""Words that ask for a change, where nothing has to change (SP10b): two that go against each other, one that touches less
than the agent took it for, one the artifact already does. The agent says so by saving the artifact as it is."""

from __future__ import annotations

from typing import List

from aw import commands, directives
from aw.checks import approval_problem
from aw.pending import render

from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401
from .test_directives import edit, finish, item, status
from .test_loop_directives import peek
from .test_person import send
from .test_person_directives import ends, marks, package, read, waits

DROP, KEEP = "bỏ khoá theo IP đi", "thôi, cứ giữ khoá theo IP"


def save_again(flow: Flow, name: str) -> str:
    flow.draft(name, flow.work.read(name) or "")
    return flow.ok("save", name)


def both(flow: Flow, on: str) -> None:
    send(flow, "aw", DROP)
    read(flow, "change", on)
    send(flow, "aw", KEEP)
    read(flow, "change", on, ident="DIR-2")


def kinds(flow: Flow) -> List[str]:
    step = peek(flow)
    return [step.stage, step.kind, *step.items]


def test_two_that_go_against_each_other_end_in_one_question(at_implement: Flow) -> None:
    both(at_implement, "REQ-1")
    assert at_implement.next()["step"] == "work"
    before = at_implement.work.version("requirements")
    assert "giữ nguyên" in save_again(at_implement, "requirements.md")
    assert at_implement.work.version("requirements") == before
    assert at_implement.next()["step"] == "human" and peek(at_implement).items == ["DIR-2"]
    text = render(package(at_implement))
    for line in (
        "CHỜ BẠN DUYỆT · giữ nguyên như đang có",
        "  lời bạn       “%s”" % KEEP,
        "  lời trước     “%s” (DIR-1)" % DROP,
        "  tôi hiểu      nói về REQ-1",
        "  kết quả       không đổi chữ nào: agent thấy bản đang có đã đúng ý bạn",
        "  /aw-approve                   đúng, giữ nguyên",
        "  /aw DIR-2 <phải đổi gì>       chưa đúng, agent phải sửa",
    ):
        assert line + "\n" in text, text
    assert "/aw-reject" not in text
    send(at_implement, "aw")
    assert send(at_implement, "aw-approve").go_on
    assert marks(at_implement)[-1] == ("confirm", "DIR-2")
    assert [status(at_implement, i) for i in ("DIR-1", "DIR-2")] == ["done", "done"]
    assert approval_problem(commands.build(at_implement.work), "requirements") is None
    assert at_implement.next()["stage"] == "implement"  # nothing was done over


def test_the_person_says_it_has_to_change_after_all(at_implement: Flow) -> None:
    send(at_implement, "aw", DROP)
    read(at_implement, "change", "REQ-1")
    save_again(at_implement, "requirements.md")
    found = send(at_implement, "aw", "DIR-1 phải bỏ thật, câu đó vẫn còn chữ IP")
    assert found.go_on and "không hiểu là" not in found.text, found
    read(at_implement, "change", "REQ-1")  # it was read right: what came of it was not
    assert status(at_implement) == "doing" and at_implement.next()["step"] == "work"
    save_again(at_implement, "requirements.md")
    assert status(at_implement) == "ask"  # and it is asked again, as often as the agent says so
    found = send(at_implement, "aw-reject", "vẫn phải sửa")
    assert found.go_on and status(at_implement) == "new", found
    assert directives.words(item(at_implement)).endswith("vẫn phải sửa")


def test_the_terminal_says_the_same(at_implement: Flow) -> None:
    send(at_implement, "aw", DROP)
    read(at_implement, "change", "REQ-1")
    save_again(at_implement, "requirements.md")
    assert "aw confirm DIR-1" in at_implement.ok("show") and "aw reject DIR-1 <phải đổi gì>" in at_implement.ok("show")
    out = at_implement.ok("confirm", "DIR-1", answers=["yes"])
    assert "giữ nguyên" in out and status(at_implement) == "done"


def test_finished_tasks_are_not_done_over_when_nothing_changes(at_implement: Flow) -> None:
    finish(at_implement, "TSK-1")
    both(at_implement, "REQ-1")
    text = render(package(at_implement))
    assert "  lời khác      “%s” (DIR-2) cũng đụng REQ-1\n" % KEEP in text, text
    for ident in ("DIR-1", "DIR-2"):
        at_implement.ok("confirm", ident, answers=["yes"])
    save_again(at_implement, "requirements.md")
    assert kinds(at_implement)[1:] == ["human", "DIR-2"]
    at_implement.ok("confirm", "DIR-2", answers=["yes"])
    ctx = commands.build(at_implement.work)
    assert ctx.state.other["tasks"]["TSK-1"]["status"] == "done" and peek(at_implement).stage == "implement"


def test_what_was_changed_is_seen_there_and_the_rest_is_told_once(at_implement: Flow) -> None:
    """`--on` was too wide: the requirement changed, the design did not have to."""
    send(at_implement, "aw", DROP)
    read(at_implement, "change", "REQ-1", "DEC-1")
    ends(at_implement)  # told what it was taken for
    edit(at_implement, "liên tiếp", "liền nhau")
    assert at_implement.next()["step"] == "human"  # judged
    at_implement.ok("approve", "requirements", answers=["yes"])
    assert status(at_implement) == "doing" and at_implement.next()["stage"] == "design"
    save_again(at_implement, "design.md")
    assert status(at_implement) == "done"
    screen = waits(at_implement)
    last = "```text\n%s\n```" % render(screen) if screen is not None else "xong"
    told = ends(at_implement, last)
    line = "aw · theo lời bạn (DIR-1), agent giữ nguyên thiết kế: thấy không phải đổi gì ở đó. Không đúng thì gõ: /aw <phải đổi gì>"
    assert told is not None and line in told.text, told
    again = ends(at_implement, last)
    assert again is None or line not in again.text


def test_a_plan_that_changed_alone_does_not_answer_for_the_requirement(at_implement: Flow) -> None:
    """The person never sees the plan on its own, so they are asked about what stayed."""
    send(at_implement, "aw", DROP)
    read(at_implement, "change", "REQ-1", "TSK-1")
    save_again(at_implement, "requirements.md")
    assert status(at_implement) == "doing"
    text = (at_implement.work.read("task-plan.md") or "").replace("## TSK-1 — ", "## TSK-1 — Sửa: ")
    at_implement.draft("task-plan.md", text)
    at_implement.ok("save", "task-plan.md")
    assert status(at_implement) == "ask"
    shown = render(package(at_implement))
    assert "  đã sửa        kế hoạch task\n" in shown
    told = ends(at_implement, "```text\n%s\n```" % shown)
    assert told is None or "giữ nguyên" not in told.text, told  # they are asked: not said a second time


def test_newer_words_settle_what_was_asked_of_the_older(at_implement: Flow) -> None:
    send(at_implement, "aw", DROP)
    read(at_implement, "change", "REQ-1")
    save_again(at_implement, "requirements.md")
    assert status(at_implement) == "ask"
    send(at_implement, "aw", "khoá sau ba lần thôi nhé")
    read(at_implement, "change", "REQ-1", ident="DIR-2")
    assert status(at_implement) == "done" and at_implement.next()["step"] == "work"
    edit(at_implement, "liên tiếp", "liền nhau")
    assert status(at_implement, "DIR-2") == "done"


def test_a_rule_does_not_answer_for_the_person(at_implement: Flow) -> None:
    """What they agreed to keep no longer takes the artifact out of what a rule may approve; before that it does."""
    send(at_implement, "aw", DROP)
    read(at_implement, "change", "REQ-1")
    save_again(at_implement, "requirements.md")
    ctx = commands.build(at_implement.work)
    assert [i.id for i in directives.unapproved(ctx, "requirements")] == ["DIR-1"]
    at_implement.ok("confirm", "DIR-1", answers=["yes"])
    assert directives.unapproved(commands.build(at_implement.work), "requirements") == []


def test_the_scope_may_stay_as_it_is_too(at_implement: Flow) -> None:
    send(at_implement, "aw", "phạm vi thế này là đủ, đừng mở rộng thêm")
    read(at_implement, "change", "work-item")
    step = at_implement.next()
    assert (step["stage"], step["step"]) == ("plan", "work")
    assert "giữ nguyên" in at_implement.ok("save", "work-item.md")
    assert kinds(at_implement)[1:] == ["human", "DIR-1"]


def test_the_agent_is_told_how_to_say_so(at_implement: Flow) -> None:
    send(at_implement, "aw", DROP)
    read(at_implement, "change", "REQ-1")
    assert "không phải đổi chữ nào thì lưu lại đúng bản đang có" in at_implement.ok("next")


def test_the_agent_alone_cannot_end_it(at_implement: Flow) -> None:
    send(at_implement, "aw", DROP)
    read(at_implement, "change", "REQ-1")
    save_again(at_implement, "requirements.md")
    assert at_implement.next()["step"] == "human"
    for argv in (("save", "requirements.md"), ("task", "start")):
        code, out = at_implement.run(*argv)
        assert code == 1 and "DIR-1" in out, out
    assert not [r for r in commands.build(at_implement.work).records if r.target == "DIR-1"]
