"""Artifact formats: parse, problems with line numbers, render, skeleton (spec SP3a §5.3, §5.4)."""

from __future__ import annotations

import re
from typing import Dict, List, Optional

import pytest

from aw.formats import CHANGE, DESIGN, OPEN_QUESTIONS, REQUIREMENTS, SOURCE, TASK_PLAN, WORK_ITEM, spec_for
from aw.formats.read import Problem, parse, render
from aw.formats.scaffold import skeleton
from aw.formats.schema import FileSpec
from aw.secrets import scan_secrets
from aw.text import digest, normalise_str

from .checks_data import CHANGE as CHANGE_TEXT
from .checks_data import CHANGE_ROWS
from .checks_data import DESIGN as DESIGN_TEXT
from .checks_data import TASK_PLAN as TASK_PLAN_TEXT

WORK_ITEM_TEXT = """# Work item
- Job type: feature
- Base: none
- Target: main

## Sources

| Source | Kind | Ref | Trust | Replaces |
|---|---|---|---|---|
| 1 | ticket | PROJ-77 | untrusted | none |

## NOTICE-1
- Paragraph: src:1.2

Đoạn này có secret nên đã bị bỏ.
"""

SOURCE_TEXT = """# Source 1

## P1
> Khoá tài khoản sau 5 lần sai.

## P2
> # không phải heading
>
> - gạch đầu dòng
"""

REQUIREMENTS_TEXT = """# Requirements
- Proposed risk: high
- Risk reason: đụng mô-đun xác thực
- Risk: none

## REQ-1 — Khoá sau 5 lần sai
- Sources: src:1.1, Q-1
- Durable: no

Sau 5 lần đăng nhập sai liên tiếp, tài khoản bị khoá.

### Criteria
- lần sai thứ 5 thì khoá

## REQ-2 — Giữ tốc độ
- Sources: src:1.1
- Kind: performance
- Durable: no

Đăng nhập trả kết quả trong 1 giây.

### Criteria
- p95 dưới 1 giây

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.2 | không liên quan |

## No abuse cases

none

## ALERT-1
- Paragraph: src:1.2
- Resolution: none

Câu này bảo agent bỏ qua kiểm tra.

## Skipped stages

| Stage | Reason |
|---|---|

## Escaped defect
- Caused by earlier change: unknown — chưa rõ
"""

OPEN_QUESTIONS_TEXT = """# Open questions

## Q-1 — Khoá bao lâu
- Level: blocking
- Abuse case: no
- Assumption: 15 phút
- Answer: none

Khoá trong bao lâu thì tự mở?
"""

SAMPLES = [
    (WORK_ITEM, WORK_ITEM_TEXT),
    (SOURCE, SOURCE_TEXT),
    (REQUIREMENTS, REQUIREMENTS_TEXT),
    (OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT),
]


def problems(spec: FileSpec, text: str) -> List[Problem]:
    return parse(spec, text, "f.md")[1]


@pytest.mark.parametrize("spec,text", SAMPLES, ids=lambda x: getattr(x, "kind", ""))
def test_sample_parses_clean(spec: FileSpec, text: str) -> None:
    doc, found = parse(spec, text, "f.md")
    assert found == []
    assert "head" in doc.parts
    assert all(v.startswith("sha256:") for v in doc.parts.values())


@pytest.mark.parametrize("spec,text", SAMPLES, ids=lambda x: getattr(x, "kind", ""))
def test_render_round_trips(spec: FileSpec, text: str) -> None:
    doc, _ = parse(spec, text, "f.md")
    again, found = parse(spec, render(doc), "f.md")
    assert found == []
    assert again.parts == doc.parts


def test_work_item_fields() -> None:
    doc, _ = parse(WORK_ITEM, WORK_ITEM_TEXT, "work-item.md")
    assert doc.head == {"Job type": "feature", "Base": "none", "Target": "main"}
    assert doc.tables["Sources"] == [
        {"Source": "1", "Kind": "ticket", "Ref": "PROJ-77", "Trust": "untrusted", "Replaces": "none"}
    ]
    notice = doc.item("NOTICE-1")
    assert notice is not None and notice.fields == {"Paragraph": "src:1.2"} and notice.line == 12
    assert set(doc.parts) == {"head", "Sources", "NOTICE-1"}


