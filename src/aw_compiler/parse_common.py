from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from .diagnostics import Diagnostic, diag
from .markdown import (
    Block,
    CodeBlock,
    Heading,
    ListItem,
    Paragraph,
    Section,
    Table,
)
from .model import Field

# errors after which no model is built (globals.md, "Lỗi nào làm dừng dựng mô hình");
# each parser adds its own file-specific codes
STRUCTURAL_COMMON = frozenset(["P001", "P003", "P010", "P011", "P012", "P013", "P014", "P015"])

_KIND = {
    Heading: "heading",
    Table: "bảng",
    ListItem: "danh sách",
    Paragraph: "đoạn văn",
    CodeBlock: "khối code",
}


def kind(b: Block) -> str:
    if isinstance(b, ListItem) and b.ordered:
        return "danh sách số"
    return _KIND[type(b)]


def stray(path: str, b: Block, where: str, diags: List[Diagnostic]) -> None:
    """Report a block the template does not allow at this place."""
    if isinstance(b, Heading):
        if b.level >= 4:
            return  # already P001 from the lexer
        diags.append(diag("P011", path, b.line, detail="heading %r ở %s" % (b.text, where)))
    else:
        diags.append(diag("P015", path, b.line, detail="%s ở %s" % (kind(b), where)))


def check_sections(
    path: str, sections: List[Section], names: Sequence[str], diags: List[Diagnostic]
) -> Dict[str, Section]:
    """Known `##` sections by name: unknown/duplicate → P011, out of order → P012, missing → P010."""
    by_name: Dict[str, Section] = {}
    highest = -1
    for sec in sections:
        name = sec.heading.text
        if name not in names:
            diags.append(diag("P011", path, sec.heading.line, detail="## %s" % name))
            continue
        if name in by_name:
            diags.append(diag("P011", path, sec.heading.line, detail="## %s lặp" % name))
            continue
        idx = names.index(name)
        if idx < highest:
            diags.append(
                diag("P012", path, sec.heading.line, detail="## %s đứng sau ## %s" % (name, names[highest]))
            )
        highest = max(highest, idx)
        by_name[name] = sec
    for name in names:
        if name not in by_name:
            diags.append(diag("P010", path, 1, detail="## %s" % name))
    return by_name


def title(
    path: str, pre: List[Block], expected: str, diags: List[Diagnostic]
) -> Tuple[Optional[Heading], List[Block]]:
    """The `# <expected>` title and the prose (paragraphs, list items) after it in `pre`.

    Anything else in `pre` — a block before the title, another heading, a table, a code
    block — is reported. A missing title is P010.
    """
    head: Optional[Heading] = None
    prose: List[Block] = []
    for b in pre:
        if head is None and isinstance(b, Heading) and b.level == 1 and b.text == expected:
            head = b
        elif head is not None and isinstance(b, (Paragraph, ListItem)):
            prose.append(b)
        elif head is None and not isinstance(b, Heading):
            stray(path, b, "trước tiêu đề", diags)
        else:
            stray(path, b, "phần mở đầu", diags)
    if head is None:
        diags.append(diag("P010", path, 1, detail="tiêu đề '# %s'" % expected))
    return head, prose


def check_columns(
    path: str,
    table: Table,
    columns: Tuple[str, ...],
    where: str,
    diags: List[Diagnostic],
    rows_required: bool = False,
) -> List[Tuple[Tuple[str, ...], int]]:
    """Rows of `table` with their lines, or [] and P014 when the header is not `columns`.

    With `rows_required`, a table without rows is an empty required section (P013).
    """
    if table.header != columns:
        diags.append(
            diag("P014", path, table.line, detail="%s cần cột %s" % (where, " | ".join(columns)))
        )
        return []
    if rows_required and not table.rows:
        diags.append(diag("P013", path, table.line, detail=where + ", bảng không có hàng"))
    return list(zip(table.rows, table.row_lines))


def table(
    path: str,
    sec: Optional[Section],
    columns: Tuple[str, ...],
    diags: List[Diagnostic],
    rows_required: bool = False,
) -> List[Tuple[Tuple[str, ...], int]]:
    """Rows of the single table of a table-only section, with their lines."""
    if sec is None:
        return []
    where = "## " + sec.heading.text
    found: Optional[Table] = None
    for b in sec.blocks:
        if isinstance(b, Table) and found is None:
            found = b
        else:
            stray(path, b, where, diags)
    if found is None:
        diags.append(diag("P013", path, sec.heading.line, detail=where))
        return []
    return check_columns(path, found, columns, where, diags, rows_required)


