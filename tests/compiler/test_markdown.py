from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from aw_compiler.markdown import (
    CodeBlock,
    Heading,
    ListItem,
    Paragraph,
    Table,
    lex,
    prose_text,
    split_sections,
)


def codes(src: str) -> List[Tuple[str, int]]:
    return [(d.code, d.line) for d in lex(src, "f.md")[1]]


def test_heading_without_blank_line() -> None:
    blocks, diags = lex("## Input\n| A | B |\n|---|---|\n| x | y |\n", "f.md")
    assert blocks == [Heading(2, "Input", 1, 1), Table(("A", "B"), (("x", "y"),), 2, (4,), 4)]
    assert diags == []


def test_table_pipe_inside_backticks() -> None:
    blocks, diags = lex("| H | I |\n|---|---|\n| `a|b` | c |\n", "f.md")
    assert diags == []
    assert isinstance(blocks[0], Table) and blocks[0].rows == (("`a|b`", "c"),)


def test_table_empty_cell() -> None:
    blocks, _ = lex("| A | B |\n|---|---|\n| x |  |\n", "f.md")
    assert isinstance(blocks[0], Table) and blocks[0].rows == (("x", ""),)


def test_table_missing_separator() -> None:
    assert codes("| A | B |\n| x | y |\n") == [("P003", 1)]


def test_table_wrong_cell_count() -> None:
    assert codes("| A | B |\n|---|---|\n| x | y |\n| z |\n") == [("P003", 4)]


def test_table_ends_at_non_pipe_line() -> None:
    blocks, diags = lex("| A |\n|---|\n| x |\ntext\n", "f.md")
    assert diags == []
    assert isinstance(blocks[0], Table) and blocks[0].end_line == 3
    assert blocks[1] == Paragraph("text", 4, 4)


def test_list_item_field_with_sublist() -> None:
    blocks, diags = lex("- Rule: a\n  - b\n  - c\n- Judged by: machine\n", "f.md")
    assert diags == []
    assert blocks == [
        ListItem(False, "Rule: a\n- b\n- c", 1, 3),
        ListItem(False, "Judged by: machine", 4, 4),
    ]


def test_ordered_item_continuation() -> None:
    blocks, _ = lex("1. ab\n   cd\n2. ef\n", "f.md")
    assert blocks == [ListItem(True, "ab\ncd", 1, 2), ListItem(True, "ef", 3, 3)]


def test_paragraph_multiline() -> None:
    blocks, _ = lex("one\ntwo\n\nthree\n", "f.md")
    assert blocks == [Paragraph("one\ntwo", 1, 2), Paragraph("three", 4, 4)]


def test_code_block() -> None:
    blocks, diags = lex("x\n```\na\n  b\n```\n", "f.md")
    assert diags == []
    assert blocks[1] == CodeBlock("a\n  b", 2, 5)
    assert codes("```\na\n") == [("P001", 1)]


def test_h4_rejected() -> None:
    assert codes("#### x\n") == [("P001", 1)]


def test_html_block_rejected() -> None:
    assert codes("<div>\n") == [("P001", 1)]


def test_html_comment_rejected() -> None:
    """Hidden text must not reach the contract."""
    assert codes("<!-- ẩn -->\n") == [("P001", 1)]
    assert codes("đoạn văn\n<!-- ẩn\nnữa -->\n") == [("P001", 2)]
    assert codes("- gạch\n  <!-- ẩn -->\n") == [("P001", 2)]
    assert codes("đoạn văn\n   <!-- ẩn -->\n") == [("P001", 2)]


def test_html_comment_in_code_block_ok() -> None:
    assert codes("```\n<!-- trong code -->\n```\n") == []


def test_inline_comment_marker_ok() -> None:
    assert codes("văn bản có `<!--` ở giữa\n") == []


def test_inline_angle_ok() -> None:
    assert codes("CAP-<stage>-NN là mẫu\n") == []


def test_split_sections() -> None:
    blocks, _ = lex("# T\nintro\n## A\na\n### s\n## B\nb\n", "f.md")
    pre, secs = split_sections(blocks, 2)
    assert [type(b) for b in pre] == [Heading, Paragraph]
    assert [s.heading.text for s in secs] == ["A", "B"]
    assert [type(b) for b in secs[0].blocks] == [Paragraph, Heading]


def test_prose_text_verbatim() -> None:
    src = "# T\n\npara one\nline two\n1. ab\n   cd\n2. ef\n\n## Next\n"
    lines = src.split("\n")
    blocks, _ = lex(src, "f.md")
    assert prose_text(lines, blocks[1:4]) == "para one\nline two\n1. ab\n   cd\n2. ef"
    assert prose_text(lines, []) == ""


def test_real_interface_lexes_clean() -> None:
    root = Path(__file__).resolve().parents[2] / "interface"
    files = [p for p in root.rglob("*.md") if "generated" not in p.relative_to(root).parts]
    assert files
    for p in files:
        _, diags = lex(p.read_text(encoding="utf-8"), str(p))
        assert diags == [], (p, diags)


def test_split_sections_keeps_higher_heading_after_section() -> None:
    blocks, _ = lex("# T\n## A\na\n# U\nu\n### s\n## B\nb\n", "f.md")
    pre, secs = split_sections(blocks, 2)
    assert [(type(b), b.line) for b in pre] == [
        (Heading, 1),
        (Heading, 4),
        (Paragraph, 5),
        (Heading, 6),
    ]
    assert [s.heading.text for s in secs] == ["A", "B"]
    assert secs[0].blocks == [Paragraph("a", 3, 3)]
    assert secs[1].blocks == [Paragraph("b", 8, 8)]


def test_unclosed_fence_trailing_newline() -> None:
    blocks, diags = lex("```\na\n", "f.md")
    assert [(d.code, d.line) for d in diags] == [("P001", 1)]
    assert blocks == [CodeBlock("a", 1, 2)]
    blocks, _ = lex("```\na", "f.md")
    assert blocks == [CodeBlock("a", 1, 2)]
