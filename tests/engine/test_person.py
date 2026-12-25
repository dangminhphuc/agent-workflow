"""What the person of an agent session does, by the functions of the terminal commands (spec SP10 §5.2)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Callable, Dict, List, Optional, Tuple

import pytest

from aw import approvals, commands, loop, machine_runs, person, review
from aw.checks import Context
from aw.console import Refused
from aw.git import Git
from aw.pending import Item, Package, code_of, current
from aw.store import APPROVALS_FILE, WorkDir, save_files

from .checks_data import CONTRACT, DESIGN, NAME, REQUIREMENTS, loaded_declaration
from .conftest import FakeConsole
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
        with pytest.raises(Refused, match=r"hỏng giữa chừng\nđã ghi: `FIND-1`; chưa ghi: `accept`, `review-report`"):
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
