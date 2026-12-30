"""Pointers (spec SP3a §5.6): what they point at, and whether it is there.

`resolve` gives the reason a pointer does not resolve, or None when it does. Every pointer comes from
an agent: anything unreadable, unknown or ambiguous does not resolve. `code:`, `test:`, `doc:` read
the file as committed at the base of the work (`ctx.base`); a work with no base has no such file.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

from aw.formats import review_number, source_path
from aw.secrets import scan_secrets

if TYPE_CHECKING:
    from aw.checks import Context

SOURCE = re.compile(r"src:([1-9][0-9]{0,5})\.([1-9][0-9]{0,8})")
SIGNAL = re.compile(r"sig:([1-9][0-9]{0,5})\.([A-Za-z0-9_-]{1,80})")
ITEM = re.compile(r"([A-Z]+)-([1-9][0-9]{0,8})")
_CODE_LINES = re.compile(r"L([1-9][0-9]{0,8})(?:-L([1-9][0-9]{0,8}))?")
_SHOWN = 80

# item prefix -> the file of the work that holds it; None: its artifact is not read by this slice
ITEM_FILES: Dict[str, Optional[str]] = {
    "REQ": "requirements.md",
    "ALERT": "requirements.md",
    "Q": "open-questions.md",
    "NOTICE": "work-item.md",
    "DEC": "design.md",
    "DES": "design.md",
    "TSK": "task-plan.md",
    "FIND": None,
    "EXC": None,
    "CMT": None,
    "OPS": "operational-feedback.md",
    "DIR": "directives.md",
}
_LATER = {"CMT": "SP4c2"}


def shown(value: str) -> str:
    """`value` for a message: never a secret, never long."""
    if scan_secrets(value):
        return "(giá trị bị ẩn: giống secret)"
    value = "".join(c if c.isprintable() else "?" for c in value)
    return value if len(value) <= _SHOWN else value[: _SHOWN - 1] + "…"


def _plain_path(path: str) -> bool:
    """A path of the repo as git names it: relative, `/`, no `.` or `..`, no drive."""
    if not path or path.startswith("/") or "\\" in path or ":" in path:
        return False
    if PurePosixPath(path).as_posix() != path:
        return False
    return all(part not in (".", "..") for part in path.split("/"))


def _base_text(path: str, ctx: "Context") -> Tuple[Optional[str], Optional[str]]:
    """(text, None) of `path` where pointers are read, or (None, why not)."""
    if not _plain_path(path):
        return None, "đường dẫn `%s` không phải đường dẫn trong repo dạng `a/b.py`" % shown(path)
    commit = ctx.view or ctx.base
    if commit is None:
        return None, "việc không có điểm xuất phát (`Base: none`) nên không có file `%s`" % shown(path)
    text = ctx.pointed_file(path)
    if text is None:
        return None, "không có file `%s` %s %s (hoặc file không phải UTF-8)" % (shown(path), _where(ctx), commit[:12])
    return text, None


def _where(ctx: "Context") -> str:
    return "ở phiên bản được rà" if ctx.view is not None else "ở điểm xuất phát"


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation dropped, spaces to `-`."""
    text = unicodedata.normalize("NFC", heading.strip().lower())
    kept = "".join(c for c in text if c.isalnum() or c in " -_")
    return kept.replace(" ", "-")


_ATX = re.compile(r" {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")


def headings(text: str) -> List[Tuple[int, int, str, str]]:
    """(line from 0, level, anchor, text as written) of each heading of a Markdown file outside fenced code; the
    anchors of headings that read the same are numbered `-1`…"""
    found: List[Tuple[int, int, str, str]] = []
    seen: Dict[str, int] = {}
    fence: Optional[str] = None
    for number, line in enumerate(text.split("\n")):
        m = _FENCE.match(line)
        if m:
            run = m.group(1)
            if fence is None:
                fence = run
                continue
            if run[0] == fence[0] and len(run) >= len(fence) and not line.strip().strip(run[0]):
                fence = None
            continue
        if fence is not None:
            continue
        h = _ATX.fullmatch(line)
        if h is None:
            continue
        title = h.group(2).strip()
        base = slug(title)
        count = seen.get(base, 0)
        seen[base] = count + 1
        found.append((number, len(h.group(1)), base if count == 0 else "%s-%d" % (base, count), title))
    return found


