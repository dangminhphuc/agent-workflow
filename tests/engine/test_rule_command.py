"""`/aw-rule`: from the words of the person to a rule in force, and back (spec SP10 §5.5; SP10c Task 5)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import guard, notify, pending, person, proposed, records, rules
from aw.adapters import claude
from aw.console import Refused
from aw.git import Git
from aw.guard import Allow, Deny
from aw.rules import PATH, Rule

from .checks_data import NAME
from .flow_data import Flow
from .guide_helpers import REPO
from .test_git import with_origin
from .test_people import Work
from .test_person import now, send
from .test_rules import SMALL, add
from .test_ruled import reported

WORDS = "phát hiện nhỏ thì tự bỏ qua, ghi lý do"
KEPT = "aw · đã giữ nguyên văn lời bạn, chưa có luật nào. Agent viết nó thành luật rồi trình bạn duyệt."
OTHER = "ràng buộc: không thêm thư viện mới"
ALL = "uỷ quyền: phạm vi, yêu cầu, thiết kế"


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


@pytest.fixture
def asked(flow: Flow) -> Flow:
    """A work whose requirements wait on the person."""
    flow.to_plan_approved()
    flow.to_require_saved()
    assert flow.next()["step"] == "human"
    return flow


def told(flow: Flow, words: str) -> str:
    """What the person is shown for words that are a line of the forms."""
    found = send(flow, "aw-rule", words)
    assert not found.go_on, found
    return found.text


def code(flow: Flow) -> str:
    package = proposed.waiting(flow.work)
    assert package is not None
    return package.code


def kept(flow: Flow) -> List[Rule]:
    return rules.load(flow.repo)


def in_block(text: str) -> str:
    return "Tôi hiểu luật như dưới.\n\n```text\n%s\n```" % text


def test_a_rule_from_words_to_force(flow: Flow, tmp_path: Path) -> None:
    with_origin(flow.repo, tmp_path)
    assert send(flow, "aw-rule", WORDS) == person.Answer(True, KEPT) and proposed.waiting(flow.work) is None
    code_, screen = flow.run("rule", "propose", SMALL, interactive=False)
    assert code_ == 0 and kept(flow) == []
    screen = screen.strip("\n")
    assert screen.splitlines()[:5] == [
        "aw · %s   luật mới, chưa có hiệu lực" % NAME,
        "  Lời bạn   : “%s”" % WORDS,
        "  Tôi hiểu  : tự quyết · phát hiện nên sửa → bỏ qua",
        "  Áp cho    : mọi việc của repo này, tới khi bạn thu hồi",
        "  Không đụng: phát hiện mức chặn; mức rủi ro; merge; phát hành",
    ]
    assert "  /aw-approve                   đúng ý, cho hiệu lực" in screen and screen.endswith("Mã %s" % code(flow))
    held = person.stop(flow.work, "Tôi đã đặt luật.", False, "s1")
    assert held is not None and not held.go_on and screen in held.text  # word for word, or the turn does not end
    assert not send(flow, "aw-approve").go_on  # not shown to this person yet
    assert flow.ok("show", "--package").strip("\n") == screen
    proposed.keep(flow.work, WORDS)
    flow.ok("rule", "propose", SMALL)
    assert person.stop(flow.work, in_block(screen), False, "s1") is None
    done = send(flow, "aw-approve")
    assert done.go_on and done.text == "aw · Đã đặt luật 1. %s. Thu hồi: `/aw-rule bỏ 1`." % SMALL
    [rule] = kept(flow)
    assert (rule.line, rule.words, rule.work) == (SMALL, WORDS, None)
    assert (rule.by["via"], rule.by["words"]) == ("claude", "/aw-approve") and len(rule.by["code"]) == 4
    assert SMALL in (records.text(flow.repo, PATH) or "") and proposed.kept(flow.work) is None
    assert flow.run("rule", "propose", SMALL)[0] == 1


def test_a_line_of_the_form_needs_no_agent(flow: Flow) -> None:
    text = told(flow, "rang buoc: không thêm thư viện mới")
    assert "Tôi hiểu  : ràng buộc · không thêm thư viện mới" in text and "không cho agent quyết thay bạn điều gì" in text
    done = send(flow, "aw-approve", code(flow).lower())
    assert done.go_on and [r.line for r in kept(flow)] == [OTHER]
    assert send(flow, "aw-rule").text.startswith("aw · Luật đang có hiệu lực:\n  1. " + OTHER)


def test_a_line_that_cannot_be_a_rule_is_refused_at_once(flow: Flow) -> None:
    for words, why in (("uỷ quyền: merge", "“merge” không bao giờ giao được"), ("tự quyết: phát hiện nên sửa", "thiếu `→`")):
        found = send(flow, "aw-rule", words)
        assert not found.go_on and why in found.text and "các khuôn đặt được" in found.text
    assert proposed.kept(flow.work) is None


def test_a_second_rule_replaces_the_one_proposed(flow: Flow) -> None:
    told(flow, SMALL)
    old = code(flow)
    assert send(flow, "aw-rule", "đừng thêm thư viện nào").go_on and proposed.waiting(flow.work) is None
    assert "không có gì chờ bạn duyệt" in send(flow, "aw-approve", old).text and kept(flow) == []
    text = told(flow, OTHER)
    assert "không thêm thư viện mới" in text and code(flow) != old
    said = send(flow, "aw-approve", old)
    assert not said.go_on and "mã %s không phải của luật đang chờ" % old in said.text and kept(flow) == []


def test_two_things_wait_and_no_code_is_refused(asked: Flow) -> None:
    step = now(asked.work)
    text = told(asked, SMALL)
    assert send(asked, "aw").text == text  # the rule comes first
    found = send(asked, "aw-approve")
    assert not found.go_on and "hai thứ cùng chờ bạn" in found.text
    assert "/aw-approve %s   luật mới" % code(asked) in found.text and "/aw-approve %s   gói ở require (2/8)" % step.code in found.text
    assert person.screen(asked.work, step) in found.text and kept(asked) == []
    wrong = send(asked, "aw-approve", "ZZZZ")
    assert "mã ZZZZ không phải của cái nào đang chờ" in wrong.text
    assert send(asked, "aw-approve", step.code).text == "aw · đã duyệt gói %s" % step.code
    assert kept(asked) == [] and proposed.waiting(asked.work) is not None
    assert send(asked, "aw-approve", code(asked)).go_on and len(kept(asked)) == 1


def test_rejecting_drops_the_rule_not_the_package(asked: Flow) -> None:
    told(asked, SMALL)
    found = send(asked, "aw-reject")
    assert found == person.Answer(False, "aw · đã bỏ luật đang trình, không luật nào được đặt. Gói ở require (2/8) vẫn chờ bạn: gõ /aw để xem.")
    assert proposed.kept(asked.work) is None and kept(asked) == [] and now(asked.work).items
    told(asked, SMALL)
    assert send(asked, "aw-reject", "requirements: thiếu ý").go_on  # named: the package of the step
    assert proposed.waiting(asked.work) is not None and asked.next()["step"] == "work"


@pytest.mark.parametrize("words", ["bỏ 1", "bo 1", "thu hồi luật 1.", "Bỏ luật 1"])
def test_dropping_is_at_once(flow: Flow, words: str) -> None:
    add(flow.repo, SMALL)
    found = send(flow, "aw-rule", words)
    assert not found.go_on and found.text.startswith("aw · Đã thu hồi luật 1. " + SMALL)
    assert kept(flow)[0].dropped is not None
    assert "luật 1 đã thu hồi rồi" in send(flow, "aw-rule", words).text
    assert "Chưa có luật nào" in send(flow, "aw-rule").text


def test_the_agent_proposes_nothing_on_its_own(flow: Flow) -> None:
    found, said = flow.run("rule", "propose", SMALL, interactive=False)
    assert found == 1 and "không có lời nào của người đang chờ" in said
    assert send(flow, "aw-rule", "luật này để làm gì?").go_on and proposed.kept(flow.work) is None


def test_the_agent_cannot_add_or_drop() -> None:
    aw = "python3 aw/aw.py rule "
    for said in ("add '%s'" % SMALL, "drop 1", "--x add y"):
        found = guard.shell_rule(aw + said)
        assert isinstance(found, Deny) and "lệnh của người" in found.reason
    for said in ('propose "tự quyết: phát hiện nên sửa “lỗi chữ” → bỏ qua"', 'propose "tự quyết: lưu bền -> agent chọn"', "use FIND-1 'skip: nhỏ'", ""):
        assert isinstance(guard.shell_rule(aw + said), Allow), said


def test_words_with_a_secret_are_not_kept(flow: Flow) -> None:
    secret = "AKIA" + "Q7RSTUVWX2YZABCD"
    found = send(flow, "aw-rule", "luôn dùng khoá %s" % secret)
    assert not found.go_on and secret not in found.text and proposed.kept(flow.work) is None
    assert send(flow, "aw-rule", WORDS).go_on
    out = flow.run("rule", "propose", "ràng buộc: dùng %s" % secret)[1]
    assert "giống một secret" in out and secret not in out
    with pytest.raises(Refused, match="dài quá"):
        proposed.keep(flow.work, "x" * 1001)


def test_the_trial_names_the_findings(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with_origin(repo, tmp_path)
    work = Work(repo, monkeypatch)
    reported(work, "block", "should-fix", "should-fix")
    assert proposed.keep(work.work, SMALL)
    package = proposed.waiting(work.work)
    assert package is not None and "Thử       : trong việc này nó sẽ bỏ qua: FIND-2, FIND-3" in package.items[0].lines


def test_the_guide_shows_this_screen(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with_origin(repo, tmp_path)
    work = Work(repo, monkeypatch)
    reported(work, "block", "should-fix", "should-fix")
    assert not proposed.keep(work.work, WORDS)  # not a line of the forms: the agent writes it
    screen = pending.render(proposed.propose(work.work, SMALL))
    page = (REPO / "docs" / "guide" / "claude-code.md").read_text(encoding="utf-8").partition("### Đặt luật\n")[2]
    shown = page.partition("> /aw-rule %s\n%s\n\n" % (WORDS, KEPT))[2].partition("\n```")[0]
    assert shown.splitlines()[1:-1] == screen.splitlines()[1:-1] and shown.splitlines()[-1].startswith("Mã ")


def test_a_delegation_settles_the_risk_and_names_what_still_waits(flow: Flow) -> None:
    flow.to_plan_saved("untrusted")
    text = told(flow, ALL)
    assert "Áp cho    : chỉ việc này; hết khi việc xong" in text
    assert "Bạn chốt  : việc này rủi ro thường. Agent thấy khác thì uỷ quyền dừng và hỏi bạn" in text
    assert "phạm vi vẫn sẽ chờ bạn: nguồn 1 do người ngoài viết" in text
    assert "Bạn chốt" not in told(flow, "uỷ quyền: phạm vi")
    assert send(flow, "aw-approve", code(flow)).go_on
    assert [r.work for r in kept(flow)] == [NAME]


def test_a_rule_that_clashes_is_told_before_the_yes(flow: Flow) -> None:
    add(flow.repo, SMALL)
    assert "đã có luật 1" in send(flow, "aw-rule", SMALL).text
    assert "trái luật 1" in send(flow, "aw-rule", "tự quyết: phát hiện nên sửa → sửa").text


def test_what_is_told_outside_names_a_rule(flow: Flow) -> None:
    told(flow, SMALL)
    package = proposed.waiting(flow.work)
    assert package is not None and notify.message(package) == "aw · %s: chờ bạn duyệt một luật mới" % NAME


def test_a_kept_file_that_cannot_be_read_is_nothing(flow: Flow) -> None:
    told(flow, SMALL)
    path = flow.tree / ".aw" / "rule" / (NAME + ".json")
    good: Dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    for bad in ("{", "[]", json.dumps({**good, "line": "uỷ quyền: merge"}), json.dumps({**good, "words": 1})):
        path.write_text(bad, encoding="utf-8")
        assert proposed.kept(flow.work) is None and proposed.waiting(flow.work) is None


def test_the_session_command_reaches_the_engine(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(flow.tree))
    event = {"hook_event_name": "UserPromptExpansion", "command_name": "aw-rule", "command_args": OTHER, "session_id": "s1", "cwd": str(flow.tree)}
    said = json.loads(claude.person(json.dumps(event)))
    assert said["decision"] == "block" and "luật mới, chưa có hiệu lực" in said["reason"]
    text = claude.PERSON_COMMANDS[".claude/commands/aw-rule.md"]
    assert "rule propose" in text and rules.FORMS in text and "disable-model-invocation: true" in text
