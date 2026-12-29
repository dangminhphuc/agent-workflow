"""The machine checks of `breakdown` and INV-003, 004, 005, 013 (spec SP4b1 §5.4, §5.5, §5.7)."""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from aw import approvals
from aw.checks import Context, Finding, breakdown
from aw.checks.registry import PRE, run, stages_of
from aw.git import Git
from aw.state import State

from .checks_data import CONTRACT, DESIGN, REQUIREMENTS, TASK_PLAN, WORK_ITEM, codes, context, loaded_declaration

PERSON = {"name": "Người", "email": "nguoi@example.test"}
WIDE = TASK_PLAN.replace("`src/app/**`", "`src/**`, docs/*.md")
WITH_REASON = WIDE.replace("- Code:", "- Over threshold reason: đổi tên một hàm dùng khắp nơi\n- Code:")
EMPTY_SKIPS = "| Stage | Reason |\n|---|---|\n"
SECOND_REQ = REQUIREMENTS + "\n## REQ-6 — Mở khoá\n- Sources: src:1.1\n- Durable: no\n\nMở khoá sau 15 phút.\n\n### Criteria\n- mở được\n"


def edit(old: str, new: str, text: str = TASK_PLAN) -> str:
    assert old in text, old
    return text.replace(old, new, 1)


def said(findings: List[Finding]) -> str:
    return " | ".join(f.message for f in findings)


def plan(tmp_path: Path, text: str = TASK_PLAN, **files: Optional[str]) -> Context:
    changes: Dict[str, Optional[str]] = {"task-plan.md": text, "design.md": DESIGN}
    changes.update({name.replace("_", "-") + ".md": value for name, value in files.items()})
    return context(tmp_path, changes)


@pytest.fixture
def wide_base(repo: Git) -> Tuple[Git, str]:
    """31 files under `src/` (one with spaces and accents), one document, one file of `docs/aw/`."""
    names = ["src/m%02d.py" % n for n in range(30)] + ["src/tên có dấu/tệp mới.py", "docs/a.md", "docs/aw/x.md"]
    for rel in names:
        path = repo.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x\n")
    return repo, repo.commit(names, "mã")


def based(tmp_path: Path, wide_base: Tuple[Git, str], text: str, records: Tuple[approvals.Record, ...] = ()) -> Context:
    git, base = wide_base
    return context(tmp_path / "work", {"task-plan.md": text, "design.md": DESIGN}, records, git=git, base=base)


def confirm(ctx: Context, task: str = "TSK-1") -> approvals.Record:
    doc = ctx.parsed("task-plan.md").doc
    assert doc is not None
    item = doc.item(task)
    assert item is not None
    return approvals.record("confirm", task, breakdown.reason_digest(item), PERSON)


def test_valid_plan_passes(tmp_path: Path) -> None:
    ctx = plan(tmp_path)
    for fn in (breakdown.breakdown_01, breakdown.breakdown_04, breakdown.breakdown_06, breakdown.inv_003, breakdown.inv_004, breakdown.inv_013):
        assert fn(ctx) == [], fn.__name__


def test_warned_from_covers_every_stage_up_to_the_checked_one() -> None:
    assert stages_of(CONTRACT, "INV-009") == ({"implement"}, {"require", "design", "breakdown"})
    assert stages_of(CONTRACT, "INV-005") == ({"verify"}, {"design", "breakdown", "implement"})
    assert stages_of(CONTRACT, "INV-018") == ({"verify"}, {"implement"})


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("- Serves: REQ-1\n", "", "không phục vụ"),
        ("- Code: `src/app/**`", "- Code: none", "`Code`"),
        ("- Code: `src/app/**`", "- Code: ``, ", "`Code`"),
        ("- Proof: python -m pytest --junitxml=.aw/junit.xml", "- Proof: none", "`Proof`"),
    ],
)
def test_01_what_it_refuses(tmp_path: Path, old: str, new: str, message: str) -> None:
    found = breakdown.breakdown_01(plan(tmp_path, edit(old, new)))
    assert set(codes(found)) == {"CAP-breakdown-01"} and message in said(found), said(found)