def anchors(text: str) -> List[str]:
    """What a `doc:` pointer may name in a Markdown file: the anchor of each heading, and its text as written."""
    return [name for _, _, anchor, title in headings(text) for name in (anchor, title)]


def section(text: str, anchor: str) -> Optional[str]:
    """The part of a Markdown file under the heading `anchor`, down to the next one of its level or above."""
    found = headings(text)
    at = next((n for n, (_, _, name, title) in enumerate(found) if anchor in (name, title)), None)
    if at is None:
        return None
    start, level = found[at][0], found[at][1]
    end = next((line for line, other, _, _ in found[at + 1 :] if other <= level), None)
    return "\n".join(text.split("\n")[start:end])


def _source(ref: str, ctx: "Context") -> Optional[str]:
    m = SOURCE.fullmatch(ref)
    if m is None:
        return "con trỏ đoạn phải có dạng `src:<nguồn>.<đoạn>`, như `src:1.3`"
    rel = source_path(int(m.group(1)))
    parsed = ctx.parsed(rel)
    if parsed.doc is None:
        return "không có nguồn %s (`%s`)" % (m.group(1), rel) if parsed.missing else parsed.error
    if parsed.error is not None:
        return parsed.error
    if parsed.doc.item("P" + m.group(2)) is None:
        return "nguồn %s không có đoạn %s" % (m.group(1), m.group(2))
    return None


def _signal(ref: str, ctx: "Context") -> Optional[str]:
    m = SIGNAL.fullmatch(ref)
    if m is None:
        return "con trỏ tín hiệu phải có dạng `sig:<lượt>.<id>`, như `sig:1.s1`"
    from aw import evidence

    found = evidence.load(ctx, "signals")
    if found is None:
        return "chưa có tín hiệu nào được lưu (`%s`)" % evidence.SIGNALS_FILE
    for entry in found.get("rounds", []):
        if isinstance(entry, dict) and str(entry.get("n")) == m.group(1):
            if any(isinstance(s, dict) and s.get("id") == m.group(2) for s in entry.get("signals", [])):
                return None
            return "lượt tín hiệu %s không có tín hiệu `%s`" % (m.group(1), m.group(2))
    return "không có lượt tín hiệu %s" % m.group(1)


def _in_reports(ref: str, ctx: "Context") -> bool:
    for rel in ctx.work.texts():
        if review_number(rel) is not None:
            doc = ctx.parsed(rel).doc
            if doc is not None and doc.item(ref) is not None:
                return True
    return False


def _item(ref: str, ctx: "Context") -> Optional[str]:
    m = ITEM.fullmatch(ref)
    if m is None or m.group(1) not in ITEM_FILES:
        known = ", ".join("`%s-n`" % p for p in ITEM_FILES)
        return "con trỏ `%s` không thuộc dạng nào: %s, `src:`, `code:`, `test:`, `doc:`, `artifact:`" % (shown(ref), known)
    rel = ITEM_FILES[m.group(1)]
    if m.group(1) == "EXC":
        from aw import exceptions

        if any(e["id"] == ref for e in exceptions.listed(ctx)) or _in_reports(ref, ctx):
            return None
        return "`%s` không có trong kết quả quét (%s)" % (ref, "evidence/security.json")
    if m.group(1) == "FIND":
        return None if _in_reports(ref, ctx) else "`%s` không có trong báo cáo rà nào" % ref
    if rel is None:
        return "mục `%s-n` thuộc artifact chưa đọc được ở lát này (lát %s)" % (m.group(1), _LATER[m.group(1)])
    parsed = ctx.parsed(rel)
    if parsed.doc is None:
        return "chưa có `%s` để tìm `%s`" % (rel, ref) if parsed.missing else parsed.error
    if parsed.error is not None:
        return parsed.error
    found = parsed.doc.item(ref)
    if found is None:
        return "`%s` không có mục `%s`" % (rel, ref)
    if m.group(1) == "DIR":
        from aw import directives

        if not directives.intact(ctx, found):
            return "lời người ở `%s` đã bị sửa ngoài engine" % ref
    return None


