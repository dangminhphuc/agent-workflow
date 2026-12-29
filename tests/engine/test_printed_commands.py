"""A command the engine prints can be typed as it is printed (the person of SP10a Task 8 was given
`aw reopen breakdown`, which the parser refuses)."""

from __future__ import annotations

import argparse
import ast
import re
import shlex
from pathlib import Path
from typing import Iterator, List, Set, Tuple

import pytest

import aw
from aw import cli

SRC = Path(aw.__file__).resolve().parent
_QUOTED = re.compile(r"`aw ([a-z][^`]*)`")


def printed() -> Iterator[Tuple[str, str]]:
    """(where, the words after `aw`) of each command in a text of the engine that names more than the command."""
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)) and n.body and isinstance(n.body[0], ast.Expr)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                for said in _QUOTED.findall(node.value):
                    yield "%s:%d" % (path.relative_to(SRC), node.lineno), said


def words(said: str) -> List[str]:
    """What a person would type: a value in the place of each `<…>`, `%s` and `…`, nothing for a `[…]`."""
    return shlex.split(re.sub(r"\[[^\]]*\]", "", re.sub(r"<[^>]*>|%[sd]|…", "1", said)))


def names(parser: argparse.ArgumentParser) -> Set[str]:
    """The names of the commands and of the commands under them."""
    found: Set[str] = set()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, under in action.choices.items():
                found |= {name} | names(under)
    return found


class _Wrong(Exception):
    pass


def refused(typed: List[str], monkeypatch: pytest.MonkeyPatch) -> str:
    """Why the parser does not take these words; a made-up value where only some are allowed is not looked at."""

    def error(self: argparse.ArgumentParser, message: str) -> None:
        raise _Wrong(message)

    monkeypatch.setattr(cli._Parser, "error", error)
    try:
        cli._parser().parse_args(typed)
    except _Wrong as e:
        return "" if "invalid choice: '1'" in str(e) else str(e)
    return ""


def test_every_command_printed_with_arguments_parses(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = [(where, said, words(said)) for where, said in printed()]
    known = names(cli._parser())
    given = [(where, said, typed) for where, said, typed in seen if not set(typed) <= known]  # `aw source add` names a command
    assert len(given) > 40
    bad = ["%s: `aw %s`: %s" % (where, said, why) for where, said, typed in given for why in [refused(typed, monkeypatch)] if why]
    assert bad == [], "\n".join(bad)