def test_matched_counts_names_with_spaces_and_accents(tmp_path: Path, wide_base: Tuple[Git, str]) -> None:
    ctx = based(tmp_path, wide_base, WIDE)
    doc = ctx.parsed("task-plan.md").doc
    assert doc is not None
    assert breakdown.matched(ctx, doc.items[0]) == 32  # 31 under src/, docs/a.md; not docs/aw/
    ctx = based(tmp_path, wide_base, edit("`src/app/**`", "`src/tên có dấu/*.py`"))
    doc = ctx.parsed("task-plan.md").doc
    assert doc is not None and breakdown.matched(ctx, doc.items[0]) == 1


def test_matched_is_zero_without_a_base(tmp_path: Path) -> None:
    ctx = plan(tmp_path, WIDE)
    assert breakdown.over(ctx) == []


def test_04_wide_code_without_reason_fails(tmp_path: Path, wide_base: Tuple[Git, str]) -> None:
    ctx = based(tmp_path, wide_base, WIDE)
    assert breakdown.over(ctx) == ["TSK-1"] and codes(breakdown.breakdown_04(ctx)) == ["CAP-breakdown-04"]
    assert breakdown.breakdown_04(based(tmp_path, wide_base, WITH_REASON)) == []


def test_04_an_unreadable_base_is_not_zero_files(tmp_path: Path) -> None:
    ctx = plan(tmp_path, WIDE)
    ctx.problems["base"] = "không đọc được điểm xuất phát"
    assert codes(breakdown.breakdown_04(ctx)) == ["CAP-breakdown-04"]


def test_06_needs_the_confirm_of_each_wide_task(tmp_path: Path, wide_base: Tuple[Git, str]) -> None:
    ctx = based(tmp_path, wide_base, WITH_REASON)
    assert codes(breakdown.breakdown_06(ctx)) == ["CAP-breakdown-06"] and "aw confirm TSK-1" in said(breakdown.breakdown_06(ctx))
    assert codes(breakdown.breakdown_05(ctx)) == ["CAP-breakdown-05"]
    ctx.records.append(confirm(ctx))
    assert breakdown.breakdown_06(ctx) == [] and breakdown.breakdown_05(ctx) == []


def test_06_widening_code_after_the_confirm_fails(tmp_path: Path, wide_base: Tuple[Git, str]) -> None:
    mark = confirm(based(tmp_path, wide_base, WITH_REASON))
    widened = WITH_REASON.replace("docs/*.md", "docs/**")
    assert codes(breakdown.breakdown_06(based(tmp_path, wide_base, widened, (mark,)))) == ["CAP-breakdown-06"]
    other = WITH_REASON.replace("dùng khắp nơi", "dùng khắp mọi nơi")
    assert codes(breakdown.breakdown_06(based(tmp_path, wide_base, other, (mark,)))) == ["CAP-breakdown-06"]
    proof = WITH_REASON.replace("Đếm số lần", "Đếm kỹ số lần")
    assert breakdown.breakdown_06(based(tmp_path, wide_base, proof, (mark,))) == []


def test_inv003_sixth_requirement_without_task_fails(tmp_path: Path) -> None:
    found = breakdown.inv_003(plan(tmp_path, requirements=SECOND_REQ))
    assert codes(found) == ["INV-003"] and "`REQ-6`" in said(found)


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("- Serves: REQ-1", "- Serves: REQ-1, REQ-9", "REQ-9"),
        ("- Serves: REQ-1", "- Serves: REQ-1, DEC-1", "DEC-1"),
        ("- Serves: REQ-1\n", "- Serves: REQ-1\n- Fixes: FIND-1\n", "FIND-1"),
    ],
)
def test_inv003_what_it_refuses(tmp_path: Path, old: str, new: str, message: str) -> None:
    found = breakdown.inv_003(plan(tmp_path, edit(old, new)))
    assert set(codes(found)) == {"INV-003"} and message in said(found), said(found)


