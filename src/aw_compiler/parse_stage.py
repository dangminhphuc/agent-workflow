from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .diagnostics import Diagnostic, diag
from .markdown import (
    Block,
    Heading,
    Paragraph,
    Section,
    lex,
    prose_text,
    split_sections,
)
from .model import Capability, InputRow, OutputRow, Stage
from .parse_common import (
    STRUCTURAL_COMMON,
    bullets,
    check_sections,
    fields,
    stray,
    table,
)

SECTIONS = ("Definition", "Input", "Output", "Capabilities", "Not in this stage", "Rationale")
INPUT_COLUMNS = ("Artifact", "Required", "Used for")
OUTPUT_COLUMNS = ("Artifact", "Approval", "Description")
CAP_FIELDS = ("Rule", "Judged by", "Artifact", "Fail example", "Pass example")
CAP_REQUIRED = ("Rule", "Judged by", "Artifact", "Fail example")
RATIONALE_PREFIX = "Đã loại:"

# errors after which no model is built (globals.md, "Lỗi nào làm dừng dựng mô hình")
STRUCTURAL = STRUCTURAL_COMMON | {"S001", "S010"}

_FILENAME = re.compile(r"^(\d{2})-([a-z0-9-]+)\.md$")
_TITLE = re.compile(r"^Stage: (\S+)$")
_CAP = re.compile(r"^CAP-([a-z0-9-]+)-(\d{2}) — (\S.*)$")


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
    by_name = check_sections(path, sections, SECTIONS, diags)

    definition_blocks = _definition(path, by_name.get("Definition"), diags)
    inputs = [
        InputRow(r[0], r[1], r[2], ln)
        for r, ln in table(path, by_name.get("Input"), INPUT_COLUMNS, diags)
    ]
    outputs = [
        OutputRow(r[0], r[1], r[2], ln)
        for r, ln in table(path, by_name.get("Output"), OUTPUT_COLUMNS, diags)
    ]
    caps = _capabilities(path, by_name.get("Capabilities"), stage_id, diags)
    not_in = bullets(path, by_name.get("Not in this stage"), diags)
    rationale = bullets(path, by_name.get("Rationale"), diags)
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
            stray(path, b, "ngoài các mục của trang", diags)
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


def _definition(path: str, sec: Optional[Section], diags: List[Diagnostic]) -> List[Block]:
    if sec is None:
        return []
    paras: List[Block] = []
    for b in sec.blocks:
        if isinstance(b, Paragraph):
            paras.append(b)
        else:
            stray(path, b, "## Definition", diags)
    if not paras:
        diags.append(diag("P013", path, sec.heading.line, detail="## Definition"))
    return paras


def _capabilities(
    path: str, sec: Optional[Section], stage_id: str, diags: List[Diagnostic]
) -> List[Capability]:
    if sec is None:
        return []
    pre, subs = split_sections(sec.blocks, 3)
    for b in pre:
        stray(path, b, "## Capabilities, ngoài capability", diags)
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
        cap_fields = fields(path, cap_id, sub, CAP_FIELDS, CAP_REQUIRED, "S012", diags)
        caps.append(Capability(cap_id, m.group(3), h.line, cap_fields))
    return caps
