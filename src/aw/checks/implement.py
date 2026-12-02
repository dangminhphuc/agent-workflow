"""The machine checks of `implement` (spec SP4b2 §5.3–5.10)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from aw import evidence, tasks
from aw.checks import Context, Finding, need
from aw.checks.breakdown import TASKS_FILE

CHANGE_FILE = "change.md"


rows = tasks.rows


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


def _proof_ok(entry: Dict[str, Any]) -> bool:
    ran = entry.get("proof")
    if not isinstance(ran, dict) or ran.get("problem") is not None or ran.get("exit_code") != 0:
        return False
    tests = ran.get("tests")
    return not (isinstance(tests, dict) and any(s in ("failure", "error") for s in tests.values()))


def _manual_ok(entry: Dict[str, Any]) -> bool:
    manual = entry.get("manual")
    return isinstance(manual, dict) and all(str(manual.get(k, "")).strip() for k in ("checked", "saw", "why_no_test")) and bool(manual.get("by"))


def implement_01(ctx: Context) -> List[Finding]:
    """CAP-implement-01: every task done, each by a proof the machine ran and saw pass, or by a manual
    record with who, what, what was seen and why no test."""
    code = "CAP-implement-01"
    plan, problems = need(ctx, TASKS_FILE, code)
    if plan is None:
        return problems
    saved = (evidence.load(ctx, "task") or {}).get("tasks", {})
    out: List[Finding] = []
    for item in tasks.items(ctx):
        if tasks.status(ctx, item.id) != tasks.DONE:
            out.append(Finding(code, "`%s` chưa xong (`aw task start`, `aw task done`)" % item.id, TASKS_FILE))
            continue
        entry = saved.get(item.id)
        if not isinstance(entry, dict) or not (_proof_ok(entry) or _manual_ok(entry)):
            out.append(Finding(code, "`%s` ghi là xong nhưng máy không thấy cách chứng minh đạt hay bản kiểm tay đủ ý" % item.id, evidence.TASK_FILE))
    return out


def implement_03(ctx: Context) -> List[Finding]:
    """CAP-implement-03: each file a commit changed is in the code of the task it was made for, or declared
    in `Outside plan` for that task (`none` for a commit no task owns)."""
    code = "CAP-implement-03"
    out: List[Finding] = []
    seen = set()
    plan = {i.id: i for i in tasks.items(ctx)}
    for commit, subject in ctx.git.log_since(ctx.base):
        owner = tasks.TASK_COMMIT.match(subject)
        if ctx.base is None and not (owner or subject.startswith(tasks.OUTSIDE_SUBJECT)):
            continue
        tid = owner.group(1) if owner else "none"
        for _, path in ctx.git.commit_changes(commit):
            item = plan.get(tid)
            if (item is not None and tasks.inside(item, path)) or tasks.declared_outside(ctx, tid, path):
                continue
            if (tid, path) not in seen:
                seen.add((tid, path))
                out.append(Finding(code, "file `%s` đổi ở %s ngoài phần mã của nó mà chưa khai ở `Outside plan`" % (path, tid if owner else "lúc không có task")))
    return out
