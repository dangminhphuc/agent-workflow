"""The work commands at the command line: who may run them, what they refuse, what they print
(spec SP4a §5.2, §5.6; SP3a §5.7, §5.8)."""

from __future__ import annotations

import json
from typing import Dict, List

import pytest

from aw import approvals
from aw.git import Git
from aw.store import WorkDir, _parts

from .checks_data import QUESTIONS, REQUIREMENTS
from .flow_data import Flow

BLOCKING = QUESTIONS.replace("- Level: non-blocking", "- Level: blocking")


def fake_github() -> str:
    return "ghp_" + "a1B2" * 9


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def records(flow: Flow) -> List[approvals.Record]:
    path = flow.work.path / "approvals.json"
    return approvals.load(path) if path.exists() else []


@pytest.mark.parametrize(
    "argv",
    [
        ["approve", "work-item"],
        ["answer", "Q-1"],
        ["set", "head", "Risk", "high"],
        ["reject", "work-item", "sai"],
        ["confirm", "TSK-1"],
        ["continue"],
    ],
)
def test_person_commands_need_a_terminal(flow: Flow, argv: List[str]) -> None:
    flow.to_plan_saved()
    head = flow.git.head("HEAD")
    code, out = flow.run(*argv, interactive=False)
    assert code == 1 and "terminal" in out
    assert flow.git.head("HEAD") == head and records(flow) == []


def test_confirm_rejects_an_unknown_target(flow: Flow) -> None:
    code, out = flow.run("confirm", "work-item")
    assert code == 1 and "không phải đích hợp lệ" in out


def test_approve_needs_yes_and_records_parts(flow: Flow) -> None:
    flow.to_plan_saved()
    assert flow.next()["step"] == "human"
    code, _ = flow.run("approve", "work-item", answers=["ok"])
    assert code == 1 and records(flow) == []
    out = flow.ok("approve", "work-item", answers=["yes"])
    assert "Khoá tài khoản sau 5 lần" in out and "PROJ-42" in out
    found = records(flow)[-1]
    assert (found.kind, found.target, found.digest) == ("approve", "work-item", flow.work.version("work-item"))
    assert found.parts is not None and "sources/1.md" in found.parts
    # committed along, through the save path
    assert flow.git.dirty() == []
    assert "approvals.json" in flow.git.run("show", "--name-only", "--format=", "HEAD")
    assert "đã được duyệt" in flow.ok("approve", "work-item")


def test_reject_sends_the_agent_back_with_the_reason(flow: Flow) -> None:
    flow.to_plan_saved()
    flow.ok("reject", "work-item", "thiếu", "nguồn", "thiết", "kế", answers=["yes"])
    assert records(flow)[-1].note == "thiếu nguồn thiết kế"
    step = flow.next()
    assert (step["stage"], step["step"]) == ("plan", "work")
    assert "người duyệt từ chối `work-item`: thiếu nguồn thiết kế" in step["items"]
    assert "## Rejection" in flow.ok("next")
    code, out = flow.run("reject", "work-item", fake_github(), answers=["yes"])
    assert code == 1 and fake_github() not in out


