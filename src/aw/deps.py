"""The dependencies of a tree, as a command of the repo lists them (spec SP4d1 §5.4): the contract `aw-deps/1`.
The engine reads the JSON and compares two lists; how a dependency is found, in which language, is the command's."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

from aw import basetree
from aw.checks import Context
from aw.git import Git
from aw.secrets import scan_secrets

FORMAT = "aw-deps/1"
MAX_DEPENDENCIES = 20000
MAX_TEXT = 300


class DepsError(Exception):
    pass


@dataclass(frozen=True)
class Dep:
    ecosystem: str
    name: str
    version: str
    direct: bool
    pinned: bool

    def id(self) -> Tuple[str, str]:
        return self.ecosystem, key(self.name)


def key(name: str) -> str:
    """How a name is compared: without outer blanks, lower case, a run of `-`, `_`, `.` as one `-`."""
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def _text(value: Any, what: str, empty: bool = False) -> str:
    if not isinstance(value, str) or (not value.strip() and not empty):
        raise DepsError("`%s` phải là chữ không rỗng" % what)
    if len(value) > MAX_TEXT or not value.isprintable():
        raise DepsError("`%s` quá dài hay có ký tự điều khiển" % what)
    if scan_secrets(value):
        raise DepsError("`%s` giống một secret; không ghi" % what)
    return value.strip()


def read(raw: bytes) -> List[Dep]:
    """The dependencies of an `aw-deps/1` report; DepsError when it is anything else."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        raise DepsError("báo cáo phụ thuộc không phải JSON") from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise DepsError("báo cáo phụ thuộc phải có `format` là `%s`" % FORMAT)
    listed = data.get("dependencies")
    if not isinstance(listed, list) or len(listed) > MAX_DEPENDENCIES:
        raise DepsError("`dependencies` phải là danh sách không quá %d phần tử" % MAX_DEPENDENCIES)
    out: List[Dep] = []
    for found in listed:
        if not isinstance(found, dict):
            raise DepsError("mỗi phụ thuộc phải là một đối tượng")
        direct, pinned = found.get("direct"), found.get("pinned")
        if not isinstance(direct, bool) or not isinstance(pinned, bool):
            raise DepsError("`direct` và `pinned` phải là true hay false")
        out.append(Dep(_text(found.get("ecosystem"), "ecosystem"), _text(found.get("name"), "name"), _text(found.get("version"), "version", True), direct, pinned))
    return out


def listing(ctx: Context, git: Git) -> Tuple[Optional[List[Dep]], str]:
    """Run the `list` command of the declaration at the tree of `git`: its dependencies, or why not (None, why)."""
    from aw.machine_runs import run_command

    if ctx.declaration is None:
        return None, "chưa đọc được lời khai"
    command = ctx.declaration.declaration.dependency_commands().get("list")
    if command is None:
        return None, "lời khai không có lệnh `list` ở `### Dependency commands`"
    ran, why = run_command(ctx, git, command)
    if why is not None:
        return None, "lệnh `list`: %s" % why
    if ran.report is None:
        return None, "lệnh `list` không ghi báo cáo"
    try:
        return read(ran.report), ""
    except DepsError as e:
        return None, "lệnh `list`: %s" % e


def listing_at(ctx: Context, commit: str) -> Tuple[Optional[List[Dep]], str]:
    """`listing` at a commit (a temporary tree), made once for each commit and declaration of a context."""
    command = ctx.declaration.declaration.dependency_commands().get("list") if ctx.declaration is not None else None
    at = (commit, command.argv_text if command is not None else "")
    cached: Optional[Tuple[Optional[List[Dep]], str]] = ctx._deps.get(at)
    if cached is not None:
        return cached
    with basetree.checkout(ctx.git, commit) as tree:
        found = listing(ctx, Git(tree))
    ctx._deps[at] = found
    return found


def changes(base: Optional[List[Dep]], now: List[Dep]) -> Tuple[List[Dep], List[Dep]]:
    """(the direct dependencies the change adds, the other ones it adds or moves to another version)."""
    before = base or []
    direct: Set[Tuple[str, str]] = {d.id() for d in before if d.direct}
    same: Set[Tuple[str, str, str]] = {d.id() + (d.version,) for d in before}
    new = [d for d in now if d.direct and d.id() not in direct]
    seen = {d.id() for d in new}
    changed = [d for d in now if d.id() not in seen and d.id() + (d.version,) not in same]
    return new, changed
