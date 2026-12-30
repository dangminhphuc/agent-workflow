"""The rules a person sets (spec SP10 §5.5, SP10c Task 1): their forms, the closed list, and where they are kept."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw import judge, lessons, packages, records, review, reviewer, rules
from aw.cli import main
from aw.console import Refused
from aw.git import Git, GitError
from aw.loop import Step
from aw.rules import CONSTRAINT, DECIDE, DELEGATE

from .conftest import FakeConsole
from .test_approvals import fake_secret
from .test_git import copy_clone, with_origin
from .test_review import approve_report
from .test_reviewer import started

BY = {"name": "Lan", "email": "lan@example.invalid"}
WORK = "2026-12-30-x"
SMALL = "tự quyết: phát hiện nên sửa → bỏ qua"


@pytest.fixture
def origin(repo: Git, tmp_path: Path) -> Git:
    with_origin(repo, tmp_path)
    return repo


def add(git: Git, line: str, work: Optional[str] = None) -> rules.Rule:
    found, said = rules.add(git, line, "lời: " + line, work, BY)
    assert said is None, said
    return found


@pytest.mark.parametrize(
    "typed, wanted",
    [
        ("ràng buộc: không thêm thư viện mới", (CONSTRAINT, "ràng buộc: không thêm thư viện mới", None)),
        ("  Rang buoc :  không   thêm thư viện mới. ", (CONSTRAINT, "ràng buộc: không thêm thư viện mới.", None)),
        (SMALL, (DECIDE, SMALL, "skip")),
        ("tu quyet: phat hien nen sua -> bo qua", (DECIDE, SMALL, "skip")),
        ("Tự quyết:phát hiện nên sửa->sửa", (DECIDE, "tự quyết: phát hiện nên sửa → sửa", "fix")),
        ("tự quyết: phát hiện nên sửa → agent chọn", (DECIDE, "tự quyết: phát hiện nên sửa → agent chọn", "agent")),
        (
            "tự quyết: phát hiện nên sửa “Phát hiện quét không chặn của nhóm secret” → bỏ qua",
            (DECIDE, "tự quyết: phát hiện nên sửa “Phát hiện quét không chặn của nhóm secret” → bỏ qua", "skip"),
        ),
        ('tu quyet: phat hien nen sua "loại A -> B"  ->  bo qua', (DECIDE, "tự quyết: phát hiện nên sửa “loại A -> B” → bỏ qua", "skip")),
        ("tự quyết: lưu bền → agent chọn", (DECIDE, "tự quyết: lưu bền → agent chọn", "agent")),
        ("uỷ quyền: yêu cầu", (DELEGATE, "uỷ quyền: yêu cầu", None)),
        ("ủy quyền: thiết kế, phạm vi , yêu cầu", (DELEGATE, "uỷ quyền: phạm vi, yêu cầu, thiết kế", None)),
        ("uy quyen: pham vi va thiet ke", (DELEGATE, "uỷ quyền: phạm vi, thiết kế", None)),
    ],
)
def test_every_form_is_read_back_as_written(typed: str, wanted: Any) -> None:
    assert rules.parse(typed) == wanted
    assert rules.parse(wanted[1]) == wanted  # what the engine writes is a form too


@pytest.mark.parametrize(
    "typed",
    [
        "", "ràng buộc:", "ràng buộc", "phát hiện nhỏ thì tự bỏ qua", "tự quyết: phát hiện nên sửa", "tự quyết: phát hiện nên sửa → xoá",
        "tự quyết: lưu bền → bỏ qua", "tự quyết: phát hiện → bỏ qua", "uỷ quyền:", "uỷ quyền: yêu cầu, bữa trưa", "tự quyết: phát hiện nên sửa “” → bỏ qua",
        "luật: gì đó", "tự quyết: mọi thứ → agent chọn",
    ],
)
def test_a_line_of_no_form_is_refused_with_the_forms(typed: str) -> None:
    with pytest.raises(Refused) as e:
        rules.parse(typed)
    for form in ("ràng buộc: ", "tự quyết: phát hiện nên sửa", "tự quyết: lưu bền", "uỷ quyền: "):
        assert form in str(e.value)


@pytest.mark.parametrize("prefix, tail", [("tự quyết: ", " → agent chọn"), ("uỷ quyền: ", ""), ("uỷ quyền: yêu cầu, ", "")])
@pytest.mark.parametrize(
    "what",
    [
        "merge", "phát hành", "đường lui", "báo cáo rà", "lời chấp nhận", "mức rủi ro", "ngoại lệ", "lời khai",
        "file hàng rào", "mã nhạy cảm", "phụ thuộc mới", "sự cố ở operate",
    ],
)
def test_what_can_never_be_delegated_is_refused(prefix: str, tail: str, what: str) -> None:
    with pytest.raises(Refused, match="không bao giờ giao được"):
        rules.parse(prefix + what + tail)


def test_the_closed_list_is_what_the_person_approved() -> None:
    assert dict(rules.ALLOWED) == {
        (DECIDE, rules.FINDING): ("review-report:FIND",),
        (DECIDE, rules.DURABLE): ("requirements:REQ", "design:DEC"),
        (DELEGATE, "phạm vi"): ("work-item",),
        (DELEGATE, "yêu cầu"): ("requirements",),
        (DELEGATE, "thiết kế"): ("design",),
    }


def test_two_machines_set_a_rule_at_once(origin: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    other = copy_clone(tmp_path, "other")
    real = Git.push
    calls: List[int] = []

    def racing(self: Git, local: str, remote: str, timeout: int = 120) -> Any:
        if not calls:
            calls.append(1)
            add(other, "ràng buộc: tên không dấu")
        return real(self, local, remote, timeout)

    monkeypatch.setattr(Git, "push", racing)
    assert add(origin, SMALL).number == 2
    found = [(r.number, r.line) for r in rules.load(origin)]
    assert found == [(1, "ràng buộc: tên không dấu"), (2, SMALL)]


def test_a_rule_set_without_the_network_outlives_what_others_wrote(origin: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    other = copy_clone(tmp_path, "other")
    monkeypatch.setattr(Git, "push", lambda self, local, remote, timeout=120: "mạng đứt")
    mine, said = rules.add(origin, SMALL, "nhỏ thì bỏ", None, BY)
    assert said == "mạng đứt" and [r.line for r in rules.load(origin)] == [SMALL]
    monkeypatch.undo()
    add(other, "ràng buộc: tên không dấu")
    assert records.write(origin, WORK, {"delivery-result.md": "xong\n"}, "aw: kết quả") is None  # not a word of the rules
    assert [(r.number, r.line) for r in rules.load(origin)] == [(1, "ràng buộc: tên không dấu"), (2, SMALL)]
    assert records.read(origin, WORK, "delivery-result.md") == "xong\n"


def test_a_number_is_never_used_again(origin: Git) -> None:
    assert [add(origin, SMALL).number, add(origin, "ràng buộc: a b c").number] == [1, 2]
    dropped, said = rules.drop(origin, 2, BY)
    assert said is None and dropped.dropped is not None and dropped.dropped["name"] == "Lan"
    assert add(origin, "ràng buộc: a b c").number == 3
    assert [r.number for r in rules.standing(rules.load(origin), WORK)] == [1, 3]
    with pytest.raises(Refused, match="đã thu hồi"):
        rules.drop(origin, 2, BY)
    with pytest.raises(Refused, match="không có luật 9"):
        rules.drop(origin, 9, BY)


def test_a_rule_holds_from_when_it_was_set_until_it_was_dropped(origin: Git) -> None:
    first = add(origin, SMALL)
    add(origin, "uỷ quyền: yêu cầu", WORK)
    dropped, _ = rules.drop(origin, 1, BY)
    found = rules.load(origin)
    assert dropped.dropped is not None
    assert [r.number for r in rules.standing(found, WORK)] == [2] and rules.standing(found, "2026-01-01-khác") == []
    assert [r.number for r in rules.standing(found, WORK, first.at)] == [1]
    assert rules.standing(found, WORK, "2020-01-01T00:00:00.000000Z") == []
    assert [r.number for r in rules.standing(found, WORK, dropped.dropped["at"])] == [2]
    assert rules.standing(found, WORK, "hôm qua") == []


def test_a_repo_without_origin_keeps_its_rules_at_home(repo: Git) -> None:
    assert add(repo, SMALL).number == 1 and rules.drop(repo, 1, BY)[1] is None  # nothing to say: there is nowhere to push


def test_a_rule_that_could_not_be_written_is_not_said_to_be_set(origin: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    add(origin, SMALL)

    def full(self: Git, paths: Any, message: str) -> str:
        raise GitError("hết chỗ trên đĩa")

    monkeypatch.setattr(Git, "commit", full)
    with pytest.raises(Refused, match="chưa ghi được.*hết chỗ trên đĩa"):
        rules.add(origin, "ràng buộc: a b c", "x", None, BY)
    with pytest.raises(Refused, match="chưa ghi được.*hết chỗ trên đĩa"):
        rules.drop(origin, 1, BY)
    assert [(r.line, r.dropped) for r in rules.load(origin)] == [(SMALL, None)]


def test_a_delegation_names_one_work_and_the_others_none(origin: Git) -> None:
    with pytest.raises(Refused, match="của một việc"):
        rules.add(origin, "uỷ quyền: yêu cầu", "x", None, BY)
    assert add(origin, SMALL, WORK).work is None


def test_a_rule_with_a_secret_is_refused(origin: Git) -> None:
    secret = fake_secret()
    for line, words in (("ràng buộc: dùng khoá %s" % secret, "x"), (SMALL, "bỏ qua " + secret)):
        with pytest.raises(Refused) as e:
            rules.add(origin, line, words, None, BY)
        assert secret not in str(e.value)
    assert rules.load(origin) == []


@pytest.mark.parametrize(
    "text",
    [
        "{", "[]", '{"format": 2, "rules": []}', '{"format": 1}', '{"format": 1, "rules": [1]}',
        '{"format": 1, "rules": [{"number": 1, "kind": "decide", "line": "tự quyết: merge → agent chọn", "words": "x", "work": null, "by": {"name": "a", "email": "b"}, "at": "2026-01-01T00:00:00Z", "dropped": null}]}',
    ],
)
def test_a_broken_file_gives_no_rule(origin: Git, text: str) -> None:
    add(origin, SMALL)
    assert records.update(origin, rules.PATH, lambda old: text, "hỏng") is None
    with pytest.raises(Refused, match="luật"):
        rules.load(origin)
    with pytest.raises(Refused):
        rules.add(origin, "ràng buộc: a b c", "x", None, BY)


def test_a_line_changed_by_hand_is_no_rule(origin: Git) -> None:
    add(origin, SMALL)

    def widened(old: Optional[str]) -> str:
        data: Dict[str, Any] = json.loads(old or "")
        data["rules"][0]["kind"] = "constraint"
        return json.dumps(data)

    assert records.update(origin, rules.PATH, widened, "sửa tay") is None
    with pytest.raises(Refused):
        rules.load(origin)


@pytest.mark.parametrize(
    "first, second",
    [
        (SMALL, "tự quyết: phát hiện nên sửa → sửa"),
        ("tự quyết: phát hiện nên sửa “A” → bỏ qua", "tự quyết: phát hiện nên sửa “a” → agent chọn"),
    ],
)
def test_opposite_rules_are_refused(origin: Git, first: str, second: str) -> None:
    add(origin, first)
    with pytest.raises(Refused, match="trái luật 1.*bỏ 1"):
        rules.add(origin, second, "x", None, BY)
    with pytest.raises(Refused, match="đã có luật 1"):
        rules.add(origin, first, "x", None, BY)
    rules.drop(origin, 1, BY)
    assert add(origin, second).number == 2


def test_a_rule_for_one_kind_stands_beside_the_one_for_all(origin: Git) -> None:
    add(origin, SMALL)
    add(origin, "tự quyết: phát hiện nên sửa “A” → sửa")
    found = rules.standing(rules.load(origin), WORK)
    assert [r.number for r in (rules.for_finding(found, "a"), rules.for_finding(found, "B")) if r] == [2, 1]
    assert rules.for_finding([], "A") is None


def test_lessons_suggest_a_line_that_can_be_set() -> None:
    for kind, chosen in (("Phát hiện quét không chặn của nhóm secret", "skip"), (lessons._BY_AGENT, "fix")):
        habit = lessons.Habit(kind, {chosen: [("w", "FIND-1")]})
        assert rules.parse(lessons.rule(habit)) == (DECIDE, lessons.rule(habit), chosen)
        assert "“%s”" % kind in lessons.rule(habit)


def test_nothing_is_written_when_the_repo_has_no_rule(origin: Git) -> None:
    assert rules.load(origin) == [] and origin.head("refs/heads/" + records.RECORDS_BRANCH) is None


def test_the_command_lists_adds_and_drops(origin: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(origin.root)

    def run(*argv: str, answers: Optional[List[str]] = None) -> str:
        console = FakeConsole(answers if answers is not None else [], interactive=answers is not None)
        code = main(["rule", *argv], console)
        return "%d %s" % (code, "\n".join(console.output))

    assert "Chưa có luật nào" in run()
    assert run("add", SMALL).startswith("1") and rules.load(origin) == []  # no person at a terminal
    said = run("add", SMALL, answers=["yes"])
    assert said.startswith("0") and "luật 1" in said and SMALL in said
    assert run("add", "ràng buộc: a b c", answers=["không"]).startswith("1") and len(rules.load(origin)) == 1
    assert "1. " + SMALL in run() and "Lan" not in run("add", "sai", answers=["yes"])
    assert run("drop", "1").startswith("1") and len(rules.standing(rules.load(origin), WORK)) == 1
    assert run("drop", "1", answers=["yes"]).startswith("0") and "Chưa có luật nào" in run()


# --- constraints reach the agents (Task 2) ----------------------------------------------------------------

NO_LIBRARY = "ràng buộc: không thêm thư viện mới"


def test_a_constraint_is_in_every_package(repo: Git) -> None:
    ctx = started(repo, None)
    rule = add(repo, NO_LIBRARY)
    add(repo, SMALL)  # not a constraint
    assert rule.number == 1 and review.open_round(ctx) == 2
    assert review.rounds(ctx)["2"]["constraints"] == [{"line": rule.line, "at": rule.at}]
    made = [packages.work(ctx, Step("implement", kind, ["x"], "chữ")) for kind in ("work", "fix")]
    made += [judge.package(ctx, judge.PASSES["require"][0]), reviewer.package(ctx, 2, [])]
    for text in made:
        assert "## Constraints of the person\n\n- luật 1: không thêm thư viện mới\n" in text and "luật 2" not in text
    assert all("Không làm được mà không trái một luật thì dừng và nói với người; hai luật trái nhau cũng vậy." in text for text in made[:2])


def test_no_rule_no_line(repo: Git) -> None:
    ctx = started(repo, None)
    add(repo, SMALL)
    assert review.open_round(ctx) == 2 and "constraints" not in review.rounds(ctx)["2"]
    made = [packages.work(ctx, Step("implement", "work", [], "chữ")), judge.package(ctx, judge.PASSES["require"][0]), reviewer.package(ctx, 2, [])]
    assert not any("Constraints of the person" in text for text in made)


def test_the_review_agent_judges_constraints_only_when_there_are_some(repo: Git) -> None:
    ctx = started(repo, None)
    assert "CAP-verify-20" not in reviewer.capabilities(ctx)
    add(repo, NO_LIBRARY)
    assert "CAP-verify-20" not in reviewer.capabilities(ctx)  # the round was open already
    review.open_round(ctx)
    assert "CAP-verify-20" in reviewer.capabilities(ctx) and "CAP-verify-20" in reviewer.package(ctx, 2, [])


def test_a_constraint_set_later_does_not_reopen_an_approved_report(repo: Git) -> None:
    ctx = started(repo, None)
    approve_report(ctx, 1)
    add(repo, NO_LIBRARY)
    ctx._parsed.clear()
    assert review.needed(ctx) is False and review.approved(ctx) == 1 and "CAP-verify-20" not in reviewer.capabilities(ctx)


def test_a_dropped_constraint_is_gone_from_the_next_package(repo: Git) -> None:
    ctx = started(repo, None)
    add(repo, NO_LIBRARY)
    review.open_round(ctx)
    rules.drop(repo, 1, BY)
    assert "Constraints of the person" not in packages.work(ctx, Step("implement", "work", [], "chữ"))
    assert "- luật 1: không thêm thư viện mới" in reviewer.package(ctx, 2, [])  # it held when the round was opened
    assert review.open_round(ctx) == 3
    assert "CAP-verify-20" not in reviewer.capabilities(ctx) and "Constraints of the person" not in reviewer.package(ctx, 3, [])


def test_rules_that_cannot_be_read_stop_the_agent(repo: Git) -> None:
    ctx = started(repo, None)
    add(repo, NO_LIBRARY)
    review.open_round(ctx)
    records.update(repo, rules.PATH, lambda old: "{", "hỏng")
    text = packages.work(ctx, Step("implement", "work", [], "chữ"))
    assert "## Constraints of the person\n\n- không đọc được file luật" in text and "Dừng và nói với người." in text
    with pytest.raises(Refused, match="không đọc được file luật"):
        reviewer.package(ctx, 2, [])
    with pytest.raises(Refused, match="không đọc được file luật"):
        review.open_round(ctx)
