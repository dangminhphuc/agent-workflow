from __future__ import annotations

from pathlib import Path

from conftest import mutate

from aw_compiler.derive import (
    absent_inputs_allowed,
    expand_checked_at,
    invariants_checked,
    invariants_warned,
    producers,
    stage_order,
)
from aw_compiler.load import load_interface
from aw_compiler.model import Interface

FINISH = "stages/01-finish.md"


def load(root: Path) -> Interface:
    itf, diags = load_interface(root, display_root="interface")
    assert itf is not None, diags
    return itf


def test_derive_stage_order(minimal_root: Path) -> None:
    assert stage_order(load(minimal_root)) == {"start": 0, "finish": 1}


def test_derive_producers(minimal_root: Path) -> None:
    assert producers(load(minimal_root)) == {
        "brief": "start",
        "result": "finish",
        "extra-evidence": "start",
    }


def test_derive_producers_first_wins(minimal_root: Path) -> None:
    mutate(minimal_root, "job-types.md", "| extra-evidence |", "| result         |")
    assert producers(load(minimal_root))["result"] == "finish"


def test_derive_invariants_checked(minimal_root: Path) -> None:
    itf = load(minimal_root)
    assert invariants_checked("finish", itf) == ["INV-001"]
    assert invariants_checked("start", itf) == []


def test_derive_invariants_warned(minimal_root: Path) -> None:
    itf = load(minimal_root)
    assert invariants_warned("start", itf) == ["INV-001"]
    assert invariants_warned("finish", itf) == []


def test_derive_absent_inputs_allowed(minimal_root: Path) -> None:
    itf = load(minimal_root)
    assert absent_inputs_allowed("quick", itf) == [("finish", "brief")]
    assert absent_inputs_allowed("nowhere", itf) == []


def test_derive_expand_all(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "- Warned from: start\n", "")
    mutate(minimal_root, "invariants.md", "Checked at: finish", "Checked at: all")
    itf = load(minimal_root)
    inv = itf.invariants.invariants[0]
    assert expand_checked_at(inv, itf) == ("start", "finish")
    assert invariants_checked("start", itf) == ["INV-001"]
    assert invariants_checked("finish", itf) == ["INV-001"]


def test_warned_until_earliest_checked(minimal_root: Path) -> None:
    text = (minimal_root / FINISH).read_text(encoding="utf-8")
    text = text.replace("# Stage: finish", "# Stage: extra").replace("CAP-finish-01", "CAP-extra-01")
    (minimal_root / "stages" / "02-extra.md").write_text(text, encoding="utf-8")
    mutate(minimal_root, "invariants.md", "Checked at: finish", "Checked at: extra, finish")
    itf = load(minimal_root)
    assert invariants_warned("start", itf) == ["INV-001"]
    assert invariants_warned("finish", itf) == []
    assert invariants_warned("extra", itf) == []
    assert invariants_checked("extra", itf) == ["INV-001"]


def test_warned_bad_value_warns_nowhere(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "Warned from: start", "Warned from: start, finish")
    itf = load(minimal_root)
    assert invariants_warned("start", itf) == []
