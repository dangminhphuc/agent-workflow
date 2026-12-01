"""CLI skeleton, contract loader and the reproducible `.pyz` build (spec SP4a §5.2, §5.8)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Optional

import pytest

import aw
from aw.__main__ import run
from aw.cli import main
from aw.contract import ContractError, load_contract

REPO = Path(__file__).resolve().parents[2]
SHEBANG = b"#!/usr/bin/env python3\n"
STAGES = ["plan", "require", "design", "breakdown", "implement", "verify", "deploy", "operate"]


def run_python(
    args: List[str], cwd: Path, isolated: bool = False, env: Optional[Dict[str, str]] = None
) -> "subprocess.CompletedProcess[str]":
    # -I alone keeps site-packages, where the editable install points back at src/: -S drops it
    flags = ["-I", "-S"] if isolated else []
    return subprocess.run(
        [sys.executable, *flags, *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        encoding="utf-8",
    )


def build(out: Path, repo: Path = REPO) -> Path:
    proc = run_python([str(repo / "tools" / "build.py"), "--out", str(out)], cwd=out.parent)
    assert proc.returncode == 0, proc.stderr
    return out


def copy_repo(dest: Path) -> Path:
    for name in ("src", "tools", "interface"):
        shutil.copytree(REPO / name, dest / name, ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    return dest


@pytest.fixture(scope="module")
def pyz(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("pyz") / "aw.pyz")


def test_build_is_reproducible(tmp_path: Path) -> None:
    a, b = build(tmp_path / "a.pyz"), build(tmp_path / "b.pyz")
    assert a.read_bytes() == b.read_bytes()


def test_build_ignores_checkout_location_times_modes_and_crlf(pyz: Path, tmp_path: Path) -> None:
    repo = copy_repo(tmp_path / "thư mục khác")
    for path in repo.rglob("*"):
        if path.is_file():
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
            os.utime(path, (1_000_000_000, 1_000_000_000))
            path.chmod(0o755)
    assert build(tmp_path / "other.pyz", repo).read_bytes() == pyz.read_bytes()


def test_pyz_layout_is_fixed(pyz: Path) -> None:
    assert pyz.read_bytes().startswith(SHEBANG + b"PK")
    with zipfile.ZipFile(pyz) as z:
        infos = z.infolist()
    names = [i.filename for i in infos]
    sources = [
        p.relative_to(REPO / "src").as_posix()
        for package in ("aw", "aw_compiler")
        for p in (REPO / "src" / package).rglob("*.py")
    ]
    assert names == sorted(sources + ["aw/contract.json", "__main__.py"])
    for info in infos:
        assert info.compress_type == zipfile.ZIP_STORED
        assert info.date_time == (1980, 1, 1, 0, 0, 0)
        assert (info.create_system, info.external_attr) == (3, 0o100644 << 16)


def test_pyz_runs_without_source(pyz: Path, tmp_path: Path) -> None:
    out = run_python([str(pyz), "--version"], cwd=tmp_path, isolated=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == aw.__version__


def test_pyz_passes_exit_code_through(pyz: Path, tmp_path: Path) -> None:
    out = run_python([str(pyz), "sync"], cwd=tmp_path, isolated=True)
    assert out.returncode == 1
    assert "chưa làm, thuộc lát SP4c" in out.stderr


@pytest.mark.parametrize("argv, code", [(["sync"], 1), (["--help"], 0)])
def test_output_is_utf8_whatever_the_locale(pyz: Path, tmp_path: Path, argv: List[str], code: int) -> None:
    # a piped stream on Windows takes the locale encoding, which cannot hold Vietnamese
    env = dict(os.environ, PYTHONIOENCODING="ascii")
    out = run_python([str(pyz), *argv], cwd=tmp_path, env=env)
    assert out.returncode == code, out.stderr
    assert ("chưa làm" if code else "phiên bản") in out.stdout + out.stderr


def test_build_default_out_is_dist(tmp_path: Path) -> None:
    repo = copy_repo(tmp_path / "repo")
    proc = run_python([str(repo / "tools" / "build.py")], cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert (repo / "dist" / "aw.pyz").is_file()


def test_build_refuses_broken_interface(tmp_path: Path) -> None:
    repo = copy_repo(tmp_path / "repo")
    page = repo / "interface" / "stages" / "00-plan.md"
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace("- Judged by: ", "- Judged: ", 1), encoding="utf-8")
    out = tmp_path / "aw.pyz"
    proc = run_python([str(repo / "tools" / "build.py"), "--out", str(out)], cwd=tmp_path)
    assert proc.returncode == 1
    assert "00-plan.md" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert not out.exists()


def test_build_unwritable_out(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    out = blocker / "aw.pyz"
    proc = run_python([str(REPO / "tools" / "build.py"), "--out", str(out)], cwd=tmp_path)
    assert proc.returncode == 1
    assert str(out) in proc.stderr
    assert "Traceback" not in proc.stderr


@pytest.mark.parametrize(
    "command, slice_",
    [
        ("task", "SP4b2"),
        ("run", "SP4b2"),
        ("import", "SP4b2"),
        ("knowledge", "SP4b1"),
        ("sync", "SP4c"),
        ("comment", "SP4c"),
    ],
)
def test_later_command_is_refused(command: str, slice_: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([command]) == 1
    assert "chưa làm, thuộc lát " + slice_ in capsys.readouterr().err


def test_later_command_is_refused_with_any_arguments(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--", "pytest", "-q"]) == 1
    assert "SP4b2" in capsys.readouterr().err


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--version"]) == 0
    assert capsys.readouterr().out == aw.__version__ + "\n"


@pytest.mark.parametrize("argv", [[], ["frobnicate"], ["--frobnicate"]])
def test_wrong_usage_exits_2(argv: List[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert main(argv) == 2
    assert "gọi lệnh sai" in capsys.readouterr().err


def test_old_python_is_refused(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sys, "version_info", (3, 8, 18, "final", 0))
    assert run() == 1
    err = capsys.readouterr().err
    assert "3.9" in err and "3.8" in err


def test_module_entry_point(tmp_path: Path) -> None:
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"))
    out = run_python(["-m", "aw", "--version"], cwd=tmp_path, env=env)
    assert (out.returncode, out.stdout.strip()) == (0, aw.__version__), out.stderr


def test_contract_has_eight_stages_from_pyz_and_source(pyz: Path, tmp_path: Path) -> None:
    source = load_contract()
    assert source.stage_ids() == STAGES
    script = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); import aw.contract, aw_compiler; "
        "c = aw.contract.load_contract(); "
        "print(json.dumps({'stages': c.stage_ids(), 'data': c.data, "
        "'files': [aw.contract.__file__, aw_compiler.__file__]}))"
    )
    out = run_python(["-c", script, str(pyz)], cwd=tmp_path, isolated=True)
    assert out.returncode == 0, out.stderr
    packed = json.loads(out.stdout)
    assert all(f.startswith(str(pyz)) for f in packed["files"]), packed["files"]
    assert packed["stages"] == STAGES
    assert packed["data"] == source.data


def test_contract_json_in_pyz_is_canonical(pyz: Path) -> None:
    with zipfile.ZipFile(pyz) as z:
        raw = z.read("aw/contract.json")
    text = json.dumps(load_contract().data, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    assert raw == text.encode("utf-8")


def test_contract_accessors() -> None:
    contract = load_contract()
    plan = contract.stage("plan")
    assert plan["id"] == "plan"
    assert contract.capabilities("plan") == plan["capabilities"]
    assert contract.capabilities("plan")[0]["id"] == "CAP-plan-01"
    assert contract.invariants()[0]["id"] == "INV-001"
    assert len(contract.invariants()) == len(contract.data["invariants"])
    assert contract.job_types() == [t["id"] for t in contract.data["job_types"]["types"]]
    assert "feature" in contract.job_types()


def test_contract_unknown_stage() -> None:
    with pytest.raises(ContractError, match="nowhere"):
        load_contract().stage("nowhere")
    with pytest.raises(ContractError):
        load_contract().capabilities("nowhere")
