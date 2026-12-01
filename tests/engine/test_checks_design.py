"""The machine checks of `design` (spec SP4b1 §5.7; `interface/stages/02-design.md`)."""

from __future__ import annotations

from pathlib import Path
from typing import List

import pytest

from aw.checks import Finding, design

from .checks_data import DESIGN, OPTION_B, REQUIREMENTS, codes, context

HIGH = REQUIREMENTS.replace("- Proposed risk: normal", "- Proposed risk: high")
BOUNDARIES = """
## Trust boundaries

### Entry points
- biểu mẫu đăng nhập

### Authorization
none

### Sensitive data
- mật khẩu

### Crossings
- biểu mẫu đăng nhập — kiểm độ dài và giới hạn số lần
"""
HIGH_DESIGN = DESIGN.replace(
    OPTION_B, OPTION_B + "\n### Reason\nCần giữ qua lần khởi động lại.\n\n### Critique\nThêm một lần ghi mỗi lần sai.\n"
) + BOUNDARIES


def edit(old: str, new: str, text: str = DESIGN) -> str:
    assert old in text, old
    return text.replace(old, new, 1)


def said(findings: List[Finding]) -> str:
    return " | ".join(f.message for f in findings)


def run01(tmp_path: Path, text: str, requirements: str = REQUIREMENTS) -> List[Finding]:
    return design.design_01(context(tmp_path, {"design.md": text, "requirements.md": requirements}))


def test_valid_designs_pass(tmp_path: Path) -> None:
    assert run01(tmp_path, DESIGN) == []
    ctx = context(tmp_path, {"design.md": HIGH_DESIGN, "requirements.md": HIGH})
    assert design.design_01(ctx) + design.design_08(ctx) + design.design_09(ctx) == []


def test_01_one_option_and_serving_nothing_fails(tmp_path: Path) -> None:
    found = run01(tmp_path, edit("- Serves: REQ-1", "- Serves: none", edit(OPTION_B, "")))
    assert set(codes(found)) == {"CAP-design-01"}
    assert "ít nhất hai phương án" in said(found) and "không phục vụ yêu cầu nào" in said(found)


def test_01_a_requirement_only_a_decision_serves_fails(tmp_path: Path) -> None:
    found = run01(tmp_path, DESIGN.split("## DES-1")[0])
    assert codes(found) == ["CAP-design-01"] and "`REQ-1`" in said(found) and "phần mô tả" in said(found)


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("- Serves: REQ-1\n- Chosen", "- Serves: REQ-9\n- Chosen", "không giải được"),
        ("- Serves: REQ-1\n- Chosen", "- Serves: DES-1\n- Chosen", "chỉ được phục vụ yêu cầu"),
        ("- Chosen: A", "- Chosen: C", "`Chosen`"),
        ("- Chosen: A", "- Chosen: none", "`Chosen`"),
        ("- `src/app/*.py` — luồng đăng nhập", "luồng đăng nhập ở src/app", "Existing code"),
        ("- `src/app/*.py` — luồng đăng nhập", "- src/app — luồng đăng nhập", "Existing code"),
    ],
)
def test_01_what_it_refuses(tmp_path: Path, old: str, new: str, message: str) -> None:
    found = run01(tmp_path, edit(old, new))
    assert "CAP-design-01" in codes(found) and message in said(found), said(found)


def test_01_an_empty_problem_fails(tmp_path: Path) -> None:
    found = run01(tmp_path, edit("Số lần sai phải sống qua các lần đăng nhập.\n", ""))
    assert codes(found) == ["CAP-design-01"] and "`### Problem`" in said(found), said(found)


def test_01_high_does_not_ask_the_agent_for_a_choice(tmp_path: Path) -> None:
    assert run01(tmp_path, edit("- Chosen: A", "- Chosen: none"), HIGH) == []


def test_01_no_decision_and_no_code_is_fine(tmp_path: Path) -> None:
    text = "# Design\n\n## Existing code\n\nnone\n\n## Knowledge\n\nnone\n\n## DES-1 — Khoá\n- Serves: REQ-1\n\nĐặt cờ khoá.\n"
    assert run01(tmp_path, text) == []
    assert design.code_patterns(context(tmp_path, {"design.md": text}).parsed("design.md").doc) == []  # type: ignore[arg-type]


def test_01_a_missing_design_is_a_finding(tmp_path: Path) -> None:
    assert codes(design.design_01(context(tmp_path))) == ["CAP-design-01"]


def test_code_patterns(tmp_path: Path) -> None:
    doc = context(tmp_path, {"design.md": DESIGN}).parsed("design.md").doc
    assert doc is not None and design.code_patterns(doc) == ["src/app/*.py"]


def test_08_high_decision_without_reason_or_critique_fails(tmp_path: Path) -> None:
    for heading in ("### Reason\nCần giữ qua lần khởi động lại.\n", "### Critique\nThêm một lần ghi mỗi lần sai.\n"):
        ctx = context(tmp_path, {"design.md": edit(heading, "", HIGH_DESIGN), "requirements.md": HIGH})
        found = design.design_08(ctx)
        assert codes(found) == ["CAP-design-08"] and "`DEC-1`" in said(found), heading


@pytest.mark.parametrize(
    "old, new",
    [
        (BOUNDARIES, ""),
        ("### Authorization\nnone\n", ""),
        ("- biểu mẫu đăng nhập — kiểm độ dài và giới hạn số lần", "- biểu mẫu đăng nhập"),
        ("- biểu mẫu đăng nhập — kiểm độ dài và giới hạn số lần", "- biểu mẫu đăng nhập — "),
        ("- biểu mẫu đăng nhập — kiểm độ dài và giới hạn số lần", "biểu mẫu đăng nhập — kiểm độ dài"),
    ],
)
def test_09_what_it_refuses(tmp_path: Path, old: str, new: str) -> None:
    ctx = context(tmp_path, {"design.md": edit(old, new, HIGH_DESIGN), "requirements.md": HIGH})
    assert set(codes(design.design_09(ctx))) == {"CAP-design-09"}


def test_08_and_09_say_nothing_on_a_normal_job(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"design.md": DESIGN})
    assert design.design_08(ctx) == [] and design.design_09(ctx) == []


def test_unreadable_requirements_count_as_high(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"design.md": DESIGN, "requirements.md": "# Requirements\n"})
    assert design.is_high(ctx) and design.design_08(ctx)
