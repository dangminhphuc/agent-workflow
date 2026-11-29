from __future__ import annotations

from aw.markdown import Heading, LexError, Paragraph, Quote, lex_blocks


def test_quote_block_keeps_headings_inside() -> None:
    blocks, errs = lex_blocks("## P1\n> # not a heading\n>\n> - item\n", quotes=True)
    assert errs == []
    assert [type(b).__name__ for b in blocks] == ["Heading", "Quote"]
    quote = blocks[1]
    assert isinstance(quote, Quote)
    assert quote.text == "# not a heading\n\n- item"
    assert (quote.line, quote.end_line) == (2, 4)


def test_quotes_off_is_old_behaviour() -> None:
    blocks, _ = lex_blocks("> a\n")
    assert type(blocks[0]).__name__ == "Paragraph"


def test_quotes_off_does_not_split_paragraph() -> None:
    blocks, errs = lex_blocks("a\n> b\n")
    assert errs == []
    assert blocks == [Paragraph("a\n> b", 1, 2)]


def test_quote_interrupts_paragraph_and_ends_at_unquoted_line() -> None:
    blocks, errs = lex_blocks("a\n> b\n>c\nd\n", quotes=True)
    assert errs == []
    assert blocks == [Paragraph("a", 1, 1), Quote("b\nc", 2, 3), Paragraph("d", 4, 4)]


def test_quote_removes_only_one_marker_and_one_space() -> None:
    blocks, errs = lex_blocks(">   indented\n> > nested\n> ```\n> <!-- x -->\n", quotes=True)
    assert errs == []
    assert blocks == [Quote("  indented\n> nested\n```\n<!-- x -->", 1, 4)]


def test_blank_line_separates_quotes() -> None:
    blocks, _ = lex_blocks("> a\n\n> b\n## H\n", quotes=True)
    assert blocks == [Quote("a", 1, 1), Quote("b", 3, 3), Heading(2, "H", 4, 4)]


def test_errors_carry_code_line_and_detail() -> None:
    _, errs = lex_blocks("#### x\n", quotes=True)
    assert errs == [LexError("P001", 1, "heading mức 4")]
