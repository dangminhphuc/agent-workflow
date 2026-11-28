from __future__ import annotations

from pathlib import Path
from typing import List

from conftest import codes_at, mutate

from aw_compiler.checks import run_checks
from aw_compiler.diagnostics import Diagnostic, format_diag, has_errors
from aw_compiler.load import load_interface

REPO = Path(__file__).resolve().parents[2]

START = "stages/00-start.md"
FINISH = "stages/01-finish.md"
INV = "invariants.md"
JT = "job-types.md"

CODES = {"W001", "W002", "W003", "W004"}


def check(root: Path) -> List[Diagnostic]:
    itf, diags = load_interface(root, display_root="interface")
    assert itf is not None, diags
    return run_checks(itf)


def warnings(root: Path) -> List[Diagnostic]:
    return [d for d in check(root) if d.code in CODES]


def test_minimal_has_no_length_warnings(minimal_root: Path) -> None:
    # start's Definition has exactly 2 sentences: the limit itself is allowed
    assert warnings(minimal_root) == []


def test_definition_three_sentences(minimal_root: Path) -> None:
    mutate(minimal_root, START, "phải làm gì.", "phải làm gì. Câu thứ ba.")
    assert ("W001", START, 4) in codes_at(check(minimal_root))


def test_definition_dots_in_backticks_not_counted(minimal_root: Path) -> None:
    mutate(minimal_root, START, "ghi lại thành `brief`", "ghi lại thành `a. b. c. d`")
    assert warnings(minimal_root) == []


def test_job_type_definition_not_checked(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "bước nhận việc riêng. |", "bước nhận việc riêng. Hai. Ba. |")
    assert warnings(minimal_root) == []


def test_fail_example_two_lines(minimal_root: Path) -> None:
    mutate(minimal_root, START, "khi người duyệt chưa", "khi người duyệt\n  chưa")
    assert ("W002", START, 23) in codes_at(check(minimal_root))


def test_pass_example_two_lines(minimal_root: Path) -> None:
    mutate(minimal_root, START, "người duyệt đọc mô tả, ghi", "người duyệt đọc mô tả,\n  ghi")
    assert ("W002", START, 24) in codes_at(check(minimal_root))


def test_invariant_fail_example_two_lines(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "xác nhận, và `finish`", "xác nhận,\n  và `finish`")
    assert ("W002", INV, 15) in codes_at(check(minimal_root))


def test_other_field_two_lines_allowed(minimal_root: Path) -> None:
    mutate(minimal_root, START, "xác nhận nó nói", "xác nhận\n  nó nói")
    assert warnings(minimal_root) == []


def _bullets(prefix: str, count: int) -> str:
    return "".join("\n- %s lựa chọn %d." % (prefix, n) for n in range(count))


def test_rationale_six_bullets(minimal_root: Path) -> None:
    # 2 bullets at lines 37-38, 4 more → the 6th is at line 42
    last = "mà trông như nguồn."
    mutate(minimal_root, START, last, last + _bullets("Đã loại:", 4))
    assert ("W003", START, 42) in codes_at(check(minimal_root))


def test_not_in_stage_six_bullets(minimal_root: Path) -> None:
    # 2 bullets at lines 33-34, 5 more: one warning, on the 6th bullet (line 38)
    last = "ngoài quy trình."
    mutate(minimal_root, START, last, last + _bullets("Không", 5))
    assert [(d.code, d.line) for d in warnings(minimal_root)] == [("W003", 38)]


def test_five_bullets_allowed(minimal_root: Path) -> None:
    last = "ngoài quy trình."
    mutate(minimal_root, START, last, last + _bullets("Không", 3))
    assert warnings(minimal_root) == []


def test_why_two_sentences(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "đúng nội dung đó.", "đúng nội dung đó. Câu nữa.")
    assert ("W004", INV, 16) in codes_at(check(minimal_root))


def test_warnings_only_exit_clean(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "đúng nội dung đó.", "đúng nội dung đó. Câu nữa.")
    diags = check(minimal_root)
    assert [d.severity for d in diags] == ["warning"]
    assert not has_errors(diags)


def test_real_interface_no_errors() -> None:
    itf, diags = load_interface(REPO / "interface", display_root="interface")
    assert itf is not None, diags
    found = diags + run_checks(itf)
    assert not has_errors(found), [format_diag(d) for d in found]
