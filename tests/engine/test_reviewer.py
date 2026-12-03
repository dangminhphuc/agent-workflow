"""The review agent (SP4c1 Task 4)."""

from __future__ import annotations

import json
import shlex
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

from aw import review, reviewer
from aw.checks import Context
from aw.console import Refused
from aw.git import Git
from aw.store import save_files

from .checks_data import REQUIREMENTS, TASK_PLAN, WORK_ITEM, context, loaded_declaration

FAKE = Path(__file__).with_name("fake_reviewer.py")


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    made = tmp_path / "review dir"
    made.mkdir()
    shutil.copy(str(FAKE), str(made / "fake_reviewer.py"))
    configure(made)
    return made


def configure(folder: Path, **config: Any) -> None:
    (folder / "fake_reviewer.json").write_text(json.dumps(config), encoding="utf-8")


def started(repo: Git, folder: Optional[Path], changed: str = "a.py", work_item: str = WORK_ITEM, **sections: str) -> Context:
    """A work with one change after the base, and round 1 opened."""
    (repo.root / ".gitignore").write_text(".aw/\n", encoding="utf-8")
    repo.commit([".gitignore"], "base")
    base = repo.head("HEAD")
    assert base is not None
    (repo.root / changed).parent.mkdir(parents=True, exist_ok=True)
    (repo.root / changed).write_text("x = 1\n", encoding="utf-8")
    repo.commit([changed], "change")
    command = "none"
    if folder is not None:
        command = "`%s %s`" % (shlex.quote(sys.executable), shlex.quote(str(folder / "fake_reviewer.py")))
    sections.setdefault("Agent_commands", "- Judge: none\n- Judge isolated: none\n- Review: %s" % command)
    files: Dict[str, Optional[str]] = {"work-item.md": work_item, "requirements.md": REQUIREMENTS, "task-plan.md": TASK_PLAN}
    ctx = context(repo.root, files, git=repo, base=base, declaration=loaded_declaration(**sections))
    saved = save_files(ctx.work, {"requirements.md": REQUIREMENTS}, "aw: yêu cầu", keep_drafts=True)
    assert saved.ok, saved.messages()
    ctx.state = ctx.work.state()
    assert review.open_round(ctx) == 1
    return ctx


def records(ctx: Context) -> list:  # type: ignore[type-arg]
    return sorted((ctx.work.path / "judgements").glob("verify-*.json"))


def manual_result(ctx: Context, verdict: str = "pass") -> Path:
    path = ctx.git.root / ".aw" / "judge" / ctx.work.name / "verify-review.result.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    capabilities = [
        {"id": c, "verdict": verdict, "pointers": ["artifact:work-item"], "note": "ổn"} for c in reviewer.capabilities(ctx)
    ]
    path.write_text(json.dumps({"format": 1, "capabilities": capabilities, "findings": []}), encoding="utf-8")
    return path


def test_command_review_saves_report_and_verdicts_together(repo: Git, folder: Path) -> None:
    ctx = started(repo, folder)
    frame = ctx.work.read(review.path(1))
    assert frame is not None
    configure(folder, report=frame + "\n## Performance impact\n\nkhông đo\n")
    assert not reviewer.done(ctx, 1)
    outcome = reviewer.run(ctx, 1, [])
    assert outcome.kind == "judged", outcome.reason
    assert "không đo" in (ctx.work.read(review.path(1)) or "")
    found = json.loads(records(ctx)[-1].read_text(encoding="utf-8"))
    assert found["by"] == "command" and found["round"] == 1
    last = repo.run("show", "--name-only", "--format=", "HEAD").split()
    assert any(p.endswith("review/1.md") for p in last) and any("judgements/verify-" in p for p in last)
    assert reviewer.done(ctx, 1)
    assert "x = 1" in (folder / "stdin.txt").read_text(encoding="utf-8")


def test_review_that_edits_code_is_dropped(repo: Git, folder: Path) -> None:
    ctx = started(repo, folder)
    configure(folder, edit="a.py")
    before = ctx.work.read(review.path(1))
    with pytest.raises(Refused, match="agent rà đã sửa cây việc: a.py"):
        reviewer.run(ctx, 1, [])
    assert "agent rà sửa" in (repo.root / "a.py").read_text(encoding="utf-8")
    assert ctx.work.read(review.path(1)) == before and not records(ctx)


def test_review_that_commits_is_dropped(repo: Git, folder: Path) -> None:
    ctx = started(repo, folder)
    configure(folder, edit="a.py", commit=True)
    with pytest.raises(Refused, match="agent rà đã sửa cây việc: a.py"):
        reviewer.run(ctx, 1, [])
    assert not records(ctx)


def test_no_command_asks_session(repo: Git) -> None:
    ctx = started(repo, None)
    outcome = reviewer.run(ctx, 1, ["lỗi cũ cần sửa"])
    assert outcome.kind == "session" and outcome.package_path is not None
    assert "lỗi cũ cần sửa" in outcome.package_path.read_text(encoding="utf-8")
    assert reviewer.accept_manual(ctx, manual_result(ctx))
    assert json.loads(records(ctx)[-1].read_text(encoding="utf-8"))["by"] == "manual"
    assert reviewer.done(ctx, 1)


