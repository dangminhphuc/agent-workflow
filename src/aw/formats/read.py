"""Read and check a Markdown artifact against its `FileSpec`; write one back (spec SP3a §5.3).

Every deviation is a `Problem` with its line; nothing is guessed or skipped. The file is cut into
parts (the head, each item, each fixed section) that cover all of it, each with a digest.
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from aw.formats.schema import TITLE_NONE, TITLE_REQUIRED, FieldSpec, FileSpec, ItemSpec, SectionSpec
from aw.markdown import Block, CodeBlock, Heading, ListItem, Quote, Table, lex_blocks
from aw.text import digest, normalise_str

HEAD = "head"
TODO = "TODO"
_ITEM_DIGITS = 9  # an item number longer than this is nobody's

_FIELD = re.compile(r"([A-Z][A-Za-z -]*?):(?:[ \t]+(.*))?")
_TODO = re.compile(r"\bTODO\b")
# What may open a line before a link reference definition: indentation of any depth (list continuation),
# `>` markers with or without a space, list markers
_LINK_PREFIX = re.compile(r"(?:[ \t]|>|[-*+](?=[ \t]|$)|[0-9]{1,9}[.)](?=[ \t]|$))*")
_ESCAPED = re.compile(r"\\.")
# CommonMark: blank means spaces and tabs only; a fence is indented at most 3 spaces
_BLANK = re.compile(r"[ \t]*")
_FENCE = re.compile(r"( {0,3})(`{3,}|~{3,})(.*)")
# every `<` that may open raw HTML (a tag, `</`, `<!--`, `<!X`, `<![CDATA[`, `<?`)
_RAW_HTML = re.compile(r"<[A-Za-z!?/]")
# CommonMark autolinks that open with a letter, which cannot be HTML (`<?a@b.c>`, `<!x@y.z>` open
# an HTML block); one holding a backtick is refused (it would hide that backtick from the code span
# reading below)
_AUTOLINK = re.compile(
    r"<(?:[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\x00-\x20<>`\x7f]*"
    r"|[A-Za-z][A-Za-z0-9.!#$%&'*+/=?^_{|}~-]*@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*)>"
)
_RUN = re.compile(r"`+")
_WORD_BREAK = re.compile(r"[ \t]")
_URL_MARK = re.compile(r":|(?=[Ww][Ww][Ww]\.)")
# a link destination that surely ends at its `)`: no space, parenthesis, quote, `<`, backslash, backtick
_PLAIN_DESTINATION = re.compile(r"[^\s()<>`\"'\\]*\)")
_HTML_MESSAGE = (
    "HTML (thẻ, `<!--`, `<!`, `<?`) bị trình hiển thị Markdown ẩn đi, không được dùng trong artifact; "
    "nếu chỉ là chữ (như `List<String>`) thì đặt trong backtick trên cùng một dòng, hoặc viết `\\<`"
)
_DASH = " — "


@dataclass(frozen=True)
class Problem:
    path: str
    line: int
    message: str

    def __str__(self) -> str:
        """`path:line: message`; line 0 means the whole file."""
        if self.line:
            return "%s:%d: %s" % (self.path, self.line, self.message)
        return "%s: %s" % (self.path, self.message)


@dataclass
class Item:
    """An item (`## REQ-1 — …`) or a fixed section (`id` is then its name, `title` empty).

    `body` and `subsections` hold the Markdown as written; for a source paragraph `body` is the `>` block.
    """

    id: str
    title: str
    fields: Dict[str, str]
    subsections: Dict[str, str]
    body: str
    line: int
    field_lines: Dict[str, int] = field(default_factory=dict)


@dataclass
class Doc:
    spec: FileSpec
    title: str
    head: Dict[str, str]
    items: List[Item]
    sections: Dict[str, Item]
    tables: Dict[str, List[Dict[str, str]]]
    parts: Dict[str, str]
    head_lines: Dict[str, int] = field(default_factory=dict)
    order: List[str] = field(default_factory=list)  # the `##` parts, in file order
    # part -> (what it held when read, its text as read): `render` keeps a part that did not change
    _read: Dict[str, Tuple[Any, str]] = field(default_factory=dict, repr=False)

    def text(self, key: str) -> str:
        """The part `key` as read, whose normalised form `parts[key]` is the digest of."""
        return self._read[key][1]

    def item(self, id: str) -> Optional[Item]:
        for item in self.items:
            if item.id == id:
                return item
        return None

    def add_item(
        self,
        id: str,
        fields: Optional[Dict[str, str]] = None,
        body: str = "",
        title: str = "",
        subsections: Optional[Dict[str, str]] = None,
    ) -> Item:
        """Append an item at the end of the file (the engine's own items, such as `NOTICE-n`)."""
        item = Item(id, title, dict(fields or {}), dict(subsections or {}), body, 0)
        self.items.append(item)
        self.order.append(id)
        return item


# --- reading ---------------------------------------------------------------------------------------


class _Reader:
    def __init__(self, spec: FileSpec, path: str) -> None:
        self.spec = spec
        self.path = path
        self.problems: List[Problem] = []

    def problem(self, line: int, message: str) -> None:
        self.problems.append(Problem(self.path, line, message))

    def fields(
        self, blocks: Sequence[Block], specs: Sequence[FieldSpec], owner: str, line: int
    ) -> Tuple[Dict[str, str], Dict[str, int], List[Block]]:
        """The `- Field: value` list items that open `blocks`, checked; and the blocks after them."""
        by_name = {s.name: s for s in specs}
        found: Dict[str, str] = {}
        lines: Dict[str, int] = {}
        i = 0
        while i < len(blocks):
            block = blocks[i]
            if not isinstance(block, ListItem) or block.ordered:
                break
            first, _, more = block.text.partition("\n")
            m = _FIELD.fullmatch(first)
            if m is None:
                break
            i += 1
            name, value = m.group(1), (m.group(2) or "").strip()
            spec = by_name.get(name)
            if spec is None:
                self.problem(block.line, "trường lạ `%s` ở %s" % (name, owner))
                continue
            if name in found:
                self.problem(block.line, "trường `%s` lặp lại ở %s" % (name, owner))
                continue
            if more:
                self.problem(block.line, "giá trị trường `%s` phải nằm trên một dòng" % name)
            if not value:
                self.problem(block.line, "trường `%s` để trống" % name)
            elif spec.values is not None and not re.match(r"TODO\b", value) and not _allowed(spec, value):
                self.problem(
                    block.line,
                    "giá trị trường `%s` ngoài tập: phải là một trong %s"
                    % (name, ", ".join("`%s`" % v for v in spec.values)),
                )
            found[name] = value
            lines[name] = block.line
        for spec in specs:
            if spec.required and spec.name not in found:
                self.problem(line, "thiếu trường `%s` ở %s" % (spec.name, owner))
        return found, lines, list(blocks[i:])


def _allowed(spec: FieldSpec, value: str) -> bool:
    if value == spec.default:
        return True
    first = re.split(r"[\s,;:]", value, maxsplit=1)[0]
    return spec.values is not None and first in spec.values


def _text(lines: List[str], start: int, end: int) -> str:
    """Lines `start`..`end` (1-based, inclusive) without blank lines at either edge."""
    return "\n".join(lines[start - 1 : end]).strip("\n")


def _span(lines: List[str], blocks: Sequence[Block]) -> str:
    if not blocks:
        return ""
    return _text(lines, blocks[0].line, blocks[-1].end_line)


def _title_pattern(title: str) -> "re.Pattern[str]":
    # `TODO` in place of the number is reported as a blank, not as a wrong title
    return re.compile(re.escape(title).replace(re.escape("<n>"), "(?:[1-9][0-9]*|TODO)"))


def _item_pattern(spec: ItemSpec) -> "re.Pattern[str]":
    return re.compile(re.escape(spec.prefix + spec.joiner) + r"([1-9][0-9]*)(?:[ \t]+—(?:[ \t]+(.*))?)?")


def link_definition_at(line: str) -> int:
    """Where the `[` of what may be a link reference definition opening `line` stands, or -1.

    Fail-closed (a definition is shown to nobody): after any indentation, `>` and list markers, a line
    that starts with `[` and holds `]:`, or leaves that `[` unclosed (the label may go on), counts.
    """
    prefix = _LINK_PREFIX.match(line)
    start = prefix.end() if prefix else 0
    if not line.startswith("[", start):
        return -1
    rest = _ESCAPED.sub("", line[start + 1 :])
    return start if "]:" in rest or "]" not in rest else -1


def _fences(lines: List[str]) -> Set[Tuple[int, int]]:
    """The top-level fenced code blocks CommonMark reads, as (opening line, closing line); an unclosed
    one closes at the last line.

    A fence indented 1–3 spaces outside a fence may belong to a list item, and then which fences are
    open after it is unknown: no block from there on is returned (fail closed). A fence at column 0 is
    never inside a list item, a quote or a paragraph, so up to there the reading is exact.
    """
    found: Set[Tuple[int, int]] = set()
    opened: Optional[Tuple[int, str]] = None
    for number, line in enumerate(lines, start=1):
        m = _FENCE.fullmatch(line)
        if opened is None:
            if m is None:
                continue
            indent, run, info = m.groups()
            if run[0] == "`" and "`" in info:
                continue  # no fence: paragraph text
            if indent:
                return found
            opened = (number, run)
        elif m and m.group(2)[0] == opened[1][0] and len(m.group(2)) >= len(opened[1]) and _BLANK.fullmatch(m.group(3)):
            found.add((opened[0], number))
            opened = None
    if opened is not None:
        found.add((opened[0], len(lines)))
    return found


def _agreed_code(lines: List[str], blocks: Sequence[Block]) -> Set[int]:
    """The lines of fenced code blocks that this reader and CommonMark see with the same two fences."""
    fences = _fences(lines)
    code: Set[int] = set()
    for block in blocks:
        if isinstance(block, CodeBlock) and (block.line, block.end_line) in fences:
            code.update(range(block.line, block.end_line + 1))
    return code


def _code_spans(line: str) -> Optional[List[Tuple[int, int]]]:
    """The code spans of `line` read as CommonMark pairs backtick runs, or None if a run stays unpaired."""
    runs = [(m.start(), m.end()) for m in _RUN.finditer(line)]
    spans: List[Tuple[int, int]] = []
    i = 0
    while i < len(runs):
        start, end = runs[i]
        closer = next((k for k in range(i + 1, len(runs)) if runs[k][1] - runs[k][0] == end - start), None)
        if closer is None:
            return None
        spans.append((start, runs[closer][1]))
        i = closer + 1
    return spans


def _trusted_spans(chunk: List[str]) -> Optional[List[List[Tuple[int, int]]]]:
    """The code spans of each line of `chunk` (lines with no blank line between them), or None
    whenever a renderer might pair the backticks otherwise.

    Each line pairing all its own runs makes the pairing the same however the lines group into
    paragraphs. It may still differ where something before a backtick takes it as plain text: a
    backslash, a cell border `|`, a link destination or title, an extended autolink (`www.`, `x:`);
    raw HTML and autolinks holding a backtick are refused anyway. Linear in the length of the chunk.
    """
    out: List[List[Tuple[int, int]]] = []
    for line in chunk:
        spans = _code_spans(line)
        if spans is None or "\\`" in line:
            return None
        breaks = [m.start() for m in _WORD_BREAK.finditer(line)]
        marks = [m.start() for m in _URL_MARK.finditer(line)]
        for start, end in spans:
            if "|" in line[start:end]:
                return None
            # the word before the opening run holds `:` or `www.`: an extended autolink may take the run
            word = breaks[bisect.bisect_left(breaks, start) - 1] + 1 if bisect.bisect_left(breaks, start) else 0
            k = bisect.bisect_left(marks, word)
            if k < len(marks) and marks[k] < start:
                return None
        out.append(spans)
    joined = "\n".join(chunk)
    last_tick = joined.rfind("`")
    for m in re.finditer(r"\]\(", joined):
        if last_tick >= m.end() and not _PLAIN_DESTINATION.match(joined, m.end()):
            return None
    return out


def _escaped(line: str, at: int) -> bool:
    """`line[at]` is escaped by a backslash that nothing can take as its own: an odd run of them that
    opens the line or follows a space or tab (a GFM extended autolink before it would swallow it)."""
    k = at
    while k > 0 and line[k - 1] == "\\":
        k -= 1
    return (at - k) % 2 == 1 and (k == 0 or line[k - 1] in " \t")


def _raw_html(line: str, spans: Sequence[Tuple[int, int]]) -> List[int]:
    """Where in `line` a `<` may open raw HTML: outside code spans, not escaped, not an autolink."""
    found = []
    starts = [start for start, _ in spans]
    for m in _RAW_HTML.finditer(line):
        at = m.start()
        k = bisect.bisect_right(starts, at) - 1
        if k >= 0 and at < spans[k][1]:
            continue
        if _escaped(line, at) or (line[at + 1].isalpha() and line[at + 1].isascii() and _AUTOLINK.match(line, at)):
            continue
        found.append(at)
    return found


def hidden_text(lines: List[str], code: Set[int]) -> Dict[int, List[Tuple[int, str]]]:
    """Line -> (column, `html` | `link`) for each place outside `code` where a renderer may hide text.

    Fail-closed: any `<` that may open raw HTML outside a code span this reader is sure of; any line
    that may be a link reference definition.
    """
    found: Dict[int, List[Tuple[int, str]]] = {}
    chunk: List[int] = []
    for number in range(1, len(lines) + 2):
        line = lines[number - 1] if number <= len(lines) else ""
        if number not in code and not _BLANK.fullmatch(line):
            chunk.append(number)
            continue
        if chunk:
            texts = [lines[n - 1] for n in chunk]
            spans = _trusted_spans(texts) or [[] for _ in texts]
            for n, text, line_spans in zip(chunk, texts, spans):
                marks = [(at, "html") for at in _raw_html(text, line_spans)]
                at = link_definition_at(text)
                if at >= 0:
                    marks.append((at, "link"))
                if marks:
                    found[n] = sorted(marks)
            chunk = []
    return found


def visible(text: str) -> str:
    """`text` as shown, but unable to hide anything: each place where a renderer may hide text gets a
    backslash where one escapes it for sure (after a space or tab, or opening the line); elsewhere a
    `<` becomes `&lt;` (an extended autolink could take the backslash)."""
    for _ in range(3):
        lines = text.split("\n")
        blocks, _ = lex_blocks(text)
        marks = hidden_text(lines, _agreed_code(lines, blocks))
        if not marks:
            break
        for number, places in marks.items():
            line = lines[number - 1]
            for at, kind in sorted(places, reverse=True):
                k = at
                while k > 0 and line[k - 1] == "\\":
                    k -= 1
                if kind == "html" and k > 0 and line[k - 1] not in " \t":
                    line = line[:at] + "&lt;" + line[at + 1 :]
                else:
                    line = line[:at] + "\\" + line[at:]
            lines[number - 1] = line
        text = "\n".join(lines)
    return text


def _scan_lines(reader: _Reader, lines: List[str], blocks: Sequence[Block], lexed: Set[int]) -> None:
    """Text a renderer hides (HTML, link definitions), even inside a quote; `TODO` marks a blank left unfilled."""
    # code only where this reader and CommonMark agree: nothing a renderer hides goes unchecked
    code = _agreed_code(lines, blocks)
    quoted: Set[int] = set()
    for block in blocks:
        if isinstance(block, Quote):
            quoted.update(range(block.line, block.end_line + 1))
    hidden = hidden_text(lines, code)
    for number, line in enumerate(lines, start=1):
        if number in code:
            continue
        kinds = {kind for _, kind in hidden.get(number, [])}
        # one problem a line: a definition's `<destination>` is not reported again as HTML
        if "html" in kinds and "link" not in kinds and number not in lexed:
            reader.problem(number, _HTML_MESSAGE)
        if "link" in kinds:
            reader.problem(number, "định nghĩa liên kết tham chiếu (`[nhãn]: …`) ẩn chữ khỏi người đọc, không được dùng")
        if number not in quoted and _TODO.search(line):
            reader.problem(number, "còn chỗ `TODO` chưa điền")


def _snapshot(doc: Doc, key: str) -> Any:
    if key == HEAD:
        return (doc.title, tuple(doc.head.items()))
    item = doc.sections.get(key) or doc.item(key)
    if item is None:
        return None
    rows = tuple(tuple(r.items()) for r in doc.tables.get(key, ())) if key in doc.sections else ()
    return (item.title, tuple(item.fields.items()), tuple(item.subsections.items()), item.body, rows)


def parse(spec: FileSpec, text: str, path: str) -> Tuple[Doc, List[Problem]]:
    text = normalise_str(text)
    lines = text.split("\n")
    reader = _Reader(spec, path)
    blocks, errors = lex_blocks(text, quotes=spec.quotes)
    for error in errors:
        reader.problem(error.line, error.detail)
    _scan_lines(reader, lines, blocks, {e.line for e in errors})

    doc = Doc(spec, "", {}, [], {}, {}, {})
    # cut at every heading of level 1 or 2
    cuts = [i for i, b in enumerate(blocks) if isinstance(b, Heading) and b.level <= 2]
    first = blocks[0] if blocks else None
    if not isinstance(first, Heading) or first.level != 1:
        reader.problem(first.line if first else 1, "file phải mở bằng `# %s`" % spec.title)
        head_blocks = list(blocks[: cuts[0]] if cuts else blocks)
    else:
        doc.title = first.text
        if not _title_pattern(spec.title).fullmatch(first.text):
            reader.problem(first.line, "tiêu đề phải là `# %s`" % spec.title)
        cuts = cuts[1:]
        head_blocks = list(blocks[1 : cuts[0]] if cuts else blocks[1:])
    head_end = blocks[cuts[0]].line - 1 if cuts else len(lines)
    doc.head, doc.head_lines, rest = reader.fields(head_blocks, spec.head, "đầu file", 1)
    if rest:
        reader.problem(rest[0].line, "nội dung lạ ở đầu file: chỉ được có các trường `- Tên: giá trị`")
    doc.parts[HEAD] = digest(normalise_str(_text(lines, 1, head_end)))
    doc._read[HEAD] = (_snapshot(doc, HEAD), _text(lines, 1, head_end))

    seen: Dict[str, int] = {}
    numbers: Dict[str, List[Tuple[int, int]]] = {}  # prefix -> (number, line)
    for k, cut in enumerate(cuts):
        heading = blocks[cut]
        assert isinstance(heading, Heading)
        inner = list(blocks[cut + 1 : cuts[k + 1]] if k + 1 < len(cuts) else blocks[cut + 1 :])
        end = blocks[cuts[k + 1]].line - 1 if k + 1 < len(cuts) else len(lines)
        if heading.level == 1:
            reader.problem(heading.line, "chỉ được một heading cấp 1")
            continue
        key = _read_part(reader, doc, heading, inner, lines, numbers)
        if key is None:
            continue
        if key in seen:
            kind = "phần" if key in doc.sections else "mã"
            reader.problem(heading.line, "%s `%s` trùng (đã có ở dòng %d)" % (kind, key, seen[key]))
            continue
        seen[key] = heading.line
        raw = _text(lines, heading.line, end)
        doc.order.append(key)
        doc.parts[key] = digest(normalise_str(raw))
        doc._read[key] = (_snapshot(doc, key), raw)

    for section in spec.sections:
        if section.required and section.name not in doc.sections:
            reader.problem(1, "thiếu phần `## %s`" % section.name)
    if spec.ordered:
        names = [s.name for s in spec.sections]
        present = [k for k in doc.order if k in names]
        if present != sorted(present, key=names.index):
            reader.problem(1, "các phần phải theo thứ tự: %s" % ", ".join(names))
    for item_spec in spec.items:
        if not item_spec.counted:
            for expected, (number, line) in enumerate(numbers.get(item_spec.prefix, []), start=1):
                if number != expected:
                    wanted = item_spec.prefix + item_spec.joiner + str(expected)
                    reader.problem(line, "mã phải liên tục: cần `%s` ở đây" % wanted)
                    break
    reader.problems.sort(key=lambda p: p.line)
    return doc, reader.problems


def _read_part(
    reader: _Reader,
    doc: Doc,
    heading: Heading,
    inner: List[Block],
    lines: List[str],
    numbers: Dict[str, List[Tuple[int, int]]],
) -> Optional[str]:
    """Read one `##` part into `doc`; its key, or None when it is not a part of this kind of file."""
    for item_spec in doc.spec.items:
        m = _item_pattern(item_spec).fullmatch(heading.text)
        if m is None:
            continue
        if len(m.group(1)) > _ITEM_DIGITS:
            wanted = item_spec.prefix + item_spec.joiner
            reader.problem(heading.line, "số của mã `%s…` quá dài (tối đa %d chữ số)" % (wanted, _ITEM_DIGITS))
            return None
        id = item_spec.prefix + item_spec.joiner + m.group(1)
        if doc.item(id) is not None:
            return id  # the caller reports the duplicate
        numbers.setdefault(item_spec.prefix, []).append((int(m.group(1)), heading.line))
        title = (m.group(2) or "").strip()
        if item_spec.title == TITLE_NONE and title:
            reader.problem(heading.line, "`%s` không có tiêu đề" % id)
        if item_spec.title == TITLE_REQUIRED and not title:
            reader.problem(heading.line, "`%s` thiếu tiêu đề: `## %s — <tiêu đề>`" % (id, id))
        item = _read_item(reader, item_spec, id, title, heading, inner, lines)
        doc.items.append(item)
        return id
    for section_spec in doc.spec.sections:
        if heading.text == section_spec.name:
            if section_spec.name in doc.sections:
                return section_spec.name
            doc.sections[section_spec.name] = _read_section(reader, doc, section_spec, heading, inner, lines)
            return section_spec.name
    reader.problem(heading.line, "phần lạ `## %s`" % heading.text)
    return None


def _known_subsection(spec: ItemSpec, name: str) -> bool:
    if name in spec.subsections or name in spec.optional:
        return True
    return spec.lettered is not None and re.fullmatch(re.escape(spec.lettered) + " [A-Z]", name) is not None


def _read_item(
    reader: _Reader, spec: ItemSpec, id: str, title: str, heading: Heading, inner: List[Block], lines: List[str]
) -> Item:
    found, field_lines, rest = reader.fields(inner, spec.fields, "`%s`" % id, heading.line)
    subs = [i for i, b in enumerate(rest) if isinstance(b, Heading) and b.level == 3]
    body_blocks = rest[: subs[0]] if subs else rest
    subsections: Dict[str, str] = {}
    present: Set[str] = set()
    for k, at in enumerate(subs):
        sub = rest[at]
        assert isinstance(sub, Heading)
        content = rest[at + 1 : subs[k + 1]] if k + 1 < len(subs) else rest[at + 1 :]
        present.add(sub.text)
        if not _known_subsection(spec, sub.text):
            reader.problem(sub.line, "mục con lạ `### %s` ở `%s`" % (sub.text, id))
        elif sub.text in subsections:
            reader.problem(sub.line, "mục con `### %s` lặp lại ở `%s`" % (sub.text, id))
        elif not content:
            reader.problem(sub.line, "mục con `### %s` ở `%s` trống" % (sub.text, id))
        else:
            subsections[sub.text] = _span(lines, content)
    for name in spec.subsections:
        if name not in present:
            reader.problem(heading.line, "`%s` thiếu mục con `### %s`" % (id, name))
    if spec.quote:
        if len(body_blocks) != 1 or not isinstance(body_blocks[0], Quote) or subs:
            reader.problem(heading.line, "đoạn `%s` phải là đúng một khối trích `>`" % id)
    elif spec.body_required and not body_blocks:
        reader.problem(heading.line, "`%s` thiếu nội dung" % id)
    return Item(id, title, found, subsections, _span(lines, body_blocks), heading.line, field_lines)


def _ambiguous_cells(line: str) -> bool:
    """A table line whose cells GFM splits otherwise than `aw.markdown`: the engine keeps a `|` inside
    backticks in its cell, GFM splits there (it only keeps an escaped `\\|`, which the engine splits)."""
    in_tick = False
    for k, ch in enumerate(line):
        if ch == "`":
            in_tick = not in_tick
        elif ch == "|" and (in_tick or (k > 0 and line[k - 1] == "\\")):
            return True
    return False


def _read_section(
    reader: _Reader, doc: Doc, spec: SectionSpec, heading: Heading, inner: List[Block], lines: List[str]
) -> Item:
    owner = "`## %s`" % spec.name
    if spec.fields:
        found, field_lines, rest = reader.fields(inner, spec.fields, owner, heading.line)
    else:
        found, field_lines, rest = {}, {}, list(inner)
    body = ""
    if spec.columns is not None:
        tables = [b for b in rest if isinstance(b, Table)]
        others = [b for b in rest if not isinstance(b, Table)]
        if others:
            reader.problem(others[0].line, "nội dung lạ ở %s: chỉ được có bảng" % owner)
        if not tables:
            reader.problem(heading.line, "%s thiếu bảng `| %s |`" % (owner, " | ".join(spec.columns)))
        for table in tables[1:]:
            reader.problem(table.line, "%s chỉ được có một bảng" % owner)
        if tables:
            table = tables[0]
            for number in range(table.line, table.end_line + 1):
                if _ambiguous_cells(lines[number - 1]):
                    reader.problem(
                        number,
                        "dòng bảng có `|` trong backtick hay viết `\\|`: trình hiển thị chia ô khác máy đọc; "
                        "bỏ ký tự `|` đó khỏi ô",
                    )
            if table.header != spec.columns:
                reader.problem(table.line, "cột của %s phải là `| %s |`" % (owner, " | ".join(spec.columns)))
            else:
                doc.tables[spec.name] = [dict(zip(spec.columns, row)) for row in table.rows]
    elif spec.prose:
        headings = [b for b in rest if isinstance(b, Heading) and not (spec.subheadings and b.level == 3)]
        for h in headings:
            reader.problem(h.line, "mục con lạ `%s` ở %s" % ("#" * h.level + " " + h.text, owner))
        if not rest:
            reader.problem(heading.line, "%s trống: ghi `none` nếu không có gì" % owner)
        body = _span(lines, rest)
    elif rest:
        reader.problem(rest[0].line, "nội dung lạ ở %s: chỉ được có các trường" % owner)
    return Item(spec.name, "", found, {}, body, heading.line, field_lines)


# --- writing ---------------------------------------------------------------------------------------


def _field_lines(specs: Sequence[FieldSpec], values: Dict[str, str]) -> List[str]:
    names = [s.name for s in specs if s.name in values] + [n for n in values if n not in {s.name for s in specs}]
    return ["- %s: %s" % (name, values[name]) for name in names]


def _table(columns: Sequence[str], rows: Sequence[Dict[str, str]]) -> List[str]:
    out = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    out += ["| " + " | ".join(row.get(c, "") for c in columns) + " |" for row in rows]
    return out


def _render_part(doc: Doc, key: str) -> str:
    spec = doc.spec
    if key == HEAD:
        return "\n".join(["# " + doc.title] + _field_lines(spec.head, doc.head))
    section = doc.sections.get(key)
    if section is not None:
        section_spec = next(s for s in spec.sections if s.name == key)
        out = ["## " + key] + _field_lines(section_spec.fields, section.fields)
        if section_spec.columns is not None:
            out += [""] + _table(section_spec.columns, doc.tables.get(key, []))
        elif section.body:
            out += ["", section.body]
        return "\n".join(out)
    item = doc.item(key)
    assert item is not None, key
    item_spec = next(
        (s for s in spec.items if key.startswith(s.prefix + s.joiner) and key[len(s.prefix + s.joiner) :].isdigit()),
        None,
    )
    out = ["## " + key + (_DASH + item.title if item.title else "")]
    out += _field_lines(item_spec.fields if item_spec else (), item.fields)
    if item.body:
        out += ["", item.body]
    for name, content in item.subsections.items():
        out += ["", "### " + name, content]
    return "\n".join(out)


def render(doc: Doc) -> str:
    """The file for `doc`. A part whose content did not change since it was read keeps its text as written."""
    chunks = []
    for key in [HEAD] + doc.order:
        read = doc._read.get(key)
        if read is not None and read[0] == _snapshot(doc, key):
            chunks.append(read[1])
        else:
            chunks.append(_render_part(doc, key))
    return normalise_str("\n\n".join(chunks))
