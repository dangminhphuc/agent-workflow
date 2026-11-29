"""Spec §6.2 rule 2: values of fields and cells (X001), form of name cells (X002)."""

from __future__ import annotations

import re
from typing import Dict, List, Set

from ..diagnostics import Diagnostic, diag
from ..model import Interface
from ..names import bare, split_names

FIELD_LABELS: Dict[str, str] = {
    "Judged by": "Judged by",
    "Required": "Required (Input)",
    "Approval": "Approval (Output)",
    "Checked at": "Checked at (invariant)",
}

_NAME = r"[a-z0-9-]+"
# one name, with or without backticks around it
_NAME_PART = re.compile(r"`%s`|%s" % (_NAME, _NAME))
# Giá trị cell: backticked values joined by " / ", or one name
_VALUES_CELL = re.compile(r"`{0}`(?: / `{0}`)*|{0}".format(_NAME))


def allowed(iface: Interface, label: str) -> Set[str]:
    return {v for row in iface.overview.values if row.used_in == label for v in row.values}


def check_values(iface: Interface) -> List[Diagnostic]:
    """X001: a field or cell value not in the Giá trị table for its Dùng ở label."""
    out: List[Diagnostic] = []

    def need(value: str, label: str, path: str, line: int, where: str) -> None:
        if value not in allowed(iface, label):
            out.append(diag("X001", path, line, detail="%s: %r" % (where, value)))

    for st in iface.stages:
        for i in st.inputs:
            need(bare(i.required), FIELD_LABELS["Required"], st.path, i.line, "Required")
        for o in st.outputs:
            need(bare(o.approval), FIELD_LABELS["Approval"], st.path, o.line, "Approval")
        for cap in st.capabilities:
            for f in cap.fields:
                if f.name == "Judged by":
                    need(bare(f.value), FIELD_LABELS["Judged by"], st.path, f.line, cap.id + " Judged by")

    stage_ids = {st.id for st in iface.stages}
    label = FIELD_LABELS["Checked at"]
    for inv in iface.invariants.invariants:
        for f in inv.fields:
            if f.name != "Checked at":
                continue
            for item in split_names(f.value):
                if item not in stage_ids:
                    need(item, label, iface.invariants.path, f.line, inv.id + " Checked at")
    return out


def name_cell_ok(cell: str) -> bool:
    """`—`, one name, or comma-separated names; each name optionally in backticks."""
    s = cell.strip()
    if s == "—":
        return True
    return all(_NAME_PART.fullmatch(p.strip()) for p in s.split(","))


def single_name_ok(cell: str) -> bool:
    """One name, optionally in backticks."""
    return bool(_NAME_PART.fullmatch(cell.strip()))


def values_cell_ok(cell: str) -> bool:
    return bool(_VALUES_CELL.fullmatch(cell.strip()))


def check_cell_shapes(iface: Interface) -> List[Diagnostic]:
    """X002: a cell of a name column (or a capability's Artifact field) that is not names."""
    out: List[Diagnostic] = []

    def need(
        cell: str, path: str, line: int, column: str, single: bool = False, dash: bool = True
    ) -> None:
        if not dash and cell.strip() == "—":
            # spec §11: `—` here would silently drop content from the contract
            out.append(diag("X002", path, line, detail="cột %s không được là '—'" % column))
        elif not (single_name_ok(cell) if single else name_cell_ok(cell)):
            out.append(diag("X002", path, line, detail="cột %s: %r" % (column, cell)))

    for st in iface.stages:
        for i in st.inputs:
            need(i.artifact, st.path, i.line, "Artifact (Input)", dash=False)
            need(i.required, st.path, i.line, "Required")
        for o in st.outputs:
            need(o.artifact, st.path, o.line, "Artifact (Output)", single=True)
            need(o.approval, st.path, o.line, "Approval")
        for cap in st.capabilities:
            for f in cap.fields:
                if f.name in ("Artifact", "Judged by"):
                    need(f.value, st.path, f.line, "%s %s" % (cap.id, f.name), dash=f.name != "Artifact")

    inv_path = iface.invariants.path
    for inv in iface.invariants.invariants:
        for f in inv.fields:
            if f.name in ("Checked at", "Warned from", "Only for"):
                need(f.value, inv_path, f.line, "%s %s" % (inv.id, f.name), dash=f.name != "Checked at")

    jt = iface.job_types
    for t in jt.types:
        need(t.raw_cells[0], jt.path, t.line, "Job type")
        need(t.raw_cells[2], jt.path, t.line, "Optional")
        need(t.raw_cells[3], jt.path, t.line, "Skipped")
    for a in jt.added:
        for idx, column in enumerate(("Job type", "Artifact", "Produced by", "Consumed by")):
            need(a.raw_cells[idx], jt.path, a.line, column)

    ov = iface.overview
    for fr in ov.flow_rows:
        need(fr.raw_stage, ov.path, fr.line, "Stage (Luồng)")
    for pr in ov.permission_rows:
        need(pr.raw_stages, ov.path, pr.line, "Stage (Quyền theo stage)")
    for sr in ov.scenario_rows:
        need(sr.raw_stage, ov.path, sr.line, "Stage (Kịch bản xuyên suốt)")
    for vr in ov.values:
        if not values_cell_ok(vr.raw):
            out.append(diag("X002", ov.path, vr.line, detail="cột Giá trị: %r" % vr.raw))
    return out
