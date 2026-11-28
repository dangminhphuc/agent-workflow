"""Spec §7 "derived": relations computed from what people wrote; shared by checks, contract, generated."""

from __future__ import annotations

from typing import Dict, List, Set, Tuple

from .model import Interface, Invariant
from .names import bare, split_names

ALL = "all"


def stage_order(iface: Interface) -> Dict[str, int]:
    """Stage id → NN; the first page wins on a duplicate id (X003 reports it)."""
    out: Dict[str, int] = {}
    for st in iface.stages:
        out.setdefault(st.id, st.order)
    return out


def producers(iface: Interface) -> Dict[str, str]:
    """Artifact → stage that creates it (Output, then Added artifacts' Produced by); first wins (X004)."""
    out: Dict[str, str] = {}
    for st in iface.stages:
        for o in st.outputs:
            for name in split_names(o.artifact):
                out.setdefault(name, st.id)
    for a in iface.job_types.added:
        out.setdefault(a.artifact, a.produced_by)
    return out


def expand_checked_at(inv: Invariant, iface: Interface) -> Tuple[str, ...]:
    """`Checked at` with `all` opened to every stage in order."""
    if ALL in inv.checked_at:
        return tuple(stage_order(iface))
    return inv.checked_at


def invariants_checked(stage_id: str, iface: Interface) -> List[str]:
    return [inv.id for inv in iface.invariants.invariants if stage_id in expand_checked_at(inv, iface)]


def warned_range(inv: Invariant, iface: Interface) -> Set[str]:
    """Stages from `Warned from` up to before the earliest stage of `Checked at`; empty when the
    fields do not name such a range (I010 reports it)."""
    if inv.warned_from is None:
        return set()
    order = stage_order(iface)
    start = order.get(inv.warned_from)
    checked = [order[s] for s in expand_checked_at(inv, iface) if s in order]
    if start is None or not checked:
        return set()
    end = min(checked)
    return {sid for sid, n in order.items() if start <= n < end}


def invariants_warned(stage_id: str, iface: Interface) -> List[str]:
    """Not filtered by Only for: a stage does not know the job type (spec §7)."""
    return [inv.id for inv in iface.invariants.invariants if stage_id in warned_range(inv, iface)]


def absent_inputs_allowed(job_type: str, iface: Interface) -> List[Tuple[str, str]]:
    """(stage, artifact): Input `Required: yes` whose producing stage is Optional or Skipped for the job type."""
    types = [t for t in iface.job_types.types if t.id == job_type]
    if not types:
        return []
    away = set(types[0].optional) | set(types[0].skipped)
    made = producers(iface)
    out: List[Tuple[str, str]] = []
    for st in iface.stages:
        for i in st.inputs:
            if bare(i.required) != "yes":
                continue
            for name in split_names(i.artifact):
                if made.get(name) in away:
                    out.append((st.id, name))
    return out
