"""Spec §6.2 rules 4–7, 9–12: flow of artifacts (X010–X014), invariant fields (I010, I011),
job types (J001–J013, J020), overview stage tables (O001–O003)."""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Sequence, Set, Tuple

from ..derive import ALL, producers, stage_order
from ..diagnostics import Diagnostic, diag
from ..model import AddedArtifact, Field, Interface
from ..names import bare, is_name, split_names


def _field_line(fields: Tuple[Field, ...], name: str, default: int) -> int:
    for f in fields:
        if f.name == name:
            return f.line
    return default


def check_inputs(iface: Interface) -> List[Diagnostic]:
    """X010: Input artifact created nowhere; X011: Input `Required: yes` not created by an earlier stage."""
    order = stage_order(iface)
    made = producers(iface)
    out: List[Diagnostic] = []
    for st in iface.stages:
        for i in st.inputs:
            for name in split_names(i.artifact):
                if not is_name(name):
                    continue  # X002
                if name not in made:
                    out.append(diag("X010", st.path, i.line, detail=name))
                elif bare(i.required) == "yes" and order.get(made[name], -1) >= st.order:
                    out.append(
                        diag("X011", st.path, i.line, detail="%s do %s tạo" % (name, made[name]))
                    )
    return out


def check_outputs(iface: Interface) -> List[Diagnostic]:
    """X012: Output with no capability naming it; X013: capability artifact not in the stage's
    Output; X014: Approval `yes` with no `human` capability naming it."""
    out: List[Diagnostic] = []
    for st in iface.stages:
        outputs = {n for o in st.outputs for n in split_names(o.artifact)}
        for o in st.outputs:
            for name in split_names(o.artifact):
                if not is_name(name):
                    continue
                caps = [c for c in st.capabilities if name in c.artifacts]
                if not caps:
                    out.append(diag("X012", st.path, o.line, detail=name))
                if bare(o.approval) == "yes" and not any(bare(c.judged_by) == "human" for c in caps):
                    out.append(diag("X014", st.path, o.line, detail=name))
        for cap in st.capabilities:
            line = _field_line(cap.fields, "Artifact", cap.line)
            for name in cap.artifacts:
                if is_name(name) and name not in outputs:
                    out.append(diag("X013", st.path, line, detail="%s ghi %s" % (cap.id, name)))
    return out


def check_invariant_refs(iface: Interface) -> List[Diagnostic]:
    """I010: `Warned from` not one stage strictly before every `Checked at` stage, or with `all`;
    I011: `Only for` names a job type that does not exist."""
    order = stage_order(iface)
    types = {t.id for t in iface.job_types.types}
    path = iface.invariants.path
    out: List[Diagnostic] = []
    for inv in iface.invariants.invariants:
        w = inv.warned_from
        if w is not None:
            line = _field_line(inv.fields, "Warned from", inv.line)
            if ALL in inv.checked_at:
                out.append(diag("I010", path, line, detail="%s: Warned from đi với Checked at: all" % inv.id))
            elif w not in order:
                out.append(diag("I010", path, line, detail="%s: %r không phải một stage" % (inv.id, w)))
            else:
                late = [s for s in inv.checked_at if s in order and order[s] <= order[w]]
                if late:
                    out.append(
                        diag("I010", path, line, detail="%s: %s không trước %s" % (inv.id, w, ", ".join(late)))
                    )
        line = _field_line(inv.fields, "Only for", inv.line)
        for jt in inv.only_for:
            if jt not in types:
                out.append(diag("I011", path, line, detail="%s: %s" % (inv.id, jt)))
    return out


def check_job_types(iface: Interface) -> List[Diagnostic]:
    """J001, J002 on the Job types table; J010–J013 on Added artifacts."""
    order = stage_order(iface)
    jt = iface.job_types
    out: List[Diagnostic] = []
    for t in jt.types:
        for name in t.optional + t.skipped:
            if is_name(name) and name not in order:
                out.append(diag("J001", jt.path, t.line, detail="%s: %s" % (t.id, name)))
        for name in sorted(set(t.optional) & set(t.skipped)):
            out.append(diag("J002", jt.path, t.line, detail="%s: %s" % (t.id, name)))

    skipped = {t.id: set(t.skipped) for t in reversed(jt.types)}  # first row wins (X003)
    for a in jt.added:
        if a.job_type not in skipped:
            out.append(diag("J010", jt.path, a.line, detail=a.job_type))
        elif a.produced_by in skipped[a.job_type]:
            out.append(diag("J012", jt.path, a.line, detail="%s: %s" % (a.job_type, a.produced_by)))
        out.extend(_added_order(a, order, jt.path))
    out.extend(_consumed_matches_inputs(iface))
    return out


