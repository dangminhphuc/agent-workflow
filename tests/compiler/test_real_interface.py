"""The committed interface/ itself: it must pass check, and compile to the same bytes every time."""

from __future__ import annotations

from pathlib import Path

from aw_compiler.checks import check_generated, run_checks
from aw_compiler.contract import build_contract, dump_json
from aw_compiler.diagnostics import has_errors
from aw_compiler.generated import render_overview
from aw_compiler.load import load_interface
from aw_compiler.model import Interface

REAL = Path(__file__).resolve().parents[2] / "interface"


def load_real() -> Interface:
    itf, diags = load_interface(REAL, display_root="interface")
    assert itf is not None, diags
    return itf


def test_real_check_clean() -> None:
    itf, diags = load_interface(REAL, display_root="interface")
    assert itf is not None, diags
    diags = diags + run_checks(itf) + check_generated(itf, REAL)
    assert not has_errors(diags), diags


def test_real_counts() -> None:
    # numbers as of the SP2 spec; whoever changes interface/ changes them in the same commit
    contract = build_contract(load_real())
    assert len(contract["stages"]) == 8
    assert len(contract["invariants"]) == 18
    assert len(contract["job_types"]["types"]) == 5


def test_real_deterministic() -> None:
    first, second = load_real(), load_real()
    assert dump_json(build_contract(first)).encode("utf-8") == dump_json(build_contract(second)).encode("utf-8")
    assert render_overview(first).encode("utf-8") == render_overview(second).encode("utf-8")
