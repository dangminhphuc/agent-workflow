"""What the person types once the scope is approved: words that become a directive, a pause, a cancelled work, and the
packages that come of them (SP10b Task 4, spec SP10 §5.4)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional, Tuple

import pytest

from aw import commands, directives, guard, loop, pending, person, publish
from aw.checks import approval_problem
from aw.formats.directives import MEANINGS
from aw.git import Git
from aw.pending import Package, render

from .deploy_data import Deploy
from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401
from .test_directives import SAID, TOKEN, edit, finish, item, status
from .test_loop_deploy import at_deploy  # noqa: F401
from .test_loop_directives import peek
from .test_person import send


def waits(flow: Flow) -> Optional[Package]:
    ctx = commands.build(flow.work)
    return pending.current(ctx, loop.peek(lambda: ctx))


def package(flow: Flow) -> Package:
    found = waits(flow)
    assert found is not None
    return found


def ends(flow: Flow, last: str = "xong", again: bool = False) -> Optional[person.Answer]:
    return person.stop(flow.work, last, again, "s1")


def marks(flow: Flow) -> List[Tuple[str, str]]:
    return [(r.kind, r.target) for r in commands.build(flow.work).records]


def read(flow: Flow, kind: str, *on: str, ident: str = "DIR-1", but: str = "") -> None:
    """The agent says what the words are."""
    flow.next()
    flow.ok("directive", ident, kind, *(["--on", ",".join(on)] if on else []), *(["--but", but] if but else []))


# --- words ----------------------------------------------------------------------------------------------


def test_words_after_the_scope_become_a_directive(at_implement: Flow) -> None:
    assert send(at_implement, "aw", SAID) == person.Answer(True, "aw · đã ghi lời bạn (DIR-1). Agent xem nó đụng gì rồi mới làm tiếp.")
    assert directives.words(item(at_implement)) == SAID and status(at_implement) == "new"
    assert at_implement.next()["step"] == "directive"
    assert not at_implement.work.state().person_sources  # no source of theirs: the scope stays as they approved it


@pytest.mark.parametrize("words", ["cái này là gì vậy", "sao lại khoá theo IP?"])
def test_a_question_is_only_for_the_agent(at_implement: Flow, words: str) -> None:
    found = send(at_implement, "aw", words)
    assert found.go_on and "đọc như câu hỏi" in found.text and at_implement.work.read(directives.FILE) is None


def test_two_words_are_only_for_the_agent_without_a_full_stop(at_implement: Flow) -> None:
    found = send(at_implement, "aw", "nhanh lên")
    assert found.go_on and found.text.startswith("aw · chưa ghi:") and "dấu chấm" in found.text
    assert at_implement.work.read(directives.FILE) is None
    assert "DIR-1" in send(at_implement, "aw", "nhanh lên.").text


def test_what_is_masked_in_the_words_is_said(at_implement: Flow) -> None:
    found = send(at_implement, "aw", "bị khoá thì gọi 0912345679 nhé")
    assert found.go_on and "đã che dữ liệu cá nhân" in found.text and "[redacted: pii]" in found.text
    assert "0912345679" not in found.text and "0912345679" not in (at_implement.work.read(directives.FILE) or "")


def test_words_that_look_like_a_secret_are_not_kept_nor_repeated(at_implement: Flow) -> None:
    found = send(at_implement, "aw", "dùng khoá này " + TOKEN)
    assert not found.go_on and TOKEN not in found.text and at_implement.work.read(directives.FILE) is None


def test_in_the_middle_of_a_merge_the_words_only_reach_the_agent(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Git, "merging", lambda self: True)
    found = send(at_implement, "aw", "gỡ xung đột giúp tôi")
    assert found.go_on and "chưa ghi" in found.text and at_implement.work.read(directives.FILE) is None


def test_a_merged_work_takes_no_directive(at_deploy: Deploy) -> None:
    at_deploy.to_gate()
    at_deploy.merge_ff()
    flow = at_deploy.flow
    for words in (SAID, "dừng", "huỷ việc: thôi không cần"):
        assert send(flow, "aw", words) == person.Answer(False, "aw · CHƯA ghi: việc này đã merge. Muốn đổi thì mở việc mới."), words
    assert flow.work.read(directives.FILE) is None


# --- what the words were taken for ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kind, on, told",
    [
        ("question", (), "là câu hỏi, không đổi gì"),
        ("change", ("REQ-1", "DEC-1"), "là đổi ý, đụng REQ-1, DEC-1"),
        ("source", (), "là một nguồn mới của việc"),
        ("pause", (), "là cho việc tạm dừng"),
        ("cancel", (), "là huỷ việc"),
        ("new-work", (), "là một việc khác, không làm ở đây"),
    ],
)
def test_the_person_is_told_what_it_was_taken_for(at_implement: Flow, kind: str, on: Tuple[str, ...], told: str) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, kind, *on)
    screen = waits(at_implement)
    last = "```text\n%s\n```" % render(screen) if screen is not None else "xong"
    found = ends(at_implement, last)
    assert found is not None and found.go_on
    assert found.text == "aw · hiểu lời bạn (DIR-1) %s. Không đúng thì gõ: /aw DIR-1 <nói lại>" % told
    again = ends(at_implement, last)
    assert again is None or "hiểu lời bạn" not in again.text


def test_it_is_told_once_the_turn_really_ends(at_implement: Flow) -> None:
    """The agent is sent back for the package first: what it was taken for is not lost with that."""
    finish(at_implement, "TSK-1")
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    first = ends(at_implement)
    assert first is not None and not first.go_on and "hiểu lời bạn" not in first.text
    second = ends(at_implement, "```text\n%s\n```" % render(package(at_implement)), again=True)
    assert second is not None and second.go_on and "hiểu lời bạn (DIR-1) là đổi ý" in second.text


def test_every_kind_has_words_for_the_person() -> None:
    assert set(person._TAKEN_FOR) == set(MEANINGS)


def test_an_agent_that_stops_without_reading_the_words_is_sent_back_once(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    first = ends(at_implement)
    assert first is not None and not first.go_on and "DIR-1" in first.text and "aw next" in first.text
    second = ends(at_implement, again=True)
    assert second is not None and second.go_on and "chưa đọc" in second.text and "Gõ /aw để" in second.text


def test_ending_the_work_does_not_swallow_what_else_was_to_be_told(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "question")
    send(at_implement, "aw", "huỷ việc")
    found = ends(at_implement, "```text\n%s\n```" % render(package(at_implement)))
    assert found is not None and "(DIR-1) là câu hỏi" in found.text and "DIR-2" not in found.text


def test_a_work_that_rests_lets_the_agent_stop(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    send(at_implement, "aw", "dừng")
    assert ends(at_implement) is None


@pytest.mark.parametrize("words, why", [(SAID, "xếp loại trước"), ("dừng", "tạm dừng"), ("huỷ việc", "đang chờ người")])
def test_the_engine_itself_holds_the_agent(at_implement: Flow, words: str, why: str) -> None:
    """An agent with no hooks is stopped here only."""
    at_implement.ok("task", "start")
    text = at_implement.work.read("task-plan.md") or ""
    send(at_implement, "aw", words)
    at_implement.draft("task-plan.md", text)
    before = at_implement.git.head("HEAD")
    for argv in (
        ("task", "start"), ("task", "done"), ("save", "task-plan.md"), ("sync",), ("redo", "add", "TSK-1", "sai"),
        ("exception", "add", "CAP-implement-05", "nhầm"), ("repro", "test:tests/test_app.py::test_x"), ("rule", "use", "FIND-1 skip: nhỏ"),
    ):
        code, out = at_implement.run(*argv)
        assert code == 1 and why in out, (argv, out)
    assert at_implement.git.head("HEAD") == before


@pytest.mark.parametrize("words", ["rủi ro cao", "REQ-1 khoá sau ba lần", "Q-1 đúng", "cứ viết đi", SAID, "chấp nhận An: ổn"])
def test_a_cancelled_work_takes_nothing_more(at_implement: Flow, words: str) -> None:
    send(at_implement, "aw", "huỷ việc")
    send(at_implement, "aw-approve", package(at_implement).code)
    before = at_implement.git.head("HEAD")
    found = send(at_implement, "aw", words)
    assert found == person.Answer(False, "aw · CHƯA ghi: việc này đã huỷ. Muốn làm tiếp thì gõ /aw tiếp, rồi nói lại.")
    assert at_implement.git.head("HEAD") == before
    assert send(at_implement, "aw", "sao lại huỷ vậy?").go_on  # a question is still for the agent


# --- saying it again ----------------------------------------------------------------------------------------


def test_saying_it_again_has_it_read_again(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "question")
    found = send(at_implement, "aw", "DIR-1 không phải hỏi, tôi muốn đổi thật")
    assert found == person.Answer(True, "aw · đã ghi thêm vào DIR-1; agent đọc lại cả lời.")
    assert directives.words(item(at_implement)) == SAID + "\n\nkhông phải hỏi, tôi muốn đổi thật"
    assert at_implement.next()["step"] == "directive" and status(at_implement) == "new"
    at_implement.ok("directive", "DIR-1", "change", "--on", "REQ-1")
    told = ends(at_implement)
    assert told is not None and told.text == "aw · hiểu lời bạn (DIR-1) là đổi ý, đụng REQ-1. Không đúng thì gõ: /aw DIR-1 <nói lại>"


@pytest.mark.parametrize(
    "kind, on, reading",
    [
        ("change", ("REQ-1", "DEC-1"), "là đổi ý, đụng DEC-1, REQ-1"),
        ("question", (), "là câu hỏi, không đổi gì"),
        ("cancel", (), "là huỷ việc"),
    ],
)
def test_a_detail_may_leave_the_reading_as_it_was_and_the_person_is_told_each_time(
    at_implement: Flow, kind: str, on: Tuple[str, ...], reading: str
) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, kind, *on)

    def told() -> Optional[str]:
        screen = waits(at_implement)
        found = ends(at_implement, "```text\n%s\n```" % render(screen) if screen is not None else "xong")
        return found.text if found is not None else None

    first = told()
    assert first is not None and "vẫn hiểu" not in first
    for more in ("đúng vậy, nhưng giữ cho tài khoản quản trị", "thêm nữa, chỉ áp dụng từ tháng sau"):
        assert "đọc lại cả lời" in send(at_implement, "aw", "DIR-1 " + more).text
        package = at_implement.ok("next")
        assert "người nói lại" in package and "`%s`" % kind in package and all("`%s`" % o in package for o in on), package
        read(at_implement, kind, *sorted(on))  # named in another order: that is no other reading
        assert told() == "aw · vẫn hiểu lời bạn (DIR-1) %s, như trước khi bạn nói lại. Không đúng thì gõ: /aw DIR-1 <nói lại>" % reading
        again = told()
        assert again is None or "hiểu lời bạn" not in again


@pytest.mark.parametrize("kind, on, row", [("change", ("REQ-1",), "đổi REQ-1"), ("cancel", (), "huỷ việc")])
def test_the_package_says_that_the_reading_is_as_it_was(at_implement: Flow, kind: str, on: Tuple[str, ...], row: str) -> None:
    finish(at_implement, "TSK-1")
    send(at_implement, "aw", SAID)
    read(at_implement, kind, *on)
    assert "như trước khi" not in render(package(at_implement))
    send(at_implement, "aw", "DIR-1 đúng ý đó, nhưng giữ cho tài khoản quản trị")
    read(at_implement, kind, *on)
    text = render(package(at_implement))
    assert "  tôi hiểu      %s, như trước khi bạn nói lại\n" % row in text, text


def test_a_reading_that_comes_back_is_told_again(at_implement: Flow) -> None:
    """Question, change, question: the third is as new to the person as the second was."""
    readings: Tuple[Tuple[str, Tuple[str, ...]], ...] = (("question", ()), ("change", ("REQ-1",)), ("question", ()))
    for n, (kind, on) in enumerate(readings):
        send(at_implement, "aw", "DIR-1 không phải vậy, đọc lại đi" if n else SAID)
        read(at_implement, kind, *on)
        told = ends(at_implement)
        assert told is not None and "aw · hiểu lời bạn (DIR-1) là" in told.text, (kind, told)


def test_a_change_of_something_else_is_another_reading(at_implement: Flow) -> None:
    """“Not that one, the other”: the kind was right, what it touches was not."""
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    send(at_implement, "aw", "DIR-1 không phải yêu cầu, chỉ thiết kế thôi")
    at_implement.ok("directive", "DIR-1", "change", "--on", "DEC-1")
    told = ends(at_implement)
    assert told is not None and told.text.startswith("aw · hiểu lời bạn (DIR-1) là đổi ý, đụng DEC-1."), told


def test_words_that_read_as_a_question_are_taken_when_they_correct(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    assert "DIR-1" in send(at_implement, "aw", "DIR-1 tôi chỉ hỏi thôi, có khoá theo IP không").text
    assert status(at_implement) == "new"


def test_agreeing_with_the_reading_is_no_correction(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    found = send(at_implement, "aw", "DIR-1 đúng rồi")
    assert not found.go_on and "không phải gõ gì" in found.text and status(at_implement) == "doing"


def test_words_taken_for_a_pause_by_mistake_do_not_leave_the_work_resting(at_implement: Flow) -> None:
    send(at_implement, "aw", "để phần IP đấy đã")
    read(at_implement, "pause")
    assert peek(at_implement).kind == "paused"
    send(at_implement, "aw", "DIR-1 ý là chưa làm phần IP, còn lại cứ làm")
    assert at_implement.next()["step"] == "directive"


def test_words_taken_for_a_source_by_mistake_say_which_source_to_drop(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "source")
    number = max(commands.build(at_implement.work).source_numbers())
    assert "/aw bỏ nguồn %d" % number in send(at_implement, "aw", "DIR-1 đây là đổi ý, không phải thêm").text


def test_words_already_followed_are_not_said_again(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    edit(at_implement, "liên tiếp", "liền nhau")
    found = send(at_implement, "aw", "DIR-1 à mà khoá theo cả hai")
    assert not found.go_on and "đã sửa xong theo" in found.text and "/aw <lời>" in found.text
    assert "không có `DIR-7`" in send(at_implement, "aw", "DIR-7 gì đó khác").text


# --- the package of a change that undoes finished work ---------------------------------------------------------

BUT = "Khoá theo IP chặn được dò hàng loạt; bỏ đi thì cần cách khác."


@pytest.fixture
def asks(at_implement: Flow) -> Flow:
    finish(at_implement, "TSK-1")
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1", but=BUT)
    return at_implement


def test_the_package_says_what_the_change_costs(asks: Flow) -> None:
    text = render(package(asks))
    for line in (
        "CHỜ BẠN DUYỆT · đổi ý này làm lại việc đã xong",
        "  lời bạn       “%s”" % SAID,
        "  tôi hiểu      đổi REQ-1",
        "  mất dấu       yêu cầu, thiết kế",
        "  làm lại       TSK-1",
        "  agent nghĩ    %s" % BUT,
    ):
        assert line + "\n" in text, text
    assert "/aw-approve   " in text and "/aw DIR-1 <nói lại>" in text and "/aw-reject <lý do>" in text
    assert "directives.md" in text and not package(asks).needs_code


def test_agreeing_to_redo_and_refusing_to(asks: Flow) -> None:
    shown = package(asks)
    assert send(asks, "aw") == person.Answer(False, person.screen(asks.work, shown))
    found = send(asks, "aw-approve")
    assert found.go_on and shown.code in found.text
    assert marks(asks)[-1] == ("confirm", "DIR-1") and status(asks) == "doing"
    step = asks.next()
    assert (step["stage"], step["step"]) == ("require", "work")
    send(asks, "aw", "à thôi, bỏ luôn phần khoá theo tài khoản")
    read(asks, "change", "REQ-1", ident="DIR-2")
    found = send(asks, "aw-reject", "thôi giữ như cũ")
    assert found.go_on and "DIR-2" in found.text
    assert marks(asks)[-1] == ("reject", "DIR-2") and status(asks, "DIR-2") == "done"


def test_the_code_changes_with_what_the_change_costs(asks: Flow) -> None:
    before = package(asks).code
    asks.git.run("commit", "--allow-empty", "-q", "-m", "chore: x")
    assert package(asks).code == before
    finish(asks, "TSK-1", "TSK-2")  # one more is done by now: it is not what the person saw
    assert package(asks).code != before
    before = package(asks).code
    send(asks, "aw", "DIR-1 bỏ cả khoá theo tài khoản")
    asks.ok("directive", "DIR-1", "change", "--on", "requirements")
    assert package(asks).code != before


def test_the_terminal_has_the_same_two_words(asks: Flow) -> None:
    assert "aw confirm DIR-1" in asks.ok("show") and "aw reject DIR-1" in asks.ok("show")
    code, out = asks.run("confirm", "DIR-1", answers=["no"])
    assert code == 1 and status(asks) == "ask"
    assert "làm lại" in asks.ok("confirm", "DIR-1", answers=["yes"]) and status(asks) == "doing"
    assert "không chờ" in asks.run("confirm", "DIR-1", answers=["yes"])[1]
    asks.ok("reject", "DIR-1", "thôi", answers=["yes"])
    assert status(asks) == "done"
    assert "không có `DIR-9`" in asks.run("confirm", "DIR-9", answers=["yes"])[1]


# --- nothing is approved over words nobody dealt with ------------------------------------------------------------


def test_nothing_is_approved_over_words_not_dealt_with(at_implement: Flow) -> None:
    edit(at_implement, "liên tiếp", "liền nhau")
    assert at_implement.next()["items"] == ["requirements"]
    send(at_implement, "aw")
    code, before = package(at_implement).code, marks(at_implement)
    send(at_implement, "aw", SAID)
    for typed in ("", code):
        found = send(at_implement, "aw-approve", typed)
        assert not found.go_on and found.text.startswith("aw · CHƯA duyệt: lời bạn vừa nói (DIR-1) chưa được xử lý."), found
    found = send(at_implement, "aw-reject", "chưa đúng")
    assert not found.go_on and "chưa được xử lý" in found.text
    for argv in (("approve", "requirements"), ("confirm", "rollback")):
        code_, out = at_implement.run(*argv, answers=["yes"])
        assert code_ == 1 and "DIR-1" in out, argv
    assert marks(at_implement) == before
    read(at_implement, "question")
    assert send(at_implement, "aw-approve", code).go_on  # a question changed nothing: the code still holds
    assert marks(at_implement)[-1] == ("approve", "requirements")


@pytest.mark.parametrize("also", ["dừng", "huỷ việc"])
def test_nor_at_the_terminal_while_something_else_holds_the_work(at_implement: Flow, also: str) -> None:
    """The rest, or the end that waits for its code, hides the words nobody read: they still stand."""
    edit(at_implement, "liên tiếp", "liền nhau")
    send(at_implement, "aw", SAID)
    send(at_implement, "aw", also)
    code, out = at_implement.run("approve", "requirements", answers=["yes"])
    assert code == 1 and "lời bạn vừa nói (DIR-1) chưa được xử lý" in out, out
    if also == "huỷ việc":  # the end is about the whole work, whatever else was said
        assert "đã huỷ" in at_implement.ok("confirm", "DIR-2", answers=["yes"])


def test_a_rejected_version_is_not_approved_over_new_words(at_implement: Flow) -> None:
    edit(at_implement, "liên tiếp", "liền nhau")
    at_implement.next()
    code = package(at_implement).code
    send(at_implement, "aw-reject", "chưa đúng")
    send(at_implement, "aw", SAID)
    found = send(at_implement, "aw-approve", code)
    assert not found.go_on and "chưa được xử lý" in found.text


# --- before and after -----------------------------------------------------------------------------------------


def test_before_and_after_are_shown_with_a_new_code(at_implement: Flow) -> None:
    old = package_of_requirements(at_implement)
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    edit(at_implement, "tài khoản bị khoá", "chỉ tài khoản bị khoá")
    assert at_implement.next()["items"] == ["requirements"]
    found = package(at_implement)
    lines = render(found).split("\n")
    at = lines.index("  theo lời bạn  “%s” (DIR-1)" % SAID)
    assert lines[at - 1].startswith("CHỜ BẠN DUYỆT")
    assert lines[at + 1] == "  trước         REQ-1: Sau 5 lần sai liền nhau, tài khoản bị khoá."
    assert lines[at + 2] == "  sau           REQ-1: Sau 5 lần sai liền nhau, chỉ tài khoản bị khoá."
    assert found.code != old
    send(at_implement, "aw")
    assert send(at_implement, "aw-approve").go_on and marks(at_implement)[-1] == ("approve", "requirements")
    assert not pending.moved(commands.build(at_implement.work), "requirements")  # approved: told no more


def package_of_requirements(flow: Flow) -> str:
    edit(flow, "liên tiếp", "liền nhau")
    flow.next()
    return package(flow).code


def test_what_they_named_and_nobody_touched_is_said(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    text = (at_implement.work.read("requirements.md") or "").replace("- Risk reason: ", "- Risk reason: vẫn thường; ")
    at_implement.draft("requirements.md", text)
    at_implement.ok("save", "requirements.md")
    at_implement.next()
    assert "! REQ-1 bạn nói tới mà chưa đổi chữ nào" in render(package(at_implement))


def test_pointing_at_the_words_is_no_change(at_implement: Flow) -> None:
    """An agent that only adds `DIR-1` to the sources has not done what they said."""
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    edit(at_implement, "- Sources: ", "- Sources: DIR-1, ")
    at_implement.next()
    text = render(package(at_implement))
    assert "! REQ-1 bạn nói tới mà chưa đổi chữ nào" in text and "Sources:" not in text, text


def test_a_source_that_goes_is_a_change(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "change", "REQ-1")
    edit(at_implement, "- Sources: src:1.1, Q-1", "- Sources: src:1.1, DIR-1")
    at_implement.next()
    text = render(package(at_implement))
    assert "trước         REQ-1: Sources: src:1.1, Q-1\n" in text and "sau           REQ-1: Sources: src:1.1, DIR-1\n" in text, text


# --- rest, cancel ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("typed, said", [("dừng", "dừng"), ("Dừng: chờ đối tác trả lời", "chờ đối tác trả lời"), ("tam dung", "tam dung")])
def test_stop_and_go_on(at_implement: Flow, typed: str, said: str) -> None:
    before, held = marks(at_implement), at_implement.next()["stage"]
    found = send(at_implement, "aw", typed)
    assert not found.go_on and "/aw tiếp" in found.text
    assert directives.paused(commands.build(at_implement.work)) == said
    assert at_implement.next()["step"] == "paused"
    where = send(at_implement, "aw")
    assert not where.go_on and "tạm dừng" in where.text and said in where.text
    kept = send(at_implement, "aw", SAID)  # said while it rests: kept, and nobody is called
    assert not kept.go_on and "DIR-1" in kept.text and "/aw tiếp" in kept.text
    found = send(at_implement, "aw", "tiếp")
    assert found.go_on and "chạy tiếp" in found.text
    read(at_implement, "question")
    step = at_implement.next()
    assert (step["stage"], step["step"]) == (held, "work") and marks(at_implement) == before


def test_the_terminal_ends_the_rest_too(at_implement: Flow) -> None:
    directives.pause(at_implement.work, "dừng")
    assert "chạy tiếp" in at_implement.ok("continue", answers=["yes"])
    assert at_implement.next()["step"] == "work"


@pytest.mark.parametrize("typed", ["huỷ việc: làm chung với đợt sau", "hủy việc: làm chung với đợt sau", "huy viec"])
def test_cancelling_needs_the_code_and_can_be_taken_back(at_implement: Flow, typed: str) -> None:
    found = send(at_implement, "aw", typed)
    shown = package(at_implement)
    assert found == person.Answer(False, person.screen(at_implement.work, shown)) and shown.needs_code
    text = render(shown)
    for line in ("CHỜ BẠN DUYỆT · huỷ việc này", "  lời bạn       “%s”" % typed, "  sẽ dừng       mọi stage; thay đổi không được merge", "  còn giữ       nhánh %s, hồ sơ, worktree" % at_implement.git.run("branch", "--show-current").strip()):
        assert line + "\n" in text, text
    assert "bạn tự làm" not in text and "/aw-approve %s" % shown.code in text
    assert send(at_implement, "aw", typed).text == found.text and len(directives.items(commands.build(at_implement.work))) == 1
    bare = send(at_implement, "aw-approve")
    assert not bare.go_on and "luôn cần gõ mã" in bare.text and not directives.cancelled(commands.build(at_implement.work))
    done = send(at_implement, "aw-approve", shown.code)
    assert not done.go_on and "đã huỷ" in done.text and "/aw tiếp" in done.text
    assert at_implement.next()["step"] == "cancelled"
    where = send(at_implement, "aw")
    assert not where.go_on and "đã huỷ" in where.text
    refused = send(at_implement, "aw", SAID)
    assert not refused.go_on and "đã huỷ" in refused.text and len(directives.items(commands.build(at_implement.work))) == 1
    first = send(at_implement, "aw", "tiếp")
    assert not first.go_on and "gõ lại" in first.text and directives.cancelled(commands.build(at_implement.work))
    assert send(at_implement, "aw", "tiếp").go_on
    assert marks(at_implement)[-1] == ("reject", "DIR-1") and at_implement.next()["step"] == "work"


def test_a_cancel_that_is_refused_changes_nothing(at_implement: Flow) -> None:
    send(at_implement, "aw", "dừng")
    send(at_implement, "aw", SAID)  # nobody read these yet: they do not hold the newer word
    send(at_implement, "aw", "huỷ việc: thôi")
    assert package(at_implement).items[0].id == "DIR-2"
    assert "không huỷ" in send(at_implement, "aw-reject", "làm tiếp đi").text
    assert peek(at_implement).kind == "paused"  # as it was


def test_the_pull_request_is_named_for_the_person_to_close(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://github.com/acme/shop/pull/12"
    monkeypatch.setattr(publish, "_last", lambda ctx: publish.Kept("v", True, url, ""))
    send(at_implement, "aw", "huỷ việc")
    assert "  bạn tự làm    đóng PR %s\n" % url in render(package(at_implement))


# --- the terminal, and the agent --------------------------------------------------------------------------------


def test_say_is_the_way_of_the_terminal(at_implement: Flow) -> None:
    code, out = at_implement.run("say", SAID, answers=["no"])
    assert code == 1 and at_implement.work.read(directives.FILE) is None
    assert "DIR-1" in at_implement.ok("say", SAID, answers=["yes"])
    assert directives.words(item(at_implement)) == SAID
    code, out = at_implement.run("say", "REQ-1 khoá sau ba lần", answers=["yes"])
    assert code == 1 and "gõ lại y hệt" in out
    at_implement.ok("say", "REQ-1 khoá sau ba lần", answers=["yes"])
    last = commands.build(at_implement.work).records[-1]
    assert (last.kind, last.target) == ("reject", "requirements") and "via" not in last.by  # not from a session
    out = at_implement.ok("say", "huỷ việc", answers=["yes"])
    assert "aw confirm DIR-2" in out and directives.item(commands.build(at_implement.work), "DIR-2") is not None


def test_say_never_says_that_an_agent_hears_it(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nobody is called from a terminal: words that are not kept went nowhere."""
    for words, why in (("khoá mấy lần vậy", "đọc như câu hỏi"), ("bỏ khoá", "ngắn quá")):
        out = at_implement.ok("say", words, answers=["yes"])
        assert "chưa ghi gì" in out and why in out and "dấu chấm" in out, out
        assert "agent trả lời" not in out and "gửi cho agent" not in out, out
    monkeypatch.setattr(Git, "merging", lambda self: True)
    monkeypatch.setattr("aw.sync.refuse_while_merging", lambda work: None)
    out = at_implement.ok("say", SAID, answers=["yes"])
    assert "chưa ghi gì" in out and "đang gộp" in out and "gửi cho agent" not in out, out
    assert at_implement.work.read(directives.FILE) is None


