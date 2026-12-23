"""What the person does at `verify` (SP4c1 Task 8)."""

from __future__ import annotations

import re
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw import approvals, commands, exceptions, keep, loop, packages, review, reviewer
from aw.checks import Context
from aw.console import Refused
from aw.git import Git
from aw.state import State
from aw.store import APPROVALS_FILE, WorkDir, save_files
from aw.text import digest

from .implement_data import SCANS_ON
from .checks_data import CONTRACT, REQUIREMENTS, TASK_PLAN, WORK_ITEM, context, loaded_declaration
from .conftest import FakeConsole

FIND = (
    "## FIND-%d — tên\n- Level: %s\n- Location: a\n- Requirement: REQ-1\n- By: agent\n- Items: none\n- Choice: none\n\nMô tả.\n"
)
TOUCHED = ".github/workflows/ci.yml"


class Work:
    def __init__(self, repo: Git, monkeypatch: pytest.MonkeyPatch, work_item: str = WORK_ITEM) -> None:
        self.repo = repo
        self.write(".gitignore", ".aw/\n")
        self.write("requirements.txt", "requests==2.0.0\n")
        self.base = repo.head("HEAD")
        self.write("src/auth/s.py", "def check():\n    return 'bí mật'\n")
        self.write("requirements.txt", "requests==3.0.0\n")
        self.write(TOUCHED, "on: push\n")
        self.declaration = loaded_declaration(Sensitive_code="- `src/auth/**`", Security_scans=SCANS_ON)
        files: Dict[str, Optional[str]] = {"work-item.md": work_item, "requirements.md": REQUIREMENTS, "task-plan.md": TASK_PLAN}
        first = context(repo.root, files, git=repo, base=self.base, declaration=self.declaration)
        self.work = first.work
        assert save_files(self.work, {"requirements.md": REQUIREMENTS}, "aw: yêu cầu", keep_drafts=True).ok
        review.open_round(self.ctx())
        monkeypatch.setattr(commands, "build", lambda work: self.ctx())
        monkeypatch.setattr(commands, "_build", lambda work: self.ctx())

    def write(self, rel: str, text: str) -> None:
        path = self.repo.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.repo.commit([rel], "đổi " + rel)

    def ctx(self) -> Context:
        work = WorkDir(self.repo, self.work.name) if hasattr(self, "work") else None
        assert work is not None
        records = approvals.load(work.path / APPROVALS_FILE)
        return Context(CONTRACT, self.repo, work, self.declaration, State(work.path) and work.state(), records, self.base)

    def report(self, merge: str = "merge", *finds: str, extra: str = "") -> None:
        """The report as an agent saves it, and its verdicts by hand."""
        text = self.work.read(review.path(1)) or ""
        text = text.replace("Merge verdict: do-not-merge", "Merge verdict: " + merge)
        text = text.replace("## Verdicts", "".join(f + "\n" for f in finds) + extra + "## Verdicts", 1)
        saved = save_files(self.work, {review.path(1): text}, "aw: rà", keep_drafts=True)
        assert saved.ok, saved.messages()

    def judged(self) -> None:
        ctx = self.ctx()
        assert reviewer.run(ctx, 1, []).kind == "session"
        path = self.repo.root / ".aw" / "judge" / self.work.name / "verify-review.result.json"
        capabilities = [
            {"id": c, "verdict": "pass", "pointers": ["artifact:work-item"], "note": "ổn"} for c in reviewer.capabilities(ctx)
        ]
        path.write_text(json.dumps({"format": 1, "capabilities": capabilities, "findings": []}), encoding="utf-8")
        reviewer.accept_manual(self.ctx(), path)

    def tables(self) -> Dict[str, List[Dict[str, str]]]:
        doc = review.doc(self.ctx(), 1)
        assert doc is not None
        return doc.tables

    def people(self) -> str:
        return " | ".join(review.people(self.ctx(), 1))


@pytest.fixture
def at_verify(repo: Git, monkeypatch: pytest.MonkeyPatch) -> Work:
    return Work(repo, monkeypatch)


def yes(*answers: str) -> FakeConsole:
    return FakeConsole(list(answers) + ["yes"])


