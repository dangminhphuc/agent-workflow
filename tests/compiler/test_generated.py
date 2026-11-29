from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List

import pytest

from conftest import codes_at, mutate

from aw_compiler.checks import check_generated
from aw_compiler.generated import HEADER, render_overview
from aw_compiler.load import load_interface
from aw_compiler.model import Interface

GEN = "generated/overview.md"
SECTIONS = [
    "## Stage × artifact",
    "## Job type × stage",
    "## Khi nào mỗi stage xong",
    "## Invariant × stage",
]


def load(root: Path) -> Interface:
    itf, diags = load_interface(root, display_root="interface")
    assert itf is not None, diags
    return itf


def cells(line: str) -> List[str]:
    return [c.strip() for c in line.strip()[1:-1].split("|")]


def table(text: str, heading: str) -> Dict[str, Dict[str, str]]:
    """Rows of the first table under `heading`: first cell → {column header: cell}."""
    lines = text.split("\n")
    i = lines.index(heading) + 1
    while not lines[i].startswith("|"):
        i += 1
    header = cells(lines[i])
    assert set(cells(lines[i + 1])) <= {"---"}, lines[i + 1]
    out: Dict[str, Dict[str, str]] = {}
    i += 2
    while i < len(lines) and lines[i].startswith("|"):
        row = cells(lines[i])
        assert len(row) == len(header), lines[i]
        out[row[0]] = dict(zip(header, row))
        i += 1
    return out


def write_generated(root: Path, text: str) -> None:
    path = root / GEN
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def test_header_first_line(minimal_root: Path) -> None:
    text = render_overview(load(minimal_root))
    assert text.split("\n")[0] == HEADER
    assert HEADER == (
        "<!-- Sinh tự động bởi aw_compiler — đừng sửa tay. Sửa file trong interface/ rồi chạy generate. -->"
    )
    positions = [text.split("\n").index(h) for h in SECTIONS]
    assert positions == sorted(positions)
    assert [ln for ln in text.split("\n") if ln.startswith("#")] == SECTIONS
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "\r" not in text


def test_stage_artifact_cells(minimal_root: Path) -> None:
    rows = table(render_overview(load(minimal_root)), "## Stage × artifact")
    # rows by creating stage: extra-evidence is created at start
    assert list(rows) == ["`brief`", "`extra-evidence` (`quick`)", "`result`"]
    assert rows["`brief`"]["`start`"] == "tạo"
    assert rows["`brief`"]["`finish`"] == "đọc"
    assert rows["`result`"]["`start`"] == "đọc?"
    assert rows["`result`"]["`finish`"] == "tạo"
    assert rows["`extra-evidence` (`quick`)"]["`start`"] == "tạo"
    assert rows["`extra-evidence` (`quick`)"]["`finish`"] == "đọc?"


def test_job_type_cells(minimal_root: Path) -> None:
    rows = table(render_overview(load(minimal_root)), "## Job type × stage")
    assert rows["`quick`"]["`start`"] == "tuỳ chọn"
    assert rows["`quick`"]["`finish`"] == "chạy"


def test_job_type_skipped(minimal_root: Path) -> None:
    mutate(minimal_root, "job-types.md", "| start    | —       |", "| —        | start   |")
    rows = table(render_overview(load(minimal_root)), "## Job type × stage")
    assert rows["`quick`"]["`start`"] == "bỏ"


def test_invariant_cells(minimal_root: Path) -> None:
    rows = table(render_overview(load(minimal_root)), "## Invariant × stage")
    (key,) = rows
    assert key.startswith("`INV-001`")
    assert rows[key]["`start`"] == "báo"
    assert rows[key]["`finish`"] == "chặn"
    assert rows[key]["Only for"] == "`quick`"


def test_invariant_all_and_no_only_for(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "- Checked at: finish\n- Warned from: start\n- Only for: quick\n",
           "- Checked at: all\n")
    rows = table(render_overview(load(minimal_root)), "## Invariant × stage")
    (row,) = rows.values()
    assert row["`start`"] == "chặn" and row["`finish`"] == "chặn"
    assert row["Only for"] == "—"


