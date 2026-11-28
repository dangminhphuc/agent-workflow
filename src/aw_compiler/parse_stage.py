from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from .diagnostics import Diagnostic, diag
from .markdown import (
    Block,
    CodeBlock,
    Heading,
    ListItem,
    Paragraph,
    Section,
    Table,
    lex,
    prose_text,
    split_sections,
)
from .model import Capability, Field, InputRow, OutputRow, Stage

SECTIONS = ("Definition", "Input", "Output", "Capabilities", "Not in this stage", "Rationale")
INPUT_COLUMNS = ("Artifact", "Required", "Used for")
OUTPUT_COLUMNS = ("Artifact", "Approval", "Description")
CAP_FIELDS = ("Rule", "Judged by", "Artifact", "Fail example", "Pass example")
CAP_REQUIRED = ("Rule", "Judged by", "Artifact", "Fail example")
RATIONALE_PREFIX = "Đã loại:"

# errors after which no model is built (globals.md, "Lỗi nào làm dừng dựng mô hình")
STRUCTURAL = frozenset(
    ["P001", "P003", "P010", "P011", "P012", "P013", "P014", "P015", "S001", "S010"]
)

_FILENAME = re.compile(r"^(\d{2})-([a-z0-9-]+)\.md$")
_TITLE = re.compile(r"^Stage: (\S+)$")
_CAP = re.compile(r"^CAP-([a-z0-9-]+)-(\d{2}) — (\S.*)$")
_FIELD = re.compile(r"^(Rule|Judged by|Artifact|Fail example|Pass example): ")

_KIND = {
    Heading: "heading",
    Table: "bảng",
    ListItem: "danh sách",
    Paragraph: "đoạn văn",
    CodeBlock: "khối code",
}


def _kind(b: Block) -> str:
    if isinstance(b, ListItem) and b.ordered:
        return "danh sách số"
    return _KIND[type(b)]


def _stray(path: str, b: Block, where: str, diags: List[Diagnostic]) -> None:
    """Report a block the template does not allow at this place."""
    if isinstance(b, Heading):
        if b.level >= 4:
            return  # already P001 from the lexer
        diags.append(diag("P011", path, b.line, detail="heading %r ở %s" % (b.text, where)))
    else:
        diags.append(diag("P015", path, b.line, detail="%s ở %s" % (_kind(b), where)))


def parse_stage(path: str, text: str) -> Tuple[Optional[Stage], List[Diagnostic]]:
    blocks, diags = lex(text, path)
    lines = text.split("\n")

    filename = path.rsplit("/", 1)[-1]
    fm = _FILENAME.match(filename)
    if not fm:
        diags.append(diag("S001", path, 1, detail="tên file %r" % filename))
    file_id = fm.group(2) if fm else ""
    order = int(fm.group(1)) if fm else -1

    pre, sections = split_sections(blocks, 2)
    stage_id = _title(path, pre, file_id, diags)
    by_name = _check_sections(path, sections, diags)

    definition_blocks = _definition(path, by_name.get("Definition"), diags)
    inputs = [
        InputRow(r[0], r[1], r[2], ln)
        for r, ln in _table(path, by_name.get("Input"), INPUT_COLUMNS, diags)
    ]
    outputs = [
        OutputRow(r[0], r[1], r[2], ln)
        for r, ln in _table(path, by_name.get("Output"), OUTPUT_COLUMNS, diags)
    ]
    caps = _capabilities(path, by_name.get("Capabilities"), stage_id, diags)
    not_in = _bullets(path, by_name.get("Not in this stage"), diags)
    rationale = _bullets(path, by_name.get("Rationale"), diags)
    for item in rationale:
        if not item.text.startswith(RATIONALE_PREFIX):
            diags.append(diag("S013", path, item.line, detail=item.text.split("\n")[0]))

    if any(d.code in STRUCTURAL for d in diags):
        return None, diags
    first = definition_blocks[0]
    return (
        Stage(
            id=stage_id,
            order=order,
            path=path,
            definition=prose_text(lines, definition_blocks),
            definition_line=first.line,
            inputs=tuple(inputs),
            outputs=tuple(outputs),
            capabilities=tuple(caps),
            not_in_stage=tuple(not_in),
            rationale=tuple(rationale),
            text=text,
        ),
        diags,
    )


def _title(path: str, pre: List[Block], file_id: str, diags: List[Diagnostic]) -> str:
    """The `# Stage: <id>` heading must be the only block before the first section."""
    title: Optional[Heading] = None
    for b in pre:
        if title is None and isinstance(b, Heading) and b.level == 1:
            title = b
        else:
            _stray(path, b, "ngoài các mục của trang", diags)
    if title is None:
        diags.append(diag("P010", path, 1, detail="tiêu đề '# Stage: <id>'"))
        return file_id
    tm = _TITLE.match(title.text)
    if not tm:
        diags.append(diag("S001", path, title.line, detail="tiêu đề %r" % title.text))
        return file_id
    if file_id and tm.group(1) != file_id:
        diags.append(
            diag("S001", path, title.line, detail="file %r, tiêu đề %r" % (file_id, tm.group(1)))
        )
    return tm.group(1)


