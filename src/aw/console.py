"""Spec SP4a §5.6: talking to the person at the terminal.

Commands that are the person's alone call `require_human`. Nothing here reads the environment, a flag
or a file: whether there is a person is decided by the two standard streams only.
"""

from __future__ import annotations

import sys
from typing import Protocol


class Refused(Exception):
    """The command is not carried out; the message says why."""


class Console(Protocol):
    def interactive(self) -> bool:
        """Is a person at both ends?"""

    def write(self, text: str) -> None:
        """Show `text`, ending the line."""

    def ask(self, prompt: str) -> str:
        """Show `prompt` and read one line, without its line ending."""


class TtyConsole:
    """The process's own terminal."""

    def interactive(self) -> bool:
        try:
            return sys.stdin.isatty() and sys.stdout.isatty()
        except (AttributeError, ValueError):  # a stream that is absent or closed
            return False

    def write(self, text: str) -> None:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        sys.stdout.flush()

    def ask(self, prompt: str) -> str:
        sys.stdout.write(prompt)
        sys.stdout.flush()
        line = sys.stdin.readline()
        if not line:
            raise Refused("đầu vào đã đóng, chưa nhận được câu trả lời")
        return line.rstrip("\r\n")


def require_human(console: Console) -> None:
    if not console.interactive():
        raise Refused("lệnh này chỉ chạy trong terminal tương tác của bạn")
