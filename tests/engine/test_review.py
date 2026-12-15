"""The rounds of review (SP4c1 Task 3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from aw import evidence, review
from aw.checks import Context, breakdown
from aw.git import Git
from aw.loop import input_versions
from aw.store import save_files

from .checks_data import NAME, answer, codes, loaded_declaration, record, context
from .checks_data import TASK_PLAN
from .conftest import declaration_text, write_declaration

REQ2 = "\n## REQ-2 — Thông báo\n- Sources: src:1.2\n- Durable: no\n\nHiện thông báo.\n\n### Criteria\n- thấy thông báo\n"


def made(repo: Git, files: Optional[Dict[str, Optional[str]]] = None, base: Optional[str] = None, **sections: str) -> Context:
    from .checks_data import REQUIREMENTS

    if repo.head("HEAD") is None:
        (repo.root / "a.txt").write_text("a\n", encoding="utf-8")
        repo.commit(["a.txt"], "base")
    wanted: Dict[str, Optional[str]] = {"requirements.md": REQUIREMENTS.replace("\n## Out of scope", REQ2 + "\n## Out of scope"), "task-plan.md": TASK_PLAN}
    wanted.update(files or {})
    return context(repo.root, wanted, git=repo, base=base or repo.head("HEAD"), declaration=loaded_declaration(**sections))


def approve_report(ctx: Context, number: int, at: str = "2026-11-30T10:00:00Z") -> None:
    from aw.text import digest

    text = ctx.work.read(review.path(number))
    assert text is not None
    ctx.records.append(record("approve", "review-report", digest(text), at))


def find(ident: int, level: str = "block", choice: str = "none", by: str = "agent") -> str:
    return (
        "## FIND-%d — lỗi %d\n- Level: %s\n- Location: a\n- Requirement: REQ-1\n- By: %s\n- Items: none\n- Choice: %s\n\nMô tả.\n"
        % (ident, ident, level, by, choice)
    )


def with_finds(ctx: Context, number: int, *items: str, choices: Optional[Dict[str, str]] = None) -> None:
    """Put findings into the saved report of the round, as a reviewer (and a person) would."""
    text = ctx.work.read(review.path(number))
    assert text is not None
    text = text.replace("## Verdicts", "\n".join(items) + "\n## Verdicts", 1)
    saved = save_files(ctx.work, {review.path(number): text}, "aw: rà", human_values=choices, keep_drafts=True, engine=True)
    assert saved.ok, saved.messages()
    ctx._parsed.clear()
    ctx.state = ctx.work.state()


def report(ctx: Context, number: int) -> str:
    return ctx.work.read(review.path(number)) or ""


def test_open_round_lists_every_requirement(repo: Git) -> None:
    ctx = made(repo)
    assert review.needed(ctx)
    assert review.open_round(ctx) == 1
    assert "| REQ-1 | pending |" in report(ctx, 1) and "| REQ-2 | pending |" in report(ctx, 1)
    assert ctx.parsed(review.path(1)).error is None, ctx.parsed(review.path(1)).error
    assert review.rounds(ctx)["1"]["commit"] == repo.head("HEAD") or review.rounds(ctx)["1"]["change_version"]
    assert not review.needed(ctx)


def test_reopening_the_same_number_keeps_the_draft_being_written(repo: Git) -> None:
    """D-151 finding 4: opening round 1 with a draft of the same number already being written keeps
    it byte for byte, and the round's entry says the draft is kept (spec SP5a §8, trial 2)."""
    ctx = made(repo)
    draft = ctx.work.draft / review.path(1)
    draft.parent.mkdir(parents=True, exist_ok=True)
    written = (
        "## FIND-7 — đang soạn dỡ\n- Level: block\n- Location: a\n- Requirement: REQ-1\n"
        "- By: agent\n- Items: none\n- Choice: none\n\nCâu của agent đang viết, chưa lưu.\n"
    )
    draft.write_text(written, encoding="utf-8")
    assert review.open_round(ctx) == 1
    assert draft.read_text(encoding="utf-8") == written  # byte for byte
    assert "nháp soạn dỡ có sẵn" in repo.run("log", "--format=%s", "-1")  # the entry says the draft is kept


def test_opening_with_no_draft_writes_the_frame(repo: Git) -> None:
    """D-151 finding 4: with no draft of the same number, the frame is written as before."""
    ctx = made(repo)
    assert not (ctx.work.draft / review.path(1)).exists()
    assert review.open_round(ctx) == 1
    assert "| REQ-1 | pending |" in report(ctx, 1)


def test_old_unfixed_find_copied_with_choice(repo: Git) -> None:
    ctx = made(repo)
    review.open_round(ctx)
    with_finds(ctx, 1, find(1), find(2, "should-fix", "skip"), choices={"FIND-2.Choice": "skip"})
    approve_report(ctx, 1)
    assert review.to_fix(ctx) == ["FIND-1"]
    assert review.open_round(ctx) == 2
    assert "## FIND-2 —" in report(ctx, 2) and "- Choice: skip" in report(ctx, 2)
    assert "## FIND-1 —" not in report(ctx, 2)


def security(ctx: Context, *hits: Dict[str, Any]) -> None:
    evidence.save(ctx, "security", {"findings": list(hits)}, "aw: quét")


def hit(blocking: bool) -> Dict[str, Any]:
    return {"group": "secret", "file": "a.py", "line": 3, "kind": "token", "line_hash": "sha256:00", "blocking": blocking}


def test_machine_finding_for_old_secret_not_blocking(repo: Git) -> None:
    ctx = made(repo)
    security(ctx, hit(False))
    review.open_round(ctx)
    assert "- By: machine" in report(ctx, 1) and "a.py#L3" in report(ctx, 1)


