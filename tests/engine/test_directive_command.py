"""`aw directive`: the agent says what the words of the person are, and follows them (SP10b Task 3, spec SP10 §5.4)."""

from __future__ import annotations

import json

import pytest

from aw import commands, directives, judge, loop, pending
from aw.checks import approval_problem
from aw.git import Git
from aw.pointers import resolve

from .checks_data import NAME
from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401
from .test_directives import SAID, edit, finish, item, status, word
from .test_judge import STAGE
from .test_loop_verify import at_verify  # noqa: F401
from .verify_flow import VerifyFlow


def say(flow: Flow, words: str) -> str:
    return "DIR-%d" % directives.add(flow.work, words)


def refused(flow: Flow, *argv: str) -> str:
    code, out = flow.run("directive", *argv)
    assert code == 1, out
    return out


def test_a_change_without_an_item_is_refused(at_implement: Flow) -> None:
    say(at_implement, SAID)
    assert "--on" in refused(at_implement, "DIR-1", "change")
    assert "không có mục `REQ-9`" in refused(at_implement, "DIR-1", "change", "--on", "REQ-9")
    assert "`--on` chỉ đi cùng" in refused(at_implement, "DIR-1", "question", "--on", "REQ-1")
    assert "loại phải là" in refused(at_implement, "DIR-1", "đổi")
    assert status(at_implement) == "new"
    said = at_implement.ok("directive", "DIR-1", "change", "--on", "REQ-1,", "DEC-1")
    assert item(at_implement).fields["On"] == "REQ-1, DEC-1" and "aw next" in said


def test_a_question_leaves_the_code_of_the_package_as_it_was(at_implement: Flow) -> None:
    edit(at_implement, "liên tiếp", "liền nhau")
    assert at_implement.next()["items"] == ["requirements"]

    def code() -> str:
        ctx = commands.build(at_implement.work)
        found = pending.current(ctx, loop.peek(lambda: ctx))
        assert found is not None and found.code
        return found.code

    before, marks = code(), len(commands.build(at_implement.work).records)
    for words, kind in (("cái này tính cả tài khoản dịch vụ à", "question"), ("làm thêm trang quản trị luôn", "new-work")):
        said = at_implement.ok("directive", say(at_implement, words), kind)
        assert "không đổi gì" in said
        assert at_implement.next()["items"] == ["requirements"]
    assert code() == before and len(commands.build(at_implement.work).records) == marks


def test_a_source_keeps_the_words_and_asks_for_the_scope_again(at_implement: Flow) -> None:
    words = "tài khoản dịch vụ\n\nthì không khoá"
    said = at_implement.ok("directive", say(at_implement, words), "source")
    ctx = commands.build(at_implement.work)
    number = max(ctx.source_numbers())
    assert "nguồn %d" % number in said
    text = at_implement.work.read("sources/%d.md" % number) or ""
    assert "tài khoản dịch vụ" in text and "thì không khoá" in text
    assert approval_problem(ctx, "work-item") is not None and status(at_implement) == "done"
    assert at_implement.next()["stage"] == "plan"


def test_a_pause_said_in_other_words_rests_the_work(at_implement: Flow) -> None:
    at_implement.ok("directive", say(at_implement, "để đấy đã, tuần sau tính"), "pause")
    assert at_implement.next()["step"] == "paused"
    assert directives.paused(commands.build(at_implement.work)) == "để đấy đã, tuần sau tính"


def test_a_change_that_undoes_no_finished_task_goes_on_at_once(at_implement: Flow) -> None:
    finish(at_implement, "TSK-1")  # serves REQ-1; the plan touches no other need
    at_implement.ok("directive", say(at_implement, "task 2 chỉ cần sửa một file"), "change", "--on", "TSK-2")
    step = at_implement.next()
    assert (step["stage"], step["step"]) == ("breakdown", "work"), step


def test_a_change_that_does_waits_for_the_person(at_implement: Flow) -> None:
    finish(at_implement, "TSK-1")
    said = at_implement.ok("directive", say(at_implement, SAID), "change", "--on", "REQ-1")
    assert "TSK-1" in said and "chờ người" in said
    assert at_implement.next()["step"] == "human"
    assert "chờ người" in at_implement.ok("directive", say(at_implement, "thôi huỷ đi"), "cancel")


def test_the_objection_is_kept_once(at_implement: Flow) -> None:
    but = "Khoá theo IP đang chặn hai đợt dò mật khẩu; bỏ nó thì phải có giới hạn khác."
    at_implement.ok("directive", say(at_implement, SAID), "change", "--on", "REQ-1", "--but", but)
    assert item(at_implement).fields["Objection"] == but
    assert "đã xếp loại" in refused(at_implement, "DIR-1", "change", "--on", "REQ-1", "--but", "Tôi vẫn thấy không nên.")
    assert item(at_implement).fields["Objection"] == but


def test_the_package_shows_the_words_and_what_they_may_be(at_implement: Flow) -> None:
    say(at_implement, "bỏ khoá theo IP,\nchỉ khoá theo *tài khoản*")
    out = at_implement.ok("next")
    assert out.startswith("step: directive\n")
    assert "> bỏ khoá theo IP,\n> chỉ khoá theo *tài khoản*\n" in out
    for kind in ("question", "change", "source", "pause", "cancel", "new-work"):
        assert "`%s`" % kind in out, kind
    assert "aw directive DIR-1 change --on" in out and "--but" in out
    assert "Không chắc là hỏi hay đổi thì chọn đổi: người còn thấy trước và sau." in out
    for there in ("`REQ-1`", "`DEC-1`", "`DES-1`", "`TSK-1`", "`TSK-2`", "`work-item`", "`task-plan`"):
        assert there in out, there
    assert "## Capabilities" not in out  # nothing of the stage: that work comes after


