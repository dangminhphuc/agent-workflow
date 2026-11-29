"""Spec §7: the machine contract built from a model that passed run_checks without errors."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

from . import derive
from .model import Interface, Invariant, JobType, Overview, Stage
from .names import bare, split_names

CONTRACT_VERSION = 1


def dump_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n"


def _yes(cell: str) -> bool:
    """Required / Approval as a boolean. X001 only checks the cell against the Giá trị table,
    which a human may extend with a third value; such a value must not silently become
    false in the contract, so anything but yes / no fails loudly."""
    value = bare(cell)
    if value not in ("yes", "no"):
        raise ValueError("Required/Approval %r không phải yes/no: hợp đồng chỉ có true/false" % value)
    return value == "yes"


def _values(ov: Overview) -> List[Dict[str, Any]]:
    """One entry per value: a `yes` / `no` row gives two entries."""
    return [
        {"value": v, "used_in": row.used_in.strip(), "meaning": row.meaning.strip()}
        for row in ov.values
        for v in row.values
    ]


def _permissions(stage_id: str, ov: Overview) -> Dict[str, str]:
    row = next(r for r in ov.permission_rows if stage_id in r.stages)
    return {
        "write": row.write.strip(),
        "run": row.run.strip(),
        "network": row.network.strip(),
        "production": row.production.strip(),
    }


def _stage(st: Stage, iface: Interface) -> Dict[str, Any]:
    return {
        "id": st.id,
        "order": st.order,
        "definition": st.definition.strip(),
        "inputs": [
            {"artifact": name, "required": _yes(i.required), "used_for": i.used_for.strip()}
            for i in st.inputs
            for name in split_names(i.artifact)
        ],
        "outputs": [
            {"artifact": bare(o.artifact), "approval": _yes(o.approval), "description": o.description.strip()}
            for o in st.outputs
        ],
        "capabilities": [
            {
                "id": c.id,
                "name": c.name.strip(),
                "rule": c.rule.strip(),
                "judged_by": bare(c.judged_by),
                "artifacts": list(c.artifacts),
                "fail_example": c.fail_example.strip(),
                "pass_example": c.pass_example.strip() if c.pass_example is not None else None,
            }
            for c in st.capabilities
        ],
        "not_in_stage": [item.text.strip() for item in st.not_in_stage],
        "permissions": _permissions(st.id, iface.overview),
        "derived": {
            "judged_by": sorted({bare(c.judged_by) for c in st.capabilities}),
            "approval_artifacts": [bare(o.artifact) for o in st.outputs if _yes(o.approval)],
            "invariants_checked": derive.invariants_checked(st.id, iface),
            "invariants_warned": derive.invariants_warned(st.id, iface),
        },
    }


def _invariant(inv: Invariant, iface: Interface) -> Dict[str, Any]:
    return {
        "id": inv.id,
        "name": inv.name.strip(),
        "rule": inv.rule.strip(),
        "checked_at": list(derive.expand_checked_at(inv, iface)),
        "checked_at_all": derive.ALL in inv.checked_at,
        "warned_from": inv.warned_from,
        "only_for": list(inv.only_for),
        "fail_example": inv.fail_example.strip(),
        "why": inv.why.strip(),
    }


def _job_type(jt: JobType, iface: Interface) -> Dict[str, Any]:
    seen: List[Tuple[str, str]] = []
    for pair in derive.absent_inputs_allowed(jt.id, iface):
        if pair not in seen:
            seen.append(pair)
    return {
        "id": bare(jt.id),
        "definition": jt.definition.strip(),
        "optional": [bare(s) for s in jt.optional],
        "skipped": [bare(s) for s in jt.skipped],
        "derived": {"absent_inputs_allowed": [{"stage": s, "artifact": a} for s, a in seen]},
    }


def build_contract(iface: Interface) -> Dict[str, Any]:
    ov = iface.overview
    jts = iface.job_types
    return {
        "contract_version": CONTRACT_VERSION,
        "concepts": [{"name": c.name.strip(), "meaning": c.meaning.strip()} for c in ov.concepts],
        "values": _values(ov),
        "flow": {
            "diagram": ov.flow_diagram.strip("\n"),
            "stages": [{"id": bare(r.stage), "summary": r.summary.strip()} for r in ov.flow_rows],
        },
        "completion": ov.completion.strip(),
        "untrusted_content": ov.untrusted_content.strip(),
        "permissions_intro": ov.permissions_intro.strip(),
        "invariants_intro": iface.invariants.intro.strip(),
        "stages": [_stage(st, iface) for st in iface.stages],
        "invariants": [_invariant(inv, iface) for inv in iface.invariants.invariants],
        "job_types": {
            "intro": jts.intro.strip(),
            "added_intro": jts.added_intro.strip(),
            "types": [_job_type(jt, iface) for jt in jts.types],
            "added_artifacts": [
                {
                    "job_type": bare(a.job_type),
                    "artifact": bare(a.artifact),
                    "produced_by": bare(a.produced_by),
                    "consumed_by": [bare(s) for s in a.consumed_by],
                    "description": a.description.strip(),
                }
                for a in jts.added
            ],
        },
    }
