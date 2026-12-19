"""The documents that describe the code say what the code does (CAP-verify-09, kept by a test)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List

from .test_signals_tools import load

ROOT = Path(__file__).resolve().parents[2]  # the files are read where the test tree is, base tree or change


def section(rel: str, heading: str) -> List[str]:
    """The lines of the section of `rel` whose heading text is `heading`, up to the next heading of its level or above."""
    lines = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    start = next(n for n, line in enumerate(lines) if line.lstrip("#").strip() == heading and line.startswith("#"))
    level = len(lines[start]) - len(lines[start].lstrip("#"))
    opening = re.compile(r"#{1,%d} " % level)
    end = next((n for n in range(start + 1, len(lines)) if opening.match(lines[n])), len(lines))
    return lines[start:end]


def blocks(lines: List[str]) -> List[str]:
    """Each bullet and each paragraph of `lines` as one string; its wrapped lines are joined."""
    out: List[str] = []
    for n, line in enumerate(lines):
        if not line.strip():
            continue
        if line.startswith(("- ", "#")) or n == 0 or not lines[n - 1].strip():
            out.append(line.strip())
        else:
            out[-1] += " " + line.strip()
    return out


def test_the_declaration_rules_tell_of_the_way_past_the_gate_after_a_merge() -> None:
    for rel, heading in (
        ("docs/specs/SP3c-repo.md", "5.5 Duyệt lời khai"),
        ("docs/specs/SP4d4-release.md", "5. Engine tự kiểm sha256"),
    ):
        said = [block for block in blocks(section(rel, heading)) if "đã nằm trên nhánh đích" in block]
        assert said, rel
        assert all("`deploy`" in block and "`operate`" in block for block in said), rel


def test_the_key_that_reuses_the_run_at_the_base_is_written_whole() -> None:
    said = [block for block in blocks(section("docs/specs/SP4b2-implement.md", "5.4 Test và lượt trên điểm xuất phát")) if "khóa" in block]
    assert said and any("đầu nhánh việc" in block for block in said)


def test_the_prometheus_sample_no_longer_says_it_was_never_run() -> None:
    module = load("prometheus")
    assert module.__doc__ is not None
    assert "Not run against a real Prometheus" not in module.__doc__ and "D-185" in module.__doc__