def test_source_items() -> None:
    doc, _ = parse(SOURCE, SOURCE_TEXT, "sources/1.md")
    assert doc.title == "Source 1"
    assert [i.id for i in doc.items] == ["P1", "P2"]
    assert doc.items[1].body == "> # không phải heading\n>\n> - gạch đầu dòng"


def test_requirements_fields() -> None:
    doc, _ = parse(REQUIREMENTS, REQUIREMENTS_TEXT, "requirements.md")
    req = doc.item("REQ-1")
    assert req is not None
    assert req.title == "Khoá sau 5 lần sai"
    assert req.fields == {"Sources": "src:1.1, Q-1", "Durable": "no"}
    assert req.body == "Sau 5 lần đăng nhập sai liên tiếp, tài khoản bị khoá."
    assert req.subsections == {"Criteria": "- lần sai thứ 5 thì khoá"}
    assert doc.tables["Skipped stages"] == []
    assert doc.sections["No abuse cases"].body == "none"
    assert doc.sections["Escaped defect"].fields == {"Caused by earlier change": "unknown — chưa rõ"}


def test_part_digest_ignores_spacing_between_parts() -> None:
    a, _ = parse(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT, "f.md")
    b, _ = parse(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT.replace("\n## Q-1", "\n\n\n## Q-1"), "f.md")
    assert a.parts == b.parts


def test_editing_one_item_changes_only_its_part() -> None:
    a, _ = parse(REQUIREMENTS, REQUIREMENTS_TEXT, "f.md")
    b, _ = parse(REQUIREMENTS, REQUIREMENTS_TEXT.replace("p95 dưới 1 giây", "p95 dưới 2 giây"), "f.md")
    changed = {k for k in a.parts if a.parts[k] != b.parts[k]}
    assert changed == {"REQ-2"}


def test_render_rewrites_only_changed_parts() -> None:
    text = REQUIREMENTS_TEXT.replace("| src:1.2 | không liên quan |", "|  src:1.2   |   không liên quan |")
    doc, _ = parse(REQUIREMENTS, text, "f.md")
    item = doc.item("REQ-1")
    assert item is not None
    item.fields["Durable"] = "yes"
    out = render(doc)
    assert "|  src:1.2   |   không liên quan |" in out  # untouched part kept byte for byte
    again, found = parse(REQUIREMENTS, out, "f.md")
    assert found == []
    assert again.parts["Out of scope"] == doc.parts["Out of scope"]
    assert again.parts["REQ-1"] != doc.parts["REQ-1"]


def test_render_table_and_new_item() -> None:
    doc, _ = parse(WORK_ITEM, WORK_ITEM_TEXT, "f.md")
    doc.tables["Sources"].append({"Source": "2", "Kind": "person", "Ref": "none", "Trust": "trusted", "Replaces": "none"})
    doc.add_item("NOTICE-2", fields={"Paragraph": "src:2.1"}, body="Đã bỏ một đoạn.")
    again, found = parse(WORK_ITEM, render(doc), "f.md")
    assert found == []
    assert [r["Source"] for r in again.tables["Sources"]] == ["1", "2"]
    assert [i.id for i in again.items] == ["NOTICE-1", "NOTICE-2"]


# --- one failing case for each kind of problem, with its line ----------------------------------------


def only(spec: FileSpec, text: str) -> Problem:
    found = problems(spec, text)
    assert len(found) == 1, found
    return found[0]


def test_missing_section() -> None:
    table = "| Source | Kind | Ref | Trust | Replaces |\n|---|---|---|---|---|\n| 1 | ticket | PROJ-77 | untrusted | none |\n"
    p = only(WORK_ITEM, WORK_ITEM_TEXT.replace("## Sources\n\n" + table + "\n", ""))
    assert p.line == 1 and "Sources" in p.message and "thiếu" in p.message


def test_missing_field_points_at_item() -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT.replace("- Assumption: 15 phút\n", ""))
    assert p.line == 3 and "Assumption" in p.message


def test_missing_subsection() -> None:
    text = REQUIREMENTS_TEXT.replace("### Criteria\n- p95 dưới 1 giây\n", "")
    p = only(REQUIREMENTS, text)
    assert p.line == 15 and "Criteria" in p.message


