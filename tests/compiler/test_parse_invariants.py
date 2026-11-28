from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Set, Tuple

from conftest import codes_at, mutate

from aw_compiler.diagnostics import Diagnostic
from aw_compiler.model import InvariantsFile
from aw_compiler.parse_invariants import parse_invariants

REL = "invariants.md"


def parse(root: Path) -> Tuple[Optional[InvariantsFile], List[Diagnostic]]:
    return parse_invariants("interface/" + REL, (root / REL).read_text(encoding="utf-8"))


def at(root: Path) -> Set[Tuple[str, int]]:
    return {(c, line) for c, p, line in codes_at(parse(root)[1]) if p == REL}


INV_002 = """
### INV-002 — Luật thứ hai
- Rule: điều thứ hai.
- Checked at: start
- Fail example: ví dụ.
- Why: lý do.
"""


def test_fixture_invariants_parse_clean(minimal_root: Path) -> None:
    inv, diags = parse(minimal_root)
    assert diags == []
    assert inv is not None
    assert inv.path == "interface/" + REL
    assert inv.intro.startswith("- **") and inv.intro.endswith("vì sao cần.")
    assert inv.text == (minimal_root / REL).read_text(encoding="utf-8")
    (i0,) = inv.invariants
    assert (i0.id, i0.line) == ("INV-001", 10)
    assert i0.name == "Artifact đã duyệt không bị sửa sau khi duyệt"
    assert i0.rule.startswith("mọi artifact ghi Approval")
    assert i0.checked_at == ("finish",)
    assert i0.warned_from == "start"
    assert i0.only_for == ("quick",)
    assert i0.fail_example.startswith("`brief` bị sửa")
    assert i0.why.startswith("người duyệt")
    assert [(f.name, f.line) for f in i0.fields][-1] == ("Why", 16)


def test_optional_fields_absent(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "- Warned from: start\n- Only for: quick\n", "")
    inv, diags = parse(minimal_root)
    assert diags == [] and inv is not None
    assert inv.invariants[0].warned_from is None
    assert inv.invariants[0].only_for == ()


def test_inv_heading_bad(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "### INV-001 —", "### INV-01 —")
    inv, _ = parse(minimal_root)
    assert inv is None
    assert ("I001", 10) in at(minimal_root)


def test_inv_heading_bad_body_still_checked(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "### INV-001 —", "### INV-1 —")
    mutate(minimal_root, REL, "- Why: người", "- Lý do: người")
    assert {("I001", 10), ("I003", 16)} <= at(minimal_root)


def test_inv_number_not_increasing(minimal_root: Path) -> None:
    path = minimal_root / REL
    path.write_text(
        path.read_text(encoding="utf-8").replace("### INV-001", "### INV-003") + INV_002,
        encoding="utf-8",
    )
    inv, _ = parse(minimal_root)
    assert ("I002", 18) in at(minimal_root)
    assert inv is not None  # I002 still builds the model
    assert [i.id for i in inv.invariants] == ["INV-003", "INV-002"]


def test_inv_field_order(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        REL,
        "- Checked at: finish\n- Warned from: start\n",
        "- Warned from: start\n- Checked at: finish\n",
    )
    inv, _ = parse(minimal_root)
    assert ("I003", 13) in at(minimal_root)
    assert inv is not None


def test_inv_field_missing_why(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "- Why: người duyệt một nội dung thì stage sau phải dùng đúng nội dung đó.\n", "")
    inv, _ = parse(minimal_root)
    assert ("I003", 10) in at(minimal_root)
    assert inv is not None and inv.invariants[0].why == ""


def test_inv_field_duplicate(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "- Only for: quick\n", "- Only for: quick\n- Only for: quick\n")
    assert ("I003", 15) in at(minimal_root)


def test_inv_unknown_bullet(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "- Only for: quick\n", "- Only for: quick\n- `quick`: ghi chú\n")
    assert ("I003", 15) in at(minimal_root)


def test_paragraph_in_inv_block(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "- Only for: quick\n", "- Only for: quick\n\nGhi chú lẻ.\n\n")
    inv, _ = parse(minimal_root)
    assert inv is None
    assert ("P015", 16) in at(minimal_root)


def test_table_in_intro(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "- **Why** — vì sao cần.\n", "- **Why** — vì sao cần.\n\n| a |\n|---|\n| b |\n")
    assert ("P015", 10) in at(minimal_root)


def test_level2_section_not_allowed(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "### INV-001", "## Thêm\n\n### INV-001")
    inv, _ = parse(minimal_root)
    assert inv is None
    assert ("P011", 10) in at(minimal_root)


def test_missing_title(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "# Invariants\n", "")
    assert ("P010", 1) in at(minimal_root)


def test_wrong_title(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "# Invariants\n", "# Luật\n")
    assert {("P011", 1), ("P010", 1)} <= at(minimal_root)


def test_empty_intro(minimal_root: Path) -> None:
    path = minimal_root / REL
    text = path.read_text(encoding="utf-8")
    path.write_text("# Invariants\n\n" + text[text.index("### INV-001") :], encoding="utf-8")
    assert ("P013", 1) in at(minimal_root)


def test_no_invariant(minimal_root: Path) -> None:
    path = minimal_root / REL
    text = path.read_text(encoding="utf-8")
    path.write_text(text[: text.index("### INV-001")], encoding="utf-8")
    assert ("P010", 1) in at(minimal_root)


def test_content_before_title(minimal_root: Path) -> None:
    mutate(minimal_root, REL, "# Invariants\n", "Lời dẫn.\n\n# Invariants\n")
    assert ("P015", 1) in at(minimal_root)


def test_real_invariants_parse_clean() -> None:
    path = Path(__file__).resolve().parents[2] / "interface" / REL
    inv, diags = parse_invariants("interface/" + REL, path.read_text(encoding="utf-8"))
    assert diags == []
    assert inv is not None
    assert inv.intro.startswith("Luật nối nhiều stage")
    assert len(inv.invariants) == 18
    by_id = {i.id: i for i in inv.invariants}
    assert by_id["INV-009"].only_for == ("refactor", "perf")
    assert by_id["INV-005"].warned_from == "design"
    assert by_id["INV-001"].checked_at == ("all",)
