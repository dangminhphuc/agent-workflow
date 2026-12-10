"""`CAP-operate-01` and `CAP-operate-03` (spec SP4d3 §5.4, §5.6) and the `sig:` pointer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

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


def ctx_of(tmp_path: Path, text: Optional[str], signals: bool = True) -> Context:
    changes = {"operational-feedback.md": text, "evidence/signals.json": json.dumps(SIGNALS) if signals else None}
    return context(tmp_path, changes)


def test_01_accepts_an_item_pointing_at_a_stored_signal(tmp_path: Path) -> None:
    assert operate.operate_01(ctx_of(tmp_path, feedback(ops(1)))) == []


def test_01_rejects_a_pointer_to_a_missing_signal(tmp_path: Path) -> None:
    assert codes(operate.operate_01(ctx_of(tmp_path, feedback(ops(1, "sig:1.nope"))))) == ["CAP-operate-01"]
    assert codes(operate.operate_01(ctx_of(tmp_path, feedback(ops(1, "sig:2.s1"))))) == ["CAP-operate-01"]


def test_01_rejects_an_item_with_no_or_odd_source(tmp_path: Path) -> None:
    for source in ("none", "agent kể", "sig:"):
        assert codes(operate.operate_01(ctx_of(tmp_path, feedback(ops(1, source))))) == ["CAP-operate-01"], source


def test_01_accepts_the_delivery_result_as_source(tmp_path: Path) -> None:
    assert operate.operate_01(ctx_of(tmp_path, feedback(ops(1, "delivery-result"))), ) == []


def test_01_without_a_file_has_nothing_to_say(tmp_path: Path) -> None:
    assert operate.operate_01(ctx_of(tmp_path, None)) == []


def test_03_flags_an_undecided_item(tmp_path: Path) -> None:
    assert codes(operate.operate_03(ctx_of(tmp_path, feedback(ops(1), ops(2, decision="new-work"))))) == ["CAP-operate-03"]
    assert operate.operate_03(ctx_of(tmp_path, feedback(ops(1, decision="new-work"), ops(2, decision="dismiss: ồn")))) == []


def test_a_rollback_caused_item_cannot_be_dismissed(tmp_path: Path) -> None:
    text = feedback(ops(1, "delivery-result", decision="dismiss: bỏ"))
    assert codes(operate.operate_03(ctx_of(tmp_path, text))) == ["CAP-operate-03"]
    assert operate.operate_03(ctx_of(tmp_path, feedback(ops(1, "delivery-result", decision="new-work")))) == []


def test_registry_has_real_checkers_for_operate() -> None:
    assert not isinstance(registry.REGISTRY["CAP-operate-01"], registry.Pending)
    assert not isinstance(registry.HUMAN["CAP-operate-03"], registry.Pending)
