from __future__ import annotations

from pathlib import Path
from typing import List, Set, Tuple

from conftest import codes_at, mutate, mutate_all

from aw_compiler.checks import run_checks
from aw_compiler.checks.refs import known_names
from aw_compiler.diagnostics import Diagnostic
from aw_compiler.load import load_interface

REPO = Path(__file__).resolve().parents[2]

START = "stages/00-start.md"
FINISH = "stages/01-finish.md"


def check(root: Path) -> List[Diagnostic]:
    itf, diags = load_interface(root, display_root="interface")
    assert itf is not None, diags
    return run_checks(itf)


def codes(root: Path) -> Set[str]:
    return {d.code for d in check(root)}


def test_minimal_no_errors(minimal_root: Path) -> None:
    assert check(minimal_root) == []


def test_run_checks_sorted(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "Judged by: agent", "Judged by: robot")
    mutate(minimal_root, START, "Judged by: machine", "Judged by: robot")
    diags = check(minimal_root)
    assert diags == sorted(diags, key=lambda d: (d.path, d.line, d.code))


# X001


def test_judged_by_unknown(minimal_root: Path) -> None:
    mutate(minimal_root, START, "Judged by: machine", "Judged by: robot")
    assert ("X001", START, 28) in codes_at(check(minimal_root))


def test_judged_by_backticks_ok(minimal_root: Path) -> None:
    mutate(minimal_root, START, "Judged by: machine", "Judged by: `machine`")
    assert check(minimal_root) == []


def test_required_maybe(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "| brief          | yes ", "| brief          | maybe ")
    assert ("X001", FINISH, 9) in codes_at(check(minimal_root))


def test_approval_unknown(minimal_root: Path) -> None:
    mutate(minimal_root, START, "| brief    | yes ", "| brief    | all ")
    assert ("X001", START, 15) in codes_at(check(minimal_root))


def test_value_of_other_label_not_accepted(minimal_root: Path) -> None:
    """`all` is a value, but not for Judged by."""
    mutate(minimal_root, START, "Judged by: machine", "Judged by: all")
    assert ("X001", START, 28) in codes_at(check(minimal_root))


def test_checked_at_unknown_stage(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "Checked at: finish", "Checked at: start, nowhere")
    assert ("X001", "invariants.md", 12) in codes_at(check(minimal_root))


def test_checked_at_all_ok(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "- Warned from: start\n", "")
    mutate(minimal_root, "invariants.md", "Checked at: finish", "Checked at: all")
    assert "X001" not in codes(minimal_root)


def test_checked_at_trailing_comma(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "Checked at: finish", "Checked at: finish,")
    assert ("X001", "invariants.md", 12) in codes_at(check(minimal_root))


# X002


def test_name_cell_prose(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "| result   | no  ", "| brief và result | no ")
    assert ("X002", FINISH, 15) in codes_at(check(minimal_root))


def test_name_cell_empty(minimal_root: Path) -> None:
    mutate(minimal_root, "job-types.md", "| start    | —       |", "|          | —       |")
    assert ("X002", "job-types.md", 9) in codes_at(check(minimal_root))


def test_name_cell_trailing_comma(minimal_root: Path) -> None:
    mutate(minimal_root, "job-types.md", "| finish      | bằng", "| finish,     | bằng")
    assert ("X002", "job-types.md", 16) in codes_at(check(minimal_root))


def test_name_cell_list_ok(minimal_root: Path) -> None:
    mutate(minimal_root, "job-types.md", "| start    | —       |", "| `start`, finish | — |")
    assert "X002" not in codes(minimal_root)


def test_name_cell_half_backtick(minimal_root: Path) -> None:
    mutate(minimal_root, START, "- Artifact: brief\n- Fail example: agent", "- Artifact: `brief\n- Fail example: agent")
    assert ("X002", START, 22) in codes_at(check(minimal_root))


def test_judged_by_half_backtick(minimal_root: Path) -> None:
    mutate(minimal_root, START, "Judged by: machine", "Judged by: `machine")
    assert ("X002", START, 28) in codes_at(check(minimal_root))


def test_checked_at_half_backtick(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "Checked at: finish", "Checked at: `finish")
    assert ("X002", "invariants.md", 12) in codes_at(check(minimal_root))


def test_output_artifact_list(minimal_root: Path) -> None:
    """Output Artifact is one name; a list is X002 and does not flood other rules."""
    mutate(minimal_root, START, "| brief    | yes ", "| brief, notes | yes ")
    found = codes_at(check(minimal_root))
    assert ("X002", START, 15) in found
    # each listed name counts as an output: only `notes` itself lacks a (human) capability
    assert {c for c, _, _ in found} <= {"X002", "X012", "X014"}
    assert ("X012", START, 15) in found


def test_input_artifact_list_ok(minimal_root: Path) -> None:
    """Spec §6.2 rule 2: the Input Artifact cell may be a comma list (other rules may still report)."""
    mutate(minimal_root, FINISH, "| brief          | yes ", "| brief, `result` | yes ")
    assert "X002" not in codes(minimal_root)


