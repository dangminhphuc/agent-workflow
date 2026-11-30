from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Tuple

import pytest
from conftest import mutate

from aw_compiler.cli import main
from aw_compiler.contract import build_contract, dump_json
from aw_compiler.load import load_interface

GEN = "generated/overview.md"


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> Tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().err


def test_check_clean_exit0(minimal_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "generate", "--root", str(minimal_root)) == (0, "")
    assert (minimal_root / GEN).is_file()
    assert run(capsys, "check", "--root", str(minimal_root)) == (0, "")


def test_check_error_exit1_and_format(
    minimal_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mutate(minimal_root, "stages/00-start.md", "- Judged by: human\n", "")
    code, err = run(capsys, "check", "--root", str(minimal_root) + "/")
    assert code == 1
    lines = err.splitlines()
    assert any(
        re.match(r"^.+/stages/00-start\.md:\d+: error S012: ", ln) for ln in lines
    ), err
    # display root: as typed, trailing "/" stripped
    assert all(ln.startswith(str(minimal_root) + "/") for ln in lines), err
    assert "//" not in err


def test_check_output_sorted(minimal_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mutate(minimal_root, "stages/00-start.md", "- Judged by: human\n", "")
    mutate(minimal_root, "invariants.md", "- Checked at: finish\n", "- Checked at: nowhere\n")
    code, err = run(capsys, "check", "--root", str(minimal_root))
    assert code == 1
    keys = []
    for ln in err.splitlines():
        m = re.match(r"^(.+):(\d+): (?:error|warning) ([A-Z]\d{3}): ", ln)
        assert m, ln
        keys.append((m.group(1), int(m.group(2)), m.group(3)))
    assert len(keys) >= 2
    assert keys == sorted(keys)


def test_warning_exit0(minimal_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mutate(
        minimal_root,
        "invariants.md",
        "- Why: người duyệt một nội dung thì stage sau phải dùng đúng nội dung đó.",
        "- Why: câu một. Câu hai.",
    )
    assert run(capsys, "generate", "--root", str(minimal_root))[0] == 0
    code, err = run(capsys, "check", "--root", str(minimal_root))
    assert code == 0
    assert re.search(r"^.+/invariants\.md:\d+: warning W004: ", err, re.M), err


def test_generate_refuses_on_error(minimal_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mutate(minimal_root, "stages/00-start.md", "- Judged by: human\n", "")
    code, err = run(capsys, "generate", "--root", str(minimal_root))
    assert code == 1
    assert "error S012" in err
    assert not (minimal_root / "generated").exists()


def test_generate_output_matches_render(
    minimal_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from aw_compiler.generated import render_overview

    assert run(capsys, "generate", "--root", str(minimal_root))[0] == 0
    itf, _ = load_interface(minimal_root, display_root="x")
    assert itf is not None
    assert (minimal_root / GEN).read_bytes() == render_overview(itf).encode("utf-8")


def test_contract_writes_file(
    minimal_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out" / "deep" / "contract.json"
    assert run(capsys, "contract", "--out", str(out), "--root", str(minimal_root)) == (0, "")
    itf, _ = load_interface(minimal_root, display_root=str(minimal_root))
    assert itf is not None
    text = out.read_bytes().decode("utf-8")
    assert text == dump_json(build_contract(itf))
    assert json.loads(text)


def test_contract_refuses_on_error(
    minimal_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mutate(minimal_root, "stages/00-start.md", "- Judged by: human\n", "")
    out = tmp_path / "c.json"
    code, err = run(capsys, "contract", "--out", str(out), "--root", str(minimal_root))
    assert code == 1 and "error S012" in err
    assert not out.exists()


def test_contract_requires_out(minimal_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        main(["contract", "--root", str(minimal_root)])
    assert e.value.code == 2


def test_unknown_command_exit2(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        main(["frobnicate"])
    assert e.value.code == 2
    with pytest.raises(SystemExit) as e:
        main([])
    assert e.value.code == 2


def test_check_reports_stale_generated(
    minimal_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(capsys, "generate", "--root", str(minimal_root))[0] == 0
    with open(minimal_root / GEN, "a", encoding="utf-8") as f:
        f.write("sửa tay\n")
    code, err = run(capsys, "check", "--root", str(minimal_root))
    assert code == 1
    assert err == "%s/%s:1: error G001: " % (minimal_root, GEN) + err.split(": error G001: ")[1]


def test_check_skips_generated_on_blocking_error(
    minimal_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mutate(minimal_root, "invariants.md", "- Checked at: finish\n", "- Checked at: nowhere\n")
    code, err = run(capsys, "check", "--root", str(minimal_root))
    assert code == 1
    assert "G001" not in err


def test_missing_root(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing = str(tmp_path / "nope")
    code, err = run(capsys, "check", "--root", missing)
    assert code == 1
    assert re.search(r"^%s/overview\.md:1: error P010: " % re.escape(missing), err, re.M), err
    assert "Traceback" not in err
    code, err = run(capsys, "generate", "--root", missing)
    assert code == 1 and "P010" in err
    assert not Path(missing).exists()


def test_unwritable_out(
    minimal_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    code, err = run(capsys, "contract", "--out", str(blocker / "c.json"), "--root", str(minimal_root))
    assert code == 1
    assert str(blocker / "c.json") in err
    assert "Traceback" not in err


def test_default_root_and_module(minimal_root: Path) -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "aw_compiler", "generate"],
        cwd=str(minimal_root.parent),
        env=env,
        capture_output=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    assert (minimal_root / GEN).is_file()
    mutate(minimal_root, "stages/00-start.md", "- Judged by: human\n", "")
    proc = subprocess.run(
        [sys.executable, "-m", "aw_compiler", "check"],
        cwd=str(minimal_root.parent),
        env=env,
        capture_output=True,
        encoding="utf-8",
    )
    assert proc.returncode == 1
    assert re.search(r"^interface/stages/00-start\.md:\d+: error S012: ", proc.stderr, re.M), proc.stderr
