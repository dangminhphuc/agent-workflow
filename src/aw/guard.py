"""Spec SP5a §5.1: the rules `aw guard` applies before an agent's tool call.

This module knows no agent: an adapter turns its agent's tool call into a neutral `kind` and a few
fields, and turns the `Decision` back. A denial is one instruction in Vietnamese that says what to do
instead; anything it quotes goes through `pointers.shown` (INV-015).
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass
from typing import List, Optional, Union

from aw.pointers import shown


@dataclass(frozen=True)
class Allow:
    pass


@dataclass(frozen=True)
class Deny:
    reason: str


@dataclass(frozen=True)
class Rewrite:
    command: str


Decision = Union[Allow, Deny, Rewrite]

AW_FORMS = (("aw",), ("python3", "aw/aw.py"), ("python", "aw/aw.py"))
GIT_SUBCOMMANDS = ("status", "diff", "log", "show")
GIT_NEEDS_FLAGS = ("diff", "log", "show")
GIT_ADDED_FLAGS = ("--no-textconv", "--no-ext-diff")
_GIT_LONG_BANNED = ("--output", "--ext-diff", "--textconv")
_READERS = ("cat", "head", "tail", "less", "more", "ls", "grep", "rg", "find", "sed", "awk", "wc", "file", "stat")
_OPERATORS = ";&|<>()`\n"

_HOW = "chạy lệnh của dự án bằng `aw run -- <lệnh>`, đọc file bằng tool đọc, sửa file bằng tool sửa"


def _operator(command: str) -> Optional[str]:
    """The first shell operator outside quotes (inside double quotes only `$` and a backtick count);
    `"?"` for a quote that never closes."""
    quote = ""
    i = 0
    while i < len(command):
        c = command[i]
        if quote == "'":
            if c == "'":
                quote = ""
        elif quote == '"':
            if c == "\\":
                i += 1
            elif c == '"':
                quote = ""
            elif c in "$`":
                return c
        elif c == "\\":
            i += 1
        elif c in "'\"":
            quote = c
        elif c == "$" or c in _OPERATORS:
            return "\\n" if c == "\n" else c
        i += 1
    return "?" if quote else None



def _banned_git_flag(tokens: List[str]) -> Optional[str]:
    for t in tokens:
        if t == "-o" or (t.startswith("-o") and not t.startswith("--")):
            return t
        for flag in _GIT_LONG_BANNED:
            if t == flag or t.startswith(flag + "="):
                return t
    return None


def _git(tokens: List[str]) -> Decision:
    if len(tokens) < 2 or tokens[1] not in GIT_SUBCOMMANDS:
        return Deny("git chỉ được `status`, `diff`, `log`, `show`, và tên lệnh con phải đứng ngay sau `git`; lệnh khác do người làm")
    banned = _banned_git_flag(tokens[2:])
    if banned is not None:
        return Deny("cờ `%s` của git không được dùng (nó ghi file hay chạy lệnh ngoài); bỏ cờ đó" % shown(banned))
    if tokens[1] in GIT_NEEDS_FLAGS:
        missing = [f for f in GIT_ADDED_FLAGS if f not in tokens[2:]]
        if missing:
            return Rewrite(shlex.join(tokens[:2] + missing + tokens[2:]))
    return Allow()


def shell_rule(command: str) -> Decision:
    """Judge a shell command from its text alone (spec §5.1.1). It does not know the stage."""
    if not command.strip():
        return Deny("lệnh rỗng; chạy `aw next` để biết việc kế")
    op = _operator(command)
    if op == "?":
        return Deny("lệnh có dấu nháy không đóng; viết lại một lệnh đơn")
    if op is not None:
        return Deny("lệnh có toán tử shell `%s` ngoài dấu nháy; mỗi lần gọi một lệnh đơn, không nối, không chuyển hướng" % op)
    try:
        tokens = shlex.split(command)
    except ValueError:
        return Deny("lệnh có dấu nháy không đóng; viết lại một lệnh đơn")
    if not tokens:
        return Deny("lệnh rỗng; chạy `aw next` để biết việc kế")
    for form in AW_FORMS:
        if tuple(tokens[: len(form)]) == form:
            return Allow()
    if tokens[0] == "git":
        return _git(tokens)
    if tokens[0] == "cd":
        return Deny("không đổi thư mục: mọi lệnh chạy ở gốc worktree; " + _HOW)
    if tokens[0] in _READERS:
        return Deny("đọc file bằng tool đọc, không bằng `%s`; " % shown(tokens[0]) + _HOW)
    return Deny("lệnh `%s` không được chạy trực tiếp: " % shown(tokens[0]) + _HOW)