def test_manual_refused_without_session(repo: Git) -> None:
    ctx = started(repo, None)
    with pytest.raises(Refused, match="chưa được giao"):
        reviewer.accept_manual(ctx, manual_result(ctx))
    assert not records(ctx)


def test_manual_refused_after_command(repo: Git, folder: Path) -> None:
    ctx = started(repo, folder)
    assert reviewer.run(ctx, 1, []).kind == "judged"
    with pytest.raises(Refused, match="đã có kết quả của lệnh"):
        reviewer.accept_manual(ctx, manual_result(ctx))


@pytest.mark.parametrize("mode", ["prose", "exit"])
def test_bad_json_asks_session(repo: Git, folder: Path, mode: str) -> None:
    ctx = started(repo, folder)
    configure(folder, mode=mode)
    assert reviewer.run(ctx, 1, []).kind == "session"
    assert not records(ctx)


def test_review_timeout(repo: Git, folder: Path) -> None:
    ctx = started(repo, folder)
    configure(folder, mode="hang")
    outcome = reviewer.run(ctx, 1, [], timeout=1)
    assert outcome.kind == "session" and "quá" in outcome.reason


def test_secret_in_report_refused_and_not_shown(repo: Git, folder: Path) -> None:
    ctx = started(repo, folder)
    secret = "ghp_" + "a1B2c3D4e5" * 4
    configure(folder, report="# Review 1\n\n%s\n" % secret)
    with pytest.raises(reviewer.Rejected) as raised:
        reviewer.run(ctx, 1, [])
    assert secret not in str(raised.value) and "secret" in str(raised.value)
    assert secret not in (ctx.work.read(review.path(1)) or "") and not records(ctx)


def test_capabilities_by_job_and_risk(repo: Git) -> None:
    ctx = started(repo, None, changed="src/a.py")
    always = {"CAP-verify-01", "CAP-verify-03", "CAP-verify-09"}
    found = set(reviewer.capabilities(ctx))
    assert always <= found and "CAP-verify-19" not in found and "CAP-verify-11" not in found
    assert "CAP-verify-12" in found  # `src/**` is production code in the test declaration
    ctx.work.path.joinpath("work-item.md").write_text(WORK_ITEM.replace("Job type: feature", "Job type: bugfix"), encoding="utf-8")
    ctx.work.path.joinpath("requirements.md").write_text(REQUIREMENTS.replace("Proposed risk: normal", "Proposed risk: high"), encoding="utf-8")
    ctx._parsed.clear()
    assert {"CAP-verify-10", "CAP-verify-11"} <= set(reviewer.capabilities(ctx))


def test_person_field_keeps_verdicts_current(repo: Git) -> None:
    ctx = started(repo, None)
    finding = "## FIND-1 — tên\n- Level: should-fix\n- Location: a.py\n- Requirement: REQ-1\n- By: agent\n- Items: none\n- Choice: none\n\nMô tả.\n"
    text = (ctx.work.read(review.path(1)) or "").replace("## Verdicts", finding + "\n## Verdicts", 1)
    assert save_files(ctx.work, {review.path(1): text}, "aw: rà", keep_drafts=True).ok
    ctx._parsed.clear()
    reviewer.run(ctx, 1, [])
    reviewer.accept_manual(ctx, manual_result(ctx))
    chosen = text.replace("- Choice: none", "- Choice: skip")
    assert save_files(ctx.work, {review.path(1): chosen}, "aw: chọn", {"FIND-1.Choice": "skip"}, keep_drafts=True).ok
    ctx._parsed.clear()
    assert reviewer.done(ctx, 1)
    changed = chosen.replace("Mô tả.", "Mô tả khác.")
    assert save_files(ctx.work, {review.path(1): changed}, "aw: sửa", {"FIND-1.Choice": "skip"}, keep_drafts=True).ok
    ctx._parsed.clear()
    assert not reviewer.done(ctx, 1)


def test_09_needs_pointer_per_document(repo: Git) -> None:
    (repo.root / "aw" / "knowledge").mkdir(parents=True)
    doc = repo.root / "aw" / "knowledge" / "m.md"
    doc.write_text("# M\n\n- Kind: module\n- Covers: src/**\n- From: x\n\nNội dung.\n", encoding="utf-8")
    repo.commit(["aw/knowledge/m.md"], "tri thức")
    ctx = started(repo, None, changed="src/a.py")
    reviewer.run(ctx, 1, [])
    reviewer.accept_manual(ctx, manual_result(ctx))
    messages = [f.message for f in reviewer.evaluate(ctx, 1) if f.code == "CAP-verify-09"]
    assert messages and "aw/knowledge/m.md" in messages[0]
    path = manual_result(ctx)
    result = json.loads(path.read_text(encoding="utf-8"))
    for entry in result["capabilities"]:
        if entry["id"] == "CAP-verify-09":
            entry["pointers"] = ["doc:aw/knowledge/m.md#m", "code:src/a.py#L1-L1"]
    path.write_text(json.dumps(result), encoding="utf-8")
    reviewer.accept_manual(ctx, path)
    assert not [f for f in reviewer.evaluate(ctx, 1) if f.code == "CAP-verify-09"]
