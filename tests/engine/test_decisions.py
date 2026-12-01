"""Marks of the decisions of a design and what a save keeps of a choice in a `high` job
(spec SP4b1 §5.3, §5.7; SP3a §5.7)."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

import pytest

from aw import approvals, decisions
from aw.checks import design
from aw.formats import DESIGN as DESIGN_SPEC
from aw.formats.read import Doc, parse
from aw.git import Git
from aw.store import SaveResult, WorkDir, save_files

from .checks_data import DESIGN, REQUIREMENTS, approve, codes, context

PERSON = {"name": "Người", "email": "nguoi@example.test"}
REASON = "Cần giữ qua lần khởi động lại."
PRESENTED = DESIGN.split("## DES-1")[0].replace("- Chosen: A", "- Chosen: none")
CHOSEN = PRESENTED.replace("- Chosen: none", "- Chosen: A") + "\n### Reason\n" + REASON + "\n"
CRITIQUED = CHOSEN + "\n### Critique\nThêm một lần ghi mỗi lần sai.\n"


def doc_of(text: str) -> Doc:
    doc, problems = parse(DESIGN_SPEC, text, "design.md")
    assert problems == [], problems
    return doc


def choice(text: str, dec: str = "DEC-1", letter: str = "A", reason: str = REASON) -> approvals.Record:
    doc = doc_of(text)
    return approvals.record(
        "set",
        dec + decisions.CHOICE,
        decisions.choice_digest(doc, dec),
        PERSON,
        extra={
            "artifact": "design",
            "values": {dec + ".Chosen": letter, dec + ".Reason": reason},
            "body": decisions.body_digest(doc, dec),
        },
    )


def keep(text: str, dec: str = "DEC-1") -> approvals.Record:
    return approvals.record("confirm", dec, decisions.kept_digest(doc_of(text), dec), PERSON)


# --- digests ------------------------------------------------------------------------------------------


def test_durable_does_not_move_the_decision_digests() -> None:
    before, after = doc_of(CRITIQUED), doc_of(CRITIQUED.replace("- Durable: no", "- Durable: yes"))
    for fn in (decisions.kept_digest, decisions.choice_digest, decisions.body_digest):
        assert fn(before, "DEC-1") == fn(after, "DEC-1"), fn.__name__


def test_critique_moves_kept_but_not_choice() -> None:
    before, after = doc_of(CHOSEN), doc_of(CRITIQUED)
    assert decisions.kept_digest(before, "DEC-1") != decisions.kept_digest(after, "DEC-1")
    assert decisions.choice_digest(before, "DEC-1") == decisions.choice_digest(after, "DEC-1")
    assert decisions.body_digest(before, "DEC-1") == decisions.body_digest(after, "DEC-1")


def test_the_choice_moves_choice_but_not_body() -> None:
    before, after = doc_of(PRESENTED), doc_of(CHOSEN)
    assert decisions.choice_digest(before, "DEC-1") != decisions.choice_digest(after, "DEC-1")
    assert decisions.body_digest(before, "DEC-1") == decisions.body_digest(after, "DEC-1")


@pytest.mark.parametrize(
    "old, new",
    [("thêm một cột", "thêm hai cột"), ("- Serves: REQ-1", "- Serves: REQ-1, REQ-2"), ("Nơi lưu", "Chỗ lưu"), ("### Option B", "### Option C")],
)
def test_the_content_moves_every_digest(old: str, new: str) -> None:
    before, after = doc_of(CHOSEN), doc_of(CHOSEN.replace(old, new, 1))
    for fn in (decisions.kept_digest, decisions.choice_digest, decisions.body_digest):
        assert fn(before, "DEC-1") != fn(after, "DEC-1"), (fn.__name__, new)


# --- the save of a high job ---------------------------------------------------------------------------


@pytest.fixture
def work(repo: Git) -> WorkDir:
    repo.exclude(".aw/")
    w = WorkDir(repo, "2026-12-01-quyet-dinh")
    w.draft.mkdir(parents=True)
    return w


def save(work: WorkDir, text: str, records: List[approvals.Record]) -> SaveResult:
    return save_files(work, {"design.md": text}, "x", approvals.human_values(records, parse(DESIGN_SPEC, text, "design.md")[0]), high_records=records)


def said(result: SaveResult) -> str:
    return " | ".join(result.messages())


def test_save_high_accepts_the_presented_decisions(work: WorkDir) -> None:
    result = save(work, PRESENTED, [])
    assert result.ok, said(result)


@pytest.mark.parametrize(
    "text",
    [
        PRESENTED.replace("- Chosen: none", "- Chosen: A"),
        PRESENTED + "\n### Reason\nagent nghĩ hộ\n",
        PRESENTED + "\n### Critique\nA tốt hơn B.\n",
    ],
)
def test_save_high_refuses_a_choice_nobody_made(work: WorkDir, text: str) -> None:
    result = save(work, text, [])
    assert not result.ok and "chỉ người chọn" in said(result), said(result)
    assert work.read("design.md") is None


def test_save_high_keeps_choice_and_adds_critique(work: WorkDir) -> None:
    records = [choice(CHOSEN)]
    for text in (CHOSEN, CRITIQUED, CRITIQUED.replace("- Durable: no", "- Durable: no")):
        result = save(work, text, records)
        assert result.ok, said(result)


@pytest.mark.parametrize(
    "text",
    [
        PRESENTED,
        CHOSEN.replace("- Chosen: A", "- Chosen: B"),
        CHOSEN.replace(REASON, "lý do agent viết lại"),
    ],
)
def test_save_high_refuses_to_move_what_the_person_chose(work: WorkDir, text: str) -> None:
    result = save(work, text, [choice(CHOSEN)])
    assert not result.ok and "người đã chọn" in said(result), said(result)


def test_save_high_changed_options_must_drop_the_choice(work: WorkDir) -> None:
    records = [choice(CHOSEN)]
    changed = CRITIQUED.replace("thêm một cột", "thêm hai cột")
    result = save(work, changed, records)
    assert not result.ok and "đã đổi" in said(result), said(result)
    reset = PRESENTED.replace("thêm một cột", "thêm hai cột")
    for half in (reset + "\n### Critique\nlời phản biện cũ\n", reset + "\n### Reason\n" + REASON + "\n"):
        assert not save(work, half, records).ok
    result = save(work, reset, records)
    assert result.ok, said(result)


def test_save_high_lets_a_chosen_decision_be_deleted(work: WorkDir) -> None:
    text = "# Design\n\n## Existing code\n\nnone\n\n## Knowledge\n\nnone\n"
    result = save(work, text, [choice(CHOSEN)])
    assert result.ok, said(result)


def test_save_normal_leaves_the_choice_to_the_agent(work: WorkDir) -> None:
    result = save_files(work, {"design.md": DESIGN}, "x")
    assert result.ok, said(result)


# --- the marks the checks ask for ---------------------------------------------------------------------

THREE = CRITIQUED + "".join(
    "\n" + CRITIQUED[CRITIQUED.index("## DEC-1") :].replace("DEC-1", "DEC-%d" % n) for n in (2, 3)
)


def test_04_two_of_three_confirmed_fails(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"design.md": THREE}, [keep(THREE, "DEC-1"), keep(THREE, "DEC-2")])
    approve(ctx, "design")
    found = design.design_04(ctx)
    assert codes(found) == ["CAP-design-04"] and "`DEC-3`" in found[0].message
    ctx.records.append(keep(THREE, "DEC-3"))
    assert design.design_04(ctx) == []


def test_04_needs_the_approval_even_without_a_decision(tmp_path: Path) -> None:
    text = "# Design\n\n## Existing code\n\nnone\n\n## Knowledge\n\nnone\n"
    found = design.design_04(context(tmp_path, {"design.md": text}))
    assert codes(found) == ["CAP-design-04"] and "aw approve design" in found[0].message
    ctx = context(tmp_path, {"design.md": text})
    approve(ctx, "design")
    assert design.design_04(ctx) == []


def test_07_agent_choice_without_a_record_fails(tmp_path: Path) -> None:
    high: Dict[str, Optional[str]] = {"design.md": CRITIQUED, "requirements.md": "# Requirements\n"}  # unreadable: high
    found = design.design_07(context(tmp_path, high, [keep(CRITIQUED)]))
    assert codes(found) == ["CAP-design-07"] and "`DEC-1`" in found[0].message
    assert design.design_07(context(tmp_path, high, [choice(CHOSEN), keep(CRITIQUED)])) == []


def test_07_kept_before_the_critique_does_not_count(tmp_path: Path) -> None:
    high: Dict[str, Optional[str]] = {"design.md": CRITIQUED, "requirements.md": "# Requirements\n"}
    found = design.design_07(context(tmp_path, high, [choice(CHOSEN), keep(CHOSEN)]))
    assert codes(found) == ["CAP-design-07"]


def test_07_says_nothing_on_a_normal_job(tmp_path: Path) -> None:
    assert design.design_07(context(tmp_path, {"design.md": DESIGN})) == []


def test_06_durable_must_be_what_the_person_set(tmp_path: Path) -> None:
    yes = DESIGN.replace("- Durable: no", "- Durable: yes")
    found = design.design_06(context(tmp_path, {"design.md": yes}))
    assert codes(found) == ["CAP-design-06"]
    mine = approvals.record("set", "design:DEC-1", "x", PERSON, extra={"artifact": "design", "values": {"DEC-1.Durable": "yes"}})
    assert design.design_06(context(tmp_path, {"design.md": yes}, [mine])) == []
    assert codes(design.design_06(context(tmp_path, {"design.md": DESIGN}, [mine]))) == ["CAP-design-06"]


def test_gate_asks_to_restore_a_choice_that_still_stands(tmp_path: Path) -> None:
    # another letter was written while the work was `normal`: the save of a high job wants the person's
    high = REQUIREMENTS.replace("- Proposed risk: normal", "- Proposed risk: high")
    files: Dict[str, Optional[str]] = {"requirements.md": high, "design.md": CHOSEN.replace("- Chosen: A", "- Chosen: B")}
    found = decisions.gate(context(tmp_path, files, [choice(CHOSEN)]))
    assert found is not None
    kind, items, text = found
    assert (kind, items) == ("work", ["DEC-1"])
    assert "`Chosen: A`" in text and REASON in text and "Chosen: none" not in text, text
