"""The human console (spec SP4a §5.6): a real terminal on both ends, and no way around it."""

from __future__ import annotations

import io
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import pytest

from aw.console import Refused, TtyConsole, require_human

from .conftest import FakeConsole

PRINT = "from aw.console import TtyConsole; print(TtyConsole().interactive())"


class Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_require_human_refuses_pipe() -> None:
    console = FakeConsole([], interactive=False)
    with pytest.raises(Refused, match="lệnh này chỉ chạy trong terminal tương tác của bạn"):
        require_human(console)


def test_require_human_accepts_a_terminal() -> None:
    require_human(FakeConsole([]))


@pytest.mark.parametrize("stdin_tty, stdout_tty", [(False, False), (False, True), (True, False), (True, True)])
def test_both_ends_must_be_terminals(monkeypatch: pytest.MonkeyPatch, stdin_tty: bool, stdout_tty: bool) -> None:
    monkeypatch.setattr(sys, "stdin", Tty() if stdin_tty else io.StringIO())
    monkeypatch.setattr(sys, "stdout", Tty() if stdout_tty else io.StringIO())
    assert TtyConsole().interactive() is (stdin_tty and stdout_tty)


@pytest.mark.parametrize("stream", ["stdin", "stdout"])
def test_missing_or_closed_stream_is_not_a_terminal(monkeypatch: pytest.MonkeyPatch, stream: str) -> None:
    closed = io.StringIO()
    closed.close()  # isatty() now raises ValueError
    monkeypatch.setattr(sys, "stdin", Tty())
    monkeypatch.setattr(sys, "stdout", Tty())
    for broken in (None, closed):
        monkeypatch.setattr(sys, stream, broken)
        assert TtyConsole().interactive() is False


def test_write_and_ask(monkeypatch: pytest.MonkeyPatch) -> None:
    out = Tty()
    monkeypatch.setattr(sys, "stdin", Tty("  trả lời \n\nyes"))
    monkeypatch.setattr(sys, "stdout", out)
    console = TtyConsole()
    console.write("một")
    console.write("hai\n")
    assert console.ask("? ") == "  trả lời "
    assert console.ask("? ") == ""
    assert console.ask("? ") == "yes"
    assert out.getvalue() == "một\nhai\n? ? ? "
    with pytest.raises(Refused):  # end of input is not an empty answer: a reading loop must stop
        console.ask("? ")


def run_on_pty(code: str, cwd: Path, typed: bytes = b"", pipe: Optional[str] = None) -> str:
    """Run `python -c code` on a pseudo terminal; `pipe` names one stream to replace by a pipe."""
    if sys.platform == "win32":  # written as a branch so that mypy on Windows skips `pty`
        raise AssertionError("pty chỉ có trên POSIX")
    else:
        import pty
        import select

        master, slave = pty.openpty()
        try:
            proc = subprocess.Popen(
                [sys.executable, "-c", code],
                cwd=str(cwd),
                stdin=subprocess.PIPE if pipe == "stdin" else slave,
                stdout=subprocess.PIPE if pipe == "stdout" else slave,
                stderr=slave,
            )
            if typed:
                os.write(master, typed)
            seen = b""
            deadline = time.monotonic() + 30
            # the slave stays open here: macOS drops unread output once its last descriptor closes
            while True:
                done = proc.poll() is not None
                if select.select([master], [], [], 0.05)[0]:
                    seen += os.read(master, 4096)
                elif done:
                    break
                assert time.monotonic() < deadline, seen
            piped = proc.communicate(input=b"" if pipe == "stdin" else None, timeout=30)[0]
            assert proc.returncode == 0, seen
            return (piped if pipe == "stdout" else seen).decode("utf-8")
        finally:
            os.close(master)
            os.close(slave)


@pytest.mark.skipif(os.name == "nt", reason="pty chỉ có trên POSIX")
def test_tty_console_true_under_pty_false_under_pipe(tmp_path: Path) -> None:
    assert run_on_pty(PRINT, tmp_path).strip() == "True"
    assert run_on_pty(PRINT, tmp_path, pipe="stdin").strip() == "False"
    assert run_on_pty(PRINT, tmp_path, pipe="stdout").strip() == "False"
    piped = subprocess.run(
        [sys.executable, "-c", PRINT], cwd=str(tmp_path), input=b"", capture_output=True, check=True
    )
    assert piped.stdout.strip() == b"False"


@pytest.mark.skipif(os.name == "nt", reason="pty chỉ có trên POSIX")
def test_tty_console_reads_a_typed_answer(tmp_path: Path) -> None:
    code = "from aw.console import TtyConsole; c = TtyConsole(); print('got=' + c.ask('Gõ yes: '))"
    assert "got=yes" in run_on_pty(code, tmp_path, typed=b"yes\n")


def test_environment_cannot_fake_a_terminal(tmp_path: Path) -> None:
    env = dict(os.environ, AW_INTERACTIVE="1", AW_HUMAN="1", AW_CONSOLE="tty", FORCE_TTY="1", TERM="xterm")
    piped = subprocess.run(
        [sys.executable, "-c", PRINT], cwd=str(tmp_path), env=env, input=b"", capture_output=True, check=True
    )
    assert piped.stdout.strip() == b"False"