def test_inv003_fixes_of_a_finding_that_is_nowhere(tmp_path: Path) -> None:
    found = breakdown.inv_003(plan(tmp_path, edit("- Serves: REQ-1", "- Fixes: FIND-2")))
    assert "không có trong báo cáo rà" in said(found) and "`REQ-1`" in said(found)


def test_inv004_unknown_decision_fails(tmp_path: Path) -> None:
    found = breakdown.inv_004(plan(tmp_path, edit("- Based on: DEC-1", "- Based on: DEC-2")))
    assert codes(found) == ["INV-004"] and "`DEC-2`" in said(found)
    found = breakdown.inv_004(plan(tmp_path, edit("- Based on: DEC-1", "- Based on: DES-1")))
    assert codes(found) == ["INV-004"]


def test_inv004_without_a_design_no_task_is_based_on_a_decision(tmp_path: Path) -> None:
    assert codes(breakdown.inv_004(plan(tmp_path, design=None))) == ["INV-004"]
    assert breakdown.inv_004(plan(tmp_path, edit("- Based on: DEC-1", "- Based on: none"), design=None)) == []
    assert breakdown.inv_004(plan(tmp_path, edit("- Based on: DEC-1\n", ""), design=None)) == []


def built(ctx: Context, artifact: str, *inputs: str) -> None:
    state = State(ctx.work.path)
    state.artifacts = dict(ctx.state.artifacts)
    versions = {name: ctx.work.version(name) for name in inputs}
    state.artifacts[artifact] = {"built_from": {k: v for k, v in versions.items() if v is not None}}
    ctx.state = state


def test_inv005_design_built_from_old_requirements_warns_but_answer_does_not(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"design.md": DESIGN})
    for artifact in ("work-item", "requirements", "open-questions"):
        built(ctx, artifact, *{"work-item": (), "requirements": ("work-item",), "open-questions": ("work-item",)}[artifact])
    built(ctx, "design", "work-item", "requirements", "open-questions")
    assert breakdown.inv_005(ctx) == []
    (ctx.work.path / "open-questions.md").write_bytes(b"# Open questions\n")
    assert breakdown.inv_005(ctx) == []
    (ctx.work.path / "requirements.md").write_bytes(REQUIREMENTS.replace("5 lần", "3 lần").encode("utf-8"))
    found = breakdown.inv_005(ctx)
    assert codes(found) == ["INV-005"] and "`design`" in said(found) and "`requirements`" in said(found)


def test_inv005_an_input_that_appeared_later_or_no_record_warns(tmp_path: Path) -> None:
    ctx = plan(tmp_path)
    built(ctx, "requirements", "work-item")
    built(ctx, "open-questions", "work-item")
    built(ctx, "design", "work-item", "requirements")
    built(ctx, "task-plan", "work-item", "requirements")
    found = breakdown.inv_005(ctx)
    assert codes(found) == ["INV-005"] and "`task-plan`" in said(found) and "`design`" in said(found)
    del ctx.state.artifacts["task-plan"]
    found = breakdown.inv_005(ctx)
    assert codes(found) == ["INV-005"] and "`task-plan`" in said(found)


def test_inv005_runs_as_a_warning(tmp_path: Path) -> None:
    ctx = plan(tmp_path)
    for stage in ("design", "breakdown"):
        blocking, warned = run(stage, "pre", ctx)
        assert "INV-005" in codes(warned) and "INV-005" not in codes(blocking), stage


def job(name: str) -> str:
    return WORK_ITEM.replace("- Job type: feature", "- Job type: " + name)


HIGH = REQUIREMENTS.replace("- Proposed risk: normal", "- Proposed risk: high")


def skipping(text: str = REQUIREMENTS, stage: str = "design", reason: str = "sửa một dòng") -> str:
    return edit(EMPTY_SKIPS, EMPTY_SKIPS + "| %s | %s |\n" % (stage, reason), text)