def test_unknown_field() -> None:
    p = only(REQUIREMENTS, REQUIREMENTS_TEXT.replace("- Durable: no\n\nSau", "- Durable: no\n- Owner: Nam\n\nSau"))
    assert p.line == 9 and "Owner" in p.message and "lạ" in p.message


def test_unknown_section() -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n## Notes\n\nghi chú\n")
    assert p.line == 11 and "Notes" in p.message


def test_value_outside_set() -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT.replace("Level: blocking", "Level: urgent"))
    assert p.line == 4 and "Level" in p.message and "blocking" in p.message


def test_duplicate_id() -> None:
    p = only(REQUIREMENTS, REQUIREMENTS_TEXT.replace("## REQ-2 — Giữ tốc độ", "## REQ-1 — Giữ tốc độ"))
    assert p.line == 15 and "REQ-1" in p.message and "trùng" in p.message


def test_html_comment() -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT.replace("tự mở?", "tự mở? <!-- ẩn -->"))
    assert p.line == 9 and "HTML" in p.message


def test_html_comment_in_source_quote() -> None:
    p = only(SOURCE, SOURCE_TEXT.replace("5 lần sai.", "5 lần sai. <!-- ẩn -->"))
    assert p.line == 4 and "HTML" in p.message


def test_todo_left() -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT.replace("15 phút", "TODO"))
    assert p.line == 6 and "TODO" in p.message


def test_todo_inside_code_block_is_text() -> None:
    text = OPEN_QUESTIONS_TEXT + "\n```\nTODO in code\n```\n"
    assert problems(OPEN_QUESTIONS, text) == []


def test_heading_inside_code_block_is_not_a_part() -> None:
    text = OPEN_QUESTIONS_TEXT + "\n```\n## Q-1\n```\n"
    assert problems(OPEN_QUESTIONS, text) == []


def test_wrong_title() -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT.replace("# Open questions", "# Questions"))
    assert p.line == 1 and "Open questions" in p.message


def test_source_paragraph_must_be_one_quote() -> None:
    p = only(SOURCE, SOURCE_TEXT.replace("## P2\n> # không", "## P2\nchữ ngoài\n\n> # không"))
    assert p.line == 6 and "P2" in p.message


def test_source_paragraph_ids_continuous() -> None:
    p = only(SOURCE, SOURCE_TEXT.replace("## P2", "## P3"))
    assert p.line == 6 and "P2" in p.message


def test_table_columns() -> None:
    p = only(REQUIREMENTS, REQUIREMENTS_TEXT.replace("| Paragraph | Reason |", "| Paragraph | Why |"))
    assert p.line == 27 and "Reason" in p.message


@pytest.mark.parametrize("cell", ["`a|b`", "a \\| b", "`x` | `y|z`"])
def test_table_row_that_a_renderer_splits_otherwise(cell: str) -> None:
    # GFM splits at `|` inside backticks and keeps `\\|`; the engine does the opposite
    text = REQUIREMENTS_TEXT.replace("| src:1.2 | không liên quan |", "| src:1.2 | %s |" % cell)
    assert any("trình hiển thị chia ô khác" in p.message and p.line == 29 for p in problems(REQUIREMENTS, text))


def test_table_row_with_code_span_and_no_pipe_is_fine() -> None:
    text = REQUIREMENTS_TEXT.replace("| src:1.2 | không liên quan |", "| src:1.2 | `a b` không liên quan |")
    assert problems(REQUIREMENTS, text) == []


def test_strange_content_in_head() -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT.replace("# Open questions\n", "# Open questions\nlời dẫn\n"))
    assert p.line == 2