def test_choice_only_should_fix(at_verify: Work) -> None:
    at_verify.report("do-not-merge", FIND % (1, "block"), FIND % (2, "should-fix"))
    at_verify.judged()
    with pytest.raises(Refused, match="should-fix"):
        commands.set_field(yes(), at_verify.work, "FIND-1", "Choice", "skip")
    with pytest.raises(Refused):
        commands.set_field(yes(), at_verify.work, "FIND-2", "Choice", "maybe")
    assert "aw set FIND-2" in at_verify.people()
    commands.set_field(yes(), at_verify.work, "FIND-2", "Choice", "fix")
    assert "- Choice: fix" in (at_verify.work.read(review.path(1)) or "")
    assert "FIND-2" not in at_verify.people()
    assert reviewer.done(at_verify.ctx(), 1)


def test_accept_needs_terminal_and_name(at_verify: Work) -> None:
    at_verify.report()
    with pytest.raises(Refused, match="terminal"):
        commands.accept(FakeConsole([], interactive=False), at_verify.work)
    for answers in (["", "ổn", ""], ["Minh", ""], ["Minh", "ghp_" + "a1B2c3D4e5" * 4, ""]):
        with pytest.raises(Refused):
            commands.accept(FakeConsole(answers + ["yes"]), at_verify.work)
    assert at_verify.tables().get("Acceptance", []) == []
    assert "aw accept" in at_verify.people()
    console = yes("Minh", "đồng ý | cả hai", "dòng hai", "")
    commands.accept(console, at_verify.work)
    assert "REQ-1" in "\n".join(console.output)
    assert at_verify.tables()["Acceptance"] == [{"Name": "Minh", "Words": "đồng ý / cả hai / dòng hai", "Kept from": "none"}]
    assert "aw accept" not in at_verify.people()


def test_the_package_says_what_a_met_rests_on(at_verify: Work) -> None:
    """D-206 (4): the review command runs no test; its `met` rests on the run the machine kept."""
    at_verify.report()
    assert "căn cứ của `met`" not in packages.human(at_verify.ctx(), "verify")  # no `met` yet
    text = re.sub(r"(?m)^\| REQ-1 \|.*$", "| REQ-1 | met | test:status.txt::a | none | none |", at_verify.work.read(review.path(1)) or "")
    assert save_files(at_verify.work, {review.path(1): text}, "aw: rà", keep_drafts=True).ok
    shown = packages.human(at_verify.ctx(), "verify")
    after = shown[shown.index("### Phán quyết từng yêu cầu"):shown.index("### Phát hiện nên sửa")]
    assert "evidence/test.json" in after and "không có bằng chứng nó tự chạy test" in after, shown


def test_accept_refused_for_do_not_merge(at_verify: Work) -> None:
    at_verify.report("do-not-merge", FIND % (1, "block"))
    for command in (commands.accept, commands.read_sensitive):
        with pytest.raises(Refused, match="merge"):
            command(yes("Minh", "ổn", ""), at_verify.work)


def test_acceptance_lost_when_requirements_change(at_verify: Work) -> None:
    at_verify.report()
    commands.accept(yes("Minh", "ổn", ""), at_verify.work)
    changed = REQUIREMENTS.replace("lần sai thứ 5", "lần sai thứ 3")
    assert save_files(at_verify.work, {"requirements.md": changed}, "aw: đổi", keep_drafts=True).ok
    assert "aw accept" in at_verify.people()


def test_read_sensitive_shows_full_diff(at_verify: Work) -> None:
    at_verify.report()
    assert "aw read-sensitive" in at_verify.people()
    console = yes("Lan")
    commands.read_sensitive(console, at_verify.work)
    shown = "\n".join(console.output)
    assert "src/auth/s.py" in shown and "+def check():" in shown
    assert at_verify.tables()["Sensitive code readers"] == [{"Name": "Lan", "Kept from": "none"}]
    assert "aw read-sensitive" not in at_verify.people()


def test_touched_part_can_be_rejected(at_verify: Work) -> None:
    at_verify.report()
    commands.approve_touched(FakeConsole(["no", "chưa muốn đổi CI"]), at_verify.work)
    found = [r for r in at_verify.ctx().records if r.target == "fence:" + TOUCHED]
    assert found[-1].kind == "reject" and found[-1].note == "chưa muốn đổi CI"
    assert "aw approve touched" in at_verify.people()
    commands.approve_touched(FakeConsole(["yes"]), at_verify.work)
    assert "aw approve touched" not in at_verify.people()


