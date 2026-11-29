from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple, Union


@dataclass(frozen=True)
class Heading:
    level: int
    text: str
    line: int
    end_line: int


@dataclass(frozen=True)
class Table:
    header: Tuple[str, ...]
    rows: Tuple[Tuple[str, ...], ...]
    line: int
    row_lines: Tuple[int, ...]
    end_line: int


@dataclass(frozen=True)
class ListItem:
    ordered: bool
    text: str
    line: int
    end_line: int


@dataclass(frozen=True)
class Paragraph:
    text: str
    line: int
    end_line: int


@dataclass(frozen=True)
class CodeBlock:
    text: str
    line: int
    end_line: int


@dataclass(frozen=True)
class Quote:
    text: str
    line: int
    end_line: int


Block = Union[Heading, Table, ListItem, Paragraph, CodeBlock, Quote]


@dataclass(frozen=True)
class Section:
    heading: Heading
    blocks: List[Block]


@dataclass(frozen=True)
class LexError:
    code: str
    line: int
    detail: str


_HEADING = re.compile(r"^(#+)[ \t]+(.*?)[ \t]*$")
_ITEM = re.compile(r"^(- |\d+\. )")
_HTML = re.compile(r"^<(?:[A-Za-z]|!--)")
# an HTML comment anywhere in prose hides text from the reader but not from the contract
_COMMENT = re.compile(r"^[ \t]*<!--")
_SEP_CELL = re.compile(r"^:?-+:?$")
_QUOTE = re.compile(r"^> ?")


def _split_cells(line: str) -> List[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    cells: List[str] = []
    cur: List[str] = []
    in_tick = False
    for ch in s:
        if ch == "`":
            in_tick = not in_tick
            cur.append(ch)
        elif ch == "|" and not in_tick:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        cells.append(tail)
    return cells


def _is_separator(line: str) -> bool:
    cells = _split_cells(line)
    return bool(cells) and all(_SEP_CELL.match(c) for c in cells)


def _is_fence(line: str) -> bool:
    """An opening code fence: CommonMark refuses a backtick fence whose info string holds a backtick."""
    return line.startswith("```") and "`" not in line.lstrip("`")


def _starts_block(line: str, quotes: bool) -> bool:
    return bool(
        (quotes and line.startswith(">"))
        or _is_fence(line)
        or line.startswith("|")
        or _HEADING.match(line)
        or _ITEM.match(line)
        or _HTML.match(line)
    )


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def lex_blocks(text: str, quotes: bool = False) -> Tuple[List[Block], List[LexError]]:
    """Split text into blocks. With quotes, `>` lines form a Quote whose content is not lexed."""
    lines = text.split("\n")
    blocks: List[Block] = []
    errors: List[LexError] = []
    n = len(lines)
    # text ending in "\n" splits into a phantom empty last line; it is not a real line
    last = n - 1 if text.endswith("\n") else n
    i = 0
    while i < n:
        line = lines[i]
        no = i + 1
        if not line.strip():
            i += 1
            continue
        if _is_fence(line):
            j = i + 1
            while j < n and not lines[j].startswith("```"):
                j += 1
            if j >= n:
                errors.append(LexError("P001", no, "khối code không đóng"))
                blocks.append(CodeBlock("\n".join(lines[i + 1 : last]), no, max(last, no)))
                i = n
            else:
                blocks.append(CodeBlock("\n".join(lines[i + 1 : j]), no, j + 1))
                i = j + 1
            continue
        m = _HEADING.match(line)
        if m:
            level = len(m.group(1))
            if level >= 4:
                errors.append(LexError("P001", no, "heading mức %d" % level))
            blocks.append(Heading(level, m.group(2), no, no))
            i += 1
            continue
        if line.startswith("|"):
            j = i
            while j < n and lines[j].startswith("|"):
                j += 1
            _lex_table(lines, i, j, blocks, errors)
            i = j
            continue
        if _ITEM.match(line):
            ordered = line[0].isdigit()
            first = _ITEM.sub("", line, count=1)
            j = i + 1
            cont: List[str] = []
            while j < n and lines[j].strip() and _indent(lines[j]) >= 2:
                cont.append(lines[j])
                j += 1
            if cont:
                common = min(_indent(c) for c in cont)
                cont = [c[common:].rstrip() for c in cont]
            _comments(lines, i + 1, j, errors)
            blocks.append(ListItem(ordered, "\n".join([first.rstrip()] + cont), no, j))
            i = j
            continue
        if quotes and line.startswith(">"):
            j = i
            while j < n and lines[j].startswith(">"):
                j += 1
            blocks.append(Quote("\n".join(_QUOTE.sub("", s) for s in lines[i:j]), no, j))
            i = j
            continue
        if _HTML.match(line):
            errors.append(LexError("P001", no, "khối HTML"))
        j = i + 1
        while j < n and lines[j].strip() and not _starts_block(lines[j], quotes):
            j += 1
        _comments(lines, i + 1, j, errors)
        blocks.append(Paragraph("\n".join(s.rstrip() for s in lines[i:j]), no, j))
        i = j
    return blocks, errors


def _comments(lines: List[str], start: int, end: int, errors: List[LexError]) -> None:
    """P001 for an (indented) `<!--` continuation line of a list item or paragraph."""
    for k in range(start, end):
        if _COMMENT.match(lines[k]):
            errors.append(LexError("P001", k + 1, "chú thích HTML"))


def _lex_table(
    lines: List[str],
    start: int,
    end: int,
    blocks: List[Block],
    errors: List[LexError],
) -> None:
    no = start + 1
    if end - start < 2 or not _is_separator(lines[start + 1]):
        errors.append(LexError("P003", no, "thiếu dòng phân cách"))
        return
    header = tuple(_split_cells(lines[start]))
    if len(_split_cells(lines[start + 1])) != len(header):
        errors.append(LexError("P003", no + 1, "dòng phân cách sai số cột"))
    rows: List[Tuple[str, ...]] = []
    row_lines: List[int] = []
    for k in range(start + 2, end):
        cells = _split_cells(lines[k])
        if len(cells) != len(header):
            errors.append(LexError("P003", k + 1, "%d ô, cần %d" % (len(cells), len(header))))
            continue
        rows.append(tuple(cells))
        row_lines.append(k + 1)
    blocks.append(Table(header, tuple(rows), no, tuple(row_lines), end))


def split_sections(blocks: List[Block], level: int) -> Tuple[List[Block], List[Section]]:
    pre: List[Block] = []
    sections: List[Section] = []
    cur: Optional[Section] = None
    for b in blocks:
        if isinstance(b, Heading) and b.level <= level:
            if b.level == level:
                cur = Section(b, [])
                sections.append(cur)
                continue
            cur = None
        if cur is not None:
            cur.blocks.append(b)
        else:
            # before the first section, or after a higher-level heading closed one:
            # never dropped, the caller decides whether it is allowed
            pre.append(b)
    return pre, sections


def prose_text(lines: List[str], blocks: List[Block]) -> str:
    if not blocks:
        return ""
    return "\n".join(lines[blocks[0].line - 1 : blocks[-1].end_line]).strip()
