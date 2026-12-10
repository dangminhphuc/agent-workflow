"""`operational-feedback.md` (spec SP4d3 §5.3)."""

from __future__ import annotations

from aw.formats import ARTIFACT_FILES, OPERATIONAL_FEEDBACK
from aw.formats.read import parse, render

FEEDBACK = (
    "# Operational feedback\n\n- Window: 7d\n\n"
    "## OPS-1\n- Source: sig:1.s1\n- Requirement: REQ-1\n- Rollback: none\n- Decision: none\n\n"
    "Tỉ lệ đăng nhập thất bại tăng gấp ba sau phát hành.\n"
)


def test_round_trips_and_is_registered() -> None:
    doc, problems = parse(OPERATIONAL_FEEDBACK, FEEDBACK, "operational-feedback.md")
    assert problems == [], [str(p) for p in problems]
    assert render(doc) == FEEDBACK
    assert ARTIFACT_FILES["operational-feedback.md"] is OPERATIONAL_FEEDBACK


def test_decision_and_window_are_the_persons_fields() -> None:
    fields = {f.name: f for f in OPERATIONAL_FEEDBACK.head}
    assert fields["Window"].human and fields["Window"].default == "none"
    item = OPERATIONAL_FEEDBACK.items[0]
    marked = {f.name for f in item.fields if f.human}
    assert marked == {"Rollback", "Decision"}


def test_decision_values() -> None:
    for value in ("new-work", "dismiss: ồn, không đáng", "none"):
        _, problems = parse(OPERATIONAL_FEEDBACK, FEEDBACK.replace("Decision: none", "Decision: " + value), "operational-feedback.md")
        assert problems == [], value
    _, problems = parse(OPERATIONAL_FEEDBACK, FEEDBACK.replace("Decision: none", "Decision: maybe"), "operational-feedback.md")
    assert problems