def test_input_artifact_dash_rejected(minimal_root: Path) -> None:
    """Spec §11: an Input row with Artifact `—` cannot be represented in the contract."""
    mutate(minimal_root, FINISH, "| brief          | yes ", "| —              | yes ")
    assert ("X002", FINISH, 9) in codes_at(check(minimal_root))


def test_cap_artifact_dash_rejected(minimal_root: Path) -> None:
    """Spec §11: a capability's Artifact `—` would silently drop the artifact from the contract."""
    mutate(minimal_root, FINISH, "- Artifact: result", "- Artifact: —")
    assert ("X002", FINISH, 22) in codes_at(check(minimal_root))


def test_checked_at_dash_rejected(minimal_root: Path) -> None:
    """Spec §11: `Checked at: —` would silently give an invariant checked nowhere."""
    mutate(minimal_root, "invariants.md", "- Checked at: finish", "- Checked at: —")
    assert ("X002", "invariants.md", 12) in codes_at(check(minimal_root))


def test_warned_from_dash_still_ok(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "- Warned from: start", "- Warned from: —")
    assert "X002" not in codes(minimal_root)


def test_cap_artifact_field_prose(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "- Artifact: result", "- Artifact: result và brief")
    assert ("X002", FINISH, 22) in codes_at(check(minimal_root))


def test_input_artifact_cell_prose(minimal_root: Path) -> None:
    mutate(minimal_root, START, "| result   | no ", "| Result   | no ")
    assert ("X002", START, 10) in codes_at(check(minimal_root))


def test_job_type_cell(minimal_root: Path) -> None:
    mutate(minimal_root, "job-types.md", "| `quick`  | Việc", "| `Quick`  | Việc")
    assert ("X002", "job-types.md", 9) in codes_at(check(minimal_root))


def test_added_produced_by_cell(minimal_root: Path) -> None:
    mutate(minimal_root, "job-types.md", "| start       | finish", "| start start | finish")
    assert ("X002", "job-types.md", 16) in codes_at(check(minimal_root))


def test_overview_flow_stage_cell(minimal_root: Path) -> None:
    mutate(minimal_root, "overview.md", "| `start`  | Nhận", "| `st`art  | Nhận")
    assert ("X002", "overview.md", 22) in codes_at(check(minimal_root))


def test_overview_permission_stage_cell(minimal_root: Path) -> None:
    mutate(minimal_root, "overview.md", "| `start`, `finish` |", "| `start` và `finish` |")
    assert ("X002", "overview.md", 46) in codes_at(check(minimal_root))


def test_overview_scenario_stage_cell(minimal_root: Path) -> None:
    mutate(minimal_root, "overview.md", "| `finish` | `brief` |", "| `finish`, | `brief` |")
    assert ("X002", "overview.md", 79) in codes_at(check(minimal_root))


def test_values_cell_slash_ok(minimal_root: Path) -> None:
    assert "X002" not in codes(minimal_root)


def test_values_cell_plain_name_ok(minimal_root: Path) -> None:
    mutate(minimal_root, "overview.md", "| `machine`    |", "| machine      |")
    assert "X002" not in codes(minimal_root)


def test_values_cell_dangling_slash(minimal_root: Path) -> None:
    mutate(minimal_root, "overview.md", "| `human`      |", "| `human` /    |")
    assert ("X002", "overview.md", 54) in codes_at(check(minimal_root))


def test_values_cell_slash_without_backticks(minimal_root: Path) -> None:
    mutate(minimal_root, "overview.md", "| `yes` / `no` | Required", "| yes / no     | Required")
    assert ("X002", "overview.md", 55) in codes_at(check(minimal_root))


# X003, X004


def test_duplicate_cap(minimal_root: Path) -> None:
    mutate(minimal_root, START, "### CAP-start-02", "### CAP-start-01")
    assert ("X003", START, 26) in codes_at(check(minimal_root))


def test_duplicate_inv(minimal_root: Path) -> None:
    path = minimal_root / "invariants.md"
    text = path.read_text(encoding="utf-8")
    block = text[text.index("### INV-001") :]
    path.write_text(text + "\n" + block, encoding="utf-8")
    assert ("X003", "invariants.md", 18) in codes_at(check(minimal_root))


def test_duplicate_job_type(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        "job-types.md",
        "| start    | —       |\n",
        "| start    | —       |\n| `quick`  | Lặp. | — | — |\n",
    )
    assert ("X003", "job-types.md", 10) in codes_at(check(minimal_root))


def test_duplicate_stage(minimal_root: Path) -> None:
    text = (minimal_root / FINISH).read_text(encoding="utf-8")
    (minimal_root / "stages" / "02-finish.md").write_text(
        text.replace("CAP-finish-01", "CAP-finish-02"), encoding="utf-8"
    )
    assert ("X003", "stages/02-finish.md", 1) in codes_at(check(minimal_root))