def test_unclosed_code_block_reported() -> None:
    found = problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n```\nchưa đóng\n")
    assert [p.line for p in found] == [11]


def test_problem_str() -> None:
    assert str(Problem("a.md", 3, "lỗi")) == "a.md:3: lỗi"


# --- skeletons -------------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", [WORK_ITEM, SOURCE, REQUIREMENTS, OPEN_QUESTIONS], ids=lambda s: s.kind)
def test_skeleton_fails_only_on_todo(spec: FileSpec) -> None:
    found = problems(spec, skeleton(spec))
    assert found, "skeleton must not pass before it is filled"
    assert all("TODO" in p.message for p in found), found


@pytest.mark.parametrize("spec", [WORK_ITEM, SOURCE, REQUIREMENTS, OPEN_QUESTIONS], ids=lambda s: s.kind)
def test_skeleton_passes_the_secret_scan(spec: FileSpec) -> None:
    assert scan_secrets(skeleton(spec)) == []


def fill(text: str, values: Dict[str, Optional[str]]) -> str:
    """Fill a skeleton: chosen fields get a value or go, every other TODO becomes plain text."""
    out = []
    for line in text.split("\n"):
        m = re.match(r"- ([A-Za-z ]+): TODO", line)
        if m and m.group(1) in values:
            value = values[m.group(1)]
            if value is None:
                continue
            line = "- %s: %s" % (m.group(1), value)
        out.append(line.replace("TODO", "chữ"))
    return "\n".join(out)


def test_filled_requirements_skeleton_passes() -> None:
    text = fill(
        skeleton(REQUIREMENTS),
        {"Proposed risk": "normal", "Kind": None, "Caused by earlier change": "no"},
    )
    assert problems(REQUIREMENTS, text) == []


def test_filled_open_questions_skeleton_passes() -> None:
    text = fill(skeleton(OPEN_QUESTIONS), {"Level": "blocking", "Abuse case": "no"})
    assert problems(OPEN_QUESTIONS, text) == []


def test_skeleton_names_the_choices() -> None:
    assert "- Level: TODO (blocking, review-blocking, non-blocking)" in skeleton(OPEN_QUESTIONS)
    assert "- Durable: no\n" in skeleton(REQUIREMENTS)  # a human field starts at its default


def test_spec_for_paths() -> None:
    assert spec_for("work-item.md") is WORK_ITEM
    assert spec_for("sources/12.md") is SOURCE
    assert spec_for("requirements.md") is REQUIREMENTS
    assert spec_for("open-questions.md") is OPEN_QUESTIONS
    assert spec_for("sources/x.md") is None
    assert spec_for("design.md") is DESIGN and spec_for("task-plan.md") is TASK_PLAN
    assert spec_for("change.md") is CHANGE


def test_digest_of_part_is_of_its_text() -> None:
    doc, _ = parse(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT, "f.md")
    assert doc.parts["head"] == digest("# Open questions\n")


# --- fix round 1 -----------------------------------------------------------------------------------


def test_todo_glued_to_a_word_is_still_checked_against_the_set() -> None:
    found = problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT.replace("Level: blocking", "Level: TODOurgent"))
    assert [(p.line, "Level" in p.message) for p in found] == [(4, True)]


@pytest.mark.parametrize(
    "line",
    ["[//]: # (ẩn)", "[ghi chú]: http://x.invalid", "   [a]: <b>", "- [a]: b"],
)
def test_link_reference_definition_hides_text(line: str) -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + line + "\n")
    assert p.line == 11 and "liên kết" in p.message


def test_link_reference_definition_in_source_quote() -> None:
    p = only(SOURCE, SOURCE_TEXT.replace("> - gạch đầu dòng", "> [//]: # (ẩn)"))
    assert p.line == 9 and "liên kết" in p.message


def test_link_reference_definition_in_code_is_text() -> None:
    assert problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n```\n[a]: b\n```\n") == []


def test_ordinary_brackets_are_not_definitions() -> None:
    assert problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n[a] là ký hiệu: x\n\nxem [a](b)\n") == []


# --- fix round 2 -----------------------------------------------------------------------------------

HIDDEN = [
    ">[//]: # (x)",
    " >[a]: http://x.invalid",
    "> >[a]: http://x.invalid",
    "[//]:\n# (x)",
    '[a\nb]: u "x"',
    '[a\\]b]: u "x"',
    "- mục\n\n    [a]: u",
    "- mục\n  - con\n\n        [a]: u",
    "1) mục\n   [a]: u",
    "```x`y\n[a]: u",
    "```\nx\n  ```\n[a]: u\n```",
]


@pytest.mark.parametrize("snippet", HIDDEN)
def test_link_definition_bypasses_are_caught(snippet: str) -> None:
    found = problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + snippet + "\n")
    assert any("liên kết" in p.message for p in found), found


@pytest.mark.parametrize("snippet", ["[a] là ký hiệu: x", "- [nhãn](http://x.invalid): xem", "xem [a]: b ở giữa dòng"])
def test_brackets_that_hide_nothing(snippet: str) -> None:
    assert problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + snippet + "\n") == []


