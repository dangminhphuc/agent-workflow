"""Spec SP4a §5.1: the machine contract, packed in the `.pyz` or compiled from `interface/`."""

from __future__ import annotations

import json
import pkgutil
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from aw_compiler.checks import run_checks
from aw_compiler.contract import build_contract
from aw_compiler.diagnostics import format_diag, has_errors, sort_diags
from aw_compiler.load import load_interface

PACKED = "contract.json"


class ContractError(Exception):
    """No usable contract, or a question about something the contract does not have."""


class Contract:
    def __init__(self, data: Dict[str, Any]) -> None:
        self.data = data

    def stage_ids(self) -> List[str]:
        """In flow order."""
        return [s["id"] for s in sorted(self.data["stages"], key=lambda s: int(s["order"]))]

    def stage(self, stage_id: str) -> Mapping[str, Any]:
        for s in self.data["stages"]:
            if s["id"] == stage_id:
                found: Mapping[str, Any] = s
                return found
        raise ContractError("hợp đồng không có stage %r" % stage_id)

    def capabilities(self, stage_id: str) -> List[Mapping[str, Any]]:
        return list(self.stage(stage_id)["capabilities"])

    def invariants(self) -> List[Mapping[str, Any]]:
        return list(self.data["invariants"])

    def job_types(self) -> List[str]:
        return [t["id"] for t in self.data["job_types"]["types"]]


def compile_contract(root: Path, display_root: str = "interface") -> Dict[str, Any]:
    iface, diags = load_interface(root, display_root)
    if iface is not None:
        diags = diags + run_checks(iface)
    if iface is None or has_errors(diags):
        lines = [format_diag(d) for d in sort_diags(diags)]
        raise ContractError("\n".join(["%s có lỗi, không biên dịch được hợp đồng:" % display_root] + lines))
    try:
        return build_contract(iface)
    except ValueError as e:
        raise ContractError("không biên dịch được hợp đồng: %s" % e) from e


def _packed() -> Optional[bytes]:
    try:
        return pkgutil.get_data(__package__ or "aw", PACKED)
    except OSError:  # running from source: there is no packed file
        return None


def load_contract() -> Contract:
    raw = _packed()
    if raw is not None:
        return Contract(json.loads(raw.decode("utf-8")))
    here = Path(__file__)
    # inside a zip `here` is no real file, and what lies beside the zip must never become the rules
    if not here.is_file():
        raise ContractError("gói thiếu aw/%s: build lại bằng tools/build.py" % PACKED)
    return Contract(compile_contract(here.resolve().parents[2] / "interface"))