def test_blocking_item_never_machine_finding(repo: Git) -> None:
    ctx = made(repo)
    security(ctx, hit(True))
    assert review.machine_findings(ctx) == []


def wide(repo: Git, files: int, changed: int) -> Context:
    (repo.root / "src").mkdir()
    names = ["src/f%d.py" % i for i in range(files)]
    for name in names:
        (repo.root / name).write_text("x\n", encoding="utf-8")
    base = repo.commit(names, "base")
    for name in names[:changed]:
        (repo.root / name).write_text("y\n", encoding="utf-8")
    repo.commit(names[:changed], "change")
    plan = TASK_PLAN.replace("`src/app/**`", "`src/**`")
    assert plan != TASK_PLAN
    return made(repo, {"task-plan.md": plan}, base=base)


def test_wide_task_ratio(repo: Git) -> None:
    assert [f.items for f in review.machine_findings(wide(repo, 30, 2))] == [("TSK-1",)]


def test_narrow_task_is_no_finding(repo: Git) -> None:
    assert review.machine_findings(wide(repo, 20, 2)) == []


def test_confirmed_wide_task_is_skipped(repo: Git) -> None:
    ctx = wide(repo, 30, 2)
    plan = ctx.parsed("task-plan.md").doc
    assert plan is not None
    ctx.records.append(record("confirm", "TSK-1", breakdown.reason_digest(plan.items[0])))
    assert review.machine_findings(ctx) == []


def fixes(*ids: str) -> str:
    return TASK_PLAN + "\n## TSK-2 — Sửa\n- Fixes: %s\n- Code: a.txt\n- Proof: manual\n\nSửa.\n" % ", ".join(ids)


def asked(repo: Git, *items: str, choices: Optional[Dict[str, str]] = None) -> Context:
    ctx = made(repo)
    review.open_round(ctx)
    with_finds(ctx, 1, *items, choices=choices)
    approve_report(ctx, 1)
    return ctx


def inv_003(ctx: Context, plan: str) -> List[str]:
    (ctx.work.path / "task-plan.md").write_text(plan, encoding="utf-8")
    ctx._parsed.clear()
    return [f.message for f in breakdown.inv_003(ctx) if "REQ-2" not in f.message]


def test_inv_003_needs_task_for_block(repo: Git) -> None:
    ctx = asked(repo, find(1), find(2))
    assert any("`FIND-1`" in m and "chưa có task" in m for m in inv_003(ctx, TASK_PLAN))
    assert any("`FIND-2`" in m for m in inv_003(ctx, fixes("FIND-1")))
    assert inv_003(ctx, fixes("FIND-1", "FIND-2")) == []
    assert any("FIND-9" in m for m in inv_003(ctx, fixes("FIND-1", "FIND-2", "FIND-9")))


def test_inv_003_skip_needs_no_task(repo: Git) -> None:
    ctx = asked(repo, find(1, "should-fix", "skip"), choices={"FIND-1.Choice": "skip"})
    assert inv_003(ctx, TASK_PLAN) == []


def test_opening_round_two_keeps_breakdown_done(repo: Git) -> None:
    ctx = asked(repo, find(1))
    before = input_versions(ctx, "breakdown")
    assert "review-report" in before
    review.open_round(ctx)
    assert input_versions(ctx, "breakdown") == before


def test_report_asking_nothing_is_no_input_of_breakdown(repo: Git) -> None:
    ctx = made(repo)
    review.open_round(ctx)
    assert "review-report" not in input_versions(ctx, "breakdown")


def test_answered_question_opens_new_round(repo: Git) -> None:
    ctx = made(repo)
    review.open_round(ctx)
    answer(ctx, "Q-1", "30 phút")
    assert review.needed(ctx)


def test_inv_017_accepts_commands_of_the_declaration_at_the_head(repo: Git) -> None:
    """(run cũ trial 2, D-166) sau sync, nhật ký giữ cả lượt chạy theo lời khai cũ: một mục lệnh
    khớp lời khai ở điểm xuất phát hay ở đầu nhánh việc đều được INV-017 chấp nhận."""
    from aw.checks import invariants

    ctx = made(repo)
    old = ["python", "-m", "pytest", "--junitxml=.aw/junit.xml"]
    new = ["python", "-m", "pytest", "-x", "--junitxml=.aw/junit.xml"]
    log = json.dumps({"format": 1, "work": NAME, "commands": [
        {"stage": "implement", "argv": old, "exit_code": 0, "at": "2026-12-15T00:00:00Z"},
        {"stage": "implement", "argv": new, "exit_code": 0, "at": "2026-12-15T00:01:00Z"},
    ]})
    # lời khai ở đầu nhánh việc khai thêm lệnh thứ hai (như khi sync mang lời khai mới về)
    write_declaration(repo, declaration_text(Commands=(
        "| Stage | Kind | Command | Report |\n|---|---|---|---|\n"
        "| implement | test | `python -m pytest --junitxml=.aw/junit.xml` | `.aw/junit.xml` |\n"
        "| verify | e2e | `make e2e *` | none |\n"
        "| implement | test | `python -m pytest -x --junitxml=.aw/junit.xml` | `.aw/junit.xml` |"
    )))
    repo.commit(["aw/repo.md"], "lời khai hai lệnh test")
    log_path = ctx.work.path / "evidence/commands.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(log, encoding="utf-8")
    said = [f.message for f in invariants.inv_017(ctx, "implement") if f.path == "evidence/commands.json"]
    assert said == []
