from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Set, Tuple

from conftest import codes_at, mutate

from aw_compiler.diagnostics import Diagnostic
from aw_compiler.model import JobTypesFile
from aw_compiler.parse_job_types import parse_job_types

REL = "job-types.md"


def parse(root: Path) -> Tuple[Optional[JobTypesFile], List[Diagnostic]]:
    return parse_job_types("interface/" + REL, (root / REL).read_text(encoding="utf-8"))


def at(root: Path) -> Set[Tuple[str, int]]:
    return {(c, line) for c, p, line in codes_at(parse(root)[1]) if p == REL}


def test_fixture_job_types_parse_clean(minimal_root: Path) -> None:
    jt, diags = parse(minimal_root)
    assert diags == []
    assert jt is not None
    assert jt.path == "interface/" + REL
    assert jt.intro.startswith("Loại việc quyết định") and jt.intro.endswith("thì luôn chạy.")
    assert jt.text == (minimal_root / REL).read_text(encoding="utf-8")
    (t0,) = jt.types
    assert (t0.id, t0.line) == ("quick", 9)
    assert t0.definition.startswith("Việc nhỏ")
    assert t0.optional == ("start",)
    assert t0.skipped == ()
    assert t0.raw_cells[0] == "`quick`"
    assert jt.added_intro.startswith("Artifact thêm") and jt.added_intro.endswith("tạo ra nó.")
    (a0,) = jt.added
    assert (a0.job_type, a0.artifact, a0.produced_by, a0.line) == ("quick", "extra-evidence", "start", 16)
    assert a0.consumed_by == ("finish",)
    assert a0.description == "bằng chứng thêm do máy ghi"
    assert a0.raw_cells[1] == "extra-evidence"
    assert [w.line for w in jt.why] == [19, 20]


def test_why_bullets_are_plain(minimal_root: Path) -> None:
    jt, diags = parse(minimal_root)
    assert diags == [] and jt is not None
    assert jt.why[0].text.startswith("`quick`: ")


def test_added_section_paragraph_right_after_heading(minimal_root: Path) -> None:
    jt, diags = parse(minimal_root)
    assert diags == [] and jt is not None
    assert jt.added_intro.startswith("Artifact thêm")  # line 12, directly under line 11's heading


def test_job_types_wrong_columns(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "| Job type | Definition ", "| Loại     | Definition ")
    jt, _ = parse(minimal_root)
    assert jt is None
    assert ("P014", 7) in at(minimal_root)


def test_added_wrong_columns(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "| Produced by |", "| Made by     |")
    assert ("P014", 14) in at(minimal_root)


def test_added_missing_prose(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        REL,
        "Artifact thêm của job type đều do máy ghi, Approval `no`, và không ghi ở bảng Output của stage tạo ra nó.\n\n",
        "",
    )
    assert ("P013", 11) in at(minimal_root)


def test_added_missing_table(minimal_root: Path) -> None:
    text = (minimal_root / REL).read_text(encoding="utf-8")
    start = text.index("| Job type | Artifact")
    end = text.index("## Why")
    (minimal_root / REL).write_text(text[:start] + text[end:], encoding="utf-8")
    assert ("P013", 11) in at(minimal_root)


def test_paragraph_after_added_table(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "## Why\n", "Thêm một đoạn.\n\n## Why\n")
    assert ("P015", 18) in at(minimal_root)


def test_paragraph_in_why(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "## Why\n", "## Why\nĐoạn văn.\n\n")
    assert ("P015", 19) in at(minimal_root)


def test_missing_section(minimal_root: Path) -> None:
    text = (minimal_root / REL).read_text(encoding="utf-8")
    (minimal_root / REL).write_text(text[: text.index("## Why")], encoding="utf-8")
    jt, _ = parse(minimal_root)
    assert jt is None
    assert ("P010", 1) in at(minimal_root)


def test_section_order(minimal_root: Path) -> None:
    text = (minimal_root / REL).read_text(encoding="utf-8")
    i, j = text.index("## Added artifacts"), text.index("## Why")
    (minimal_root / REL).write_text(text[:i] + text[j:] + "\n" + text[i:j], encoding="utf-8")
    assert "P012" in {c for c, _ in at(minimal_root)}


def test_extra_section(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "## Why\n", "## Ghi chú\nĐoạn.\n\n## Why\n")
    assert ("P011", 18) in at(minimal_root)


def test_wrong_title(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "# Job types\n\nLoại", "# Loại việc\n\nLoại")
    assert {("P011", 1), ("P010", 1)} <= at(minimal_root)


def test_code_block_in_intro(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "thì luôn chạy.\n", "thì luôn chạy.\n\n```\nx\n```\n")
    assert ("P015", 6) in at(minimal_root)


def test_real_job_types_parse_clean() -> None:
    path = Path(__file__).resolve().parents[2] / "interface" / REL
    jt, diags = parse_job_types("interface/" + REL, path.read_text(encoding="utf-8"))
    assert diags == []
    assert jt is not None
    assert [t.id for t in jt.types] == ["feature", "bugfix", "refactor", "perf", "chore"]
    assert jt.types[4].skipped == ("design",)
    assert "**Mã production**" in jt.intro
    assert [a.artifact for a in jt.added] == ["reproduction-evidence", "performance-evidence"]
    assert len(jt.why) == 6


def test_job_types_table_without_rows(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        REL,
        "| `quick`  | Việc nhỏ, người duyệt được phép bỏ bước nhận việc riêng. | start    | —       |\n",
        "",
    )
    jt, _ = parse(minimal_root)
    assert jt is None
    assert ("P013", 7) in at(minimal_root)


def test_added_artifacts_table_without_rows_ok(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        REL,
        "| `quick`  | extra-evidence | start       | finish      | bằng chứng thêm do máy ghi     |\n",
        "",
    )
    jt, diags = parse(minimal_root)
    assert diags == [] and jt is not None
    assert jt.added == ()
