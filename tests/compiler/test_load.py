from __future__ import annotations

import shutil
from pathlib import Path
from typing import List, Optional, Tuple

from conftest import codes_at, mutate

from aw_compiler.diagnostics import Diagnostic
from aw_compiler.load import load_interface
from aw_compiler.model import Interface

REPO = Path(__file__).resolve().parents[2]


def load(root: Path) -> Tuple[Optional[Interface], List[Diagnostic]]:
    return load_interface(root, display_root="interface")


def test_load_minimal_clean(minimal_root: Path) -> None:
    itf, diags = load(minimal_root)
    assert diags == []
    assert itf is not None
    assert itf.root == "interface"
    assert [(s.id, s.order, s.path) for s in itf.stages] == [
        ("start", 0, "interface/stages/00-start.md"),
        ("finish", 1, "interface/stages/01-finish.md"),
    ]
    assert itf.invariants.path == "interface/invariants.md"
    assert itf.job_types.path == "interface/job-types.md"
    assert itf.overview.path == "interface/overview.md"


def test_real_interface_loads_clean() -> None:
    itf, diags = load(REPO / "interface")
    assert diags == []
    assert itf is not None
    assert len(itf.stages) == len(list((REPO / "interface" / "stages").glob("*.md")))


def test_stray_file(minimal_root: Path) -> None:
    (minimal_root / "notes.md").write_text("ghi chú\n", encoding="utf-8")
    _, diags = load(minimal_root)
    assert ("P002", "notes.md", 1) in codes_at(diags)


def test_stray_files_in_subdirs(minimal_root: Path) -> None:
    (minimal_root / "stages" / "notes.txt").write_text("x\n", encoding="utf-8")
    (minimal_root / "stages" / "sub").mkdir()
    (minimal_root / "stages" / "sub" / "02-x.md").write_text("x\n", encoding="utf-8")
    (minimal_root / "generated").mkdir()
    (minimal_root / "generated" / "other.md").write_text("x\n", encoding="utf-8")
    _, diags = load(minimal_root)
    found = codes_at(diags)
    assert ("P002", "stages/notes.txt", 1) in found
    assert ("P002", "stages/sub/02-x.md", 1) in found
    assert ("P002", "generated/other.md", 1) in found


def test_generated_allowed(minimal_root: Path) -> None:
    (minimal_root / "generated").mkdir()
    (minimal_root / "generated" / "overview.md").write_text("# bảng tra\n", encoding="utf-8")
    itf, diags = load(minimal_root)
    assert "P002" not in {d.code for d in diags}
    assert diags == [] and itf is not None


def test_stage_number_gap(minimal_root: Path) -> None:
    (minimal_root / "stages" / "01-finish.md").rename(minimal_root / "stages" / "02-finish.md")
    _, diags = load(minimal_root)
    assert ("S002", "stages/02-finish.md", 1) in codes_at(diags)


def test_stage_bad_filename_reported(minimal_root: Path) -> None:
    (minimal_root / "stages" / "01-finish.md").rename(minimal_root / "stages" / "finish.md")
    itf, diags = load(minimal_root)
    assert ("S001", "stages/finish.md", 1) in codes_at(diags)
    assert itf is None


def test_missing_invariants_file(minimal_root: Path) -> None:
    (minimal_root / "invariants.md").unlink()
    itf, diags = load(minimal_root)
    assert ("P010", "invariants.md", 1) in codes_at(diags)
    assert itf is None


def test_empty_stages_dir(minimal_root: Path) -> None:
    for p in (minimal_root / "stages").iterdir():
        p.unlink()
    itf, diags = load(minimal_root)
    assert ("P010", "stages", 1) in codes_at(diags)
    assert itf is None


def test_missing_root(tmp_path: Path) -> None:
    itf, diags = load(tmp_path / "interface")
    assert itf is None
    found = codes_at(diags)
    for rel in ("overview.md", "invariants.md", "job-types.md", "stages"):
        assert ("P010", rel, 1) in found


def test_non_utf8_file(minimal_root: Path) -> None:
    (minimal_root / "invariants.md").write_bytes(b"# Invariants\n\n\xff\xfe\n")
    itf, diags = load(minimal_root)
    assert itf is None
    assert ("P001", "invariants.md", 1) in codes_at(diags)


def test_duplicate_cap_still_built(minimal_root: Path) -> None:
    mutate(minimal_root, "stages/00-start.md", "### CAP-start-02", "### CAP-start-01")
    itf, diags = load(minimal_root)
    assert "S011" not in {d.code for d in diags}
    assert itf is not None


def test_errors_in_two_files_both_reported(minimal_root: Path) -> None:
    mutate(minimal_root, "overview.md", "## Giá trị", "## Values")
    mutate(minimal_root, "stages/00-start.md", "- Judged by: machine\n", "")
    itf, diags = load(minimal_root)
    assert itf is None
    found = codes_at(diags)
    assert ("P010", "overview.md", 1) in found
    assert ("S012", "stages/00-start.md", 26) in found


def test_display_root_used_verbatim(tmp_path: Path) -> None:
    root = tmp_path / "elsewhere"
    shutil.copytree(REPO / "tests" / "compiler" / "fixtures" / "minimal", root)
    itf, diags = load_interface(root, display_root="x/y")
    assert diags == [] and itf is not None
    assert itf.stages[0].path == "x/y/stages/00-start.md"
