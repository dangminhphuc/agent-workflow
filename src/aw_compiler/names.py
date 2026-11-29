from __future__ import annotations

import re
from typing import List, Tuple

_NAME = re.compile(r"[a-z0-9-]+")
_SPAN = re.compile(r"`([^`]*)`")
# lines that are a block on their own, and lines that open a new block (backtick_spans)
_OWN_BLOCK = re.compile(r"^(#|\|)")
_NEW_BLOCK = re.compile(r"^[ \t]*(- |\d+\. |<)")
# sentence end: . ! ? (optionally followed by closing quotes/brackets) then whitespace or end
_SENTENCE_END = re.compile(r"[.!?][\"')\]”’»]*(?=\s|$)")


def bare(s: str) -> str:
    """A single value as written, backticks dropped."""
    return s.replace("`", "").strip()


def split_names(cell: str) -> List[str]:
    """Names in a name cell: `—` is none; comma separated, backticks dropped."""
    if cell.strip() == "—":
        return []
    return [p.replace("`", "").strip() for p in cell.split(",")]


def is_name(s: str) -> bool:
    return bool(_NAME.fullmatch(s))


def backtick_spans(text: str) -> List[Tuple[str, int]]:
    """(text inside backticks, 1-based line where it opens) for every inline span outside code
    blocks. A span may wrap onto following lines of the same paragraph or list item (the line
    end reads as a space); never across a blank line, code block, heading, table row or a new
    list item."""
    out: List[Tuple[str, int]] = []
    run: List[str] = []
    run_start = 0

    def flush() -> None:
        joined = "\n".join(run)
        for m in _SPAN.finditer(joined):
            span = m.group(1)
            if "\n" in span:
                span = " ".join(span.split())
            out.append((span, run_start + joined.count("\n", 0, m.start())))
        del run[:]

    in_code = False
    for no, line in enumerate(text.split("\n"), start=1):
        if line.startswith("```"):
            flush()
            in_code = not in_code
            continue
        if in_code:
            continue
        if not line.strip() or _OWN_BLOCK.match(line) or _NEW_BLOCK.match(line):
            flush()
        if not line.strip():
            continue
        if not run:
            run_start = no
        run.append(line)
        if _OWN_BLOCK.match(line):
            flush()  # one line on its own: heading, table row
    flush()
    return out


def count_sentences(text: str) -> int:
    """Spec §6.2: a sentence ends with . ! ? followed by whitespace or end; dots inside
    backticks do not count. A trailing fragment without an end mark counts as one sentence."""
    s = _SPAN.sub("x", text).strip()
    if not s:
        return 0
    ends = list(_SENTENCE_END.finditer(s))
    tail = s[ends[-1].end() :] if ends else s
    return len(ends) + (1 if tail.strip() else 0)
