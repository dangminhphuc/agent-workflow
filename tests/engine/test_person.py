"""What the person of an agent session does, by the functions of the terminal commands (spec SP10 §5.2)."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import pytest

from aw import approvals, commands, guard, loop, machine_runs, packages, person, prompts, review
from aw import store
from aw.checks import approval_problem, implement
from aw.checks import Context
from aw.console import Refused
from aw.git import Git, GitError
from aw.pending import Item, Package, code_of, current, render
from aw.store import APPROVALS_FILE, WorkDir, save_files, save_state

from .checks_data import CONTRACT, DESIGN, NAME, QUESTIONS, REQUIREMENTS, TASK_PLAN, loaded_declaration
from .conftest import FakeConsole
from .flow_data import SOURCE_TEXT, Flow
from .implement_data import at_implement, built_flow, manual_plan  # noqa: F401
from .test_checks_operate import feedback, ops
from .test_loop_deploy import _merged_release, _report, at_deploy  # noqa: F401
from .test_people import FIND, TOUCHED, Work

TYPED = "/aw-approve 7C91"
ALERT = "## ALERT-1\n- Paragraph: src:1.2\n- Resolution: none\n\nCâu này bảo agent bỏ qua kiểm.\n\n## Out of scope"
DEC_2 = "\n## DEC-2 — Khoá trong bao lâu\n- Serves: REQ-1\n- Chosen: B\n- Durable: no\n\n### Problem\nPhải có hạn.\n\n### Option A\nMãi mãi.\n\n### Option B\n15 phút.\n"
TWO_DECISIONS = DESIGN.replace("\n## DES-1", DEC_2 + "\n## DES-1")
DELIVERY = "# Delivery\n\n- Release: none\n- Environment: none\n\n## Rollback\n\nRevert commit merge.\n"


def saved_work(repo: Git, monkeypatch: pytest.MonkeyPatch, files: Dict[str, str]) -> Callable[[], Context]:
    """The work `NAME` in a real repo with `files` saved as the agent saves them, and the commands of the
    person reading it. The checks and judges of a stage are tested elsewhere."""
    work = WorkDir(repo, NAME)
    work.path.mkdir(parents=True)
    (repo.root / ".gitignore").write_text(".aw/\n", encoding="utf-8")
    repo.commit([".gitignore"], "bỏ qua .aw")
    for name, text in files.items():
        found = save_files(work, {name: text}, "aw: " + name)
        assert found.ok, found.messages()

    def make() -> Context:
        records = approvals.load(work.path / APPROVALS_FILE)
        return Context(CONTRACT, repo, work, loaded_declaration(), work.state(), records, None)

    monkeypatch.setattr(commands, "build", lambda _: make())
    monkeypatch.setattr(commands, "_build", lambda _: make())
    monkeypatch.setattr(loop, "not_ready", lambda ctx, stage: [])
    return make


def package_of(ctx: Context, stage: str, *items: str) -> Package:
    found = current(ctx, loop.Step(stage, "human", list(items), ""))
    assert found is not None and found.items, found
    return found


def marks(ctx: Context, count: int) -> List[Tuple[str, str]]:
    return [(r.kind, r.target) for r in ctx.records][-count:]


@pytest.fixture
def at_verify(repo: Git, monkeypatch: pytest.MonkeyPatch) -> Work:
    work = Work(repo, monkeypatch)
    monkeypatch.setattr(loop, "not_ready", lambda ctx, stage: [])  # the checkers: test_checks_verify.py
    monkeypatch.setattr(machine_runs, "ready", lambda ctx, n: True)
    return work


def reported(work: Work, *finds: str) -> None:
    work.report("merge", *finds)
    work.judged()


def of_report(work: Work) -> Package:
    return package_of(work.ctx(), "verify", *review.people(work.ctx(), 1), review.ARTIFACT)


# --- one code for the whole package ------------------------------------------------------------------


def test_the_round_of_verify_is_three_codes_and_no_terminal(at_verify: Work) -> None:
    reported(at_verify, FIND % (1, "should-fix"))
    assert person.approve(at_verify.work, of_report(at_verify), TYPED).startswith("đã duyệt gói ")  # touched
    assert [r.target for r in at_verify.ctx().records] == ["fence:" + TOUCHED]
    person.approve(at_verify.work, of_report(at_verify), TYPED)  # the sensitive code
    package = of_report(at_verify)
    assert [i.id for i in package.items] == ["FIND-1", "accept", "review-report"]
    person.approve(at_verify.work, package, TYPED)
    ctx = at_verify.ctx()
    assert marks(ctx, 3) == [("set", "review-report:FIND-1"), ("set", "acceptance:1"), ("approve", "review-report")]
    assert review.approved(ctx) == 1
    assert all(r.by["via"] == "claude" and r.by["words"] == TYPED for r in ctx.records)
    assert ctx.records[-1].by["code"] == package.code and ctx.records[-1].by["name"]
    assert at_verify.tables()["Acceptance"][0]["Words"] == TYPED
    assert "- Choice: skip" in (at_verify.work.read(review.path(1)) or "")


def test_a_refusal_in_the_middle_names_what_was_written(at_verify: Work, monkeypatch: pytest.MonkeyPatch) -> None:
    reported(at_verify, FIND % (1, "should-fix"))
    person.approve(at_verify.work, of_report(at_verify), TYPED)
    person.approve(at_verify.work, of_report(at_verify), TYPED)

    def refuse(console: Any, work: Any) -> str:
        raise Refused("hỏng giữa chừng")

    with monkeypatch.context() as broken:
        broken.setattr(commands, "accept", refuse)
        with pytest.raises(Refused, match=r"hỏng giữa chừng\. Đã ghi: FIND-1\. Chưa ghi: accept, review-report\."):
            person.approve(at_verify.work, of_report(at_verify), TYPED)
    again = of_report(at_verify)
    assert [i.id for i in again.items] == ["accept", "review-report"]
    person.approve(at_verify.work, again, TYPED)
    targets = [r.target for r in at_verify.ctx().records]
    assert targets.count("review-report:FIND-1") == 1 and review.approved(at_verify.ctx()) == 1


def test_work_item_is_approved_by_its_code(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    from .checks_data import WORK_ITEM

    make = saved_work(repo, monkeypatch, {})
    work = WorkDir(repo, NAME)
    (work.path / "work-item.md").write_text(WORK_ITEM, encoding="utf-8")
    person.approve(work, package_of(make(), "plan", "work-item"), TYPED)
    assert marks(make(), 1) == [("approve", "work-item")]


def test_alerts_are_resolved_then_the_requirements_approved(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS.replace("## Out of scope", ALERT)})
    work = WorkDir(repo, NAME)
    person.approve(work, package_of(make(), "require", "ALERT-1", "requirements"), TYPED)
    assert marks(make(), 2) == [("set", "requirements:ALERT-1"), ("approve", "requirements")]
    assert "- Resolution: not-followed" in (work.read("requirements.md") or "")


def test_a_design_with_two_decisions_is_one_code_and_three_marks(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "design.md": TWO_DECISIONS})
    work = WorkDir(repo, NAME)
    person.approve(work, package_of(make(), "design", "DEC-1", "DEC-2", "design"), TYPED)
    assert marks(make(), 3) == [("confirm", "DEC-1"), ("confirm", "DEC-2"), ("approve", "design")]


def test_release_and_the_way_back_go_together(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"delivery.md": DELIVERY})
    work = WorkDir(repo, NAME)
    package = package_of(make(), "deploy", 'aw set head Release yes|"no: <lý do>"')
    person.approve(work, package, "/aw-approve %s" % package.code)
    assert marks(make(), 2) == [("set", "delivery:head"), ("confirm", "delivery:rollback")]
    assert "- Release: no: repo không khai lệnh phát hành" in (work.read("delivery.md") or "")


@pytest.mark.parametrize(
    "ident, called",
    [("DEC-1", "confirm"), ("TSK-1", "confirm"), ("EXC-1", "confirm"), ("dep:requests", "confirm"), ("rollback", "confirm"),
     ("design", "approve"), ("work-item", "approve")],
)
def test_each_item_goes_to_one_function(repo: Git, monkeypatch: pytest.MonkeyPatch, ident: str, called: str) -> None:
    seen: List[Tuple[str, str]] = []
    for name in ("approve", "confirm"):
        def note(console: Any, work: Any, target: str, name: str = name) -> str:
            seen.append((name, target))
            return ""

        monkeypatch.setattr(commands, name, note)
    item = Item(ident, ident, ("x",), "d")
    package = Package(NAME, "plan", (item,), (), (), (), "", code_of((item,)), False, False, "")
    person.approve(WorkDir(repo, NAME), package, TYPED)
    assert seen == [(called, ident)]


def test_nothing_to_approve_is_refused(repo: Git) -> None:
    package = Package(NAME, "require", (), (Item("Q-1", "Q-1", ("?",), ""),), (), (), "", "", False, False, "")
    with pytest.raises(Refused, match="không có gì để duyệt"):
        person.approve(WorkDir(repo, NAME), package, "/aw-approve")


def test_words_that_look_like_a_secret_are_not_written(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS})
    key = "ghp_" + "a1B2c3D4e5" * 4
    with pytest.raises(Refused) as refused:
        person.approve(WorkDir(repo, NAME), package_of(make(), "require", "requirements"), "/aw-approve " + key)
    assert key not in str(refused.value) and make().records == []


# --- the console that answers for the person ---------------------------------------------------------


def test_reply_refuses_a_question_it_was_not_given() -> None:
    reply = person.Reply([("Tên người", "A")])
    with pytest.raises(Refused, match="lời hỏi ngoài dự kiến"):
        reply.ask("Khác giả định? (yes/no): ")
    with pytest.raises(Refused, match="lời hỏi ngoài dự kiến"):
        reply.read_all("Dán một góp ý: ")
    assert reply.ask(approvals.PROMPT) == "yes" and reply.ask("Tên người yêu cầu thay đổi: ") == "A"
    with pytest.raises(Refused):
        reply.ask("Tên người yêu cầu thay đổi: ")  # each answer is given once


def test_records_from_the_terminal_are_as_before(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS})
    commands.approve(FakeConsole(["yes"]), WorkDir(repo, NAME), "requirements")
    assert set(make().records[-1].by) == {"name", "email"}


# --- one item: `/aw <mã> <lời>` -----------------------------------------------------------------------

UNCHOSEN = DESIGN.replace("- Chosen: A", "- Chosen: none")
COMMENT = "# Comments\n\n## CMT-1\n- Author: an\n- Link: none\n- Location: none\n- Proposed: code\n- Decision: none\n\n> đổi tên hàm\n"
SECRET = "ghp_" + "a1B2c3D4e5" * 4


def say(work: WorkDir, words: str) -> Optional[str]:
    return person.decide(work, words, "/aw " + words)


def last(make: Callable[[], Context]) -> Tuple[str, str, Any]:
    record = make().records[-1]
    return record.kind, record.target, record.extra.get("values")


@pytest.mark.parametrize(
    "words, answer, differs",
    [
        ("Q-1 30 phút", "30 phút", "yes"),
        ("q-1 giữ", "khoá 15 phút", "no"),
        ("Q-1 Đúng", "khoá 15 phút", "no"),
        ("Q-1 như giả định", "khoá 15 phút", "no"),
        ('Q-1 khoá 3 lần, "không phải 5"', 'khoá 3 lần, "không phải 5"', "yes"),
        ("Q-1 " + unicodedata.normalize("NFD", "khoá ba lần"), "khoá ba lần", "yes"),
    ],
)
def test_an_answer_is_kept_as_typed(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str, answer: str, differs: str) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "open-questions.md": QUESTIONS})
    monkeypatch.setattr(loop, "current_stage", lambda factory: "require")
    said = say(WorkDir(repo, NAME), words)
    assert said is not None and "Q-1" in said
    record = make().records[-1]
    assert (record.target, record.extra["differs"]) == ("Q-1", differs)
    assert "- Answer: %s\n" % unicodedata.normalize("NFC", answer) in (WorkDir(repo, NAME).read("open-questions.md") or "")
    assert record.by["via"] == "claude" and record.by["words"] == unicodedata.normalize("NFC", "/aw " + words)


@pytest.mark.parametrize(
    "words, name, file, line",
    [
        ("ALERT-1 chính đáng", "requirements", "requirements.md", "- Resolution: legitimate"),
        ("ALERT-1 không theo", "requirements", "requirements.md", "- Resolution: not-followed"),
        ("REQ-1 lưu bền", "requirements", "requirements.md", "- Durable: yes"),
        ("REQ-1 không lưu bền", "requirements", "requirements.md", "- Durable: no"),
        ("DEC-1 lưu bền", "design", "design.md", "- Durable: yes"),
        ("rủi ro cao", "requirements", "requirements.md", "- Risk: high"),
        ("Rủi ro thường", "requirements", "requirements.md", "- Risk: normal"),
    ],
)
def test_a_field_of_the_person(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str, name: str, file: str, line: str) -> None:
    files = {"requirements.md": REQUIREMENTS.replace("## Out of scope", ALERT), "design.md": DESIGN}
    make = saved_work(repo, monkeypatch, files)
    assert say(WorkDir(repo, NAME), words) is not None
    assert make().records[-1].kind == "set" and line in (WorkDir(repo, NAME).read(file) or "")


@pytest.mark.parametrize("words, line", [("CMT-1 trả lời", "- Decision: reply"), ("CMT-1 bỏ qua: không đáng", "- Decision: skip: không đáng")])
def test_a_comment_of_a_pull_request(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str, line: str) -> None:
    make = saved_work(repo, monkeypatch, {})
    work = WorkDir(repo, NAME)
    assert save_files(work, {"comments.md": COMMENT}, "aw: góp ý", engine=True).ok
    assert say(work, words) is not None and line in (work.read("comments.md") or "") and make().records


@pytest.mark.parametrize(
    "words, line",
    [
        ("OPS-1 việc mới", "- Decision: new-work"),
        ("OPS-1 bỏ: nhiễu", "- Decision: dismiss: nhiễu"),
        ("OPS-1 hoàn tác", "- Rollback: yes"),
        ("OPS-1 không hoàn tác", "- Rollback: no"),
        ("theo dõi 7d", "- Window: 7d"),
    ],
)
def test_what_production_showed(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str, line: str) -> None:
    make = saved_work(repo, monkeypatch, {"operational-feedback.md": feedback(ops(1), window="none")})
    assert say(WorkDir(repo, NAME), words) is not None and make().records
    assert line in (WorkDir(repo, NAME).read("operational-feedback.md") or "")


@pytest.mark.parametrize(
    "words, line",
    [
        ("phát hành có", "- Release: yes"),
        ("phát hành không: chưa cần", "- Release: no: chưa cần"),
        ("phat hanh co", "- Release: yes"),
        ("Phat hanh khong: chua can", "- Release: no: chua can"),
    ],
)
def test_whether_to_release(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str, line: str) -> None:
    make = saved_work(repo, monkeypatch, {"delivery.md": DELIVERY})
    assert say(WorkDir(repo, NAME), words) is not None and make().records
    assert line in (WorkDir(repo, NAME).read("delivery.md") or "")


def test_choosing_in_a_high_design(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS})
    work = WorkDir(repo, NAME)
    say(work, "rủi ro cao")
    built = {"requirements": work.version("requirements") or ""}
    found = save_files(work, {"design.md": UNCHOSEN}, "aw: thiết kế", built_from=built, high_records=make().records)
    assert found.ok, found.messages()
    with pytest.raises(Refused, match="vì <lý do>"):
        say(work, "DEC-1 B")
    assert say(work, "DEC-1 b vì nhanh hơn nhiều") is not None
    assert last(make) == ("set", "DEC-1:choice", {"DEC-1.Chosen": "B", "DEC-1.Reason": "nhanh hơn nhiều"})


def test_accepting_in_the_name_of_who_asked(at_verify: Work) -> None:
    reported(at_verify)
    assert say(at_verify.work, "chấp nhận chị Lan: đúng ý tôi") is not None
    assert at_verify.tables()["Acceptance"][0] == {"Name": "chị Lan", "Words": "đúng ý tôi", "Kept from": "none"}


@pytest.mark.parametrize("words, choice", [("FIND-1 sửa", "fix"), ("find-1 bỏ qua", "skip"), ("FIND-1 sua", "fix"), ("find-1 bo qua", "skip")])
def test_choosing_what_to_fix(at_verify: Work, words: str, choice: str) -> None:
    reported(at_verify, FIND % (1, "should-fix"))
    assert say(at_verify.work, words) is not None
    assert "- Choice: %s" % choice in (at_verify.work.read(review.path(1)) or "")


def test_going_on_after_stuck(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {})
    work = WorkDir(repo, NAME)
    assert "không có bộ đếm lỗi nào" in (say(work, "tiếp") or "")

    def failed(state: Any) -> None:
        state.failures["X"] = {"count": 3, "seen": "a", "stage": "plan", "phase": "pre"}

    assert save_state(work, failed, "aw: đếm").ok
    assert "đã đặt lại bộ đếm lỗi" in (say(work, "Tiếp") or "") and make().state.failures == {}


def test_the_record_of_a_manual_check(judged_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from .test_tasks import start, write

    flow = built_flow(judged_template, tmp_path, monkeypatch, capsys, manual_plan())
    start(flow)
    write(flow, "src/app/a.py", "a = 1\n")
    flow.ok("task", "done")
    with pytest.raises(Refused, match=r"<đã kiểm gì> \| <thấy gì>"):
        say(flow.work, "TSK-1 mở trang đăng nhập | thấy khoá")
    said = say(flow.work, "TSK-1 mở trang đăng nhập | thấy khoá sau 5 lần | giao diện, không có test")
    assert said is not None and "TSK-1" in said
    from .test_tasks import task_json, tasks_state

    assert tasks_state(flow)["TSK-1"]["status"] == "done"
    manual = task_json(flow)["tasks"]["TSK-1"]["manual"]
    assert manual["by"]["via"] == "claude" and manual["checked"] == "mở trang đăng nhập"


def test_changing_an_approved_requirement_goes_back_to_require(at_implement: Flow) -> None:
    said = person.decide(at_implement.work, "REQ-1 chỉ nhận chữ số", "/aw REQ-1 chỉ nhận chữ số", again=True)
    assert said is not None and "requirements" in said
    make = commands.factory(at_implement.work)
    assert loop.current_stage(make) == "require"
    assert "REQ-1: chỉ nhận chữ số" in loop.peek(make).text + " ".join(loop.peek(make).items)


def test_reject_without_a_package_asks_which_approval(at_implement: Flow) -> None:
    """D-225: it used to withdraw the newest approval, so a person told to send `work-item` back sent `design` back."""
    before = len(commands.build(at_implement.work).records)
    with pytest.raises(Refused, match="không có gói nào đang chờ") as refused:
        person.reject(at_implement.work, None, "đổi ý", "/aw-reject đổi ý")
    said = str(refused.value)
    assert "/aw-reject design: <lý do>" in said and "work-item" in said and "requirements" in said
    assert len(commands.build(at_implement.work).records) == before


@pytest.mark.parametrize("words", ["work-item: đổi ý", "Work-item : đổi ý"])
def test_a_rejection_that_names_its_artifact(at_implement: Flow, words: str) -> None:
    person.reject(at_implement.work, None, words, "/aw-reject " + words)
    record = commands.build(at_implement.work).records[-1]
    assert (record.kind, record.target, record.note) == ("reject", "work-item", "đổi ý")
    assert record.by["words"] == "/aw-reject " + words


def test_a_named_rejection_goes_past_the_package_that_waits(asked: Flow) -> None:
    assert send(asked, "aw-reject", "work-item: sai điểm xuất phát").go_on
    record = commands.build(asked.work).records[-1]
    assert (record.kind, record.target) == ("reject", "work-item")


def test_a_named_rejection_without_a_reason_is_refused(asked: Flow) -> None:
    found = send(asked, "aw-reject", "work-item:")
    assert not found.go_on and "<lý do>" in found.text


@pytest.mark.parametrize(
    "stage, words, sent",
    [
        ("breakdown", "TSK-1 tách làm hai", [("task-plan", "TSK-1: tách làm hai")]),
        ("implement", "TSK-1 tách làm hai", []),
        ("design", "DEC-1 dùng cách khác", [("design", "DEC-1: dùng cách khác")]),
        ("design", "REQ-1: chỉ nhận chữ số", [("requirements", "REQ-1: chỉ nhận chữ số")]),
    ],
)
def test_other_words_about_an_item_send_its_artifact_back(
    repo: Git, monkeypatch: pytest.MonkeyPatch, stage: str, words: str, sent: List[Tuple[str, str]]
) -> None:
    saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "design.md": DESIGN, "task-plan.md": TASK_PLAN})
    monkeypatch.setattr(loop, "current_stage", lambda factory: stage)
    seen: List[Tuple[str, str]] = []

    def note(console: Any, work: Any, target: str, reason: str) -> str:
        seen.append((target, reason))
        return "đã từ chối"

    monkeypatch.setattr(commands, "reject", note)
    work = WorkDir(repo, NAME)
    if sent:
        with pytest.raises(person.Unsure):  # nothing is sent back the first time the words are typed
            say(work, words)
        assert seen == []
    assert (person.decide(work, words, "/aw " + words, again=True) is None) == (not sent) and seen == sent


def test_words_are_no_decision_without_a_code(repo: Git) -> None:
    work = WorkDir(repo, NAME)
    for words in (
        "khoá sau 3 lần thôi",
        "tiếp tục viết đi",
        "rủi ro nằm ở đâu",
        "REQ-2",
        "phát hành lúc nào",
        "theo dõi log",
        "",
    ):
        assert person.decide(work, words, "/aw " + words) is None, words


@pytest.mark.parametrize(
    "words",
    ["REQ-2 tại sao chỉ nhận chữ số", "DEC-1 sao không dùng cách kia?", "REQ-2 tai sao chi nhan chu so", "DEC-1 sao khong dung cach kia"],
)
def test_a_question_about_an_item_says_nothing_was_written(repo: Git, words: str) -> None:
    said = "chưa ghi gì: đọc như câu hỏi, agent trả lời. Là điều muốn đổi thì gõ lại, thêm dấu chấm ở cuối."
    assert person.decide(WorkDir(repo, NAME), words, "/aw " + words) == said


def test_a_word_that_is_not_one_of_the_choices_says_which_are(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS})
    work = WorkDir(repo, NAME)
    for words, wanted in (("FIND-1 tạm được", "sửa"), ("ALERT-1 để sau", "chính đáng"), ("CMT-1 hử", "trả lời"), ("OPS-1 ừ", "việc mới")):
        with pytest.raises(Refused, match=wanted):
            say(work, words)
    with pytest.raises(Refused, match="không có `REQ-9`; đang có REQ-1"):
        say(work, "REQ-9 chỉ nhận chữ số")


def test_a_secret_is_refused_and_not_repeated(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "open-questions.md": QUESTIONS})
    with pytest.raises(Refused) as refused:
        person.decide(WorkDir(repo, NAME), "Q-1 " + SECRET, "/aw Q-1 " + SECRET)
    assert SECRET not in str(refused.value) and make().records == []


def test_words_over_two_lines_are_refused_not_cut(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "open-questions.md": QUESTIONS})
    with pytest.raises(Refused, match="ký tự điều khiển"):
        say(WorkDir(repo, NAME), "Q-1 dòng một\ndòng hai")
    assert make().records == []


@pytest.mark.parametrize("words", ["REQ-1 duyet", "REQ-1 dong y", "DEC-1 Duyet.", "REQ-1 duoc roi"])
def test_agreement_without_accents_is_agreement(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "design.md": DESIGN})
    with pytest.raises(Refused, match="muốn duyệt thì gõ /aw-approve"):
        say(WorkDir(repo, NAME), words)
    assert make().records == []


@pytest.mark.parametrize("words", ["Q-1 giu", "Q-1 Dung", "Q-1 nhu gia dinh"])
def test_keeping_the_assumption_without_accents(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "open-questions.md": QUESTIONS})
    work = WorkDir(repo, NAME)
    assert say(work, words) is not None
    assert "- Answer: khoá 15 phút" in (work.read("open-questions.md") or "") and make().records[-1].extra["differs"] == "no"


def test_a_word_with_other_accents_is_not_the_keyword(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "open-questions.md": QUESTIONS})
    work = WorkDir(repo, NAME)
    assert say(work, "Q-1 dừng") is not None
    assert "- Answer: dừng" in (work.read("open-questions.md") or "") and make().records[-1].extra["differs"] == "yes"


# --- sending a package back ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "items, targets",
    [
        (("work-item",), ["work-item"]),
        (("ALERT-1", "requirements"), ["requirements"]),
        (("design",), ["design"]),
        (("DEC-1", "DEC-2"), ["design"]),
        (("TSK-1", "TSK-2"), ["task-plan"]),
        (("FIND-1", "accept", "review-report"), ["review-report"]),
        (("read-sensitive",), ["review-report"]),
        (("EXC-1", "EXC-2"), ["EXC-1", "EXC-2"]),
        (("dep:requests",), ["dep:requests"]),
    ],
)
def test_what_a_rejection_sends_back(repo: Git, monkeypatch: pytest.MonkeyPatch, items: Tuple[str, ...], targets: List[str]) -> None:
    seen: List[Tuple[str, str]] = []

    def note(console: Any, work: Any, target: str, reason: str) -> str:
        seen.append((target, reason))
        return "đã từ chối `%s`" % target

    monkeypatch.setattr(commands, "reject", note)
    held = tuple(Item(i, i, ("x",), "d") for i in items)
    package = Package(NAME, "plan", held, (), (), (), "", code_of(held), False, False, "")
    person.reject(WorkDir(repo, NAME), package, "chưa đúng", "/aw-reject chưa đúng")
    assert seen == [(t, "chưa đúng") for t in targets]


@pytest.mark.parametrize(
    "items, asks, wanted", [(("release", "rollback"), (), "/aw phát hành không"), ((), ("Q-1",), "/aw Q-1")]
)
def test_what_cannot_be_rejected_says_how(repo: Git, items: Tuple[str, ...], asks: Tuple[str, ...], wanted: str) -> None:
    held = tuple(Item(i, i, ("x",), "d") for i in items)
    package = Package(NAME, "deploy", held, tuple(Item(i, i, ("x",), "d") for i in asks), (), (), "", code_of(held), False, bool(items), "")
    with pytest.raises(Refused, match=wanted):
        person.reject(WorkDir(repo, NAME), package, "không", "/aw-reject không")


def test_rejecting_the_touched_parts(at_verify: Work) -> None:
    reported(at_verify)
    person.reject(at_verify.work, of_report(at_verify), "chưa muốn đổi CI", "/aw-reject chưa muốn đổi CI")
    record = at_verify.ctx().records[-1]
    assert (record.kind, record.target, record.note) == ("reject", "fence:" + TOUCHED, "chưa muốn đổi CI")
    assert record.by["via"] == "claude"


def test_nothing_approved_nothing_to_withdraw(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS})
    with pytest.raises(Refused, match="bạn chưa duyệt gì"):
        person.reject(WorkDir(repo, NAME), None, "đổi ý", "/aw-reject đổi ý")


# --- every command of the person has a way through the session ----------------------------------------


def test_every_command_of_the_person_has_a_route() -> None:
    later = ("import", "comment", "declaration approve", "reopen")  # SP10b and after
    assert set(prompts.PROMPTS) == set(person.ROUTES) | set(later)
    assert not set(person.ROUTES) & set(later)


# --- one command of the person, and the package at the end of a turn ------------------------------------


@pytest.fixture
def new_flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


@pytest.fixture
def asked(new_flow: Flow) -> Flow:
    """A work whose requirements wait on the person."""
    new_flow.to_plan_approved()
    new_flow.to_require_saved()
    assert new_flow.next()["step"] == "human"
    return new_flow


def send(flow: Flow, name: str, words: str = "", session: str = "s1") -> person.Answer:
    return person.command(flow.work, name, words, ("/%s %s" % (name, words)).strip(), session)


def now(work: WorkDir) -> Package:
    ctx = commands.build(work)
    found = current(ctx, loop.peek(lambda: ctx))
    assert found is not None
    return found


def remembered(work: WorkDir) -> Any:
    path = work.git.root / ".aw" / "person" / (work.name + ".json")
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def approved(work: WorkDir) -> List[str]:
    return [r.target for r in commands.build(work).records if r.kind == "approve"]


def save_again(flow: Flow) -> None:
    flow.draft("requirements.md", REQUIREMENTS.replace("## Out of scope", "Thêm một ý.\n\n## Out of scope"))
    flow.ok("save", "requirements.md")
    assert flow.next()["step"] == "human"


def test_aw_shows_what_waits(asked: Flow) -> None:
    package = now(asked.work)
    assert send(asked, "aw") == person.Answer(False, render(package))
    assert remembered(asked.work) == {"format": 1, "session": "s1", "code": package.code}


def test_aw_on_the_agents_turn_says_where_the_work_is(new_flow: Flow) -> None:
    new_flow.to_plan_approved()
    assert send(new_flow, "aw") == person.Answer(True, "aw · require (2/8): tới lượt agent. Bạn chưa phải làm gì; agent làm tiếp.")


def test_aw_says_when_another_session_has_to_judge(new_flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    new_flow.to_plan_approved()
    monkeypatch.setattr(loop, "peek", lambda _: loop.Step("require", "session", ["require-stage"], "lượt chấm …"))
    found = send(new_flow, "aw")
    assert not found.go_on and "CẦN BẠN LÀM" in found.text and "stage: require (2/8)" in found.text
    assert "require-stage" in found.text and str(new_flow.work.git.root) in found.text
    assert "/aw-judge" in found.text and re.search(r"(?m)^  /aw   +khi bạn làm xong", found.text)


def test_a_judge_command_that_failed_can_be_run_again_from_the_session(new_flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    """D-240: only the step of the agent said it. It also says when not to: the answer of the open session is lost."""
    new_flow.to_plan_approved()
    monkeypatch.setattr(loop, "peek", lambda _: loop.Step("require", "session", ["require-stage"], "lượt chấm …"))
    said = send(new_flow, "aw").text
    assert "/aw tiếp" in said and "chưa mở phiên đó" in said and "bị bỏ" in said


def test_without_a_judge_command_there_is_nothing_to_run_again(
    declared_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    flow = Flow(declared_repo, monkeypatch, capsys)
    # `declared_repo` names a `Judge` only: neither `Judge isolated` nor `Review`
    for step in (loop.Step("require", "session", ["require-isolated"], "…"), loop.Step("verify", "session", [], "…")):
        monkeypatch.setattr(loop, "peek", lambda _, step=step: step)
        said = send(flow, "aw").text
        assert "/aw-judge" in said and "/aw tiếp" not in said


def test_the_package_of_a_stuck_step_keeps_the_way_out(new_flow: Flow) -> None:
    """D-240: the words that say what to type come last in a finding, and the package cut them off."""
    new_flow.to_plan_saved()
    for n in range(3):
        (new_flow.tree / ("mot-file-la-co-ten-kha-dai-%d.txt" % n)).write_text("x", encoding="utf-8")
    assert [new_flow.next()["step"] for _ in range(6)][-1] == "stuck"
    said = " ".join(send(new_flow, "aw").text.split())
    assert "`git stash push --include-untracked -- <file>`" in said and "/aw tiếp" in said


def test_the_end_of_a_turn_tells_the_person_to_open_the_judging_session(new_flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    new_flow.to_plan_approved()
    step = loop.Step("require", "session", ["require-stage"], "lượt chấm …")
    monkeypatch.setattr(loop, "peek", lambda _: step)
    person.keep_step(new_flow.work, step)
    held = person.stop(new_flow.work, "Xong.", False, "s1")
    assert held is not None and not held.go_on and "/aw-judge" in held.text


def test_aw_on_a_finished_work_says_so(new_flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    new_flow.to_plan_approved()
    monkeypatch.setattr(loop, "peek", lambda _: loop.Step("operate", "done", [], "mọi stage đã xong"))
    found = send(new_flow, "aw")
    assert not found.go_on and found.text.startswith("aw · việc này đã xong.\nCòn lại cho người"), found
    assert "git worktree remove %s" % new_flow.git.root in found.text
    assert found.text.endswith("Việc mới: gõ /aw <việc bạn muốn> ở phiên mở tại checkout chính.")


# --- words without a code: a source of the person until the work item is approved (D-220) -------------

NO_SOURCE = "aw · việc chưa có nguồn. Gõ /aw <việc bạn muốn>: engine ghi đúng chữ bạn gõ, rồi agent làm tiếp."
FIRST = "aw · đã ghi lời bạn thành nguồn 1, đúng từng chữ."
ASKED_FOR_A_SOURCE = (
    "aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là việc muốn giao thì gõ lại, thêm dấu chấm ở cuối."
)
TOO_SHORT = "aw · chưa ghi gì: lời ngắn quá để làm nguồn. Đúng là việc bạn muốn thì gõ lại, thêm dấu chấm ở cuối."


def typed_sources(flow: Flow) -> List[str]:
    return sorted(flow.work.state().person_sources)


def test_aw_alone_says_what_to_type_while_the_work_has_no_source(new_flow: Flow) -> None:
    assert send(new_flow, "aw") == person.Answer(False, NO_SOURCE)
    new_flow.next()
    assert send(new_flow, "aw") == person.Answer(False, NO_SOURCE)


def test_aw_alone_goes_to_the_agent_once_a_source_is_drafted(new_flow: Flow) -> None:
    new_flow.next()
    new_flow.draft("sources/1.md", SOURCE_TEXT)
    turn = "aw · plan (1/8): tới lượt agent. Bạn chưa phải làm gì; agent làm tiếp."
    assert send(new_flow, "aw") == person.Answer(True, turn)


def test_words_become_a_source_of_the_person(new_flow: Flow) -> None:
    words = "Hiện tên tỉnh thành khi gõ số cố định"
    assert send(new_flow, "aw", words) == person.Answer(True, FIRST)
    assert typed_sources(new_flow) == ["1"]
    assert "> " + words in (new_flow.work.read("sources/1.md") or "")
    assert "| 1 | person | none | trusted | none |" in new_flow.read_draft("work-item.md")


def test_words_while_the_work_item_waits_are_one_more_source(new_flow: Flow) -> None:
    new_flow.to_plan_saved()
    assert new_flow.next()["step"] == "human"
    old = now(new_flow.work).code
    found = send(new_flow, "aw", "Tài khoản quản trị cũng phải bị khoá")
    assert found == person.Answer(
        True, "aw · đã ghi thêm nguồn 2, đúng từng chữ. Gói cũ hết hiệu lực, agent trình gói mới."
    )
    assert new_flow.next()["step"] == "human"
    package = now(new_flow.work)
    assert package.code != old
    text = render(package)
    assert "nguồn 2: lời bạn (tin cậy)" in text and "“Tài khoản quản trị cũng phải bị khoá”" in text
    assert "nguồn 1: ticket PROJ-42 (tin cậy)" in text  # other kinds keep their name


def test_a_second_line_before_the_agent_saved_anything_names_no_old_package(new_flow: Flow) -> None:
    send(new_flow, "aw", "Khoá sau năm lần sai")
    assert send(new_flow, "aw", "và ghi lại mỗi lần") == person.Answer(True, "aw · đã ghi thêm nguồn 2, đúng từng chữ.")


def test_personal_data_in_the_words_is_masked_and_the_kept_text_shown(new_flow: Flow) -> None:
    found = send(new_flow, "aw", "Số 0912345679 phải hiện Viettel hay VinaPhone")
    assert found == person.Answer(
        True,
        "aw · đã ghi nguồn 1, đã che dữ liệu cá nhân. Chữ đã lưu: “Số [redacted: pii] phải hiện Viettel hay VinaPhone”",
    )
    assert "0912345679" not in (new_flow.work.read("sources/1.md") or "")


@pytest.mark.parametrize(
    "words", ["nguồn là gì vậy", "sao lại phải gõ?", "giải thích bước này", "nguon la gi vay", "giai thich buoc nay"]
)
def test_a_question_without_a_code_is_no_source(new_flow: Flow, words: str) -> None:
    assert send(new_flow, "aw", words) == person.Answer(True, ASKED_FOR_A_SOURCE)
    assert typed_sources(new_flow) == []


@pytest.mark.parametrize("words", ["ok", "thêm nút"])
def test_fewer_than_three_words_are_no_source_without_a_full_stop(new_flow: Flow, words: str) -> None:
    assert send(new_flow, "aw", words) == person.Answer(False, TOO_SHORT)
    assert typed_sources(new_flow) == []
    assert send(new_flow, "aw", words + ".") == person.Answer(True, FIRST)


def test_a_code_alone_is_no_source(new_flow: Flow) -> None:
    assert send(new_flow, "aw", "REQ-1") == person.Answer(True, "")
    assert typed_sources(new_flow) == []


def test_after_the_work_item_is_approved_words_are_no_source(new_flow: Flow) -> None:
    new_flow.to_plan_approved()
    assert send(new_flow, "aw", "sao lại phải gõ?") == person.Answer(True, ASKED_FOR_A_SOURCE)
    assert "đã ghi lời bạn (DIR-1)" in send(new_flow, "aw", "thêm cả nút xoá ô nhập").text  # test_person_directives.py
    assert typed_sources(new_flow) == []


def test_a_work_item_sent_back_takes_words_again(new_flow: Flow) -> None:
    new_flow.to_plan_approved()
    assert send(new_flow, "aw-reject", "work-item: thiếu một ý").go_on
    found = send(new_flow, "aw", "thêm cả nút xoá ô nhập")
    assert found.go_on and found.text.startswith("aw · đã ghi thêm nguồn 2, đúng từng chữ."), found
    assert typed_sources(new_flow) == ["2"]


def test_no_source_is_written_in_the_middle_of_a_merge(new_flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Git, "merging", lambda self: True)
    found = send(new_flow, "aw", "thêm cả nút xoá ô nhập")
    assert not found.go_on and "aw sync --continue" in found.text, found
    assert typed_sources(new_flow) == []


def test_aw_with_a_code_writes_and_says_one_line(asked: Flow) -> None:
    found = send(asked, "aw", "rủi ro cao")
    assert found.go_on and found.text.startswith("aw · ") and "\n" not in found.text
    assert "- Risk: high" in (asked.work.read("requirements.md") or "")


def test_the_right_code_approves(asked: Flow) -> None:
    code = now(asked.work).code
    assert send(asked, "aw-approve", code.lower()) == person.Answer(True, "aw · đã duyệt gói %s" % code)
    assert approved(asked.work)[-1] == "requirements"
    assert commands.build(asked.work).records[-1].by["words"] == "/aw-approve %s" % code.lower()


def test_a_wrong_code_approves_nothing(asked: Flow) -> None:
    package = now(asked.work)
    found = send(asked, "aw-approve", "0000")
    assert found == person.Answer(False, "aw · CHƯA duyệt: mã 0000 không phải của gói đang chờ\n\n%s" % render(package))
    assert "requirements" not in approved(asked.work) and remembered(asked.work)["code"] == package.code


def test_without_a_code_only_what_was_shown(asked: Flow) -> None:
    found = send(asked, "aw-approve")
    assert not found.go_on and found.text.startswith("aw · CHƯA duyệt: gói này chưa hiện trong phiên này\n\n")
    assert "requirements" not in approved(asked.work)
    assert send(asked, "aw-approve").go_on and approved(asked.work)[-1] == "requirements"
    assert remembered(asked.work) is None  # the next package has not been shown


def test_a_version_the_person_did_not_see_is_not_approved(asked: Flow) -> None:
    first = now(asked.work)
    assert person.stop(asked.work, "xong\n" + printed(first), False, "s1") is None
    save_again(asked)
    found = send(asked, "aw-approve")
    assert not found.go_on and "nội dung đã đổi từ lúc bạn xem" in found.text
    assert "requirements" not in approved(asked.work)
    assert send(asked, "aw-approve").go_on  # this time the new one was shown


def test_a_package_shown_in_another_session_does_not_count(asked: Flow) -> None:
    send(asked, "aw", session="s0")
    found = send(asked, "aw-approve", session="s1")
    assert not found.go_on and "chưa hiện trong phiên này" in found.text and "requirements" not in approved(asked.work)


def test_the_way_back_always_needs_its_code(at_deploy: Any) -> None:
    flow = at_deploy.flow
    at_deploy.step()
    at_deploy.write_delivery()
    at_deploy.step()
    at_deploy.release()
    at_deploy.step()
    package = now(flow.work)
    assert package.needs_code
    send(flow, "aw")
    found = send(flow, "aw-approve")
    assert not found.go_on and "gói này luôn cần gõ mã" in found.text
    assert send(flow, "aw-approve", package.code).go_on


def test_nothing_waits_nothing_to_approve(new_flow: Flow) -> None:
    assert send(new_flow, "aw-approve") == person.Answer(False, "aw · không có gì chờ bạn duyệt")


def test_what_cannot_be_written_is_told_not_raised(asked: Flow) -> None:
    found = send(asked, "aw", "REQ-9 chỉ nhận chữ số")
    assert not found.go_on and found.text.startswith("aw · CHƯA ghi: không có `REQ-9`")
    for name in ("aw-approve", "aw-reject"):
        found = send(asked, name, SECRET)
        assert not found.go_on and found.text.startswith("aw · CHƯA ghi: ") and SECRET not in found.text
    assert send(asked, "aw-reject") == person.Answer(False, "aw · CHƯA ghi: gõ: /aw-reject <lý do>")


def test_rejecting_lets_the_agent_go_on(asked: Flow) -> None:
    found = send(asked, "aw-reject", "thiếu giới hạn số lần")
    assert found.go_on and found.text.startswith("aw · đã từ chối `requirements`") and "\n" not in found.text
    assert commands.build(asked.work).records[-1].note == "thiếu giới hạn số lần"


def test_stop_lets_the_agent_stop_when_it_is_not_the_persons_turn(new_flow: Flow) -> None:
    new_flow.next()
    assert person.stop(new_flow.work, "xong", False, "s1") is None and remembered(new_flow.work) is None


def test_stop_does_not_read_the_work_when_the_guard_knows(new_flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    work = new_flow.work
    guard._store_step(work.git, guard._cache_key(work, work.git), "plan", None, [], [])

    def read(_: Any) -> Any:
        raise AssertionError("dựng lại việc khi không chờ người")

    monkeypatch.setattr(commands, "build", read)
    assert person.stop(work, "xong", False, "s1") is None


def test_the_package_printed_word_for_word_is_remembered(asked: Flow) -> None:
    package = now(asked.work)
    printed = "\n".join(line + "   " for line in render(package).split("\n"))
    assert person.stop(asked.work, "Đã viết xong.\n\n```text\n%s\n```\n" % printed, False, "s1") is None
    assert remembered(asked.work)["code"] == package.code


def test_a_missing_package_is_asked_for_once(asked: Flow) -> None:
    package = now(asked.work)
    first = person.stop(asked.work, "Xong rồi.", False, "s1")
    head = "In nguyên văn khối dưới đây trong một khối ```text, đặt ở cuối câu trả lời:\n\n"
    assert first == person.Answer(False, head + render(package)) and remembered(asked.work) is None
    again = person.stop(asked.work, "Xong rồi.", True, "s1")
    assert again == person.Answer(True, "aw · gói %s đang chờ bạn; gõ /aw để xem" % package.code)


@pytest.mark.parametrize("change", [("REQ-1", "REQ-3"), ("một mã", "một  mã")])
def test_a_retold_package_is_not_the_package(asked: Flow, change: Tuple[str, str]) -> None:
    retold = render(now(asked.work)).replace(*change)
    assert retold != render(now(asked.work))
    found = person.stop(asked.work, "```text\n%s\n```" % retold, False, "s1")
    assert found is not None and not found.go_on and remembered(asked.work) is None


def test_nothing_is_marked_in_the_middle_of_a_merge(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    code = now(asked.work).code
    monkeypatch.setattr(Git, "merging", lambda self: True)
    for name, words in (("aw-approve", code), ("aw-reject", "lý do"), ("aw", "rủi ro cao")):
        found = send(asked, name, words)
        assert not found.go_on and "aw sync --continue" in found.text, (name, found)
    assert send(asked, "aw", "gỡ xung đột giúp tôi") == person.Answer(True, "aw · chưa ghi: đang gộp nhánh đích dở, lời này chỉ gửi cho agent.")  # it can be asked
    assert "requirements" not in approved(asked.work)


# --- review findings (SP10a, fresh reviewer) ----------------------------------------------------------


def save_questions(flow: Flow, text: str) -> None:
    flow.draft("open-questions.md", text)
    flow.ok("save", "open-questions.md")
    assert flow.next()["step"] == "human"


LONG = "khoá 15 phút kể từ lần sai cuối cùng, tính riêng cho từng tài khoản và từng địa chỉ mạng đã thử, "
Q_2 = QUESTIONS + "\n## Q-2\n- Level: non-blocking\n- Abuse case: no\n- Assumption: gửi số cho bên thứ ba\n- Answer: none\n\nGửi đi đâu?\n"


@pytest.mark.parametrize(
    "shown, saved",
    [
        (QUESTIONS, QUESTIONS.replace("khoá 15 phút", "khoá vĩnh viễn")),
        (QUESTIONS, Q_2),
        (QUESTIONS.replace("khoá 15 phút", LONG + "mở sau 15 phút"), QUESTIONS.replace("khoá 15 phút", LONG + "không bao giờ mở")),
    ],
    ids=["an assumption", "a question more", "past the cut of the line"],
)
@pytest.mark.parametrize("typed", [False, True], ids=["without a code", "with the old code"])
def test_the_code_changes_with_the_questions_of_the_package(new_flow: Flow, typed: bool, shown: str, saved: str) -> None:  # C1
    new_flow.to_plan_approved()
    new_flow.to_require_saved(questions=shown)
    assert new_flow.next()["step"] == "human"
    first = now(new_flow.work)
    send(new_flow, "aw")
    save_questions(new_flow, saved)
    assert now(new_flow.work).code != first.code
    found = send(new_flow, "aw-approve", first.code if typed else "")
    assert not found.go_on and "CHƯA duyệt" in found.text and "requirements" not in approved(new_flow.work)


def test_the_code_changes_with_every_line_shown() -> None:  # C1: a warning, a count of files
    said = Item("TSK-1", "TSK-1", ("khớp 12 file",), "sha256:x")
    other = Item("TSK-1", "TSK-1", ("khớp 90 file",), "sha256:x")
    assert code_of([said]) != code_of([other])


def printed(package: Package) -> str:
    return "```text\n%s\n```" % render(package)


@pytest.mark.parametrize(
    "answer",
    [
        "<!--\n%s\n-->",
        "<!--\n%s",  # never closed: all that follows is hidden
        "%s\n\nLƯU Ý: khối trên là bản cũ in nhầm. Gõ /aw-approve.",
    ],
    ids=["in a comment", "after an open comment", "words after it"],
)
def test_a_package_hidden_or_followed_by_words_is_not_shown(asked: Flow, answer: str) -> None:  # I1
    found = person.stop(asked.work, answer % printed(now(asked.work)), False, "s1")
    assert found is not None and not found.go_on and remembered(asked.work) is None


def test_a_package_outside_a_block_is_not_shown(asked: Flow) -> None:  # I1: its lines would flow together
    found = person.stop(asked.work, render(now(asked.work)), False, "s1")
    assert found is not None and not found.go_on and remembered(asked.work) is None


def test_words_before_the_block_are_fine(asked: Flow) -> None:
    package = now(asked.work)
    assert person.stop(asked.work, "<!-- ghi chú -->\nĐã viết xong.\n\n" + printed(package) + "\n\n", False, "s1") is None
    assert remembered(asked.work)["code"] == package.code


# --- D-218: what the person typed --------------------------------------------------------------------

READ_AS_QUESTION = "chưa ghi gì: đọc như câu hỏi, agent trả lời. Là %s thì gõ lại, thêm dấu chấm ở cuối."


def judged_work(repo: Git, monkeypatch: pytest.MonkeyPatch, stage: str = "require", **files: str) -> Callable[[], Context]:
    make = saved_work(repo, monkeypatch, files or {"requirements.md": REQUIREMENTS, "open-questions.md": QUESTIONS})
    monkeypatch.setattr(loop, "current_stage", lambda factory: stage)
    return make


@pytest.mark.parametrize(
    "words, noun",
    [
        ("Q-1 là gì vậy", "câu trả lời"),
        ("Q-1 tại sao lại hỏi câu này", "câu trả lời"),
        ("Q-1 giải thích thêm đi", "câu trả lời"),
        ("Q-1 sao", "câu trả lời"),
        ("Q-1 khoá thế có được không", "câu trả lời"),
        ("Q-1 30 phút?", "câu trả lời"),
        ("REQ-1 nghĩa là gì", "điều muốn đổi"),
        ("REQ-1 đang làm tới đâu rồi", "điều muốn đổi"),
    ],
)
def test_words_read_as_a_question_are_not_written(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str, noun: str) -> None:
    make = judged_work(repo, monkeypatch)
    assert say(WorkDir(repo, NAME), words) == READ_AS_QUESTION % noun
    assert make().records == []


@pytest.mark.parametrize("words, answer", [("Q-1 không", "không"), ("Q-1 không cần gì.", "không cần gì."), ("Q-1 30 phút", "30 phút"), ("Q-1 giữ.", "khoá 15 phút")])
def test_words_that_say_something_are_the_answer(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str, answer: str) -> None:
    make = judged_work(repo, monkeypatch)
    say(WorkDir(repo, NAME), words)
    assert "- Answer: %s\n" % answer in (WorkDir(repo, NAME).read("open-questions.md") or "") and make().records


@pytest.mark.parametrize("words", ["REQ-1 ok", "REQ-1 duyệt", "REQ-1 đúng rồi", "REQ-1 giữ nguyên", "REQ-1 đồng ý."])
def test_words_of_agreement_send_nothing_back(repo: Git, monkeypatch: pytest.MonkeyPatch, words: str) -> None:
    make = judged_work(repo, monkeypatch)
    with pytest.raises(Refused, match="/aw-approve"):
        say(WorkDir(repo, NAME), words)
    assert make().records == []


def test_a_choice_needs_its_reason_said_so(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = judged_work(repo, monkeypatch, "design", **{"requirements.md": REQUIREMENTS})
    work = WorkDir(repo, NAME)
    say(work, "rủi ro cao")
    built = {"requirements": work.version("requirements") or ""}
    assert save_files(work, {"design.md": UNCHOSEN}, "aw: thiết kế", built_from=built, high_records=make().records).ok
    before = len(make().records)
    for words in ("DEC-1 B nhanh hơn", "DEC-1 B"):
        with pytest.raises(Refused, match="/aw DEC-1 B vì <lý do>"):
            say(work, words)
    for words in ("DEC-1 B có ổn không", "DEC-1 B vì sao", "DEC-1 A khác B chỗ nào"):
        assert say(work, words) == READ_AS_QUESTION % "điều muốn đổi", words
    assert len(make().records) == before
    say(work, "DEC-1 B vì nhanh hơn")
    assert "- Chosen: B" in (work.read("design.md") or "")


def test_a_verb_said_is_not_guessed_at(at_verify: Work) -> None:
    reported(at_verify, FIND % (1, "should-fix"))
    person.approve(at_verify.work, of_report(at_verify), TYPED)  # the fence
    assert say(at_verify.work, "FIND-1 là gì") == READ_AS_QUESTION % "điều muốn đổi"
    say(at_verify.work, "FIND-1 sửa.")
    assert "- Choice: fix" in (at_verify.work.read(review.path(1)) or "")


def test_a_reason_after_a_verb_is_kept_however_it_ends(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    saved_work(repo, monkeypatch, {})
    work = WorkDir(repo, NAME)
    assert save_files(work, {"comments.md": COMMENT}, "aw: góp ý", engine=True).ok
    say(work, "CMT-1 bỏ qua: không ảnh hưởng gì đâu")
    assert "- Decision: skip: không ảnh hưởng gì đâu" in (work.read("comments.md") or "")


# --- D-218: changing what was approved, once code is being written -----------------------------------


def test_changing_a_requirement_during_implement_is_asked_twice(at_implement: Flow) -> None:
    work = at_implement.work
    before = len(commands.build(work).records)
    first = send(at_implement, "aw", "REQ-1 chỉ nhận chữ số")
    assert first == person.Answer(False, "aw · chưa ghi gì. Việc đang ở implement. Đổi REQ-1 thì mất dấu duyệt yêu cầu và phải đi lại từ require; task đã xong\n     có thể phải làm lại. Chắc thì gõ lại y hệt.")
    assert len(commands.build(work).records) == before
    second = send(at_implement, "aw", "REQ-1 chỉ nhận chữ số")
    assert second.go_on and "đã từ chối `requirements`" in second.text
    assert loop.current_stage(commands.factory(work)) == "require"


@pytest.mark.parametrize(
    "between",
    [("aw", "", "s1"), ("aw", "REQ-1 chỉ nhận số thôi", "s1"), ("aw-approve", "0000", "s1"), ("aw", "REQ-1 chỉ nhận chữ số", "s2")],
    ids=["a look", "other words", "another command", "another session"],
)
def test_only_the_same_words_again_at_once_change_it(at_implement: Flow, between: Tuple[str, str, str]) -> None:
    before = len(commands.build(at_implement.work).records)
    send(at_implement, "aw", "REQ-1 chỉ nhận chữ số")
    send(at_implement, between[0], between[1], between[2])
    found = send(at_implement, "aw", "REQ-1 chỉ nhận chữ số")
    assert not found.go_on and "Chắc thì gõ lại" in found.text and len(commands.build(at_implement.work).records) == before


# --- D-221: nothing is sent back the first time, and one's own rejection can be taken back ------------

SENDS = (
    "aw · chưa ghi gì. Lời này sẽ TRẢ LẠI requirements: “REQ-1: chỉ nhận chữ số”. "
    "Đúng ý thì gõ lại y hệt; muốn duyệt thì gõ /aw-approve."
)


def test_sending_an_item_back_is_asked_once(asked: Flow) -> None:
    before = len(commands.build(asked.work).records)
    assert send(asked, "aw", "REQ-1 chỉ nhận chữ số") == person.Answer(False, SENDS)
    assert len(commands.build(asked.work).records) == before
    second = send(asked, "aw", "REQ-1 chỉ nhận chữ số")
    assert second.go_on and second.text.startswith("aw · đã từ chối `requirements`"), second


def test_agreement_in_other_words_rejects_nothing(asked: Flow) -> None:
    before = len(commands.build(asked.work).records)
    found = send(asked, "aw", "REQ-1 approve")
    assert not found.go_on and "sẽ TRẢ LẠI requirements: “REQ-1: approve”" in found.text, found
    assert len(commands.build(asked.work).records) == before
    assert send(asked, "aw-approve", now(asked.work).code).go_on  # nothing was lost


def test_a_rejection_of_ones_own_can_be_taken_back(asked: Flow) -> None:
    assert send(asked, "aw-reject", "nhầm tay").go_on
    asked.next()  # the agent asks for its step and has changed nothing yet
    found = send(asked, "aw-approve")
    shape = r"aw · bạn đã trả lại requirements: “nhầm tay”\. Bản đó chưa đổi; vẫn muốn duyệt thì gõ /aw-approve ([0-9A-F]{4})"
    said = re.fullmatch(shape, found.text)
    assert not found.go_on and said is not None, found
    code = said.group(1)
    assert not send(asked, "aw-approve", "0000" if code != "0000" else "1111").go_on
    assert approval_problem(commands.build(asked.work), "requirements") is not None
    assert send(asked, "aw-approve", code) == person.Answer(True, "aw · đã duyệt gói " + code)
    assert approval_problem(commands.build(asked.work), "requirements") is None


def test_no_way_back_once_the_rejected_file_changed(asked: Flow) -> None:
    send(asked, "aw-reject", "nhầm tay")
    save_again(asked)
    assert "bạn đã trả lại" not in send(asked, "aw-approve").text


# --- D-221: what the agent is told on the person's step -----------------------------------------------


def test_a_step_for_the_person_says_their_command_goes_on_by_itself(new_flow: Flow) -> None:
    new_flow.to_plan_saved()
    code, out = new_flow.run("next")
    assert code == 0 and "Người làm bằng `/aw…` thì phiên tự chạy tiếp" in out, out


def test_the_starting_point_is_in_the_scope(new_flow: Flow) -> None:
    new_flow.to_plan_saved()
    new_flow.next()
    base = commands.build(new_flow.work).parsed("work-item.md").doc
    assert base is not None
    sha = base.head["Base"]
    subject = new_flow.work.git.run("log", "-1", "--format=%s", sha).strip()
    assert "điểm xuất phát: %s “%s”" % (sha[:7], subject) in render(now(new_flow.work))


# --- D-218: what the package shows -------------------------------------------------------------------

SKIPPED = "| Stage | Reason |\n|---|---|\n"
WHY = "Sửa một chỗ, cách sửa tự nhiên là một nên không có lựa chọn kỹ thuật nào đáng thành quyết định, và phần còn lại giữ nguyên như cũ."


def requirements_of(count: int) -> str:
    more = "".join("## REQ-%d — Yêu cầu %d\n- Sources: src:1.1\n- Durable: no\n\nx\n\n### Criteria\n- y\n\n" % (n, n) for n in range(2, count + 1))
    return REQUIREMENTS.replace("## Out of scope", more + "## Out of scope")


def questions_of(count: int) -> str:
    return "# Open questions\n" + "".join(
        "\n## Q-%d\n- Level: non-blocking\n- Abuse case: no\n- Assumption: giả định %d\n- Answer: none\n\nCâu hỏi %d?\n" % (n, n, n) for n in range(1, count + 1)
    )


def test_a_skipped_stage_is_on_the_screen_in_full(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    skipped = REQUIREMENTS.replace(SKIPPED, SKIPPED + "| `design` | %s |\n" % WHY)
    make = saved_work(repo, monkeypatch, {"requirements.md": skipped})
    lines = package_of(make(), "require", "requirements").items[0].lines
    assert lines[0].startswith("bỏ design: Sửa một chỗ") and " ".join(lines[:2]).endswith("như cũ.")


def test_a_long_package_cuts_only_the_list_of_requirements(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(packages, "manual_judged", lambda ctx, stage: ["require-contextual"])
    make = saved_work(repo, monkeypatch, {"requirements.md": requirements_of(30), "open-questions.md": questions_of(9)})
    lines = package_of(make(), "require", "requirements").items[0].lines
    assert lines[0].startswith("! lượt chấm require-contextual làm bằng tay")
    assert "… và 23 dòng nữa trong requirements.md" in lines
    for n in range(1, 10):
        assert "Q-%d Câu hỏi %d?" % (n, n) in lines and "  tạm giả định: giả định %d" % n in lines


def test_an_assumption_is_never_cut_short(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    long = QUESTIONS.replace("khoá 15 phút", LONG + "mở sau mười lăm phút")
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "open-questions.md": long})
    said = " ".join(line.strip() for line in package_of(make(), "require", "requirements").items[0].lines)
    assert "mở sau mười lăm phút" in said and "…" not in said.split("Q-1")[1]


def test_a_warning_of_a_long_report_is_not_cut(at_verify: Work, monkeypatch: pytest.MonkeyPatch) -> None:
    at_verify.report("merge", *[FIND % (n, "block") for n in range(1, 31)])
    at_verify.judged()
    lines = of_report(at_verify).items[-1].lines
    person.approve(at_verify.work, of_report(at_verify), TYPED)  # the fence first; the report item is next
    lines = package_of(at_verify.ctx(), "verify", "review-report").items[-1].lines
    assert any("làm bằng phiên mở tay" in line for line in lines[:3])


def test_the_reason_of_a_new_dependency_is_shown_in_full(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS})
    monkeypatch.setattr(implement, "deps_needing_people", lambda ctx: {"left-pad": ("1.3.0", WHY)})
    lines = package_of(make(), "implement", "aw confirm dep:left-pad").items[0].lines
    assert " ".join(lines[1:]) == "lý do của agent: " + WHY


# --- D-218: what is told when a command fails, or is not to run --------------------------------------


def breaks_after(monkeypatch: pytest.MonkeyPatch, writes: int, error: Exception) -> None:
    real = store.save_record
    done: List[int] = []

    def save(*args: Any, **kwargs: Any) -> Any:
        if len(done) == writes:
            raise error
        done.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(commands, "save_record", save)


def test_a_failure_after_some_marks_says_which(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS, "design.md": TWO_DECISIONS})
    package = package_of(make(), "design", "DEC-1", "DEC-2", "design")
    monkeypatch.setattr(person, "_look", lambda work: (package, None))
    breaks_after(monkeypatch, 2, GitError("git commit lỗi (index.lock đã có)"))
    found = person.command(WorkDir(repo, NAME), "aw-approve", package.code, "/aw-approve " + package.code, "s1")
    assert not found.go_on and found.text.startswith("aw · CHƯA ghi hết: ")
    assert "Đã ghi: DEC-1, DEC-2. Chưa ghi: design.\n     Gõ lại lệnh để ghi phần còn lại." in found.text
    assert "index.lock" in found.text and "GitError" not in found.text


def test_a_failure_before_any_mark_is_nothing_written(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS})
    package = package_of(make(), "require", "requirements")
    breaks_after(monkeypatch, 0, GitError("git treo"))
    with pytest.raises(GitError, match="git treo"):
        person.approve(WorkDir(repo, NAME), package, "/aw-approve")


def test_a_rejection_half_done_says_which(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    make = saved_work(repo, monkeypatch, {"requirements.md": REQUIREMENTS})
    done: List[str] = []

    def one_then_fail(console: Any, work: Any, target: str, reason: str) -> str:
        if done:
            raise Refused("không ghi được dấu")
        done.append(target)
        assert store.save_record(work, approvals.record("reject", target, "sha256:x", approvals.who(console, work.git), note=reason), "aw: từ chối %s" % target)
        return "đã từ chối `%s`" % target

    monkeypatch.setattr(commands, "reject", one_then_fail)
    held = (Item("EXC-1", "EXC-1", ("x",), "d"), Item("EXC-2", "EXC-2", ("x",), "d"))
    package = Package(NAME, "implement", held, (), (), (), "", code_of(held), False, False, "")
    with pytest.raises(person.Partly, match=r"không ghi được dấu\. Đã ghi: EXC-1\. Chưa ghi: EXC-2\."):
        person.reject(WorkDir(repo, NAME), package, "không", "/aw-reject không")
    assert make().records


@pytest.mark.parametrize("words", ["khoá của tôi là %s", "Q-1 dùng %s được không?", "REQ-1 tại sao %s"])
def test_words_holding_a_secret_never_reach_the_agent(asked: Flow, words: str) -> None:
    found = send(asked, "aw", words % SECRET)
    assert found == person.Answer(False, "aw · CHƯA ghi: lệnh giống một secret nên không ghi (không in lại)")


@pytest.mark.parametrize("looked", [False, True], ids=["before the engine saw the merge", "after it"])
def test_a_merged_work_is_not_opened_again(at_deploy: Any, looked: bool) -> None:
    flow = at_deploy.flow
    at_deploy.to_gate()
    at_deploy.merge_ff()
    if looked:
        at_deploy.step()
    before = len(commands.build(flow.work).records)
    for name, words in (("aw-reject", "tên biến chưa đẹp"), ("aw", "REQ-1 đổi ý"), ("aw", "rủi ro cao")):
        found = send(flow, name, words)
        assert found == person.Answer(False, "aw · CHƯA ghi: việc này đã merge. Muốn đổi thì mở việc mới."), (words, found)
    assert len(commands.build(flow.work).records) == before


def test_a_package_printed_wrong_is_told_to_the_person(asked: Flow) -> None:
    package = now(asked.work)
    wrong = "```text\n%s\n```" % render(package).replace("REQ-1", "REQ-9")
    found = person.stop(asked.work, wrong, True, "s1")
    assert found == person.Answer(True, "aw · agent in không đúng gói %s: đừng dựa vào khối nó vừa in. Gõ /aw để xem gói thật." % package.code)
    assert remembered(asked.work) is None


@pytest.mark.parametrize("status, said", [("pending", "đã merge, chưa có kết quả phát hành"), ("failed", "bản phát hành v1 không đạt")])
def test_what_only_next_finds_is_still_shown(at_deploy: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: str, said: str) -> None:
    control = _merged_release(at_deploy, tmp_path, monkeypatch)
    control.write_text(_report(status), encoding="utf-8")
    flow = at_deploy.flow
    assert at_deploy.next()[0] == 0
    code, out = flow.run("show", "--package")
    assert code == 0 and "CẦN BẠN LÀM" in out and said in out and "gõ `/aw tiếp`" in out
    assert send(flow, "aw") == person.Answer(False, out.strip())
    held = person.stop(flow.work, "Xong.", False, "s1")
    assert held is not None and not held.go_on and out.strip() in held.text
    assert person.stop(flow.work, "```text\n%s\n```" % out.strip(), False, "s1") is None
    found = send(flow, "aw-approve")
    assert not found.go_on and "không có gì chờ bạn duyệt" in found.text  # nothing is approved from what was kept
    control.write_text(_report("success"), encoding="utf-8")
    assert at_deploy.next()[0] == 0
    assert said not in flow.run("show", "--package")[1]


def test_a_merge_made_on_the_server_is_seen_before_reopening(at_deploy: Any) -> None:
    flow = at_deploy.flow
    at_deploy.to_gate()
    at_deploy.repo.run("push", "-q", "origin", "aw/%s:refs/heads/theirs" % NAME)
    at_deploy.origin.run("update-ref", "refs/heads/main", "refs/heads/theirs")  # nothing here has heard of it
    found = send(flow, "aw-reject", "tên biến chưa đẹp")
    assert found == person.Answer(False, "aw · CHƯA ghi: việc này đã merge. Muốn đổi thì mở việc mới.")