def bullets(path: str, sec: Optional[Section], diags: List[Diagnostic]) -> List[ListItem]:
    """Items of a bullets-only section; `- X: …` here is a plain bullet, never a field."""
    if sec is None:
        return []
    items: List[ListItem] = []
    for b in sec.blocks:
        if isinstance(b, ListItem) and not b.ordered:
            items.append(b)
        else:
            stray(path, b, "## " + sec.heading.text, diags)
    if not items:
        diags.append(diag("P013", path, sec.heading.line, detail="## " + sec.heading.text))
    return items


def fields(
    path: str,
    owner: str,
    sub: Section,
    names: Tuple[str, ...],
    required: Tuple[str, ...],
    code: str,
    diags: List[Diagnostic],
) -> Tuple[Field, ...]:
    """Field lines of one CAP/INV block, in source order; duplicates and unknown bullets dropped.

    Every block must be a known-field bullet: other blocks are stray (P011/P015), other
    bullets, duplicates, out-of-order and missing required fields are `code`.
    """
    pattern = re.compile("^(" + "|".join(re.escape(n) for n in names) + "): ")
    out: List[Field] = []
    seen: List[str] = []
    highest = -1
    for b in sub.blocks:
        if not isinstance(b, ListItem):
            stray(path, b, owner, diags)
            continue
        fm = pattern.match(b.text) if not b.ordered else None
        if fm is None:
            diags.append(diag(code, path, b.line, detail="%s: gạch không phải trường" % owner))
            continue
        name = fm.group(1)
        idx = names.index(name)
        if name in seen:
            diags.append(diag(code, path, b.line, detail="%s: %s lặp" % (owner, name)))
            continue
        seen.append(name)
        if idx < highest:
            diags.append(diag(code, path, b.line, detail="%s: %s sai thứ tự" % (owner, name)))
        highest = max(highest, idx)
        out.append(Field(name, b.text[fm.end() :], b.line, b.end_line))
    missing = [n for n in required if n not in seen]
    if missing:
        diags.append(
            diag(code, path, sub.heading.line, detail="%s: thiếu %s" % (owner, ", ".join(missing)))
        )
    return tuple(out)


def head_and_intro(
    path: str, pre: List[Block], sections: List[Section], expected: str, diags: List[Diagnostic]
) -> Tuple[Optional[Heading], List[Block]]:
    """`# <expected>` and its non-empty prose intro, from the blocks outside every `##` section.

    `split_sections` puts blocks after a later `#` into `pre` too: only those before the
    first section are the title and intro, the rest are stray.
    """
    first_sec = sections[0].heading.line if sections else None
    head_part = [b for b in pre if first_sec is None or b.line < first_sec]
    for b in pre:
        if first_sec is not None and b.line > first_sec:
            stray(path, b, "sau các mục", diags)
    head, intro = title(path, head_part, expected, diags)
    if head is not None and not intro:
        diags.append(diag("P013", path, head.line, detail="văn xuôi mở đầu"))
    return head, intro


def prose(path: str, sec: Optional[Section], diags: List[Diagnostic]) -> List[Block]:
    """Blocks of a prose section (paragraphs, list items of either kind); must not be empty."""
    if sec is None:
        return []
    out: List[Block] = []
    for b in sec.blocks:
        if isinstance(b, (Paragraph, ListItem)):
            out.append(b)
        else:
            stray(path, b, "## " + sec.heading.text, diags)
    if not out:
        diags.append(diag("P013", path, sec.heading.line, detail="## " + sec.heading.text))
    return out


def prose_then_table(
    path: str,
    sec: Optional[Section],
    columns: Tuple[str, ...],
    diags: List[Diagnostic],
    rows_required: bool = False,
) -> Tuple[List[Block], List[Tuple[Tuple[str, ...], int]]]:
    """Prose (paragraphs, list items), then exactly one table, nothing after; both required."""
    if sec is None:
        return [], []
    where = "## " + sec.heading.text
    text: List[Block] = []
    found: Optional[Table] = None
    for b in sec.blocks:
        if found is None and isinstance(b, (Paragraph, ListItem)):
            text.append(b)
        elif found is None and isinstance(b, Table):
            found = b
        else:
            stray(path, b, where, diags)
    if not text:
        diags.append(diag("P013", path, sec.heading.line, detail=where + ", văn xuôi"))
    if found is None:
        diags.append(diag("P013", path, sec.heading.line, detail=where + ", bảng"))
        return text, []
    return text, check_columns(path, found, columns, where, diags, rows_required)
