from __future__ import annotations

from typing import List, Optional, Tuple

from .diagnostics import Diagnostic, diag
from .markdown import CodeBlock, Section, Table, lex, prose_text, split_sections
from .model import Concept, FlowRow, Overview, PermissionRow, ScenarioRow, ValueRow
from .names import split_names
from .parse_common import (
    STRUCTURAL_COMMON,
    bullets,
    check_columns,
    check_sections,
    head_and_intro,
    prose,
    prose_then_table,
    stray,
    table,
)

TITLE = "Interface SDLC — tổng quan"
CONCEPTS = "Khái niệm"
FLOW = "Luồng"
COMPLETION = "Khi nào một stage xong"
UNTRUSTED = "Nội dung không tin cậy"
PERMISSIONS = "Quyền theo stage"
VALUES = "Giá trị"
READING = "Cách đọc một trang stage"
WHY = "Lý do chung"
SCENARIO = "Kịch bản xuyên suốt"
SECTIONS = (CONCEPTS, FLOW, COMPLETION, UNTRUSTED, PERMISSIONS, VALUES, READING, WHY, SCENARIO)

CONCEPT_COLUMNS = ("Khái niệm", "Nghĩa")
FLOW_COLUMNS = ("Stage", "Một câu")
PERMISSION_COLUMNS = ("Stage", "Ghi", "Chạy lệnh", "Mạng", "Production")
VALUE_COLUMNS = ("Giá trị", "Dùng ở", "Nghĩa")
SCENARIO_COLUMNS = ("Stage", "Nhận", "Trả", "Người duyệt làm gì", "Nội dung ví dụ")

STRUCTURAL = STRUCTURAL_COMMON


def parse_overview(path: str, text: str) -> Tuple[Optional[Overview], List[Diagnostic]]:
    """overview.md: the title with prose, then the nine `##` sections of spec §6.1 in order."""
    blocks, diags = lex(text, path)
    lines = text.split("\n")

    pre, sections = split_sections(blocks, 2)
    head_and_intro(path, pre, sections, TITLE, diags)
    by_name = check_sections(path, sections, SECTIONS, diags)

    concepts = [
        Concept(r[0], r[1], ln) for r, ln in table(path, by_name.get(CONCEPTS), CONCEPT_COLUMNS, diags, rows_required=True)
    ]
    diagram, flow_rows = _flow(path, by_name.get(FLOW), diags)
    completion = prose(path, by_name.get(COMPLETION), diags)
    untrusted = prose(path, by_name.get(UNTRUSTED), diags)
    perm_intro, perm_rows = prose_then_table(
        path, by_name.get(PERMISSIONS), PERMISSION_COLUMNS, diags, rows_required=True
    )
    values = [
        ValueRow(
            values=tuple(_name(v) for v in r[0].split(" / ")),
            used_in=r[1],
            meaning=r[2],
            line=ln,
            raw=r[0],
        )
        for r, ln in table(path, by_name.get(VALUES), VALUE_COLUMNS, diags, rows_required=True)
    ]
    prose(path, by_name.get(READING), diags)
    bullets(path, by_name.get(WHY), diags)
    _, scenario = prose_then_table(
        path, by_name.get(SCENARIO), SCENARIO_COLUMNS, diags, rows_required=True
    )

    if any(d.code in STRUCTURAL for d in diags):
        return None, diags
    return (
        Overview(
            path=path,
            concepts=tuple(concepts),
            flow_diagram=diagram.text if diagram is not None else "",
            flow_diagram_line=diagram.line if diagram is not None else 0,
            flow_rows=tuple(FlowRow(_name(r[0]), r[1], ln, r[0]) for r, ln in flow_rows),
            completion=prose_text(lines, completion),
            untrusted_content=prose_text(lines, untrusted),
            permissions_intro=prose_text(lines, perm_intro),
            permission_rows=tuple(
                PermissionRow(tuple(split_names(r[0])), r[1], r[2], r[3], r[4], ln, r[0])
                for r, ln in perm_rows
            ),
            values=tuple(values),
            scenario_rows=tuple(ScenarioRow(_name(r[0]), ln, r[0]) for r, ln in scenario),
            text=text,
        ),
        diags,
    )


def _name(cell: str) -> str:
    """A single-name cell with backticks dropped; its form is checked later (X002)."""
    return cell.replace("`", "").strip()


def _flow(
    path: str, sec: Optional[Section], diags: List[Diagnostic]
) -> Tuple[Optional[CodeBlock], List[Tuple[Tuple[str, ...], int]]]:
    """`## Luồng`: one code block (the diagram), then one `Stage | Một câu` table, nothing else."""
    if sec is None:
        return None, []
    where = "## " + sec.heading.text
    diagram: Optional[CodeBlock] = None
    found: Optional[Table] = None
    for b in sec.blocks:
        if diagram is None and found is None and isinstance(b, CodeBlock):
            diagram = b
        elif found is None and isinstance(b, Table):
            found = b
        else:
            stray(path, b, where, diags)
    if diagram is None:
        diags.append(diag("O004", path, sec.heading.line, detail=where))
    elif not diagram.text.strip():
        diags.append(diag("O004", path, sec.heading.line, detail=where + ", khối code rỗng"))
    if found is None:
        diags.append(diag("P013", path, sec.heading.line, detail=where + ", bảng"))
        return diagram, []
    return diagram, check_columns(path, found, FLOW_COLUMNS, where, diags, rows_required=True)
