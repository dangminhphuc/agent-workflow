"""Spec §6.2 rule 3: duplicates (X003, X004) and backtick references (X005)."""

from __future__ import annotations

from typing import Dict, List, Set, Tuple

from ..diagnostics import Diagnostic, diag
from ..model import Interface
from ..names import backtick_spans, split_names

# (name, path, line) of one place a name is defined
_Place = Tuple[str, str, int]


def created_artifacts(iface: Interface) -> List[_Place]:
    """Every place an artifact is created: stage Outputs in stage order, then Added artifacts."""
    out: List[_Place] = []
    for st in iface.stages:
        out.extend((name, st.path, o.line) for o in st.outputs for name in split_names(o.artifact))
    jt = iface.job_types
    out.extend((a.artifact, jt.path, a.line) for a in jt.added)
    return out


def known_names(iface: Interface) -> Set[str]:
    """Names a backtick may hold: stages, artifacts, job types, CAP/INV ids, values."""
    names: Set[str] = {st.id for st in iface.stages}
    names.update(name for name, _, _ in created_artifacts(iface))
    names.update(t.id for t in iface.job_types.types)
    names.update(cap.id for st in iface.stages for cap in st.capabilities)
    names.update(inv.id for inv in iface.invariants.invariants)
    names.update(v for row in iface.overview.values for v in row.values)
    return names


def _second(places: List[_Place], code: str, kind: str) -> List[Diagnostic]:
    """Report every occurrence after the first of a name, pointing at the first."""
    first: Dict[str, _Place] = {}
    out: List[Diagnostic] = []
    for place in places:
        name, path, line = place
        if name in first:
            _, fpath, fline = first[name]
            out.append(diag(code, path, line, detail="%s %s, đã có ở %s:%d" % (kind, name, fpath, fline)))
        else:
            first[name] = place
    return out


def check_duplicates(iface: Interface) -> List[Diagnostic]:
    """X003: duplicate CAP, INV, job type, stage (each its own namespace), Input artifact
    within one stage; X004: artifact created in more than one place."""
    out: List[Diagnostic] = []
    out += _second([(st.id, st.path, 1) for st in iface.stages], "X003", "stage")
    out += _second(
        [(cap.id, st.path, cap.line) for st in iface.stages for cap in st.capabilities],
        "X003",
        "capability",
    )
    inv = iface.invariants
    out += _second([(i.id, inv.path, i.line) for i in inv.invariants], "X003", "invariant")
    jt = iface.job_types
    out += _second([(t.id, jt.path, t.line) for t in jt.types], "X003", "job type")
    out += _second(created_artifacts(iface), "X004", "artifact")
    for st in iface.stages:
        # spec §11: a repeated Input artifact in one stage (rows may contradict each other)
        out += _second(
            [(name, st.path, i.line) for i in st.inputs for name in split_names(i.artifact)],
            "X003",
            "Input %s:" % st.id,
        )
    return out


def check_backticks(iface: Interface) -> List[Diagnostic]:
    """X005: a backtick span outside code blocks that is no known name, id or value."""
    known = known_names(iface)
    files = [(st.path, st.text) for st in iface.stages]
    files.append((iface.invariants.path, iface.invariants.text))
    files.append((iface.job_types.path, iface.job_types.text))
    files.append((iface.overview.path, iface.overview.text))
    out: List[Diagnostic] = []
    for path, text in files:
        for span, line in backtick_spans(text):
            if span not in known:
                out.append(diag("X005", path, line, detail="`%s`" % span))
    return out
