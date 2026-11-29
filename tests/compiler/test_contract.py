from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

import pytest

from conftest import FIXTURES, mutate

from aw_compiler.checks import run_checks
from aw_compiler.contract import CONTRACT_VERSION, build_contract, dump_json
from aw_compiler.diagnostics import has_errors
from aw_compiler.load import load_interface
from aw_compiler.model import Interface

REPO = Path(__file__).resolve().parents[2]
START = "stages/00-start.md"
FINISH = "stages/01-finish.md"


def load(root: Path) -> Interface:
    itf, diags = load_interface(root, display_root="interface")
    assert itf is not None, diags
    assert not has_errors(run_checks(itf))
    return itf


def strings(obj: Any) -> Iterator[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def test_contract_golden(minimal_root: Path) -> None:
    golden = (FIXTURES / "minimal.contract.json").read_text(encoding="utf-8")
    assert dump_json(build_contract(load(minimal_root))) == golden


def test_contract_keys(minimal_root: Path) -> None:
    c = build_contract(load(minimal_root))
    assert set(c) == {
        "contract_version",
        "concepts",
        "values",
        "flow",
        "completion",
        "untrusted_content",
        "permissions_intro",
        "invariants_intro",
        "stages",
        "invariants",
        "job_types",
    }
    assert c["contract_version"] == CONTRACT_VERSION == 1
    assert set(c["job_types"]) == {"intro", "added_intro", "types", "added_artifacts"}


def test_contract_drops_rationale(minimal_root: Path) -> None:
    text = dump_json(build_contract(load(minimal_root)))
    for dropped in [
        "bỏ người duyệt ở stage này",
        "agent tự chép mô tả từ nguồn",
        "người duyệt duyệt cả `result`",
        "Đã loại",
        "việc nhỏ không cần một bước nhận việc riêng",
        "Không loại nào bỏ",
        "Các stage chỉ nối nhau qua artifact.",
        "Điều máy kiểm được thì máy phải kiểm.",
        "Một việc `quick` nhỏ.",
        "thêm nút đăng xuất",
        "nút đăng xuất đã có",
    ]:
        assert dropped not in text, dropped


def test_values_split(minimal_root: Path) -> None:
    values = build_contract(load(minimal_root))["values"]
    yes = [v for v in values if v["value"] == "yes"]
    assert [v["used_in"] for v in yes] == ["Required (Input)", "Approval (Output)"]
    assert [v["value"] for v in values] == ["machine", "agent", "human", "yes", "no", "yes", "no", "all"]


def test_dump_deterministic(minimal_root: Path) -> None:
    c = build_contract(load(minimal_root))
    a, b = dump_json(c), dump_json(build_contract(load(minimal_root)))
    assert a == b
    assert a.endswith("}\n")
    assert "người duyệt" in a
    assert "\\u" not in a


def test_contract_values_are_bare(minimal_root: Path) -> None:
    mutate(minimal_root, FINISH, "| brief          | yes ", "| `brief`        | yes ")
    mutate(minimal_root, FINISH, "| result   | no ", "| `result` | `no` ")
    c = build_contract(load(minimal_root))
    finish = c["stages"][1]
    assert finish["inputs"][0] == {
        "artifact": "brief",
        "required": True,
        "used_for": "việc cần làm, đã được người duyệt xác nhận",
    }
    assert finish["outputs"][0]["artifact"] == "result"
    assert finish["outputs"][0]["approval"] is False


def test_contract_input_list_expanded(minimal_root: Path) -> None:
    mutate(minimal_root, START, "| result   | no ", "| result, `brief` | no ")
    start = build_contract(load(minimal_root))["stages"][0]
    assert [(i["artifact"], i["required"]) for i in start["inputs"]] == [("result", False), ("brief", False)]


def test_contract_checked_at_all(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "- Checked at: finish\n- Warned from: start\n", "- Checked at: all\n")
    c = build_contract(load(minimal_root))
    inv = c["invariants"][0]
    assert inv["checked_at"] == ["start", "finish"]
    assert inv["checked_at_all"] is True
    assert inv["warned_from"] is None
    assert [s["derived"]["invariants_checked"] for s in c["stages"]] == [["INV-001"], ["INV-001"]]


def test_contract_only_for_absent(minimal_root: Path) -> None:
    mutate(minimal_root, "invariants.md", "- Only for: quick\n", "")
    assert build_contract(load(minimal_root))["invariants"][0]["only_for"] == []


def test_absent_inputs_deduplicated(minimal_root: Path) -> None:
    mutate(
        minimal_root,
        FINISH,
        "| extra-evidence | no ",
        "| brief          | yes      | lần nữa |\n| extra-evidence | no ",
    )
    # A repeated Input row is now X003 (spec §11), so `check` never reaches the contract with
    # it; build_contract still deduplicates if called on such a model directly.
    itf, _ = load_interface(minimal_root, display_root="interface")
    assert itf is not None
    assert "X003" in {d.code for d in run_checks(itf)}
    t = build_contract(itf)["job_types"]["types"][0]
    assert t["derived"]["absent_inputs_allowed"] == [{"stage": "finish", "artifact": "brief"}]


def test_contract_real_interface() -> None:
    c = build_contract(load(REPO / "interface"))
    assert len(c["stages"]) == 8
    assert len(c["invariants"]) == 18
    assert len(c["job_types"]["types"]) == 5
    keys = {"write", "run", "network", "production"}
    for st in c["stages"]:
        assert set(st["permissions"]) == keys, st["id"]
        assert all(st["permissions"][k] for k in keys), st["id"]
    json.loads(dump_json(c))


def test_contract_prose_stripped(minimal_root: Path) -> None:
    for s in strings(build_contract(load(minimal_root))):
        assert s == s.strip(), s


def test_third_yes_no_value_fails_loudly(minimal_root: Path) -> None:
    """Giá trị may grow a third Approval value that X001 then accepts; the contract has only
    true/false, so building it must not silently map the new value to false."""
    mutate(minimal_root, "overview.md", "| `yes` / `no` | Approval (Output) ", "| `yes` / `no` / `later` | Approval (Output) ")
    mutate(minimal_root, START, "| brief    | yes ", "| brief    | later ")
    itf = load(minimal_root)
    with pytest.raises(ValueError, match="later"):
        build_contract(itf)