def _check_sections(
    path: str, sections: List[Section], diags: List[Diagnostic]
) -> Dict[str, Section]:
    by_name: Dict[str, Section] = {}
    highest = -1
    for sec in sections:
        name = sec.heading.text
        if name not in SECTIONS:
            diags.append(diag("P011", path, sec.heading.line, detail="## %s" % name))
            continue
        if name in by_name:
            diags.append(diag("P011", path, sec.heading.line, detail="## %s lặp" % name))
            continue
        idx = SECTIONS.index(name)
        if idx < highest:
            diags.append(
                diag("P012", path, sec.heading.line, detail="## %s đứng sau ## %s" % (name, SECTIONS[highest]))
            )
        highest = max(highest, idx)
        by_name[name] = sec
    for name in SECTIONS:
        if name not in by_name:
            diags.append(diag("P010", path, 1, detail="## %s" % name))
    return by_name


def _definition(path: str, sec: Optional[Section], diags: List[Diagnostic]) -> List[Block]:
    if sec is None:
        return []
    paras: List[Block] = []
    for b in sec.blocks:
        if isinstance(b, Paragraph):
            paras.append(b)
        else:
            _stray(path, b, "## Definition", diags)
    if not paras:
        diags.append(diag("P013", path, sec.heading.line, detail="## Definition"))
    return paras


def _table(
    path: str,
    sec: Optional[Section],
    columns: Tuple[str, ...],
    diags: List[Diagnostic],
) -> List[Tuple[Tuple[str, ...], int]]:
    """Rows of the single table of an Input/Output section, with their lines."""
    if sec is None:
        return []
    where = "## " + sec.heading.text
    table: Optional[Table] = None
    for b in sec.blocks:
        if isinstance(b, Table) and table is None:
            table = b
        else:
            _stray(path, b, where, diags)
    if table is None:
        diags.append(diag("P013", path, sec.heading.line, detail=where))
        return []
    if table.header != columns:
        diags.append(
            diag("P014", path, table.line, detail="%s cần cột %s" % (where, " | ".join(columns)))
        )
        return []
    return list(zip(table.rows, table.row_lines))


def _bullets(path: str, sec: Optional[Section], diags: List[Diagnostic]) -> List[ListItem]:
    if sec is None:
        return []
    items: List[ListItem] = []
    for b in sec.blocks:
        if isinstance(b, ListItem) and not b.ordered:
            items.append(b)
        else:
            _stray(path, b, "## " + sec.heading.text, diags)
    if not items:
        diags.append(diag("P013", path, sec.heading.line, detail="## " + sec.heading.text))
    return items


def _capabilities(
    path: str, sec: Optional[Section], stage_id: str, diags: List[Diagnostic]
) -> List[Capability]:
    if sec is None:
        return []
    pre, subs = split_sections(sec.blocks, 3)
    for b in pre:
        _stray(path, b, "## Capabilities, ngoài capability", diags)
    if not subs:
        diags.append(diag("P013", path, sec.heading.line, detail="## Capabilities"))
    caps: List[Capability] = []
    last_no = -1
    for sub in subs:
        h = sub.heading
        m = _CAP.match(h.text)
        if not m or m.group(1) != stage_id:
            diags.append(diag("S010", path, h.line, detail=h.text))
            continue
        no = int(m.group(2))
        if no < last_no:
            diags.append(diag("S011", path, h.line, detail="CAP-%s-%s" % (m.group(1), m.group(2))))
        last_no = max(last_no, no)
        cap_id = "CAP-%s-%s" % (m.group(1), m.group(2))
        caps.append(Capability(cap_id, m.group(3), h.line, _fields(path, cap_id, sub, diags)))
    return caps


def _fields(path: str, cap_id: str, sub: Section, diags: List[Diagnostic]) -> Tuple[Field, ...]:
    """Field lines of one capability, in source order; duplicates and misplaced ones dropped."""
    fields: List[Field] = []
    seen: List[str] = []
    highest = -1
    for b in sub.blocks:
        if not isinstance(b, ListItem):
            _stray(path, b, cap_id, diags)
            continue
        fm = _FIELD.match(b.text) if not b.ordered else None
        if fm is None:
            diags.append(
                diag("S012", path, b.line, detail="%s: gạch không phải trường" % cap_id)
            )
            continue
        name = fm.group(1)
        idx = CAP_FIELDS.index(name)
        if name in seen:
            diags.append(diag("S012", path, b.line, detail="%s: %s lặp" % (cap_id, name)))
            continue
        seen.append(name)
        if idx < highest:
            diags.append(
                diag("S012", path, b.line, detail="%s: %s sai thứ tự" % (cap_id, name))
            )
        highest = max(highest, idx)
        fields.append(Field(name, b.text[fm.end() :], b.line, b.end_line))
    missing = [n for n in CAP_REQUIRED if n not in seen]
    if missing:
        diags.append(
            diag("S012", path, sub.heading.line, detail="%s: thiếu %s" % (cap_id, ", ".join(missing)))
        )
    return tuple(fields)
