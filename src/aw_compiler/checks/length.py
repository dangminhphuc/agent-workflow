"""Spec §6.2 "Cảnh báo": length limits of SP1 §4 (W001–W004). None of them blocks."""

from __future__ import annotations

from typing import List, Tuple

from ..diagnostics import Diagnostic, diag
from ..model import Field, Interface
from ..names import count_sentences

MAX_DEFINITION_SENTENCES = 2
MAX_BULLETS = 5
MAX_WHY_SENTENCES = 1
EXAMPLE_FIELDS = ("Fail example", "Pass example")


def check_lengths(iface: Interface) -> List[Diagnostic]:
    out: List[Diagnostic] = []

    def examples(owner: str, fields: Tuple[Field, ...], path: str) -> None:
        for f in fields:
            if f.name in EXAMPLE_FIELDS and f.end_line > f.line:
                out.append(diag("W002", path, f.line, detail="%s %s" % (owner, f.name)))

    for st in iface.stages:
        # only the stage page: a job type's Definition cell has no limit
        n = count_sentences(st.definition)
        if n > MAX_DEFINITION_SENTENCES:
            out.append(diag("W001", st.path, st.definition_line, detail="%d câu" % n))
        for cap in st.capabilities:
            examples(cap.id, cap.fields, st.path)
        for section, items in (("Not in this stage", st.not_in_stage), ("Rationale", st.rationale)):
            if len(items) > MAX_BULLETS:
                # reported once, at the first bullet over the limit
                detail = "## %s có %d gạch" % (section, len(items))
                out.append(diag("W003", st.path, items[MAX_BULLETS].line, detail=detail))

    path = iface.invariants.path
    for inv in iface.invariants.invariants:
        examples(inv.id, inv.fields, path)
        for f in inv.fields:
            if f.name != "Why":
                continue
            n = count_sentences(f.value)
            if n > MAX_WHY_SENTENCES:
                out.append(diag("W004", path, f.line, detail="%s: %d câu" % (inv.id, n)))
    return out
