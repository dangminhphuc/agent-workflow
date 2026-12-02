"""The machine checks of `implement` (spec SP4b2 §5.3–5.10)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from aw import evidence
from aw.checks import Context, Finding

CHANGE_FILE = "change.md"


def rows(ctx: Context, table: str) -> List[Dict[str, str]]:
    """The rows of a table of `change.md`; none when there is no readable file (the checks that need it say so)."""
    parsed = ctx.parsed(CHANGE_FILE)
    if parsed.doc is None or parsed.error is not None:
        return []
    return list(parsed.doc.tables.get(table, []))


def _dotted(path: str) -> str:
    return os.path.splitext(path)[0].replace("\\", "/").replace("/", ".")


def _same_class(classname: str, path: str) -> bool:
    """A JUnit `classname` and a file: `tests.test_a` ~ `tests/test_a.py`, `com.x.Foo` ~ `src/test/java/com/x/Foo.java`."""
    wanted = _dotted(path)
    return bool(classname) and (classname == wanted or wanted.endswith("." + classname) or classname.endswith("." + wanted))


def covers(declared: str, test: str) -> bool:
    """Whether a `Test` cell of `Modified tests` names the test `<classname>::<name>`: the test as JUnit
    names it, `<file>::<name>`, or a file (every test of it)."""
    declared = declared.strip().strip("`")
    if declared == test:
        return True
    classname, _, name = test.partition("::")
    if "::" in declared:
        path, _, wanted = declared.partition("::")
        return wanted == name and _same_class(classname, path)
    return _same_class(classname, declared)


def declared_modified(ctx: Context) -> List[Tuple[str, str]]:
    """(`Test`, `Action`) of each row of `Modified tests`."""
    return [(r["Test"], r["Action"]) for r in rows(ctx, "Modified tests")]


def _saved(ctx: Context, code: str) -> Tuple[Optional[Dict[str, Any]], List[Finding]]:
    found = evidence.load(ctx, "test")
    if found is None or not isinstance(found.get("change"), dict):
        return None, [Finding(code, "chưa có lượt chạy test trên thay đổi; gọi `aw next`", evidence.TEST_FILE)]
    return found, []


def implement_02(ctx: Context) -> List[Finding]:
    """CAP-implement-02: the tests were run by the machine, on the base and on the current version of the
    change, and none that passed at the base is lost, none fails that did not already."""
    code = "CAP-implement-02"
    found, missing = _saved(ctx, code)
    if found is None:
        return missing
    base, change = found.get("base"), found["change"]
    if not isinstance(base, dict):
        return [Finding(code, "chưa có lượt chạy test ở điểm xuất phát; gọi `aw next`", evidence.TEST_FILE)]
    if change.get("change_version") != evidence.current_version(ctx):
        return [Finding(code, "lượt chạy test cuối không phải của phiên bản thay đổi hiện tại; gọi `aw next`", evidence.TEST_FILE)]
    out: List[Finding] = []
    for label, run in (("điểm xuất phát", base), ("thay đổi", change)):
        if run.get("broken"):
            out.append(Finding(code, "lượt chạy test ở %s hỏng: %s" % (label, run.get("problem")), evidence.TEST_FILE))
    if out:
        return out
    before: Dict[str, str] = base.get("tests", {})
    after: Dict[str, str] = change.get("tests", {})
    modified = declared_modified(ctx)
    for name, status in sorted(after.items()):
        if status in ("failure", "error") and before.get(name) not in ("failure", "error"):
            out.append(Finding(code, "test `%s` không đạt trên thay đổi (ở điểm xuất phát: %s)" % (name, before.get(name, "chưa có")), evidence.TEST_FILE))
    for name, status in sorted(before.items()):
        if status == "passed" and name not in after and not any(covers(t, name) for t, _ in modified):
            out.append(Finding(code, "test `%s` đạt ở điểm xuất phát mà vắng trên thay đổi; khai ở `Modified tests` của change.md" % name, evidence.TEST_FILE))
    return out
