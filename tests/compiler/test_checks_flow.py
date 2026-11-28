from __future__ import annotations

from pathlib import Path
from typing import List, Set, Tuple

from conftest import codes_at, mutate

from aw_compiler.checks import run_checks
from aw_compiler.diagnostics import Diagnostic
from aw_compiler.load import load_interface

REPO = Path(__file__).resolve().parents[2]

START = "stages/00-start.md"
FINISH = "stages/01-finish.md"
INV = "invariants.md"
JT = "job-types.md"
OV = "overview.md"


def check(root: Path) -> List[Diagnostic]:
    itf, diags = load_interface(root, display_root="interface")
    assert itf is not None, diags
    return run_checks(itf)


def codes(root: Path) -> Set[str]:
    return {d.code for d in check(root)}


# X010, X011


def test_input_never_produced(minimal_root: Path) -> None:
    mutate(minimal_root, START, "| result   | no ", "| ghost    | no ")
    assert ("X010", START, 10) in codes_at(check(minimal_root))


def test_required_input_from_later_stage(minimal_root: Path) -> None:
    mutate(minimal_root, START, "| result   | no ", "| result   | yes")
    assert ("X011", START, 10) in codes_at(check(minimal_root))


def test_required_input_from_same_stage(minimal_root: Path) -> None:
    mutate(minimal_root, START, "| result   | no ", "| brief    | yes")
    assert ("X011", START, 10) in codes_at(check(minimal_root))


def test_optional_input_from_later_stage_ok(minimal_root: Path) -> None:
    assert not codes(minimal_root) & {"X010", "X011"}


# X012, X013, X014


def test_output_without_capability(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        FINISH,
        "| result   | no       | kết quả của việc   |\n",
        "| result   | no       | kết quả của việc   |\n| notes    | no       | ghi chú |\n",
    )
    assert ("X012", FINISH, 16) in codes_at(check(minimal_root))


def test_cap_artifact_not_in_output(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "- Artifact: result", "- Artifact: result, brief")
    assert ("X013", FINISH, 22) in codes_at(check(minimal_root))


def test_approval_yes_without_human(minimal_root: Path) -> None:
    mutate(minimal_root, START, "- Judged by: human", "- Judged by: agent")
    assert ("X014", START, 15) in codes_at(check(minimal_root))


def test_approval_yes_human_with_backticks_ok(minimal_root: Path) -> None:
    mutate(minimal_root, START, "- Judged by: human", "- Judged by: `human`")
    assert check(minimal_root) == []


# I010, I011


def test_warned_after_checked(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "Checked at: finish", "Checked at: start")
    mutate(minimal_root, INV, "Warned from: start", "Warned from: finish")
    assert ("I010", INV, 13) in codes_at(check(minimal_root))


def test_warned_equal_to_checked(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "Warned from: start", "Warned from: finish")
    assert ("I010", INV, 13) in codes_at(check(minimal_root))


def test_warned_with_all(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "Checked at: finish", "Checked at: all")
    assert ("I010", INV, 13) in codes_at(check(minimal_root))


def test_warned_merged_list(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "Warned from: start", "Warned from: start, finish")
    assert ("I010", INV, 13) in codes_at(check(minimal_root))


def test_warned_unknown_stage(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "Warned from: start", "Warned from: nowhere")
    assert ("I010", INV, 13) in codes_at(check(minimal_root))


def test_only_for_unknown(minimal_root: Path) -> None:
    mutate(minimal_root, INV, "Only for: quick", "Only for: quick, slow")
    assert ("I011", INV, 14) in codes_at(check(minimal_root))


# J001, J002, J010–J013