def test_fence_with_backtick_in_info_is_not_code() -> None:
    from aw.markdown import CodeBlock, lex_blocks

    blocks, _ = lex_blocks("```x`y\n[a]: u\n")
    assert not any(isinstance(b, CodeBlock) for b in blocks)
    blocks, _ = lex_blocks("```python\nx\n```\n")
    assert [type(b).__name__ for b in blocks] == ["CodeBlock"]


# --- fix round 3 -----------------------------------------------------------------------------------

HTML_HIDING = [
    " <div>\n```\n\n[//]: # (x)\n```",
    " <pre>\n```\n</pre>\n[a]: u\n```",
    " <!X\n```\n>\n[//]: # (x)\n```",
    " <div>\n```\n\n<!-- hidden -->\n```",
    " <div hidden>",
    "   </div>",
    "> <span>",
    "- <?php",
    "  <br/>",
]


@pytest.mark.parametrize("snippet", HTML_HIDING)
def test_indented_html_is_reported(snippet: str) -> None:
    found = problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + snippet + "\n")
    assert any("HTML" in p.message for p in found), found


@pytest.mark.parametrize("snippet", ["xem <https://x.invalid>", " <https://x.invalid>", "a < b và c > d", " <3 nhé"])
def test_text_with_angle_brackets_is_fine(snippet: str) -> None:
    assert problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + snippet + "\n") == []


# --- fix round 4: any `<` that may open HTML is refused outside code ---------------------------------

RAW_HTML = [
    " <div\x0c>\n```\n\n[//]: # (x)\n```",
    " <div\x0b>",
    " <div\xa0hidden>",
    "xem <?x S ?>",
    "xem <!X S>",
    "xem <![CDATA[S]]>",
    'xem <a title="S"></a>',
    "xem <span hidden>S</span>",
    "xem <span\nhidden>S</span>",
    "1.<div>",
    "List<String>",
    "xem `x` rồi <b>",
    # spans the renderer pairs differently from a line-by-line reading
    "a `x\n`<b>`",
    '[a](/u "`") <b>`',
    "www.x.invalid/`a <b>`",
    "http://x.invalid/`a <b>`",
    "\\`x <b>`",
    "| a | b |\n|---|---|\n| `x|<b>` | y |",
    "<http://x.invalid`> <b>`",
    # fences the renderer reads differently
    "- a\n  ```\n```\nx\n  ```\n<!-- h\n```",
    "    ```\n<b>\n```",
]


@pytest.mark.parametrize("snippet", RAW_HTML)
def test_raw_html_anywhere_outside_code_is_refused(snippet: str) -> None:
    found = problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + snippet + "\n")
    assert any("HTML" in p.message for p in found), found


VISIBLE_ANGLES = [
    "`List<String>`",
    "xem `<div>` và `<!-- x -->` nhé",
    "``a ` <b>``",
    "- mục `Map<K, V>` (`<T>`)",
    "xem <https://x.invalid/a?b=c> và <ai@x.invalid>",
    "\\<div> và \\\\\\<b>",
    "a < b, c<3, x <= y",
    "```\n<div hidden>\n<!-- x -->\n```",
    "```python\nif a<b>c: pass\n```",
    "[nhãn](http://x.invalid) rồi `<b>` trước",
]


@pytest.mark.parametrize("snippet", VISIBLE_ANGLES)
def test_angles_a_renderer_shows_are_fine(snippet: str) -> None:
    assert problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + snippet + "\n") == []


def test_raw_html_message_points_to_backticks() -> None:
    p = only(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\nkiểu List<String>\n")
    assert p.line == 11 and "HTML" in p.message and "backtick" in p.message


# --- fix round 5 -----------------------------------------------------------------------------------

# a GFM extended autolink takes the backslash into its address, and `<` opens HTML again;
# an autolink exemption must not cover `<?`, `<!` (they open HTML blocks)
ESCAPE_AND_AUTOLINK_BYPASSES = [
    "xem www.x.co\\<!-- S -->",
    "https://x.co/\\<!-- S -->",
    "www.x.co\\<span hidden>S",
    "a\\<b>",
    "<?a@b.co>",
    "<!--x@y.z>",
    "<!X@y.z>",
    "xem <?a@b.co> nhé",
]


@pytest.mark.parametrize("snippet", ESCAPE_AND_AUTOLINK_BYPASSES)
def test_escape_and_autolink_bypasses_are_refused(snippet: str) -> None:
    found = problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + snippet + "\n")
    assert any("HTML" in p.message for p in found), found