def test_answer_refuses_what_it_cannot_write(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved(questions=BLOCKING)
    for answers in ([fake_github()], ["", "no"], ["none"], ["x", "có lẽ"], ["a\x1bb"]):
        code, out = flow.run("answer", "Q-1", answers=answers)
        assert code == 1, answers
        assert fake_github() not in out
    assert flow.run("answer", "Q-9", answers=[])[0] == 1
    assert flow.run("answer", "REQ-1", answers=[])[0] == 1
    assert records(flow)[-1].target == "work-item"


def test_answer_keeps_the_agents_draft_in_step(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved(questions=BLOCKING)
    flow.draft("open-questions.md", BLOCKING + "\n## Q-2\n- Level: non-blocking\n- Abuse case: no\n- Assumption: không\n- Answer: none\n\nCâu khác?\n")
    flow.ok("answer", "Q-1", answers=["15 phút", "no", "yes"])
    assert "## Q-2" in flow.read_draft("open-questions.md")
    assert "- Answer: 15 phút" in flow.read_draft("open-questions.md")
    flow.ok("save", "open-questions.md")


def test_set_risk_high_brings_the_abuse_cases_check(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved()
    assert flow.next()["step"] == "human"
    for argv in (["set", "head", "Risk", "huge"], ["set", "REQ-1", "Risk", "high"], ["set", "head", "Answer", "x"], ["set", "ALERT-9", "Resolution", "legitimate"]):
        assert flow.run(*argv, answers=["yes"])[0] == 1, argv
    flow.ok("set", "head", "Risk", "high", answers=["yes"])
    assert "- Risk: high" in (flow.work.read("requirements.md") or "")
    found = records(flow)[-1]
    assert (found.kind, found.target, found.extra["values"]) == ("set", "requirements:head", {"head.Risk": "high"})
    step = flow.next()
    assert step["step"] == "fix" and any("CAP-require-10" in i for i in step["items"])
    # the agent's save keeps the person's value, or is refused
    flow.draft("requirements.md", REQUIREMENTS)
    code, out = flow.run("save", "requirements.md")
    assert code == 1 and "Risk" in out


def test_save_refuses_lowering_a_blocking_question(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved(questions=BLOCKING)
    flow.draft("open-questions.md", QUESTIONS)
    code, out = flow.run("save", "open-questions.md")
    assert code == 1 and "không hạ mức được" in out


def test_save_refuses_changes_outside_the_work(flow: Flow) -> None:
    assert flow.next()["step"] == "work"
    (flow.tree / "README.md").write_bytes("sửa\n".encode("utf-8"))
    flow.draft("work-item.md", flow.item_draft())
    code, out = flow.run("save", "work-item.md")
    assert code == 1 and "INV-017" in out and "README.md" in out


def test_a_hand_edit_is_saved_again(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved()
    saved = flow.work.path / "requirements.md"
    saved.write_bytes(REQUIREMENTS.replace("tài khoản bị khoá.", "tài khoản bị khoá ngay.").encode("utf-8"))
    step = flow.next()
    assert step["step"] == "fix" and any("INV-015" in i for i in step["items"])
    flow.ok("save", "docs/aw/%s/requirements.md" % flow.work.name)
    assert flow.next()["step"] == "human"
    # unknown files, sources alone, missing files
    for name in ("state.json", "sources/1.md", "khong-co.md"):
        assert flow.run("save", name)[0] == 1, name


def test_show_and_status_say_the_step(flow: Flow) -> None:
    flow.to_plan_saved()
    assert flow.next()["step"] == "human"
    shown = flow.ok("show")
    assert shown.splitlines()[:3] == ["step: human", "work: %s" % flow.work.name, "stage: plan"]
    assert "aw approve work-item" in shown
    status = flow.ok("status")
    assert "step: human\nwork: %s\nstage: plan\nwaiting: người: work-item" % flow.work.name in status
    data = json.loads(flow.ok("status", "--json"))
    assert data == {"format": 1, "work": flow.work.name, "stage": "plan", "step": "human", "items": ["work-item"]}


def test_reopen_needs_a_known_stage_and_cause(flow: Flow) -> None:
    flow.to_plan_approved()
    for argv in (
        ["reopen", "khac", "--because", "Q-1", "x"],
        ["reopen", "plan", "--because", "q1", "x"],
        ["reopen", "plan", "--because", "Q-1", fake_github()],
    ):
        code, out = flow.run(*argv, answers=["yes"])
        assert code == 1 and fake_github() not in out, argv
    assert flow.run("reopen", "plan", "Q-1", "x")[0] == 2


# --- what is shown is what is stamped -------------------------------------------------------------


@pytest.mark.parametrize("read", range(1, 8))
def test_approve_stamps_only_what_was_shown(flow: Flow, monkeypatch: pytest.MonkeyPatch, read: int) -> None:
    """The file changes after the person said `yes`, at whichever read the command makes next: the
    command refuses, or stamps exactly the version and parts it showed - never the unseen content."""
    flow.to_plan_saved()
    assert flow.next()["step"] == "human"
    shown = flow.work.texts()
    version, parts = flow.work.version("work-item"), _parts(shown, "work-item")
    seen: Dict[str, int] = {"asked": 0, "reads": 0}
    real = WorkDir.texts

    def texts(self: WorkDir) -> Dict[str, str]:
        out = real(self)
        if seen["asked"]:
            seen["reads"] += 1
            if seen["reads"] == read:
                (self.path / "sources" / "1.md").write_bytes("Một câu khác hẳn.\n".encode("utf-8"))
        return out

    monkeypatch.setattr(WorkDir, "texts", texts)

    def asked() -> None:
        seen["asked"] = 1

    code, out = flow.run("approve", "work-item", answers=["yes"], while_typing={"Gõ yes": asked})
    stamped = [r for r in records(flow) if r.kind == "approve"]
    if code != 0:
        assert stamped == [], out
    else:
        assert [(r.digest, r.parts) for r in stamped] == [(version, parts)], out


def test_approve_refuses_when_the_file_changes_while_the_person_reads(flow: Flow) -> None:
    flow.to_plan_saved()
    assert flow.next()["step"] == "human"

    def change() -> None:
        (flow.work.path / "sources" / "1.md").write_bytes("Một câu khác hẳn.\n".encode("utf-8"))

    code, out = flow.run("approve", "work-item", answers=["yes"], while_typing={"Gõ yes": change})
    assert code == 1 and "đã đổi" in out
    assert [r for r in records(flow) if r.kind == "approve"] == []


def test_answer_refuses_when_the_questions_change_while_the_person_types(flow: Flow) -> None:
    """The agent saves other questions while the person types: the answer is not written over text
    the person has not seen."""
    flow.to_plan_approved()
    flow.to_require_saved(questions=BLOCKING)

    def agent_saves() -> None:
        flow.draft("open-questions.md", BLOCKING.replace("Khoá bao lâu?", "Khoá bao lâu, tính từ lúc nào?"))
        flow.ok("save", "open-questions.md")

    code, out = flow.run("answer", "Q-1", answers=["30 phút", "no", "yes"], while_typing={"Câu trả lời": agent_saves})
    assert code == 1 and "đã đổi" in out, out
    assert [r for r in records(flow) if r.kind == "set"] == []
    saved = flow.work.read("open-questions.md") or ""
    assert "tính từ lúc nào" in saved and "30 phút" not in saved
    assert flow.git.run("log", "-1", "--format=%s").strip() == "aw: lưu open-questions.md"


def test_set_refuses_when_the_requirements_change_while_the_person_confirms(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.to_require_saved()
    assert flow.next()["step"] == "human"

    def agent_saves() -> None:
        flow.draft("requirements.md", REQUIREMENTS.replace("lần sai thứ 5 thì khoá", "lần sai thứ 5 liên tiếp thì khoá"))
        flow.ok("save", "requirements.md")

    code, out = flow.run("set", "head", "Risk", "high", answers=["yes"], while_typing={"Gõ yes": agent_saves})
    assert code == 1 and "đã đổi" in out, out
    assert [r for r in records(flow) if r.kind == "set"] == []
    assert "- Risk: high" not in (flow.work.read("requirements.md") or "")


def test_import_is_a_later_slice(capsys: pytest.CaptureFixture[str]) -> None:
    from aw import cli

    assert cli.main(["import", "design", "x.md"]) == 1
    assert "SP4c2" in capsys.readouterr().err