def test_completion_section(minimal_root: Path) -> None:
    rows = table(render_overview(load(minimal_root)), "## Khi nào mỗi stage xong")
    assert list(rows) == ["`start`", "`finish`"]
    start, finish = rows["`start`"], rows["`finish`"]
    assert start["Người"] == "`CAP-start-01`"
    assert start["Máy"] == "`CAP-start-02`"
    assert start["Agent"] == "—"
    assert start["Artifact cần duyệt"] == "`brief`"
    assert start["Invariant được báo sớm"] == "`INV-001` (`quick`)"
    assert start["Invariant phải đúng"] == "—"
    assert finish["Agent"] == "`CAP-finish-01`"
    assert finish["Invariant phải đúng"] == "`INV-001` (`quick`)"
    assert finish["Artifact cần duyệt"] == "—"


def test_completion_unrestricted_invariant_unmarked(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "- Only for: quick\n", "")
    rows = table(render_overview(load(minimal_root)), "## Khi nào mỗi stage xong")
    assert rows["`start`"]["Invariant được báo sớm"] == "`INV-001`"
    assert rows["`finish`"]["Invariant phải đúng"] == "`INV-001`"


def test_pipe_and_newline_escaped(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "Artifact đã duyệt không bị sửa", "A | B")
    text = render_overview(load(minimal_root))
    rows = table(text.replace("\\|", "¦"), "## Invariant × stage")
    (key,) = rows
    assert "A ¦ B" in key


def test_render_deterministic(minimal_root: Path) -> None:
    assert render_overview(load(minimal_root)) == render_overview(load(minimal_root))


def test_generated_missing(minimal_root: Path) -> None:
    diags = check_generated(load(minimal_root), minimal_root)
    assert ("G001", GEN, 1) in codes_at(diags)
    assert diags[0].path == "interface/" + GEN


def test_generated_stale(minimal_root: Path) -> None:
    itf = load(minimal_root)
    write_generated(minimal_root, render_overview(itf) + "x")
    assert ("G001", GEN, 1) in codes_at(check_generated(itf, minimal_root))


@pytest.mark.parametrize(
    "change",
    [
        lambda t: t.replace("\n", "\r\n"),
        lambda t: "\ufeff" + t,
        lambda t: "\ufeff" + t.replace("\n", "\r\n"),
    ],
    ids=["crlf", "bom", "bom-crlf"],
)
def test_generated_crlf_bom_not_stale(minimal_root: Path, change: Callable[[str], str]) -> None:
    """Controller ruling (spec §11): the generated page is read normalised like every input,
    so a checkout that turned it into CRLF or added a BOM is not G001. (Replaces the earlier
    test that treated CRLF as stale.)"""
    itf = load(minimal_root)
    write_generated(minimal_root, change(render_overview(itf)))
    assert check_generated(itf, minimal_root) == []


def test_generated_real_change_still_stale(minimal_root: Path) -> None:
    itf = load(minimal_root)
    write_generated(minimal_root, render_overview(itf).replace("\n", "\r\n", 3) + "x\r\n")
    assert ("G001", GEN, 1) in codes_at(check_generated(itf, minimal_root))


def test_generated_not_utf8(minimal_root: Path) -> None:
    itf = load(minimal_root)
    path = minimal_root / GEN
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\xff\xfe")
    assert ("G001", GEN, 1) in codes_at(check_generated(itf, minimal_root))


def test_generated_fresh_ok(minimal_root: Path) -> None:
    itf = load(minimal_root)
    write_generated(minimal_root, render_overview(itf))
    assert check_generated(itf, minimal_root) == []
    # the generated file is allowed by load (no P002)
    _, diags = load_interface(minimal_root, display_root="interface")
    assert not [d for d in diags if d.code == "P002"]


def test_completion_legend_explains_only_for(minimal_root: Path) -> None:
    lines = render_overview(load(minimal_root)).split("\n")
    legend = lines[lines.index("## Khi nào mỗi stage xong") + 2]
    assert "Hậu tố sau mã invariant, như (`bugfix`): invariant chỉ áp cho job type đó (Only for)." in legend