def _code(rest: str, ctx: "Context") -> Optional[str]:
    path, sep, lines = rest.rpartition("#")
    m = _CODE_LINES.fullmatch(lines) if sep else None
    if m is None:
        return "con trỏ mã phải có dạng `code:<file>#L<từ>-L<tới>`, như `code:src/a.py#L10-L20`"
    text, error = _base_text(path, ctx)
    if text is None:
        return error
    first = int(m.group(1))
    last = int(m.group(2) or first)
    count = len(text.split("\n")) - (1 if text.endswith("\n") else 0)
    if last < first:
        return "dải dòng `%s` ngược" % lines
    if last > count:
        return "`%s` chỉ có %d dòng %s, không có dòng %d" % (shown(path), count, _where(ctx), last)
    return None


def _test(rest: str, ctx: "Context") -> Optional[str]:
    path, sep, name = rest.partition("::")
    if not sep or not name:
        return "con trỏ test phải có dạng `test:<file>::<tên>`"
    text, error = _base_text(path, ctx)
    if text is None:
        return error
    if name not in text:
        return "`%s` %s không chứa `%s`" % (shown(path), _where(ctx), shown(name))
    return None


def _doc(rest: str, ctx: "Context") -> Optional[str]:
    path, sep, anchor = rest.partition("#")
    if not sep or not anchor:
        return "con trỏ tài liệu phải có dạng `doc:<file>#<neo>`"
    text, error = _base_text(path, ctx)
    if text is None:
        return error
    if anchor not in anchors(text):
        return "`%s` %s không có heading `%s`" % (shown(path), _where(ctx), shown(anchor))
    return None


def _artifact(name: str, ctx: "Context") -> Optional[str]:
    if name not in ctx.artifact_names():
        return "không có artifact tên `%s`" % shown(name)
    if ctx.work.version(name) is None:
        return "việc này chưa có artifact `%s`" % name
    return None


def resolve(ref: str, ctx: "Context") -> Optional[str]:
    """Why `ref` does not resolve in this work; None when it does."""
    ref = ref.strip()
    if not ref:
        return "con trỏ rỗng"
    kind, sep, rest = ref.partition(":")
    if sep and kind == "src":
        return _source(ref, ctx)
    if sep and kind == "sig":
        return _signal(ref, ctx)
    if sep and kind == "code":
        return _code(rest, ctx)
    if sep and kind == "test":
        return _test(rest, ctx)
    if sep and kind == "doc":
        return _doc(rest, ctx)
    if sep and kind == "artifact":
        return _artifact(rest, ctx)
    return _item(ref, ctx)


# the two kinds that end in words a person wrote (a test, a heading), where a comma may be a part of the name
_WORDED = re.compile(r"\s*`?(?:test|doc):")
# what can stand after a comma that does separate: a pointer, `none`, or nothing
_NEXT = re.compile(r"\s*(?:`?(?:(?:src|sig|code|test|doc|artifact):\S.*|(?:%s)-[1-9][0-9]{0,8}`?)|none)?\s*" % "|".join(ITEM_FILES))


def split_list(value: str) -> List[str]:
    """The pointers of a field such as `Sources: src:1.3, Q-1`, as written (empty ones kept, so that
    `src:1.1,,` is seen to be wrong). A comma in the name of a test or of a heading does not cut it (D-243)."""
    parts: List[str] = []
    for part in value.split(","):
        if parts and _WORDED.match(parts[-1]) and not _NEXT.fullmatch(part):
            parts[-1] += "," + part
        else:
            parts.append(part)
    return [part.strip() for part in parts]
