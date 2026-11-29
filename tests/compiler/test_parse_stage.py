from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from conftest import codes_at, mutate

from aw_compiler.diagnostics import Diagnostic
from aw_compiler.model import InputRow, Stage
from aw_compiler.names import backtick_spans, count_sentences, is_name, split_names
from aw_compiler.parse_stage import parse_stage

START = "stages/00-start.md"
FINISH = "stages/01-finish.md"


def parse(root: Path, rel: str) -> Tuple[Optional[Stage], List[Diagnostic]]:
    return parse_stage("interface/" + rel, (root / rel).read_text(encoding="utf-8"))


def at(root: Path, rel: str = START) -> set[tuple[str, int]]:
    return {(c, line) for c, p, line in codes_at(parse(root, rel)[1]) if p == rel}


# --- fixture -----------------------------------------------------------------


def test_fixture_stages_parse_clean(minimal_root: Path) -> None:
    start, d1 = parse(minimal_root, START)
    finish, d2 = parse(minimal_root, FINISH)
    assert d1 == [] and d2 == []
    assert start is not None and finish is not None
    assert (start.id, start.order, finish.id, finish.order) == ("start", 0, "finish", 1)
    assert start.path == "interface/" + START
    assert start.definition.startswith("Nhận một việc") and start.definition.endswith("làm gì.")
    assert start.definition_line == 4
    assert start.inputs == (InputRow("result", "no", start.inputs[0].used_for, 10),)
    assert [(o.artifact, o.approval, o.line) for o in start.outputs] == [("brief", "yes", 15)]
    caps = start.capabilities
    assert [(c.id, c.line) for c in caps] == [("CAP-start-01", 19), ("CAP-start-02", 26)]
    assert caps[0].name == "Người duyệt xác nhận mô tả việc"
    assert caps[0].pass_example is not None
    assert caps[1].pass_example is None
    assert (caps[0].judged_by, caps[1].judged_by) == ("human", "machine")
    assert caps[0].artifacts == ("brief",)
    assert caps[0].rule.startswith("người duyệt đọc")
    assert caps[0].fail_example.startswith("agent chuyển")
    assert [(f.name, f.line, f.end_line) for f in caps[0].fields][0] == ("Rule", 20, 20)
    assert [i.line for i in start.not_in_stage] == [33, 34]
    assert [i.line for i in start.rationale] == [37, 38]
    assert start.text == (minimal_root / START).read_text(encoding="utf-8")
    assert finish.inputs[1] == InputRow("extra-evidence", "no", finish.inputs[1].used_for, 10)
    assert finish.inputs[0].artifact == "brief" and finish.inputs[0].required == "yes"
    assert finish.capabilities[0].judged_by == "agent"
    assert finish.capabilities[0].artifacts == ("result",)


def test_real_stage_pages_parse_clean() -> None:
    root = Path(__file__).resolve().parents[2] / "interface" / "stages"
    files = sorted(root.glob("*.md"))
    assert files
    for p in files:
        stage, diags = parse_stage("interface/stages/" + p.name, p.read_text(encoding="utf-8"))
        assert diags == [], (p.name, diags)
        assert stage is not None and stage.capabilities


# --- structure (stops model building) -----------------------------------------


def test_missing_section(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        START,
        "\n## Rationale\n- Đã loại: bỏ người duyệt ở stage này — việc sai đi thẳng vào `finish`.\n"
        "- Đã loại: agent tự chép mô tả từ nguồn — chỗ suy đoán lọt vào mà trông như nguồn.\n",
        "",
    )
    assert ("P010", 1) in at(minimal_root)
    assert parse(minimal_root, START)[0] is None


def test_section_order(minimal_root: Path) -> None:
    text = (minimal_root / START).read_text(encoding="utf-8")
    a, b, c = text.index("## Input\n"), text.index("## Output\n"), text.index("## Capabilities\n")
    mutate(minimal_root, START, text[a:c], text[b:c] + text[a:b])
    assert ("P012", 12) in at(minimal_root)
    assert parse(minimal_root, START)[0] is None


def test_extra_section(minimal_root: Path) -> None:
    mutate(minimal_root, START, "## Rationale\n", "## Notes\nghi chú\n\n## Rationale\n")
    assert ("P011", 36) in at(minimal_root)


