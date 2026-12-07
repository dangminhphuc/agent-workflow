"""Spec SP4a §5.6: talking to the person at the terminal.

Commands that are the person's alone call `require_human`. Nothing here reads the environment, a flag
or a file: whether there is a person is decided by the two standard streams only.
"""

from __future__ import annotations

import sys
from typing import Protocol


NOT_UTF8 = "chữ gõ vào không phải UTF-8; chưa ghi gì"


class Refused(Exception):
    """The command is not carried out; the message says why."""


class Console(Protocol):
    def interactive(self) -> bool:
        """Is a person at both ends?"""

    def write(self, text: str) -> None:
        """Show `text`, ending the line."""

    def ask(self, prompt: str) -> str:
        """Show `prompt` and read one line, without its line ending; Refused if it is not UTF-8."""

    def read_all(self, prompt: str) -> str:
        """Show `prompt` and read everything up to the end of the input (Ctrl-D); Refused if it is not UTF-8."""


READ_LIMIT = 100_000  # characters `read_all` takes; the callers' own limits are tighter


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
        try:
            line = sys.stdin.readline()
            line.encode("utf-8")  # a stream may pass such bytes on as surrogates
        except UnicodeError:
            raise Refused(NOT_UTF8) from None
        if not line:
            raise Refused("đầu vào đã đóng, chưa nhận được câu trả lời")
        return line.rstrip("\r\n")

    def read_all(self, prompt: str) -> str:
        sys.stdout.write(prompt)
        sys.stdout.flush()
        try:
            data = sys.stdin.read(READ_LIMIT + 1)
            data.encode("utf-8")
            if len(data) > READ_LIMIT:
                raise Refused("dài quá %d ký tự; chưa ghi gì" % READ_LIMIT)
        except UnicodeError:
            raise Refused(NOT_UTF8) from None
        return data


def require_human(console: Console) -> None:
    if not console.interactive():
        raise Refused("lệnh này chỉ chạy trong terminal tương tác của bạn")