def test_an_older_change_still_being_made_is_shown_beside_the_new_words(at_implement: Flow) -> None:
    at_implement.ok("directive", say(at_implement, SAID), "change", "--on", "REQ-1")
    say(at_implement, "thôi giữ lại khoá theo IP")
    out = at_implement.ok("next")
    assert "DIR-1" in out and SAID in out and "theo lời sau" in out


def test_before_there_are_requirements_the_package_leans_to_a_source(
    judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    flow = Flow(judged_repo, monkeypatch, capsys)
    flow.to_plan_approved()
    say(flow, "tài khoản dịch vụ thì không khoá")
    assert "chưa có yêu cầu nào" in flow.ok("next")
    assert "không có `REQ-1`" in refused(flow, "DIR-1", "change", "--on", "REQ-1")


def test_the_work_package_says_how_to_follow_the_words(at_implement: Flow) -> None:
    at_implement.ok("directive", say(at_implement, SAID), "change", "--on", "REQ-1")
    at_implement.ok("directive", say(at_implement, "thôi giữ lại khoá theo IP"), "change", "--on", "REQ-1")
    out = at_implement.ok("next")
    assert out.startswith("step: work\n") and "stage: require" in out
    assert out.index("> " + SAID) < out.index("> thôi giữ lại khoá theo IP")
    assert "chỉ sửa mục bị đụng" in out and "trỏ thêm tới `DIR-n`" in out and "theo lời sau" in out


def test_of_two_that_disagree_the_judge_sees_both_in_order(at_implement: Flow) -> None:
    assert "## Chỉ đạo" not in judge.package(commands.build(at_implement.work), STAGE)
    for words in (SAID, "thôi giữ lại khoá theo IP"):
        at_implement.ok("directive", say(at_implement, words), "change", "--on", "REQ-1")
    at_implement.ok("directive", say(at_implement, "đổi cả tên lớp nữa"), "change", "--on", "DEC-1")
    at_implement.ok("directive", say(at_implement, "bỏ hết đi"), "change", "--on", "REQ-1")
    word(at_implement, "reject", "DIR-4")  # the person took it back
    edit(at_implement, "Sources: src:1.1, Q-1", "Sources: src:1.1, DIR-1, DIR-2")
    text = judge.package(commands.build(at_implement.work), STAGE)
    assert text.index(SAID) < text.index("thôi giữ lại khoá theo IP") < text.index("## Capabilities")
    assert "tên lớp" not in text and "bỏ hết đi" not in text
    assert "theo lời sau" in text and "`CAP-require-05`" in text
    assert resolve("DIR-2", commands.build(at_implement.work)) is None


def test_words_at_verify_go_back_to_require(at_verify: VerifyFlow) -> None:
    flow = at_verify.flow
    assert loop.peek(commands.factory(flow.work)).stage == "verify"
    flow.ok("directive", say(flow, SAID), "change", "--on", "REQ-1")
    step = loop.peek(commands.factory(flow.work))
    assert (step.stage, step.kind, step.items) == ("verify", "human", ["DIR-1"])  # every task is finished
    word(flow, "confirm")
    step = loop.peek(commands.factory(flow.work))
    assert (step.stage, step.kind) == ("require", "work")


def test_the_log_has_the_code_and_the_kind_but_no_word(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AW_LOG")
    say(at_implement, SAID)
    at_implement.next()
    at_implement.ok("directive", "DIR-1", "change", "--on", "REQ-1", "--but", "Khoá theo IP đang chặn dò mật khẩu.")
    at_implement.next()
    text = (at_implement.repo.root / ".aw" / "log" / (NAME + ".jsonl")).read_text(encoding="utf-8")
    called = [line for line in map(json.loads, text.splitlines()) if str(line.get("name", "")).startswith("directive")]
    assert [(line["name"], line["codes"]) for line in called] == [("directive change", ["DIR-1"])]
    assert "IP" not in text and "mật khẩu" not in text


@pytest.mark.parametrize("ends", [False, True])
def test_a_refused_command_leaves_no_word_in_the_log(at_implement: Flow, monkeypatch: pytest.MonkeyPatch, ends: bool) -> None:
    """What the engine refuses is kept in the log as it was said (`journal.refused`), and people send that log."""
    monkeypatch.delenv("AW_LOG")
    work = at_implement.work
    if ends:
        directives.classify(work, "DIR-%d" % directives.add(work, "huỷ việc: khách Bánh Mì chưa trả tiền"), "cancel", [], "")
        word(at_implement, "confirm")
    else:
        directives.pause(work, "khách Bánh Mì chưa trả tiền")
    at_implement.draft("task-plan.md", work.read("task-plan.md") or "")
    for argv in (("save", "task-plan.md"), ("task", "start"), ("sync",)):
        code, out = at_implement.run(*argv)
        assert code == 1 and "Dừng lại" in out and "Bánh Mì" not in out, out
    at_implement.next()
    text = (at_implement.repo.root / ".aw" / "log" / (NAME + ".jsonl")).read_text(encoding="utf-8")
    assert "Bánh Mì" not in text


def test_after_the_merge_there_is_nothing_to_direct(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    say(at_implement, SAID)
    monkeypatch.setattr(loop, "is_merged", lambda ctx, fetch=True: True)
    assert "đã merge" in refused(at_implement, "DIR-1", "source")
    assert len(commands.build(at_implement.work).source_numbers()) == 1
