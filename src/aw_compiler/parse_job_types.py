from __future__ import annotations

from typing import List, Optional, Tuple

from .diagnostics import Diagnostic, diag
from .markdown import Block, ListItem, Paragraph, Section, Table, lex, prose_text, split_sections
from .model import AddedArtifact, JobType, JobTypesFile
from .names import split_names
from .parse_common import (
    STRUCTURAL_COMMON,
    bullets,
    check_columns,
    check_sections,
    stray,
    table,
    title,
)

TITLE = "Job types"
SECTIONS = ("Job types", "Added artifacts", "Why")
TYPE_COLUMNS = ("Job type", "Definition", "Optional", "Skipped")
ADDED_COLUMNS = ("Job type", "Artifact", "Produced by", "Consumed by", "Description")

STRUCTURAL = STRUCTURAL_COMMON


def parse_job_types(path: str, text: str) -> Tuple[Optional[JobTypesFile], List[Diagnostic]]:
    blocks, diags = lex(text, path)
    lines = text.split("\n")

    pre, sections = split_sections(blocks, 2)
    # blocks after a later `#` land in `pre` too: only those before the first section
    # are the title and intro
    first_sec = sections[0].heading.line if sections else None
    head_part = [b for b in pre if first_sec is None or b.line < first_sec]
    for b in pre:
        if first_sec is not None and b.line > first_sec:
            stray(path, b, "sau các mục", diags)
    head, intro = title(path, head_part, TITLE, diags)
    if head is not None and not intro:
        diags.append(diag("P013", path, head.line, detail="văn xuôi mở đầu"))

    by_name = check_sections(path, sections, SECTIONS, diags)
    types = [
        JobType(
            id=_name(r[0]),
            definition=r[1],
            optional=tuple(split_names(r[2])),
            skipped=tuple(split_names(r[3])),
            line=ln,
            raw_cells=r,
        )
        for r, ln in table(path, by_name.get("Job types"), TYPE_COLUMNS, diags)
    ]
    added_intro, added_rows = _added(path, by_name.get("Added artifacts"), diags)
    added = [
        AddedArtifact(
            job_type=_name(r[0]),
            artifact=_name(r[1]),
            produced_by=_name(r[2]),
            consumed_by=tuple(split_names(r[3])),
            description=r[4],
            line=ln,
            raw_cells=r,
        )
        for r, ln in added_rows
    ]
    why = bullets(path, by_name.get("Why"), diags)

    if any(d.code in STRUCTURAL for d in diags):
        return None, diags
    return (
        JobTypesFile(
            path=path,
            intro=prose_text(lines, intro),
            types=tuple(types),
            added_intro=prose_text(lines, added_intro),
            added=tuple(added),
            why=tuple(why),
            text=text,
        ),
        diags,
    )


def _name(cell: str) -> str:
    """A single-name cell with backticks dropped; its form is checked later (X002, raw_cells)."""
    return cell.replace("`", "").strip()


def _added(
    path: str, sec: Optional[Section], diags: List[Diagnostic]
) -> Tuple[List[Block], List[Tuple[Tuple[str, ...], int]]]:
    """`## Added artifacts`: prose (paragraphs, list items), then exactly one table, nothing after."""
    if sec is None:
        return [], []
    where = "## " + sec.heading.text
    prose: List[Block] = []
    found: Optional[Table] = None
    for b in sec.blocks:
        if found is None and isinstance(b, (Paragraph, ListItem)):
            prose.append(b)
        elif found is None and isinstance(b, Table):
            found = b
        else:
            stray(path, b, where, diags)
    if not prose:
        diags.append(diag("P013", path, sec.heading.line, detail=where + ", văn xuôi"))
    if found is None:
        diags.append(diag("P013", path, sec.heading.line, detail=where + ", bảng"))
        return prose, []
    return prose, check_columns(path, found, ADDED_COLUMNS, where, diags)