def test_approve_report_refused_until_people_done(at_verify: Work, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loop, "not_ready", lambda ctx, stage: [])  # the checkers: test_checks_verify.py
    at_verify.report("do-not-merge", FIND % (1, "block"), FIND % (2, "should-fix"))
    with pytest.raises(Refused, match="agent"):
        commands.approve(yes(), at_verify.work, "review-report")
    at_verify.judged()
    with pytest.raises(Refused, match="aw set FIND-2"):
        commands.approve(yes(), at_verify.work, "review-report")
    commands.set_field(yes(), at_verify.work, "FIND-2", "Choice", "skip")
    console = yes()
    commands.approve(console, at_verify.work, "review-report")
    assert review.approved(at_verify.ctx()) == 1


def test_choice_after_approval_needs_new_approval(at_verify: Work, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loop, "not_ready", lambda ctx, stage: [])  # the checkers: test_checks_verify.py
    at_verify.report("do-not-merge", FIND % (1, "block"), FIND % (2, "should-fix"))
    at_verify.judged()
    commands.set_field(yes(), at_verify.work, "FIND-2", "Choice", "skip")
    commands.approve(yes(), at_verify.work, "review-report")
    commands.set_field(yes(), at_verify.work, "FIND-2", "Choice", "fix")
    assert review.approved(at_verify.ctx()) is None


def test_approve_report_refused_on_machine_findings(at_verify: Work) -> None:
    at_verify.report("do-not-merge", FIND % (1, "block"))
    at_verify.judged()
    with pytest.raises(Refused, match="kiểm của máy"):
        commands.approve(yes(), at_verify.work, "review-report")


def test_manual_review_warned(at_verify: Work) -> None:
    at_verify.report("do-not-merge", FIND % (1, "block"), FIND % (2, "should-fix"))
    at_verify.judged()
    text = packages.human(at_verify.ctx(), "verify")
    order = ["do-not-merge", "FIND-1", "REQ-1", "FIND-2", "aw set FIND-2", "aw approve review-report"]
    assert [text.index(x) for x in order] == sorted(text.index(x) for x in order)
    assert "CẢNH BÁO" in text


EXC = "## EXC-1\n- Item: %s\n- Reason: người biết việc này\n\n"


def test_notes_exception_covers_both_versions(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    work = Work(repo, monkeypatch, WORK_ITEM.replace("Job type: feature", "Job type: chore"))
    work.report("merge", extra=EXC % "notes:requests")
    assert "aw confirm EXC-1" in work.people()
    commands.confirm(yes(), work.work, "EXC-1")
    ctx = work.ctx()
    key = exceptions.blocking(ctx)["notes:requests"]
    assert "2.0.0" in key and "3.0.0" in key and exceptions.in_force(ctx, "notes:requests", key) == "EXC-1"
    work.write("requirements.txt", "requests==4.0.0\n")
    ctx = work.ctx()
    assert exceptions.in_force(ctx, "notes:requests", exceptions.blocking(ctx)["notes:requests"]) is None


def test_verify_exception_refuses_other_items(at_verify: Work) -> None:
    at_verify.report("merge", extra=EXC % "group:sast")
    assert exceptions.listed(at_verify.ctx()) == []
    with pytest.raises(Refused):
        commands.confirm(yes(), at_verify.work, "EXC-1")


def test_dast_exception_lost_when_code_changes(at_verify: Work) -> None:
    from aw import evidence, machine_runs

    code = "dast:R1:src/auth/s.py#L2"
    at_verify.report("merge", extra=EXC % code)
    ctx = at_verify.ctx()
    finding = {"rule": "R1", "location": "src/auth/s.py#L2", "message": "m", "level": "high"}
    entry = {**review.rounds(ctx)["1"], "machine": {"key": machine_runs.key(ctx), "rows": [], "blocking": {code: "high R1"}, "findings": {code: finding}}}
    evidence.save(ctx, "review", {"rounds": {"1": entry}}, "aw: giả kết quả")
    commands.confirm(yes(), at_verify.work, "EXC-1")
    ctx = at_verify.ctx()
    assert exceptions.in_force(ctx, code, exceptions.blocking(ctx)[code]) == "EXC-1"
    at_verify.write("src/auth/s.py", "def check():\n    return 'khác'\n")
    ctx = at_verify.ctx()
    assert exceptions.in_force(ctx, code, exceptions.blocking(ctx)[code]) is None
