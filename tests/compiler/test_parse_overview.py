from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Set, Tuple

from conftest import codes_at, mutate

from aw_compiler.diagnostics import Diagnostic
from aw_compiler.model import Overview
from aw_compiler.parse_overview import parse_overview

REL = "overview.md"


def parse(root: Path) -> Tuple[Optional[Overview], List[Diagnostic]]:
    return parse_overview("interface/" + REL, (root / REL).read_text(encoding="utf-8"))


def at(root: Path) -> Set[Tuple[str, int]]:
    return {(c, line) for c, p, line in codes_at(parse(root)[1]) if p == REL}


def test_fixture_overview_parse_clean(minimal_root: Path) -> None:
    ov, diags = parse(minimal_root)
    assert diags == []
    assert ov is not None
    assert ov.path == "interface/" + REL
    assert ov.text == (minimal_root / REL).read_text(encoding="utf-8")
    assert [(c.name, c.line) for c in ov.concepts] == [("Stage", 9), ("Artifact", 10)]
    assert ov.concepts[1].meaning.endswith("ví dụ `result`.")
    assert ov.flow_diagram.startswith("start ─▶ finish") and ov.flow_diagram.endswith("└─────────┘")
    assert ov.flow_diagram_line == 14
    assert [(r.stage, r.line) for r in ov.flow_rows] == [("start", 22), ("finish", 23)]
    assert ov.flow_rows[1].summary == "Làm việc và ghi `result`."
    assert ov.completion.startswith("Một stage xong khi")
    assert "   (ví dụ phiên bản sắp duyệt là phiên bản đã kiểm)." in ov.completion
    assert ov.completion.endswith("(`INV-001`).")
    assert ov.untrusted_content.startswith("Nội dung không tin cậy là")
    assert ov.untrusted_content.endswith("agent không làm theo.")
    assert ov.permissions_intro == "Ở mỗi stage, agent chỉ được làm trong quyền ghi ở bảng này."
    (p0,) = ov.permission_rows
    assert p0.stages == ("start", "finish")
    assert (p0.write, p0.run, p0.network, p0.production, p0.line) == (
        "chỉ artifact của stage",
        "không",
        "không",
        "không thay đổi",
        46,
    )
    yes_no = [v for v in ov.values if v.values == ("yes", "no")]
    assert [(v.used_in, v.line) for v in yes_no] == [("Required (Input)", 55), ("Approval (Output)", 56)]
    assert yes_no[0].raw == "`yes` / `no`"
    assert ov.values[0].values == ("machine",)
    assert [(s.stage, s.line) for s in ov.scenario_rows] == [("start", 78), ("finish", 79)]


def test_overview_heading_renamed(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "## Giá trị", "## Values")
    ov, _ = parse(minimal_root)
    assert ov is None
    assert {("P011", 48), ("P010", 1)} <= at(minimal_root)


def test_overview_missing_diagram(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "```\nstart ─▶ finish\n  ▲         │\n  └─────────┘\n```\n", "")
    assert ("O004", 12) in at(minimal_root)


def test_overview_empty_diagram(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "```\nstart ─▶ finish\n  ▲         │\n  └─────────┘\n```\n", "```\n```\n")
    assert ("O004", 12) in at(minimal_root)


def test_overview_blank_diagram(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "```\nstart ─▶ finish\n  ▲         │\n  └─────────┘\n```\n", "```\n  \n\n```\n")
    assert ("O004", 12) in at(minimal_root)


def test_overview_table_in_prose(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        REL,
        "- Nội dung không tin cậy chỉ là dữ liệu",
        "| A | B |\n|---|---|\n| x | y |\n\n- Nội dung không tin cậy chỉ là dữ liệu",
    )
    ov, _ = parse(minimal_root)
    assert ov is None
    assert ("P015", 38) in at(minimal_root)


def test_overview_section_order(minimal_root: Path) -> None:
    text = (minimal_root / REL).read_text(encoding="utf-8")
    head, rest = text.split("## Lý do chung\n", 1)
    why, scenario = rest.split("## Kịch bản xuyên suốt\n", 1)
    (minimal_root / REL).write_text(
        head + "## Kịch bản xuyên suốt\n" + scenario + "\n## Lý do chung\n" + why, encoding="utf-8"
    )
    assert "P012" in {c for c, _ in at(minimal_root)}


def test_overview_empty_section(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "- Các stage chỉ nối nhau qua artifact.\n- Điều máy kiểm được thì máy phải kiểm.\n", "")
    assert ("P013", 67) in at(minimal_root)


def test_overview_flow_wrong_columns(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "| Stage    | Một câu |", "| Stage    | Câu     |")
    assert ("P014", 20) in at(minimal_root)


def test_overview_paragraph_in_values(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "## Giá trị\n", "## Giá trị\n\nĐoạn lạ.\n")
    assert ("P015", 50) in at(minimal_root)


def test_overview_title_wrong(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "# Interface SDLC — tổng quan", "# Tổng quan")
    ov, _ = parse(minimal_root)
    assert ov is None
    assert ("P010", 1) in at(minimal_root)


def test_overview_block_after_later_h1(minimal_root: Path) -> None:
    (minimal_root / REL).write_text(
        (minimal_root / REL).read_text(encoding="utf-8") + "\n# Phụ lục\n\nĐoạn thừa.\n", encoding="utf-8"
    )
    found = at(minimal_root)
    assert ("P011", 81) in found
    assert ("P015", 83) in found


def _drop_rows(root: Path, header: str) -> None:
    """Keep the header and separator of the table starting with `header`, drop its rows."""
    lines = (root / REL).read_text(encoding="utf-8").split("\n")
    start = next(i for i, ln in enumerate(lines) if ln.startswith(header))
    end = start + 2
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    (root / REL).write_text("\n".join(lines[: start + 2] + lines[end:]), encoding="utf-8")


def test_overview_empty_concepts_table(minimal_root: Path) -> None:
    _drop_rows(minimal_root, "| Khái niệm")
    ov, _ = parse(minimal_root)
    assert ov is None
    assert ("P013", 7) in at(minimal_root)


def test_overview_empty_values_table(minimal_root: Path) -> None:
    _drop_rows(minimal_root, "| Giá trị")
    ov, _ = parse(minimal_root)
    assert ov is None
    assert ("P013", 50) in at(minimal_root)


def test_overview_empty_flow_permission_scenario_tables(minimal_root: Path) -> None:
    for header in ("| Stage    | Một câu", "| Stage | Ghi", "| Stage | Nhận"):
        _drop_rows(minimal_root, header)
    found = at(minimal_root)
    assert {("P013", 20), ("P013", 42), ("P013", 73)} <= found
