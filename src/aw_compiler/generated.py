"""Spec §8: interface/generated/overview.md, tables derived from the model for people to read."""

from __future__ import annotations

from typing import Dict, List, Sequence

from . import derive
from .model import Interface
from .names import bare, split_names

HEADER = (
    "<!-- Sinh tự động bởi aw_compiler — đừng sửa tay. Sửa file trong interface/ rồi chạy generate. -->"
)

NONE = "—"
# Judged by value → column of "Khi nào mỗi stage xong", in this order
JUDGES = (("machine", "Máy"), ("agent", "Agent"), ("human", "Người"))


def _cell(text: str) -> str:
    """One table cell: a single line with `|` escaped."""
    return " ".join(text.split()).replace("|", "\\|")


def _code(name: str) -> str:
    return "`" + name + "`"


def _codes(names: Sequence[str]) -> str:
    return ", ".join(_code(n) for n in names) if names else NONE


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> List[str]:
    def line(cells: Sequence[str]) -> str:
        return "| " + " | ".join(_cell(c) for c in cells) + " |"

    return [line(header), "|" + "---|" * len(header)] + [line(r) for r in rows]


def _stage_artifact(iface: Interface, stages: List[str]) -> List[str]:
    made = derive.producers(iface)
    added = {bare(a.artifact): bare(a.job_type) for a in iface.job_types.added}
    # every name in source order (Outputs by stage, then Added artifacts); a row sits under its creating stage
    written = [n for st in iface.stages for o in st.outputs for n in split_names(o.artifact)]
    written += [bare(a.artifact) for a in iface.job_types.added]
    rows_of = [n for sid in stages for n in written if made.get(n) == sid]
    read: Dict[str, Dict[str, List[str]]] = {}
    for st in iface.stages:
        for i in st.inputs:
            mark = "đọc" if bare(i.required) == "yes" else "đọc?"
            for name in split_names(i.artifact):
                read.setdefault(name, {}).setdefault(st.id, []).append(mark)
    names: List[str] = []
    for n in rows_of + list(read):  # artifacts read but never created come last
        if n not in names:
            names.append(n)
    rows: List[List[str]] = []
    for n in names:
        label = _code(n) + (" (" + _code(added[n]) + ")" if n in added else "")
        row = [label]
        for sid in stages:
            marks = (["tạo"] if made.get(n) == sid else []) + read.get(n, {}).get(sid, [])
            row.append(", ".join(dict.fromkeys(marks)))
        rows.append(row)
    return [
        "## Stage × artifact",
        "",
        "Ô: `tạo` — stage tạo artifact; `đọc` — Input `Required: yes`; `đọc?` — Input `Required: no`."
        " Artifact thêm của job type ghi kèm job type.",
        "",
    ] + _table(["Artifact"] + [_code(s) for s in stages], rows)


def _job_types(iface: Interface, stages: List[str]) -> List[str]:
    rows: List[List[str]] = []
    for jt in iface.job_types.types:
        optional = {bare(s) for s in jt.optional}
        skipped = {bare(s) for s in jt.skipped}
        row = [_code(bare(jt.id))]
        for sid in stages:
            row.append("bỏ" if sid in skipped else "tuỳ chọn" if sid in optional else "chạy")
        rows.append(row)
    return [
        "## Job type × stage",
        "",
        "Ô: `chạy`, `tuỳ chọn` (Optional), `bỏ` (Skipped).",
        "",
    ] + _table(["Job type"] + [_code(s) for s in stages], rows)


def _invariant_refs(ids: Sequence[str], iface: Interface) -> str:
    """Invariant ids; one restricted by `Only for` carries its job types, like `INV-008` (`bugfix`)."""
    only = {inv.id: inv.only_for for inv in iface.invariants.invariants}
    out = []
    for i in ids:
        types = [bare(t) for t in only.get(i, ())]
        out.append(_code(i) + (" (" + _codes(types) + ")" if types else ""))
    return ", ".join(out) if out else NONE


def _completion(iface: Interface) -> List[str]:
    rows: List[List[str]] = []
    for st in iface.stages:
        row = [_code(st.id)]
        for value, _ in JUDGES:
            row.append(_codes([c.id for c in st.capabilities if bare(c.judged_by) == value]))
        row.append(_codes([bare(o.artifact) for o in st.outputs if bare(o.approval) == "yes"]))
        row.append(_invariant_refs(derive.invariants_checked(st.id, iface), iface))
        row.append(_invariant_refs(derive.invariants_warned(st.id, iface), iface))
        rows.append(row)
    header = (
        ["Stage"]
        + [title for _, title in JUDGES]
        + ["Artifact cần duyệt", "Invariant phải đúng", "Invariant được báo sớm"]
    )
    return [
        "## Khi nào mỗi stage xong",
        "",
        "Ai phán từng capability; artifact cần người duyệt; invariant phải đúng khi kết thúc stage (chặn)"
        " và invariant được báo sớm (không chặn)."
        " Hậu tố sau mã invariant, như (`bugfix`): invariant chỉ áp cho job type đó (Only for).",
        "",
    ] + _table(header, rows)


def _invariants(iface: Interface, stages: List[str]) -> List[str]:
    rows: List[List[str]] = []
    for inv in iface.invariants.invariants:
        checked = derive.expand_checked_at(inv, iface)
        warned = derive.warned_range(inv, iface)
        row = [_code(inv.id) + " — " + inv.name.strip()]
        for sid in stages:
            row.append("chặn" if sid in checked else "báo" if sid in warned else "")
        row.append(_codes(inv.only_for))
        rows.append(row)
    return [
        "## Invariant × stage",
        "",
        "Ô: `chặn` — phải đúng khi kết thúc stage (Checked at); `báo` — vi phạm được báo, không chặn (Warned from)."
        " Only for `—`: áp cho mọi job type.",
        "",
    ] + _table(["Invariant"] + [_code(s) for s in stages] + ["Only for"], rows)


def render_overview(iface: Interface) -> str:
    stages = list(derive.stage_order(iface))
    lines = [HEADER, ""]
    for part in (
        _stage_artifact(iface, stages),
        _job_types(iface, stages),
        _completion(iface),
        _invariants(iface, stages),
    ):
        lines.extend(part)
        lines.append("")
    return "\n".join(lines[:-1]) + "\n"