def test_optional_unknown_stage(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| start    | —       |", "| nowhere  | —       |")
    assert ("J001", JT, 9) in codes_at(check(minimal_root))


def test_skipped_unknown_stage(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| start    | —       |", "| start    | nowhere |")
    assert ("J001", JT, 9) in codes_at(check(minimal_root))


def test_optional_and_skipped(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| start    | —       |", "| start    | start   |")
    assert ("J002", JT, 9) in codes_at(check(minimal_root))


def test_added_unknown_job_type(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| `quick`  | extra-evidence", "| `slow`   | extra-evidence")
    assert ("J010", JT, 16) in codes_at(check(minimal_root))


def test_added_produced_after_consumed(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| start       | finish      |", "| finish      | start       |")
    assert ("J011", JT, 16) in codes_at(check(minimal_root))


def test_added_produced_and_consumed_same_stage(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| start       | finish      |", "| finish      | finish      |")
    assert ("J011", JT, 16) in codes_at(check(minimal_root))


def test_added_consumed_unknown_stage(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| start       | finish      |", "| start       | nowhere     |")
    assert ("J011", JT, 16) in codes_at(check(minimal_root))


def test_added_produced_unknown_stage(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| start       | finish      |", "| nowhere     | finish      |")
    assert ("J011", JT, 16) in codes_at(check(minimal_root))


def test_added_produced_by_skipped(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "| start    | —       |", "| —        | start   |")
    assert ("J012", JT, 16) in codes_at(check(minimal_root))


def test_added_consumed_without_input(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "| extra-evidence | no       | bằng chứng thêm của việc `quick`           |\n", "")
    assert ("J013", JT, 16) in codes_at(check(minimal_root))


def test_added_consumed_input_required_yes(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "| extra-evidence | no ", "| extra-evidence | yes")
    assert ("J013", JT, 16) in codes_at(check(minimal_root))


def test_input_without_consumed_by(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        START,
        "| result   | no       | kết quả của lần chạy trước, nếu có; vòng lặp từ `finish`  |\n",
        "| result   | no       | kết quả của lần chạy trước, nếu có; vòng lặp từ `finish`  |\n"
        "| extra-evidence | no | bằng chứng |\n",
    )
    assert ("J013", START, 11) in codes_at(check(minimal_root))


# J020


def test_why_missing_job_type(minimal_root: Path) -> None:
    mutate(minimal_root, JT, "- `quick`: việc nhỏ", "- Việc `quick` nhỏ")
    assert ("J020", JT, 18) in codes_at(check(minimal_root))


def test_why_general_bullet_ok(minimal_root: Path) -> None:
    assert "J020" not in codes(minimal_root)


# O001, O002, O003


def test_flow_table_wrong_order(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        OV,
        "| `start`  | Nhận việc thành `brief`; người duyệt xác nhận. |\n"
        "| `finish` | Làm việc và ghi `result`. |\n",
        "| `finish` | Làm việc và ghi `result`. |\n"
        "| `start`  | Nhận việc thành `brief`; người duyệt xác nhận. |\n",
    )
    assert ("O001", OV, 22) in codes_at(check(minimal_root))


def test_flow_table_missing_stage(minimal_root: Path) -> None:
    mutate(minimal_root, OV, "| `finish` | Làm việc và ghi `result`. |\n", "")
    assert ("O001", OV, 22) in codes_at(check(minimal_root))


def test_permissions_stage_twice(minimal_root: Path) -> None:
    mutate(minimal_root, OV, "| `start`, `finish` |", "| `start`, `finish`, `start` |")
    assert ("O002", OV, 46) in codes_at(check(minimal_root))


def test_permissions_stage_missing(minimal_root: Path) -> None:
    mutate(minimal_root, OV, "| `start`, `finish` |", "| `start` |")
    assert ("O002", OV, 46) in codes_at(check(minimal_root))


def test_permissions_stage_unknown(minimal_root: Path) -> None:
    mutate(minimal_root, OV, "| `start`, `finish` |", "| `start`, `finish`, nowhere |")
    assert ("O002", OV, 46) in codes_at(check(minimal_root))


def test_scenario_missing_stage(minimal_root: Path) -> None:
    mutate(minimal_root, OV, "| `finish` | `brief` | `result` | — | nút đăng xuất đã có |\n", "")
    assert ("O003", OV, 78) in codes_at(check(minimal_root))


def test_real_interface_no_flow_errors() -> None:
    itf, diags = load_interface(REPO / "interface", display_root="interface")
    assert itf is not None, diags
    found: List[Tuple[str, str, int]] = sorted(
        (d.code, d.path, d.line) for d in run_checks(itf) if d.severity == "error"
    )
    assert found == []