@pytest.mark.parametrize("argv", [("confirm", "DIR-1"), ("reject", "DIR-1", "thôi"), ("say", "làm tiếp đi nhé")])
def test_the_agent_cannot_confirm_either(asks: Flow, argv: Tuple[str, ...]) -> None:
    before = asks.git.head("HEAD")
    code, out = asks.run(*argv, interactive=False)
    assert code == 1 and "terminal" in out, out
    assert asks.git.head("HEAD") == before


def test_the_guard_refuses_what_only_the_person_says() -> None:
    for typed in ('python3 aw/aw.py say "làm tiếp"', "python3 aw/aw.py person --format claude"):
        assert isinstance(guard.shell_rule(typed), guard.Deny), typed


def test_what_was_told_is_kept_where_git_does_not_look(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    read(at_implement, "question")
    before = at_implement.git.head("HEAD")
    ends(at_implement)
    kept: Path = at_implement.work.git.root / ".aw" / "person" / (at_implement.work.name + ".told.json")
    assert json.loads(kept.read_text(encoding="utf-8"))["format"] == 1
    assert at_implement.git.head("HEAD") == before and at_implement.git.run("status", "--porcelain", "-uno") == ""


def test_the_scope_still_stands_after_words_that_are_no_source(at_implement: Flow) -> None:
    send(at_implement, "aw", SAID)
    assert approval_problem(commands.build(at_implement.work), "work-item") is None