def test_artifact_two_producers(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        START,
        "| brief    | yes      | mô tả ngắn của việc, người duyệt xác nhận    |\n",
        "| brief    | yes      | mô tả ngắn của việc, người duyệt xác nhận    |\n"
        "| result   | no       | thêm |\n",
    )
    found = codes_at(check(minimal_root))
    assert ("X004", FINISH, 15) in found
    assert ("X004", START, 16) not in found


def test_output_row_twice_in_one_stage(minimal_root: Path) -> None:
    """A repeated Output row in the same stage is a second creator: X004 at the second row."""
    mutate(
        minimal_root,
        START,
        "| brief    | yes      | mô tả ngắn của việc, người duyệt xác nhận    |\n",
        "| brief    | yes      | mô tả ngắn của việc, người duyệt xác nhận    |\n"
        "| brief    | no       | lần nữa |\n",
    )
    found = codes_at(check(minimal_root))
    assert ("X004", START, 16) in found
    assert ("X004", START, 15) not in found


def test_input_row_twice_in_one_stage(minimal_root: Path) -> None:
    """Spec §11: a repeated Input artifact in one stage is X003 at the second row, even when
    the rows contradict each other (yes vs no)."""
    mutate(
        minimal_root,
        FINISH,
        "| extra-evidence | no       | bằng chứng thêm của việc `quick`           |\n",
        "| extra-evidence | no       | bằng chứng thêm của việc `quick`           |\n"
        "| brief          | no       | lần nữa |\n",
    )
    found = codes_at(check(minimal_root))
    assert ("X003", FINISH, 11) in found
    assert ("X003", FINISH, 9) not in found


def test_input_name_twice_in_one_cell(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "| brief          | yes ", "| brief, brief   | yes ")
    assert ("X003", FINISH, 9) in codes_at(check(minimal_root))


def test_same_input_in_two_stages_ok(minimal_root: Path) -> None:
    mutate(minimal_root, START, "| result   | no ", "| brief    | no ")
    assert "X003" not in codes(minimal_root)


def test_added_artifact_also_in_output(minimal_root: Path) -> None:
    mutate(minimal_root, "job-types.md", "| extra-evidence |", "| result         |")
    assert ("X004", "job-types.md", 16) in codes_at(check(minimal_root))


def test_stage_and_artifact_same_name_ok(minimal_root: Path) -> None:
    mutate_all(minimal_root, "brief", "start")
    found = codes(minimal_root)
    assert not found & {"X003", "X004", "X005"}


# X005


def test_backtick_unknown(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "việc nhỏ.", "việc nhỏ (`foo`).")
    assert ("X005", FINISH, 29) in codes_at(check(minimal_root))


def test_backtick_wrapped_unknown(minimal_root: Path) -> None:
    """A span wrapping across two lines is checked, at the line it opens."""
    mutate(
        minimal_root,
        FINISH,
        "- Sửa mô tả việc — quay lại `start`, người duyệt xác nhận lại.",
        "- Sửa mô tả việc — quay lại `extra-\n  evidence`, người duyệt xác nhận lại.",
    )
    assert ("X005", FINISH, 26) in codes_at(check(minimal_root))


def test_backtick_missing_cap(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "việc nhỏ.", "việc nhỏ (`CAP-start-09`).")
    assert ("X005", FINISH, 29) in codes_at(check(minimal_root))


def test_backtick_existing_cap_and_value_ok(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "việc nhỏ.", "việc nhỏ (`CAP-start-02`, `machine`, `extra-evidence`).")
    assert check(minimal_root) == []


def test_backtick_in_code_block_ignored(minimal_root: Path) -> None:
    mutate(minimal_root, "overview.md", "start ─▶ finish", "`foo` start ─▶ finish")
    assert "X005" not in codes(minimal_root)


def test_backtick_in_invariants_and_job_types(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "`finish` vẫn chạy", "`fin` vẫn chạy")
    mutate(minimal_root, "job-types.md", "bỏ `finish`", "bỏ `fin`")
    found = codes_at(check(minimal_root))
    assert ("X005", "invariants.md", 15) in found
    assert ("X005", "job-types.md", 20) in found


def test_known_names(minimal_root: Path) -> None:
    itf, _ = load_interface(minimal_root, display_root="interface")
    assert itf is not None
    assert known_names(itf) == {
        "start", "finish", "brief", "result", "extra-evidence", "quick",
        "CAP-start-01", "CAP-start-02", "CAP-finish-01", "INV-001",
        "machine", "agent", "human", "yes", "no", "all",
    }


def test_real_interface_no_errors() -> None:
    itf, diags = load_interface(REPO / "interface", display_root="interface")
    assert itf is not None, diags
    found: List[Tuple[str, str, int]] = sorted(
        (d.code, d.path, d.line) for d in run_checks(itf) if d.severity == "error"
    )
    assert found == []
