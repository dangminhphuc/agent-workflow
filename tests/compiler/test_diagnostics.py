from __future__ import annotations

from aw_compiler.codes import CODES
from aw_compiler.diagnostics import diag, format_diag, has_errors, sort_diags


def test_format_error() -> None:
    d = diag("S012", "interface/stages/03-breakdown.md", 12, detail="thiếu Rule")
    assert format_diag(d) == "interface/stages/03-breakdown.md:12: error S012: " + d.message


def test_format_warning() -> None:
    assert format_diag(diag("W001", "a.md", 3)).startswith("a.md:3: warning W001: ")


def test_sort_by_path_line_code() -> None:
    ds = [diag("X001", "b.md", 1), diag("S012", "a.md", 9), diag("P001", "a.md", 9)]
    assert [(d.path, d.line, d.code) for d in sort_diags(ds)] == [
        ("a.md", 9, "P001"),
        ("a.md", 9, "S012"),
        ("b.md", 1, "X001"),
    ]


def test_has_errors_ignores_warnings() -> None:
    assert not has_errors([diag("W001", "a.md", 1)])
    assert has_errors([diag("W001", "a.md", 1), diag("P001", "a.md", 1)])


def test_extra_and_missing_kw_ok() -> None:
    assert diag("P001", "a.md", 1, unused="x").code == "P001"
    assert "{" not in diag("S012", "a.md", 1).message


def test_codes_table_complete() -> None:
    expected = {"P001","P002","P003","P010","P011","P012","P013","P014","P015","S001","S002","S010","S011","S012","S013",
                "I001","I002","I003","I010","I011","J001","J002","J010","J011","J012","J013","J020",
                "O001","O002","O003","O004","X001","X002","X003","X004","X005","X010","X011","X012","X013","X014",
                "G001","W001","W002","W003","W004"}
    assert set(CODES) == expected
    assert all(CODES[c][0] == "warning" for c in expected if c.startswith("W"))
    assert all(CODES[c][0] == "error" for c in expected if not c.startswith("W"))


def test_trailing_colon_stripped_when_detail_omitted() -> None:
    assert not diag("P001", "a.md", 1).message.endswith((":", " "))
    assert diag("P001", "a.md", 1, detail="x").message.endswith(": x")
