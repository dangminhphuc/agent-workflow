"""Output never fails whatever the encoding of the streams; input that is not UTF-8 is refused."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path
from typing import List, Tuple

import pytest

from aw.cli import main
from aw.console import Refused, TtyConsole
from aw.git import Git
from aw.store import WorkDir, save_sources
from aw_compiler.cli import main as compiler_main

from .conftest import declaration_text, write_declaration
from .test_build import REPO, run_python

BAD_INPUT = "chữ gõ vào không phải UTF-8"


class Tty(io.TextIOWrapper):
    def isatty(self) -> bool:
        return True


def cp1252(monkeypatch: pytest.MonkeyPatch) -> Tuple[io.BytesIO, io.BytesIO]:
    """Replace stdout and stderr by strict cp1252 pipes, as Windows has them."""
    out, err = io.BytesIO(), io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(out, encoding="cp1252", errors="strict"))
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(err, encoding="cp1252", errors="strict"))
    return out, err


def said(out: io.BytesIO, err: io.BytesIO) -> str:
    sys.stdout.flush()
    sys.stderr.flush()
    return (out.getvalue() + err.getvalue()).decode("utf-8")


@pytest.mark.parametrize(
    "argv, code, expected",
    [
        (["init"], 0, "đã tạo"),
        (["status"], 0, "không có việc nào"),
        (["--help"], 0, "in trợ giúp"),
        (["start", "--help"], 0, "nhánh đích"),
        ([], 2, "thiếu lệnh"),
        (["đ\udcff"], 2, "gọi lệnh sai"),
        (["import"], 1, "chưa làm"),
        (["status", "đ\udcff"], 2, "\\udcff"),
        (["source", "add", "việc-không-có"], 1, "aw: "),
        (["approve", "declaration"], 1, "terminal"),
    ],
)
def test_cli_on_a_cp1252_stream(
    repo: Git, monkeypatch: pytest.MonkeyPatch, argv: List[str], code: int, expected: str
) -> None:
    monkeypatch.chdir(repo.root)
    monkeypatch.setattr(sys, "stdin", io.StringIO())
    out, err = cp1252(monkeypatch)
    assert main(argv) == code
    assert expected in said(out, err)


def test_surrogates_are_shown_escaped(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    """A file name that is not UTF-8 comes from git as surrogates; strict UTF-8 refuses them too."""
    monkeypatch.chdir(repo.root)
    out = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(out, encoding="utf-8", errors="strict"))
    assert main(["--version"]) == 0
    TtyConsole().write("tên đ\udcff")
    assert "tên đ\\udcff\n" in out.getvalue().decode("utf-8").replace("\r\n", "\n")


def test_main_called_directly_in_a_process(repo: Git) -> None:
    code = "import sys; from aw.cli import main; sys.exit(main(['status']))"
    env = dict(os.environ, PYTHONIOENCODING="cp1252:strict", PYTHONPATH=str(REPO / "src"))
    proc = run_python(["-c", code], cwd=repo.root, env=env)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "không có việc nào\n"


@pytest.mark.parametrize("errors", ["strict", "surrogateescape"])
def test_ask_refuses_input_that_is_not_utf8(monkeypatch: pytest.MonkeyPatch, errors: str) -> None:
    stdin = io.TextIOWrapper(io.BytesIO(b"y\xff\n"), encoding="utf-8", errors=errors)
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", io.StringIO())
    with pytest.raises(Refused, match=BAD_INPUT):
        TtyConsole().ask("? ")


def test_cli_approve_with_input_that_is_not_utf8(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    write_declaration(repo, declaration_text())
    monkeypatch.chdir(repo.root)
    out, err = io.BytesIO(), io.BytesIO()
    monkeypatch.setattr(sys, "stdin", Tty(io.BytesIO(b"\xff\n"), encoding="utf-8"))
    monkeypatch.setattr(sys, "stdout", Tty(out, encoding="cp1252"))
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(err, encoding="cp1252"))
    head = repo.head("HEAD")
    assert main(["approve", "declaration"]) == 1
    assert BAD_INPUT in said(out, err) and repo.head("HEAD") == head
    assert not (repo.root / "docs").exists()


def test_save_sources_refuses_a_draft_that_is_not_utf8(repo: Git) -> None:
    work = WorkDir(repo, "2026-11-30-viec")
    work.draft.mkdir(parents=True)
    (work.draft / "work-item.md").write_bytes(b"\xff\n")
    result = save_sources(work, {1: "lời"}, (False, ()))
    assert not result.ok and any("UTF-8" in m for m in result.messages()), result.messages()


@pytest.mark.parametrize("argv, code", [(["--help"], 0), (["đ\udcff"], 2)])
def test_compiler_on_a_cp1252_stream(monkeypatch: pytest.MonkeyPatch, argv: List[str], code: int) -> None:
    out, err = cp1252(monkeypatch)
    with pytest.raises(SystemExit) as exit_:
        compiler_main(argv)
    assert exit_.value.code == code
    assert said(out, err)


def test_compiler_report_on_a_cp1252_stream(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out, err = cp1252(monkeypatch)
    assert compiler_main(["check", "--root", str(tmp_path / "không có")]) == 1
    assert "không có" in said(out, err)
