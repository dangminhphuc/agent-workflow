"""Spec SP5a §5.4: the optional `## Agent tools` section, and the `Where` of `## Extra sources`."""

from __future__ import annotations

from typing import List

from aw.declaration import Declaration, parse_declaration, part_digests
from aw.formats.declaration import DECLARATION
from aw.formats.read import parse

from .conftest import declaration_text

TABLE = "| Stage | Tool |\n|---|---|\n%s"


def good(text: str) -> Declaration:
    found, problems = parse_declaration(text)
    assert found is not None, [str(p) for p in problems]
    return found


def bad(text: str) -> List[str]:
    found, problems = parse_declaration(text)
    assert found is None and problems
    return [str(p) for p in problems]


def tools(rows: str) -> str:
    return declaration_text(Agent_tools=TABLE % rows)


def test_no_section_still_reads() -> None:
    text = declaration_text().replace("## Agent tools\nnone\n\n", "")
    assert "Agent tools" not in text
    assert good(text).agent_tools("design") == []


def test_none_is_an_empty_table() -> None:
    assert good(declaration_text()).agent_tools("design") == []


def test_rows_for_the_stage_and_for_all() -> None:
    found = good(tools("| design | WebSearch |\n| all | `mcp__x__*` |"))
    assert found.agent_tools("design") == ["WebSearch", "mcp__x__*"]
    assert found.agent_tools("implement") == ["mcp__x__*"]


def test_unknown_stage_is_a_problem_by_line() -> None:
    [message] = bad(tools("| nowhere | WebSearch |"))
    assert "Stage" in message and "aw/repo.md:" in message


def test_empty_tool_is_a_problem() -> None:
    assert bad(tools("| design |  |"))


def test_star_only_at_the_end() -> None:
    assert bad(tools("| design | mcp__*__x |"))


def test_extra_sources_where_is_read() -> None:
    text = declaration_text(Extra_sources="| Where | Purpose |\n|---|---|\n| `https://docs.example.com/api/` | API |")
    assert good(text).extra_sources() == ["https://docs.example.com/api/"]


def test_changing_the_section_changes_its_digest() -> None:
    def digests(text: str) -> dict:  # type: ignore[type-arg]
        return part_digests(parse(DECLARATION, text, "aw/repo.md")[0])

    before = digests(declaration_text())
    after = digests(tools("| design | WebSearch |"))
    assert before["Agent tools"] != after["Agent tools"]
    assert {k: v for k, v in before.items() if k != "Agent tools"} == {k: v for k, v in after.items() if k != "Agent tools"}