def test_duplicate_section(minimal_root: Path) -> None:
    mutate(minimal_root, START, "## Rationale\n", "## Not in this stage\n- lặp\n\n## Rationale\n")
    assert ("P011", 36) in at(minimal_root)


def test_empty_definition(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        START,
        "Nhận một việc vào quy trình và ghi lại thành `brief` cho người duyệt xác nhận.\n"
        "Thiếu stage này thì `finish` không biết phải làm gì.\n",
        "",
    )
    assert ("P013", 3) in at(minimal_root)


def test_empty_capabilities(minimal_root: Path) -> None:
    text = (minimal_root / START).read_text(encoding="utf-8")
    a, b = text.index("### CAP-start-01"), text.index("## Not in this stage")
    mutate(minimal_root, START, text[a:b], "")
    assert ("P013", 17) in at(minimal_root)


def test_input_wrong_columns(minimal_root: Path) -> None:
    mutate(minimal_root, START, "| Used for ", "| Use ")
    assert ("P014", 8) in at(minimal_root)
    assert parse(minimal_root, START)[0] is None


def test_table_in_rationale(minimal_root: Path) -> None:
    path = minimal_root / START
    path.write_text(path.read_text(encoding="utf-8") + "| a |\n|---|\n| b |\n", encoding="utf-8")
    assert ("P015", 39) in at(minimal_root)
    assert parse(minimal_root, START)[0] is None


def test_paragraph_in_capability(minimal_root: Path) -> None:
    mutate(minimal_root, START, "- Judged by: machine\n", "- Judged by: machine\n\nđoạn lạc\n\n")
    assert ("P015", 30) in at(minimal_root)


def test_content_before_title(minimal_root: Path) -> None:
    mutate(minimal_root, START, "# Stage: start\n", "lạc\n\n# Stage: start\n")
    assert ("P015", 1) in at(minimal_root)
    assert parse(minimal_root, START)[0] is None


def test_missing_title(minimal_root: Path) -> None:
    mutate(minimal_root, START, "# Stage: start\n", "")
    assert ("P010", 1) in at(minimal_root)


def test_heading_of_unexpected_level(minimal_root: Path) -> None:
    mutate(minimal_root, START, "## Input\n", "### lạc\n\n## Input\n")
    mutate(minimal_root, START, "## Rationale\n", "# Lạc\nđoạn\n\n## Rationale\n")
    assert {("P011", 7), ("P011", 38), ("P015", 39)} <= at(minimal_root)


def test_filename_id_mismatch(minimal_root: Path) -> None:
    text = (minimal_root / START).read_text(encoding="utf-8")
    _, diags = parse_stage("interface/stages/00-begin.md", text)
    assert ("S001", "stages/00-begin.md", 1) in codes_at(diags)
    stage, diags = parse_stage("interface/stages/start.md", text)
    assert ("S001", "stages/start.md", 1) in codes_at(diags)
    assert stage is None


def test_cap_heading_wrong_stage(minimal_root: Path) -> None:
    mutate(minimal_root, START, "### CAP-start-01 —", "### CAP-finish-01 —")
    assert ("S010", 19) in at(minimal_root)
    assert parse(minimal_root, START)[0] is None


def test_cap_heading_bad_pattern(minimal_root: Path) -> None:
    mutate(minimal_root, START, "### CAP-start-02 —", "### CAP-start-2 -")
    assert ("S010", 26) in at(minimal_root)


# --- field errors (model still built) ----------------------------------------


def test_cap_number_decreasing(minimal_root: Path) -> None:
    mutate(minimal_root, START, "### CAP-start-01 —", "### CAP-start-02 —")
    mutate(minimal_root, START, "### CAP-start-02 — Mô tả", "### CAP-start-01 — Mô tả")
    assert at(minimal_root) == {("S011", 26)}
    assert parse(minimal_root, START)[0] is not None


def test_cap_field_missing(minimal_root: Path) -> None:
    mutate(minimal_root, START, "- Judged by: machine\n", "")
    assert at(minimal_root) == {("S012", 26)}
    stage = parse(minimal_root, START)[0]
    assert stage is not None and stage.capabilities[1].judged_by == ""


def test_cap_field_order(minimal_root: Path) -> None:
    rule = "- Rule: `brief` có ít nhất một câu mô tả việc.\n"
    mutate(minimal_root, START, rule + "- Judged by: machine\n", "- Judged by: machine\n" + rule)
    assert ("S012", 28) in at(minimal_root)
    assert parse(minimal_root, START)[0] is not None