def inv013(tmp_path: Path, name: str, requirements: str, design: Optional[str] = None) -> List[Finding]:
    return breakdown.inv_013(context(tmp_path, {"work-item.md": job(name), "requirements.md": requirements, "design.md": design, "task-plan.md": TASK_PLAN}))


def test_inv013_a_recorded_skip_of_an_optional_stage_passes(tmp_path: Path) -> None:
    assert inv013(tmp_path, "bugfix", skipping()) == []
    assert inv013(tmp_path, "refactor", skipping()) == []


@pytest.mark.parametrize("name", ["bugfix", "refactor"])
def test_inv013_high_bugfix_cannot_skip_design(tmp_path: Path, name: str) -> None:
    for requirements in (skipping(HIGH), HIGH):
        found = inv013(tmp_path, name, requirements)
        assert codes(found) and set(codes(found)) == {"INV-013"} and "`high`" in said(found), said(found)
    assert inv013(tmp_path, name, HIGH, DESIGN) == []


@pytest.mark.parametrize(
    "name, requirements, message",
    [
        ("bugfix", REQUIREMENTS, "Skipped stages"),
        ("feature", skipping(), "không được bỏ"),
        ("bugfix", skipping(stage="breakdown"), "không được bỏ"),
        ("chore", skipping(), "không được bỏ"),
        ("bugfix", skipping(reason=" "), "lý do"),
    ],
)
def test_inv013_what_it_refuses(tmp_path: Path, name: str, requirements: str, message: str) -> None:
    found = inv013(tmp_path, name, requirements)
    assert set(codes(found)) == {"INV-013"} and message in said(found), said(found)


@pytest.mark.parametrize(
    "name, requirements, said_early",
    [
        ("feature", skipping(stage="release", reason="không phát hành"), ["`release`"]),  # what a real session wrote (D-225)
        ("feature", skipping(), ["`design`"]),
        ("bugfix", skipping(stage="none"), ["bảng rỗng"]),
        ("bugfix", skipping(reason=" "), ["lý do"]),
        ("bugfix", skipping(HIGH), ["`high`"]),
        ("bugfix", skipping(), []),
        ("feature", REQUIREMENTS, []),
        ("bugfix", REQUIREMENTS, []),  # `design` may still run: only `breakdown` can tell
    ],
)
def test_a_row_breakdown_will_refuse_is_said_with_the_requirements(tmp_path: Path, name: str, requirements: str, said_early: List[str]) -> None:
    found = breakdown.skip_warnings(context(tmp_path, {"work-item.md": job(name), "requirements.md": requirements}))
    assert len(found) == len(said_early) and all(word in line for word, line in zip(said_early, found)), found


def test_nothing_is_said_of_a_skip_while_the_job_is_not_known(tmp_path: Path) -> None:
    assert breakdown.skip_warnings(context(tmp_path, {"work-item.md": None, "requirements.md": skipping()})) == []


def test_inv013_a_stage_the_job_never_runs_needs_no_record(tmp_path: Path) -> None:
    assert inv013(tmp_path, "chore", REQUIREMENTS) == []


def test_a_proof_the_machine_cannot_run_blocks(tmp_path: Path) -> None:
    """Said at `breakdown`, where the agent can still write it anew: at `implement` it stopped a real work (D-243)."""
    for proof in ("make e2e", "chạy lại bộ test và đọc kết quả", "manual, người xem màn hình", "python -m 'pytest"):
        ctx = plan(tmp_path, edit("python -m pytest --junitxml=.aw/junit.xml", proof))
        found = breakdown.breakdown_01(ctx)
        assert codes(found) == ["CAP-breakdown-01"] and "TSK-1" in said(found), said(found)
        assert "`python -m pytest --junitxml=.aw/junit.xml`" in said(found) and "`manual`" in said(found), said(found)
        assert [f.message for f in found] == [f.message for f in run("breakdown", "pre", ctx)[0] if "Proof" in f.message]