def _added_order(a: AddedArtifact, order: Dict[str, int], path: str) -> List[Diagnostic]:
    out: List[Diagnostic] = []
    if a.produced_by not in order:
        out.append(diag("J011", path, a.line, detail="Produced by %s không phải stage" % a.produced_by))
    for c in a.consumed_by:
        if c not in order:
            out.append(diag("J011", path, a.line, detail="Consumed by %s không phải stage" % c))
        elif a.produced_by in order and order[a.produced_by] >= order[c]:
            out.append(diag("J011", path, a.line, detail="%s không trước %s" % (a.produced_by, c)))
    return out


def _consumed_matches_inputs(iface: Interface) -> List[Diagnostic]:
    """J013 both ways: each Consumed by stage has an Input `Required: no` row for the artifact,
    and each Input row of an added artifact has its stage in Consumed by."""
    jt = iface.job_types
    rows: Dict[str, AddedArtifact] = {}
    for a in jt.added:
        rows.setdefault(a.artifact, a)  # first wins (X004)
    inputs: Dict[Tuple[str, str], str] = {}
    out: List[Diagnostic] = []
    for st in iface.stages:
        for i in st.inputs:
            for name in split_names(i.artifact):
                inputs.setdefault((st.id, name), bare(i.required))
                if name in rows and st.id not in rows[name].consumed_by:
                    out.append(
                        diag("J013", st.path, i.line, detail="%s không có %s ở Consumed by" % (name, st.id))
                    )
    stage_ids = {st.id for st in iface.stages}
    for a in rows.values():
        for c in a.consumed_by:
            if c in stage_ids and inputs.get((c, a.artifact)) != "no":
                out.append(
                    diag("J013", jt.path, a.line, detail="%s thiếu dòng Input %s Required: no" % (c, a.artifact))
                )
    return out


def _heading_line(text: str, heading: str, default: int) -> int:
    for no, line in enumerate(text.split("\n"), start=1):
        if line.rstrip() == heading:
            return no
    return default


def check_why(iface: Interface) -> List[Diagnostic]:
    """J020: a job type with no `## Why` bullet opening with `` `<job type>`: ``."""
    jt = iface.job_types
    line = _heading_line(jt.text, "## Why", 1)
    out: List[Diagnostic] = []
    for t in jt.types:
        if not any(item.text.startswith("`%s`:" % t.id) for item in jt.why):
            out.append(diag("J020", jt.path, line, detail=t.id))
    return out


def _stage_sequence(
    code: str, path: str, got: Sequence[Tuple[str, int]], want: List[str]
) -> List[Diagnostic]:
    """One diagnostic when a table's stage column is not exactly `want` in order, at the first
    row that differs (or the last row when rows are missing)."""
    names = [n for n, _ in got]
    if names == want:
        return []
    at = next((k for k in range(len(got)) if k >= len(want) or names[k] != want[k]), len(got) - 1)
    line = got[at][1] if got else 1
    return [diag(code, path, line, detail="có %s, cần %s" % (", ".join(names), ", ".join(want)))]


def check_overview_tables(iface: Interface) -> List[Diagnostic]:
    """O001 Luồng, O003 Kịch bản: every stage in order; O002 Quyền: every stage exactly once."""
    ov = iface.overview
    want = list(stage_order(iface))
    out: List[Diagnostic] = []
    out += _stage_sequence("O001", ov.path, [(bare(r.stage), r.line) for r in ov.flow_rows], want)
    out += _stage_sequence("O003", ov.path, [(bare(r.stage), r.line) for r in ov.scenario_rows], want)

    seen: Counter[str] = Counter()
    for r in ov.permission_rows:
        for name in split_names(r.raw_stages):
            if not is_name(name):
                continue
            seen[name] += 1
            if name not in want:
                out.append(diag("O002", ov.path, r.line, detail="%s không phải stage" % name))
            elif seen[name] == 2:
                out.append(diag("O002", ov.path, r.line, detail="%s lặp" % name))
    missing: Set[str] = set(want) - set(seen)
    if missing and ov.permission_rows:
        line = ov.permission_rows[0].line
        out.append(diag("O002", ov.path, line, detail="thiếu %s" % ", ".join(s for s in want if s in missing)))
    return out
