"""The agent asks before it writes the requirements: once, three questions at most (SP10b Task 5, D-213)."""

from __future__ import annotations

from typing import List

import pytest

from aw import commands, loop, pending, person
from aw.checks.require import QUESTIONS_FILE, REQUIREMENTS_FILE
from aw.git import Git
from aw.pending import Package, render

from .checks_data import QUESTIONS, REQUIREMENTS
from .flow_data import Flow
from .test_person import send


def asks(*levels: str) -> str:
    one = "\n## Q-%d\n- Level: %s\n- Abuse case: no\n- Assumption: giả định %d\n- Answer: none\n\nCâu số %d là gì?\n"
    return "# Open questions\n" + "".join(one % (n, level, n, n) for n, level in enumerate(levels, 1))


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    """The scope is approved, nothing of the requirements is written."""
    found = Flow(judged_repo, monkeypatch, capsys)
    found.to_plan_approved()
    return found


def save(flow: Flow, text: str, file: str = QUESTIONS_FILE) -> str:
    flow.draft(file, text)
    code, out = flow.run("save", file)
    return "" if code == 0 else out


def package(flow: Flow) -> Package:
    ctx = commands.build(flow.work)
    found = pending.current(ctx, loop.peek(lambda: ctx))
    assert found is not None
    return found


def answers(flow: Flow) -> List[str]:
    doc = commands.build(flow.work).parsed(QUESTIONS_FILE).doc
    assert doc is not None
    return [q.fields["Answer"] for q in doc.items]


def test_questions_come_before_the_requirements(flow: Flow) -> None:
    out = flow.ok("next")
    assert "Chưa viết yêu cầu vội" in out and "tối đa 3 câu `blocking`" in out
    assert save(flow, asks("blocking", "blocking", "non-blocking")) == ""
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["Q-1", "Q-2"])
    text = render(package(flow))
    assert "Câu số 1 là gì?" in text and "tạm giả định: giả định 2" in text and "Câu số 3" not in text
    assert "/aw Q-1 <trả lời>" in text and "/aw cứ viết đi" in text
    shown = flow.ok("show")
    assert "Câu số 1 là gì?" in shown and "aw answer Q-1" in shown and "cứ viết đi" in shown
    send(flow, "aw", "Q-1 chỉ khách hàng")
    assert flow.next()["items"] == ["Q-2"]
    send(flow, "aw", "Q-2 giữ")
    step = flow.next()
    assert (step["stage"], step["step"]) == ("require", "work")
    assert answers(flow) == ["chỉ khách hàng", "giả định 2", "none"]
    out = flow.ok("next")
    assert "Chưa viết yêu cầu vội" not in out and "chỉ khách hàng" in out  # what they said is in the package


def test_with_nothing_to_ask_both_files_are_written_at_once(flow: Flow) -> None:
    flow.to_require_saved()
    assert flow.next()["items"] == ["requirements"]


def test_questions_that_block_nothing_stop_nobody(flow: Flow) -> None:
    flow.next()
    assert save(flow, asks("non-blocking")) == ""
    assert flow.next()["step"] == "work"


def test_a_fourth_question_is_refused_when_it_is_saved(flow: Flow) -> None:
    """A saved `blocking` question can neither go nor be lowered (D-094), so it has to be stopped here."""
    flow.next()
    out = save(flow, asks("blocking", "blocking", "blocking", "blocking"))
    assert "tối đa 3 câu `blocking`" in out and flow.work.read(QUESTIONS_FILE) is None
    assert save(flow, asks("blocking", "blocking", "blocking", "non-blocking")) == ""


def test_after_the_requirements_any_number_may_be_asked(flow: Flow) -> None:
    flow.next()
    assert save(flow, REQUIREMENTS, REQUIREMENTS_FILE) == ""
    assert save(flow, asks("blocking", "blocking", "blocking", "blocking")) == ""


def test_it_asks_only_once(flow: Flow) -> None:
    flow.next()
    save(flow, asks("blocking"))
    assert save(flow, asks("blocking", "blocking")) == ""  # nobody has answered yet: one round still
    send(flow, "aw", "Q-1 giữ")
    send(flow, "aw", "Q-2 giữ")
    more = (flow.work.read(QUESTIONS_FILE) or "") + "\n## Q-3" + asks("blocking", "blocking", "blocking").split("## Q-3")[1]
    out = save(flow, more)
    assert "đã hỏi một lượt" in out and "`requirements.md`" in out
    assert save(flow, REQUIREMENTS, REQUIREMENTS_FILE) == ""
    assert save(flow, more) == ""  # with the requirements, as before
    step = flow.next()
    assert (step["stage"], step["step"], step["items"]) == ("require", "human", ["Q-3"])


def test_just_write_answers_with_the_assumptions(flow: Flow) -> None:
    flow.next()
    save(flow, asks("blocking", "blocking"))
    flow.next()
    found = send(flow, "aw", "cứ viết đi")
    assert found.go_on and "Q-1, Q-2" in found.text and "giả định" in found.text
    assert answers(flow) == ["giả định 1", "giả định 2"]
    marks = [(r.kind, r.target, r.by["words"]) for r in commands.build(flow.work).records[-2:]]
    assert marks == [("set", "Q-1", "/aw cứ viết đi"), ("set", "Q-2", "/aw cứ viết đi")]
    assert flow.next()["step"] == "work"


@pytest.mark.parametrize("typed", ["cứ viết đi", "cu viet di", "Cứ viết đi."])
def test_just_write_before_anything_was_asked(flow: Flow, typed: str) -> None:
    flow.next()
    found = send(flow, "aw", typed)
    assert found.go_on and "không hỏi trước" in found.text
    assert not flow.work.state().person_sources and flow.work.read("directives.md") is None
    assert "Chưa viết yêu cầu vội" not in flow.ok("next")
    assert save(flow, asks("blocking")) == ""
    assert flow.next()["step"] == "work"  # it writes first, and asks beside the requirements


def test_just_write_when_nothing_is_asked_any_more(flow: Flow) -> None:
    flow.to_require_saved(questions=QUESTIONS)
    flow.next()
    before = flow.git.head("HEAD")
    found = send(flow, "aw", "cứ viết đi")
    assert found.go_on and "không có câu hỏi nào" in found.text and flow.git.head("HEAD") == before


def test_the_terminal_says_it_too(flow: Flow) -> None:
    flow.next()
    save(flow, asks("blocking"))
    flow.next()
    flow.ok("say", "cứ viết đi", answers=["yes"])
    assert answers(flow) == ["giả định 1"]


def test_a_work_begun_with_an_older_engine_goes_on(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    flow.next()
    with monkeypatch.context() as older:
        older.setattr(commands, "_refuse_long_interview", lambda ctx, rel, text: None)
        assert save(flow, asks(*["blocking"] * 5)) == ""
    assert flow.next()["items"] == ["Q-%d" % n for n in range(1, 6)]
    assert person.decide(flow.work, "cứ viết đi", "/aw cứ viết đi") is not None
    assert save(flow, (flow.work.read(QUESTIONS_FILE) or "").replace("Câu số 5 là gì?", "Câu số 5 là gì vậy?")) == ""  # nothing new is asked
    assert flow.next()["items"] == ["Q-5"]  # other words: what they answered was another question
