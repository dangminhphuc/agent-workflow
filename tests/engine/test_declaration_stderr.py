"""`_stderr_cause` and the failure message of `_try` (REQ-1: a failed command shows its stderr cause).

The secret-shaped sample is assembled from two literals so the file itself matches no shape the
secret scanner looks for (INV-015); at runtime the joined string is a valid `aws`-shaped sample.
"""

from __future__ import annotations

import hashlib
import sys

from aw import declaration
from aw.git import Git


def test_stderr_cause_takes_the_last_non_empty_line() -> None:
    assert declaration._stderr_cause(b"first attempt failed\n\n  second line says why  \n") == "second line says why"


def test_stderr_cause_is_empty_without_a_line() -> None:
    assert declaration._stderr_cause(b"") == ""
    assert declaration._stderr_cause(b"\n   \n\t\n") == ""


def test_stderr_cause_secret_shaped_line_becomes_a_digest() -> None:
    line = "AKIA" + "IOSFOODSMAMPLE12"
    said = declaration._stderr_cause(("collecting 3 items\n" + line + "\n").encode("utf-8"))
    assert "AKIA" not in said
    assert "IOSFOODSMAMPLE12" not in said
    assert "aws" in said
    assert "sha256:" + hashlib.sha256(line.encode("utf-8")).hexdigest() in said


def test_stderr_cause_long_line_is_cut_at_200_with_an_ellipsis() -> None:
    said = declaration._stderr_cause(("x" * 300 + "\n").encode("utf-8"))
    assert len(said) <= 200
    assert said.endswith("…")
    assert said.startswith("x" * 199)


def test_try_appends_the_stderr_cause_to_the_exit_code_message(repo: Git) -> None:
    argv = f"{sys.executable} -c \"import sys; sys.stderr.write('error: No module named pytest' + chr(10)); sys.exit(1)\""
    said = declaration._try(repo, declaration.Command(stage="implement", kind="test", argv_text=argv, report=None), 60.0)
    assert said is not None
    assert "mã thoát 1" in said
    assert "No module named pytest" in said


def test_try_hides_a_secret_shaped_stderr_line(repo: Git) -> None:
    argv = f"{sys.executable} -c \"import sys; sys.stderr.write('key ' + 'AKIA' + 'IOSFOODSMAMPLE12' + chr(10)); sys.exit(2)\""
    said = declaration._try(repo, declaration.Command(stage="implement", kind="test", argv_text=argv, report=None), 60.0)
    assert said is not None
    assert "mã thoát 2" in said
    assert "AKIA" not in said
    assert "sha256:" in said


def test_try_without_a_stderr_line_keeps_the_old_message(repo: Git) -> None:
    argv = f"{sys.executable} -c \"import sys; sys.exit(3)\""
    said = declaration._try(repo, declaration.Command(stage="implement", kind="test", argv_text=argv, report=None), 60.0)
    assert said == "mã thoát 3; chạy lệnh đó bằng tay để xem lỗi"


def test_try_success_still_returns_none(repo: Git) -> None:
    argv = f"{sys.executable} -c \"pass\""
    said = declaration._try(repo, declaration.Command(stage="implement", kind="test", argv_text=argv, report=None), 60.0)
    assert said is None
