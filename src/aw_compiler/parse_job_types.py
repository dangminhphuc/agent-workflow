from __future__ import annotations

from typing import List, Optional, Tuple

from .diagnostics import Diagnostic, diag
from .markdown import lex, prose_text, split_sections
from .model import AddedArtifact, JobType, JobTypesFile
from .names import split_names
from .parse_common import (
    STRUCTURAL_COMMON,
    bullets,
    check_sections,
    head_and_intro,
    prose_then_table,
    table,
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
    _, intro = head_and_intro(path, pre, sections, TITLE, diags)

    by_name = check_sections(path, sections, SECTIONS, diags)
    type_rows = table(path, by_name.get("Job types"), TYPE_COLUMNS, diags, rows_required=True)
    types = [
        JobType(
            id=_name(r[0]),
            definition=r[1],
            optional=tuple(split_names(r[2])),
            skipped=tuple(split_names(r[3])),
            line=ln,
            raw_cells=r,
        )
        for r, ln in type_rows
    ]
    added_intro, added_rows = prose_then_table(path, by_name.get("Added artifacts"), ADDED_COLUMNS, diags)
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