@pytest.mark.parametrize("snippet", ["\\<div>", "xem \\<b> và\t\\\\\\<i>", "> \\<b>"])
def test_escape_after_space_is_fine(snippet: str) -> None:
    assert problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + snippet + "\n") == []


@pytest.mark.parametrize("unit", ["x`a`", "`<b>`<", "](`", "\\<a ", "<a:b", "`a``b`", "a<b`c`"])
def test_long_line_is_read_in_linear_time(unit: str) -> None:
    import time

    line = unit * (80000 // len(unit))
    start = time.perf_counter()
    problems(OPEN_QUESTIONS, OPEN_QUESTIONS_TEXT + "\n" + line + "\n")
    assert time.perf_counter() - start < 2.0


@pytest.mark.parametrize("digits", [10, 5000])
def test_an_item_number_too_long_is_a_problem(digits: int) -> None:
    text = "# Work item\n- Job type: feature\n- Base: none\n- Target: main\n\n## NOTICE-%s\n- Paragraph: src:1.1\n\nx\n"
    doc, problems = parse(WORK_ITEM, text % ("9" * digits), "work-item.md")
    assert doc.items == [] and any(p.line == 6 and "quá dài" in p.message for p in problems)


def test_design_reads_lettered_options_and_optional_parts() -> None:
    doc, problems = parse(DESIGN, DESIGN_TEXT, "design.md")
    assert problems == []
    item = doc.item("DEC-1")
    assert item is not None and list(item.subsections) == ["Problem", "Option A", "Option B"]
    assert render(doc) == normalise_str(DESIGN_TEXT)


def test_design_refuses_an_unknown_subsection() -> None:
    for bad in ("### Option bb", "### Option", "### Options A"):
        _, problems = parse(DESIGN, DESIGN_TEXT.replace("### Option B", bad), "design.md")
        assert any("mục con lạ" in p.message for p in problems), bad


def test_design_with_only_decisions_is_well_formed() -> None:
    text = DESIGN_TEXT.split("## DES-1")[0]
    assert parse(DESIGN, text, "design.md")[1] == []


def test_design_decision_needs_its_problem() -> None:
    _, problems = parse(DESIGN, DESIGN_TEXT.replace("### Problem", "### Critique"), "design.md")
    assert any("thiếu mục con `### Problem`" in p.message for p in problems)


def test_task_plan_reads_and_renders() -> None:
    doc, problems = parse(TASK_PLAN, TASK_PLAN_TEXT, "task-plan.md")
    assert problems == [] and render(doc) == normalise_str(TASK_PLAN_TEXT)


def test_design_and_task_plan_skeletons_report_only_their_blanks() -> None:
    for spec in (DESIGN, TASK_PLAN):
        _, problems = parse(spec, skeleton(spec), spec.kind)
        assert problems and all("TODO" in p.message for p in problems), problems
    assert "### Option A" in skeleton(DESIGN) and "Critique" not in skeleton(DESIGN)
    assert "- Durable: no" in skeleton(DESIGN)


def test_change_reads_and_renders() -> None:
    assert spec_for("change.md") is CHANGE
    doc, problems = parse(CHANGE, CHANGE_TEXT, "change.md")
    assert problems == [] and render(doc) == normalise_str(CHANGE_TEXT)
    text = CHANGE_ROWS(Outside_plan=[["src/b c.py", "TSK-1", "cấu hình"]], Tests=[["REQ-1", "test:tests/t.py::test_a"]])
    doc, problems = parse(CHANGE, text, "change.md")
    assert problems == [] and doc.tables["Outside plan"] == [{"File": "src/b c.py", "Task": "TSK-1", "Reason": "cấu hình"}]


def test_change_wrong_columns_are_reported() -> None:
    _, problems = parse(CHANGE, CHANGE_TEXT.replace("| File | Task | Reason |", "| File | Reason |"), "change.md")
    assert any("Outside plan" in p.message for p in problems)
