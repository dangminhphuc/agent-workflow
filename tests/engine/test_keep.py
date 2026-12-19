"""Conclusions kept from an approved round (SP4c1 Task 7)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from aw import keep, review, reviewer
from aw.checks import Context
from aw.formats.read import render
from aw.git import Git
from aw.store import save_files
from aw.text import normalise_str

from .checks_data import REQUIREMENTS, TASK_PLAN, WORK_ITEM, context, loaded_declaration
from .test_review import approve_report

CODE = "x = 1\ny = 2\n"


def write(repo: Git, rel: str, text: str) -> None:
    path = repo.root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    repo.commit([rel], "đổi " + rel)


def started(repo: Git) -> Context:
    write(repo, ".gitignore", ".aw/\n")
    base = repo.head("HEAD")
    write(repo, "src/app/a.py", CODE)
    write(repo, "src/other.py", CODE)
    write(repo, "src/auth/s.py", CODE)
    files: Dict[str, Optional[str]] = {"work-item.md": WORK_ITEM, "requirements.md": REQUIREMENTS, "task-plan.md": TASK_PLAN}
    declaration = loaded_declaration(Sensitive_code="- `src/auth/**`")
    ctx = context(repo.root, files, git=repo, base=base, declaration=declaration)
    assert save_files(ctx.work, {"requirements.md": REQUIREMENTS}, "aw: yêu cầu", keep_drafts=True).ok
    refresh(ctx)
    review.open_round(ctx)
    return ctx


def refresh(ctx: Context) -> None:
    ctx._parsed.clear()
    ctx._base_files.clear()
    ctx.state = ctx.work.state()


def fill(ctx: Context, number: int, **tables: List[List[str]]) -> None:
    """Rows into the report of the round (names with `_` for spaces), as the engine would save them."""
    doc = review.doc(ctx, number)
    assert doc is not None
    for name, rows in tables.items():
        section = name.replace("_", " ")
        columns = next(s.columns for s in doc.spec.sections if s.name == section)
        assert columns is not None
        doc.tables[section] = [dict(zip(columns, row)) for row in rows]
    saved = save_files(ctx.work, {review.path(number): normalise_str(render(doc))}, "aw: rà", keep_drafts=True, engine=True)
    assert saved.ok, saved.messages()
    refresh(ctx)


MET = ["REQ-1", "met", "code:src/other.py#L1-L1", "none", "none"]
POINT = ["log", "code:src/other.py#L2-L2", "none"]
READER = ["Lan", "none"]
ACCEPT = ["Minh", "đồng ý", "none"]


def approved_round(ctx: Context, **tables: List[List[str]]) -> None:
    rows = {"Verdicts": [MET], "Security_points": [POINT], "Sensitive_code_readers": [READER], "Acceptance": [ACCEPT]}
    rows.update(tables)
    fill(ctx, review.current(ctx) or 0, **rows)
    approve_report(ctx, review.current(ctx) or 0)


def kept(ctx: Context) -> Dict[str, keep.Kept]:
    return {k.section: k for k in keep.candidates(ctx)}


def test_met_kept_when_files_same(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx)
    write(repo, "unrelated.txt", "x\n")
    found = kept(ctx)
    assert set(found) == {"Verdicts", "Security points", "Sensitive code readers", "Acceptance"}
    assert found["Verdicts"].key == "REQ-1" and found["Verdicts"].round == 1


def test_met_not_kept_when_pointed_file_changes(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx)
    write(repo, "src/other.py", CODE + "z = 3\n")
    assert "Verdicts" not in kept(ctx) and "Security points" not in kept(ctx)


def test_met_not_kept_when_new_file_matches_task_code(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx)
    write(repo, "src/app/new.py", CODE)
    found = kept(ctx)
    assert "Verdicts" not in found and "Security points" in found


def test_requirement_change_drops_met(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx)
    changed = REQUIREMENTS.replace("lần sai thứ 5 thì khoá", "lần sai thứ 3 thì khoá")
    assert save_files(ctx.work, {"requirements.md": changed}, "aw: yêu cầu", keep_drafts=True).ok
    refresh(ctx)
    found = kept(ctx)
    assert "Verdicts" not in found and "Acceptance" not in found and "Security points" in found


def test_partial_never_kept(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx, Verdicts=[["REQ-1", "partial", "code:src/other.py#L1-L1", "none", "none"]])
    assert "Verdicts" not in kept(ctx)


def test_row_without_pointer_not_kept(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx, Verdicts=[["REQ-1", "met", "none", "none", "none"]], Security_points=[["log", "đã xem", "none"]])
    assert "Verdicts" not in kept(ctx) and "Security points" not in kept(ctx)


def test_not_applicable_row_reconsidered(repo: Git) -> None:
    ctx = started(repo)
    rows = [["A01", "not-applicable", "code:src/other.py#L1-L1", "none"], ["A02", "pass", "code:src/other.py#L1-L1", "none"]]
    approved_round(ctx, Security_catalogue=rows)
    assert [k.key for k in keep.candidates(ctx) if k.section == "Security catalogue"] == ["A02"]


def test_kept_twice_names_first_round(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx)
    write(repo, "one.txt", "1\n")
    review.open_round(ctx)
    refresh(ctx)
    doc = review.doc(ctx, 2)
    assert doc is not None and doc.tables["Verdicts"] == [dict(zip(("Requirement", "Verdict", "Pointers", "Questions", "Kept from"), MET[:4] + ["1"]))]
    assert doc.tables["Acceptance"][0]["Kept from"] == "1"
    approve_report(ctx, 2, "2026-12-01T10:00:00Z")
    write(repo, "two.txt", "2\n")
    assert kept(ctx)["Verdicts"].round == 1


def test_superseded_verdict_not_revived(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx)
    write(repo, "one.txt", "1\n")
    review.open_round(ctx)
    refresh(ctx)
    fill(ctx, 2, Verdicts=[["REQ-1", "not-met", "code:src/other.py#L1-L1", "none", "none"]])
    approve_report(ctx, 2, "2026-12-01T10:00:00Z")
    assert "Verdicts" not in kept(ctx)


def second(ctx: Context, repo: Git) -> None:
    approved_round(ctx)
    write(repo, "one.txt", "1\n")
    review.open_round(ctx)
    refresh(ctx)


def edited(ctx: Context, change: Any) -> str:
    doc = review.doc(ctx, 2)
    assert doc is not None
    change(doc)
    return normalise_str(render(doc))


def save_agent(ctx: Context, text: str) -> str:
    saved = save_files(ctx.work, {review.path(2): text}, "aw: rà", keep_drafts=True)
    return "" if saved.ok else " | ".join(saved.messages())


def test_added_kept_row_refused(repo: Git) -> None:
    ctx = started(repo)
    second(ctx, repo)
    extra = {"Kind": "điểm vào", "Pointers": "code:src/other.py#L1-L1", "Kept from": "1"}
    said = save_agent(ctx, edited(ctx, lambda d: d.tables["Security points"].append(extra)))
    assert "không có trong danh sách được giữ" in said
    said = save_agent(ctx, edited(ctx, lambda d: d.tables["Security points"][0].update({"Pointers": "code:a#L1-L1"})))
    assert "không có trong danh sách được giữ" in said


def test_dropped_row_needs_reason(repo: Git) -> None:
    ctx = started(repo)
    second(ctx, repo)

    def drop(doc: Any) -> None:
        doc.tables["Security points"] = []

    assert "Not kept" in save_agent(ctx, edited(ctx, drop))

    def explained(doc: Any) -> None:
        doc.tables["Security points"] = []
        doc.tables["Not kept"] = [{"Conclusion": "Security points: log", "Round": "1", "Reason": "chỗ gọi đã đổi"}]

    assert save_agent(ctx, edited(ctx, explained)) == ""


def test_machine_results_never_kept(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx, Machine_results=[["e2e", "pass", "ổn"]])
    assert "Machine results" not in kept(ctx)


def test_missing_commit_keeps_nothing(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx)
    found = review.rounds(ctx)
    found["1"]["commit"] = "0" * 40
    from aw import evidence

    evidence.save(ctx, "review", {"rounds": found}, "aw: mất commit")
    assert keep.candidates(ctx) == []


def test_acceptance_dropped_when_19_fails(repo: Git) -> None:
    ctx = started(repo)
    second(ctx, repo)
    assert "CAP-verify-19" in reviewer.capabilities(ctx)
    keep.drop_acceptance(ctx, 2)
    doc = review.doc(ctx, 2)
    assert doc is not None and doc.tables["Acceptance"] == []


def test_sensitive_reader_dropped_when_file_changes(repo: Git) -> None:
    ctx = started(repo)
    approved_round(ctx)
    write(repo, "src/auth/s.py", CODE + "z = 3\n")
    assert "Sensitive code readers" not in kept(ctx)


def test_check_says_when_the_kept_list_is_empty(repo: Git) -> None:
    """TSK-5 (D-151 phát hiện 5): báo cáo bị từ chối → danh sách được giữ rỗng, thông báo nói rõ lý do."""
    from aw.text import digest

    from .checks_data import record

    ctx = started(repo)
    approved_round(ctx)
    write(repo, "one.txt", "1\n")
    review.open_round(ctx)
    refresh(ctx)
    text = ctx.work.read(review.path(1))
    assert text is not None
    ctx.records.append(record("reject", "review-report", digest(text), "2026-11-30T11:00:00Z"))
    refresh(ctx)
    assert keep.candidates(ctx) == []
    doc = review.doc(ctx, 2)
    assert doc is not None
    doc.tables["Verdicts"][0]["Kept from"] = "1"
    problems = keep.check(doc, [], review.path(2))
    assert problems
    assert any("rỗng" in str(p) and "từ chối" in str(p) for p in problems)
