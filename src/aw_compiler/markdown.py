from __future__ import annotations

from typing import List, Tuple

from aw.markdown import (
    Block,
    CodeBlock,
    Heading,
    ListItem,
    Paragraph,
    Section,
    Table,
    lex_blocks,
    prose_text,
    split_sections,
)

from .diagnostics import Diagnostic, diag

__all__ = [
    "Block",
    "CodeBlock",
    "Heading",
    "ListItem",
    "Paragraph",
    "Section",
    "Table",
    "lex",
    "prose_text",
    "split_sections",
]


def lex(text: str, path: str) -> Tuple[List[Block], List[Diagnostic]]:
    blocks, errors = lex_blocks(text, quotes=False)
    return blocks, [diag(e.code, path, e.line, detail=e.detail) for e in errors]
