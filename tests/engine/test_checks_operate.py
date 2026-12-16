"""`CAP-operate-01` and `CAP-operate-03` (spec SP4d3 §5.4, §5.6) and the `sig:` pointer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import pytest

from aw.checks import Context, operate, registry

from .checks_data import codes, context

SIGNALS = {
    "format": 1,
    "work": "x",
    "rounds": [{"n": 1, "at": "2026-12-10T09:00:00Z", "signals": [{"id": "s1", "kind": "metric", "name": "login_failures", "at": "2026-12-10T08:30:00Z", "text": "x3", "value": 3.0}]}],
}


def feedback(*items: str, window: str = "7d") -> str:
    return "# Operational feedback\n\n- Window: %s\n\n%s\n" % (window, "\n\n".join(items))


def ops(n: int, source: str = "sig:1.s1", decision: str = "none", rollback: str = "none") -> str:
    return "## OPS-%d\n- Source: %s\n- Requirement: none\n- Rollback: %s\n- Decision: %s\n\nđiều bất thường %d" % (n, source, rollback, decision, n)


def ctx_of(tmp_path: Path, text: Optional[str], signals: bool = True, said: bool = True) -> Context:
    """`said`: the person's word is on record for every field they filled, about the item as it is."""
    from aw import operate as watching

    from .checks_data import record

    changes = {"operational-feedback.md": text, "evidence/signals.json": json.dumps(SIGNALS) if signals else None}
    ctx = context(tmp_path, changes)
    parsed = ctx.parsed("operational-feedback.md")
    if said and parsed.doc is not None:
        for item in parsed.doc.items:
            values = {"%s.%s" % (item.id, n): item.fields[n] for n in ("Decision", "Rollback") if item.fields.get(n, "none") != "none"}
            if values:
                ctx.records.append(record("set", "operational-feedback:%s" % item.id, "sha256:x", artifact="operational-feedback", values=values, content=watching.content_digest(item)))
    return ctx


def test_01_accepts_an_item_pointing_at_a_stored_signal(tmp_path: Path) -> None:
    assert operate.operate_01(ctx_of(tmp_path, feedback(ops(1)))) == []


def test_01_rejects_a_pointer_to_a_missing_signal(tmp_path: Path) -> None:
    assert codes(operate.operate_01(ctx_of(tmp_path, feedback(ops(1, "sig:1.nope"))))) == ["CAP-operate-01"]
    assert codes(operate.operate_01(ctx_of(tmp_path, feedback(ops(1, "sig:2.s1"))))) == ["CAP-operate-01"]


def test_01_rejects_an_item_with_no_or_odd_source(tmp_path: Path) -> None:
    for source in ("none", "agent kể", "sig:"):
        assert codes(operate.operate_01(ctx_of(tmp_path, feedback(ops(1, source))))) == ["CAP-operate-01"], source


def test_01_accepts_the_delivery_result_as_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from aw import operate as watching

    monkeypatch.setattr(watching, "rolled_back", lambda c: True)
    assert operate.operate_01(ctx_of(tmp_path, feedback(ops(1, "delivery-result")))) == []


def test_01_without_a_file_has_nothing_to_say(tmp_path: Path) -> None:
    assert operate.operate_01(ctx_of(tmp_path, None)) == []


def test_03_flags_an_undecided_item(tmp_path: Path) -> None:
    assert codes(operate.operate_03(ctx_of(tmp_path, feedback(ops(1), ops(2, decision="new-work"))))) == ["CAP-operate-03"]
    assert operate.operate_03(ctx_of(tmp_path, feedback(ops(1, decision="new-work"), ops(2, decision="dismiss: ồn")))) == []


def test_a_rollback_caused_item_cannot_be_dismissed(tmp_path: Path) -> None:
    text = feedback(ops(1, "delivery-result", decision="dismiss: bỏ"))
    assert codes(operate.operate_03(ctx_of(tmp_path, text))) == ["CAP-operate-03"]
    assert operate.operate_03(ctx_of(tmp_path / "b", feedback(ops(1, "delivery-result", decision="new-work")))) == []


def test_registry_has_real_checkers_for_operate() -> None:
    assert not isinstance(registry.REGISTRY["CAP-operate-01"], registry.Pending)
    assert not isinstance(registry.HUMAN["CAP-operate-03"], registry.Pending)


def test_delivery_result_source_needs_a_rollback_on_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from aw import operate as watching

    ctx = ctx_of(tmp_path, feedback(ops(1, "delivery-result")))
    monkeypatch.setattr(watching, "rolled_back", lambda c: False)
    assert codes(operate.operate_01(ctx)) == ["CAP-operate-01"]
    monkeypatch.setattr(watching, "rolled_back", lambda c: True)
    assert operate.operate_01(ctx) == []


def test_a_person_decided_rollback_must_be_new_work(tmp_path: Path) -> None:
    text = feedback(ops(1, decision="dismiss: bỏ", rollback="yes"))
    assert "CAP-operate-03" in codes(operate.operate_03(ctx_of(tmp_path, text)))


def test_a_decision_stops_counting_when_the_item_changes(tmp_path: Path) -> None:
    from aw import approvals

    from .checks_data import record

    item = ops(1, decision="new-work")
    ctx = ctx_of(tmp_path, feedback(item))
    doc = ctx.parsed("operational-feedback.md").doc
    assert doc is not None
    from aw import operate as watching

    seen = watching.content_digest(doc.item("OPS-1"))  # type: ignore[arg-type]
    found = record("set", "operational-feedback:OPS-1", "sha256:x", artifact="operational-feedback", values={"OPS-1.Decision": "new-work"}, content=seen)
    ctx.records.append(found)
    assert operate.operate_03(ctx) == []
    changed = ctx_of(tmp_path / "b", feedback(item.replace("điều bất thường 1", "chuyện khác hẳn")))
    changed.records.append(found)
    assert codes(operate.operate_03(changed)) == ["CAP-operate-03"]
    assert approvals is not None


def test_01_rejects_a_rollback_time_no_report_gave(tmp_path: Path) -> None:
    """`Rolled back at` is the machine's: the agent cannot write one."""
    text = feedback(ops(1, rollback="yes", decision="new-work") + "")
    text = text.replace("- Decision: new-work\n", "- Decision: new-work\n- Rolled back at: 2026-12-10T10:00:00Z\n")
    assert "CAP-operate-01" in codes(operate.operate_01(ctx_of(tmp_path, text)))


def test_01_a_rolled_back_item_of_a_signal_needs_no_second_item(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from aw import operate as watching

    monkeypatch.setattr(watching, "rolled_back", lambda c: True)
    assert operate.operate_01(ctx_of(tmp_path, feedback(ops(1, rollback="yes", decision="new-work")))) == []
