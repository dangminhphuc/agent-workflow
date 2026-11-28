from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .diagnostics import Diagnostic, diag
from .markdown import Block, Heading, Section, lex, prose_text, split_sections
from .model import Invariant, InvariantsFile
from .parse_common import STRUCTURAL_COMMON, fields, stray, title

TITLE = "Invariants"
INV_FIELDS = ("Rule", "Checked at", "Warned from", "Only for", "Fail example", "Why")
INV_REQUIRED = ("Rule", "Checked at", "Fail example", "Why")

STRUCTURAL = STRUCTURAL_COMMON | {"I001"}

_INV = re.compile(r"^INV-(\d{3}) — (\S.*)$")


def parse_invariants(path: str, text: str) -> Tuple[Optional[InvariantsFile], List[Diagnostic]]:
    """`# Invariants`, prose intro, then `### INV-NNN — <tên>` blocks of fields; no `##`."""
    blocks, diags = lex(text, path)
    lines = text.split("\n")

    # invariants.md has no `##` sections: report each such heading, then read the rest
    # as if it were absent so the INV blocks under it are still checked
    kept: List[Block] = []
    for b in blocks:
        if isinstance(b, Heading) and b.level == 2:
            stray(path, b, "invariants.md", diags)
        else:
            kept.append(b)

    pre, subs = split_sections(kept, 3)
    # split_sections puts blocks after a later `#` back into `pre`: only those before
    # the first INV block are the title and intro
    first_inv = subs[0].heading.line if subs else None
    head_part = [b for b in pre if first_inv is None or b.line < first_inv]
    for b in pre:
        if first_inv is not None and b.line > first_inv:
            stray(path, b, "sau các invariant", diags)
    head, intro = title(path, head_part, TITLE, diags)
    if head is not None and not intro:
        diags.append(diag("P013", path, head.line, detail="văn xuôi mở đầu"))
    if not subs:
        diags.append(diag("P010", path, 1, detail="### INV-NNN — <tên>"))
    invariants = _parse_subs(path, subs, diags)

    if any(d.code in STRUCTURAL for d in diags):
        return None, diags
    return (
        InvariantsFile(
            path=path,
            intro=prose_text(lines, intro),
            invariants=tuple(invariants),
            text=text,
        ),
        diags,
    )


def _parse_subs(path: str, subs: List[Section], diags: List[Diagnostic]) -> List[Invariant]:
    out: List[Invariant] = []
    last_no = -1
    for sub in subs:
        h = sub.heading
        m = _INV.match(h.text)
        if not m:
            diags.append(diag("I001", path, h.line, detail=h.text))
            # body still checked so all errors of the block come out together
            fields(path, h.text, sub, INV_FIELDS, INV_REQUIRED, "I003", diags)
            continue
        inv_id = "INV-" + m.group(1)
        no = int(m.group(1))
        if no < last_no:
            diags.append(diag("I002", path, h.line, detail=inv_id))
        last_no = max(last_no, no)
        inv_fields = fields(path, inv_id, sub, INV_FIELDS, INV_REQUIRED, "I003", diags)
        out.append(Invariant(inv_id, m.group(2), h.line, inv_fields))
    return out