@pytest.mark.parametrize("proof", ["manual", "`python -m pytest --junitxml=.aw/junit.xml`", "python -m  pytest '--junitxml=.aw/junit.xml'"])
def test_a_proof_the_machine_can_run_passes(tmp_path: Path, proof: str) -> None:
    """The same reading of the line as `aw task done` makes: quotes and spaces do not matter."""
    assert breakdown.breakdown_01(plan(tmp_path, edit("python -m pytest --junitxml=.aw/junit.xml", proof))) == []


@pytest.mark.parametrize(
    "states, held",
    [
        ({"TSK-1": {"status": "done"}}, False),
        ({"TSK-1": {"status": "open"}}, False),  # its code is in the tree: the plan could not be saved
        ({"TSK-9": {"status": "waiting", "last": None}}, False),  # nor may the record of the person be shut out
        ({"TSK-1": {"status": "open", "last": "unknown-proof"}}, True),
        ({"TSK-9": {"status": "done"}}, True),
    ],
)
def test_when_a_wrong_proof_is_held_once_the_work_began(tmp_path: Path, states: Dict[str, Any], held: bool) -> None:
    ctx = plan(tmp_path, edit("python -m pytest --junitxml=.aw/junit.xml", "make e2e"))
    ctx.state.other["tasks"] = states
    assert bool(breakdown.breakdown_01(ctx)) is held


def test_proof_may_add_arguments_where_the_declaration_allows(tmp_path: Path) -> None:
    loaded = loaded_declaration(
        Commands="| Stage | Kind | Command | Report |\n|---|---|---|---|\n| implement | test | `make test *` | `.aw/junit.xml` |\n| verify | e2e | `make e2e *` | none |"
    )
    for proof, wrong in [("make test", 0), ("make test fast", 0), ("make testing", 1)]:
        text = edit("python -m pytest --junitxml=.aw/junit.xml", proof)
        ctx = context(tmp_path, {"task-plan.md": text}, declaration=loaded)
        assert len(breakdown.breakdown_01(ctx)) == wrong, proof


def test_matched_counts_names_committed_decomposed(tmp_path: Path, repo: Git) -> None:
    rel = unicodedata.normalize("NFD", "src/tên có dấu/tệp.py")
    path = repo.root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True)
    path.write_bytes(b"x\n")
    base = repo.commit([rel], "tên dạng NFD")
    ctx = based(tmp_path, (repo, base), edit("`src/app/**`", "`src/tên có dấu/*.py`"))
    doc = ctx.parsed("task-plan.md").doc
    assert doc is not None and breakdown.matched(ctx, doc.items[0]) == 1


@pytest.mark.parametrize("pattern", ["src", "src/", "src/**/", "`src/tên có dấu`"])
def test_a_pattern_naming_a_folder_is_warned(tmp_path: Path, wide_base: Tuple[Git, str], pattern: str) -> None:
    ctx = based(tmp_path, wide_base, edit("`src/app/**`", pattern))
    found = breakdown.warn_04(ctx)
    assert codes(found) == ["CAP-breakdown-04"] and "/**`" in said(found), said(found)
    assert ("CAP-breakdown-04", found[0].message) in [(f.code, f.message) for f in run("breakdown", PRE, ctx)[1]]


@pytest.mark.parametrize("pattern", ["`src/**`", "`src/app/new.py`", "`new/**`", "`docs/a.md`"])
def test_a_pattern_for_files_or_new_code_is_not_warned(tmp_path: Path, wide_base: Tuple[Git, str], pattern: str) -> None:
    assert breakdown.warn_04(based(tmp_path, wide_base, edit("`src/app/**`", pattern))) == []


def test_inv013_the_none_sentinel_is_said_as_an_empty_table(tmp_path: Path) -> None:
    """TSK-6 (D-151 phát hiện 7): `none` thay cho bảng rỗng → từ chối kèm chỉ dẫn khuôn đúng."""
    found = inv013(tmp_path, "feature", skipping(stage="none", reason="không bỏ stage nào"))
    assert codes(found) == ["INV-013"]
    assert "bảng rỗng" in said(found)
    assert "không được bỏ" not in said(found)