def test_cap_field_duplicate(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        START,
        "- Artifact: brief\n- Fail example: mô tả",
        "- Artifact: brief\n- Artifact: brief\n- Fail example: mô tả",
    )
    assert at(minimal_root) == {("S012", 30)}


def test_cap_field_unknown_bullet(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        START,
        "- Fail example: mô tả việc chỉ có tiêu đề, không có câu nào.\n",
        "- Fail example: mô tả việc chỉ có tiêu đề, không có câu nào.\n- Note: x\n",
    )
    assert at(minimal_root) == {("S012", 31)}


def test_rationale_prefix(minimal_root: Path) -> None:
    mutate(minimal_root, START, "- Đã loại: agent tự chép", "- Agent tự chép")
    assert at(minimal_root) == {("S013", 38)}
    assert parse(minimal_root, START)[0] is not None


def test_rationale_colon_is_not_field(minimal_root: Path) -> None:
    mutate(minimal_root, START, "- Đã loại: bỏ người duyệt", "- Đã loại: Rule: x, bỏ người duyệt")
    mutate(minimal_root, START, "- Làm việc — thuộc", "- Rule: làm việc — thuộc")
    stage, diags = parse(minimal_root, START)
    assert diags == []
    assert stage is not None and stage.rationale[0].text.startswith("Đã loại: Rule: x")


def test_field_multiline_value(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        START,
        "- Rule: `brief` có ít nhất một câu mô tả việc.\n",
        "- Rule: `brief` có ít nhất:\n  - một câu mô tả việc;\n  - một người nhận.\n",
    )
    stage, diags = parse(minimal_root, START)
    assert diags == []
    assert stage is not None
    assert stage.capabilities[1].rule == "`brief` có ít nhất:\n- một câu mô tả việc;\n- một người nhận."
    assert (stage.capabilities[1].fields[0].line, stage.capabilities[1].fields[0].end_line) == (27, 29)


def test_cap_number_gap_ok(minimal_root: Path) -> None:
    mutate(minimal_root, START, "### CAP-start-02 —", "### CAP-start-03 —")
    stage, diags = parse(minimal_root, START)
    assert diags == []
    assert stage is not None and stage.capabilities[1].id == "CAP-start-03"


# --- names --------------------------------------------------------------------


def test_split_names_dash() -> None:
    assert split_names("—") == []
    assert split_names(" — ") == []


def test_split_names_backticks() -> None:
    assert split_names("`start`, `finish`") == ["start", "finish"]
    assert split_names("brief,result") == ["brief", "result"]
    assert split_names("brief và result") == ["brief và result"]


def test_is_name() -> None:
    assert is_name("extra-evidence") and is_name("a0")
    assert not is_name("") and not is_name("Brief") and not is_name("a b") and not is_name("`a`")


def test_backtick_spans_skip_code() -> None:
    text = "a `x` b `y-1`\n```\n`z`\n```\n\n`w`\n"
    assert backtick_spans(text) == [("x", 1), ("y-1", 1), ("w", 6)]


def test_backtick_spans_wrapped() -> None:
    """A span wrapping onto the next line is found at the line it opens (line end = space)."""
    assert backtick_spans("a `fo\n  o` b `x`\n") == [("fo o", 1), ("x", 2)]
    assert backtick_spans("- gạch `a\n  b`\n") == [("a b", 1)]


def test_backtick_spans_wrap_stops_at_blocks() -> None:
    # never across a blank line, a code block, a heading, a table row or a new list item
    assert backtick_spans("a `x\n\ny` b\n") == []
    assert backtick_spans("a `x\n```\n`z`\n```\ny` b\n") == []
    assert backtick_spans("a `x\n## H `y\n") == []
    assert backtick_spans("a `x\n| `y | z |\n") == []
    assert backtick_spans("- a `x\n- b `y\n") == []


def test_count_sentences_ignores_backtick_dots() -> None:
    assert count_sentences("Dùng `a.b` ở đây. Câu hai.") == 2
    assert count_sentences("Một câu.\nHai câu!\nBa câu? Bốn") == 4
    assert count_sentences("phiên bản 1.5 v.v. hết") == 2
    assert count_sentences("") == 0
