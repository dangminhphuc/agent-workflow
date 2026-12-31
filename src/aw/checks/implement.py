"""The machine checks of `implement` (spec SP4b2 §5.3–5.10)."""

from __future__ import annotations

import re

import os
from typing import Any, Dict, List, Optional, Set, Tuple

from aw import approvals, deps, evidence, exceptions, knowledge, scan, tasks
from aw.checks import Context, Finding, approved_by_rule, need
from aw.checks.breakdown import MANUAL, TASKS_FILE, proof_of
from aw.checks.design import DESIGN_FILE
from aw.checks.require import REQUIREMENTS_FILE
from aw.declaration import pattern_regex
from aw.text import digest

CHANGE_FILE = "change.md"


rows = tasks.rows


def _dotted(path: str) -> str:
    return os.path.splitext(path)[0].replace("\\", "/").replace("/", ".")


def _same_class(classname: str, path: str) -> bool:
    """A JUnit `classname` and a file: `tests.test_a` ~ `tests/test_a.py`, `com.x.Foo` ~ `src/test/java/com/x/Foo.java`."""
    wanted = _dotted(path)
    return bool(classname) and (
        classname == wanted
        or wanted.endswith("." + classname)
        or classname.endswith("." + wanted)
        or classname.startswith(wanted + ".")  # a test of a class of the file: `tests.test_a.TestX`
    )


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


# --- security: CAP-implement-05, 06, 07, 08 ----------------------------------------------------------

_PENDING = "chưa làm, thuộc SP4d"
# the states of a group that block (`reputation` is the last that is still `pending`)
_BAD_GROUP = {
    "pending": _PENDING,
    "not-declared": "chưa khai lệnh trong `Security scans` của lời khai (hay tắt kèm lý do)",
    "failed": "không chạy được",
}


def excused(ctx: Context, item: str, key: Optional[str] = None) -> bool:
    """Whether an item that blocks is not held against the change for now: a person confirmed an exception for
    exactly this content, or one waits for them (`CAP-implement-13` asks them; the stage cannot end before)."""
    return exceptions.status(ctx, item, key if key is not None else exceptions.blocking(ctx).get(item, item))[0] != "none"


def _security(ctx: Context, code: str) -> Tuple[Optional[Dict[str, Any]], List[Finding]]:
    found = evidence.load(ctx, "security")
    if found is None or not evidence.security_final(ctx):
        return None, [Finding(code, "chưa có kết quả quét trên phiên bản hiện tại của thay đổi: agent gọi `aw next`", evidence.SECURITY_FILE)]
    return found, []


def implement_05(ctx: Context) -> List[Finding]:
    """CAP-implement-05: every group that must run ran; no secret that blocks (a new one, one in a file the change
    touches) without an exception the person confirmed."""
    code = "CAP-implement-05"
    found, problems = _security(ctx, code)
    if found is None:
        return problems
    out: List[Finding] = []
    for name, state in sorted(found.get("groups", {}).items()):
        if name == "reputation" or state not in _BAD_GROUP:
            continue
        item = "group:%s" % name
        if not excused(ctx, item):
            why = found.get("tools", {}).get(name, {}).get("why", "")
            out.append(Finding(code, "nhóm quét `%s` %s (mục `%s`)" % (name, _BAD_GROUP[state] + (": " + why if why else ""), item), evidence.SECURITY_FILE))
    for hit in found.get("findings", []):
        group = str(hit.get("group", ""))
        if group.startswith("rule:") or not hit.get("blocking") or excused(ctx, scan.item_of(hit), exceptions.key_of(hit)):
            continue
        if group == "secret":
            why = "mới" if hit.get("new") else "có sẵn trong file thay đổi đụng tới"
            out.append(Finding(code, "secret %s ở `%s` dòng %s (%s), mục `%s`" % (why, hit["file"], hit["line"], hit["kind"], scan.item_of(hit)), evidence.SECURITY_FILE))
        else:
            where = "ở `%s` dòng %s " % (hit["file"], hit["line"]) if hit.get("file") else ""
            out.append(Finding(code, "phát hiện mới của nhóm `%s` mức %s %s(%s), mục `%s`" % (group, hit.get("level"), where, hit["kind"], scan.item_of(hit)), evidence.SECURITY_FILE))
    return out


def implement_06(ctx: Context) -> List[Finding]:
    """CAP-implement-06: every machine rule of the repo ran, and none is broken newly (old breaks are recorded)."""
    code = "CAP-implement-06"
    found, problems = _security(ctx, code)
    if found is None:
        return problems
    out: List[Finding] = []
    for broken in found.get("rules", {}).get("broken", []):
        item = "group:rule:%s" % broken["name"]
        if not excused(ctx, item):
            out.append(Finding(code, "luật `%s` không chạy được: %s (mục `%s`)" % (broken["name"], broken["problem"], item), evidence.SECURITY_FILE))
    for hit in found.get("findings", []):
        if str(hit.get("group", "")).startswith("rule:") and hit.get("blocking") and not excused(ctx, scan.item_of(hit), exceptions.key_of(hit)):
            out.append(Finding(code, "vi phạm luật mới ở `%s` dòng %s: %s (mục `%s`)" % (hit["file"], hit["line"], hit["kind"], scan.item_of(hit)), evidence.SECURITY_FILE))
    return out


def implement_07(ctx: Context) -> List[Finding]:
    """CAP-implement-07: each line the change adds that matches an inline switch has a row of `Suppressions`
    (Location `code:<file>#L<n>`) with a reason."""
    code = "CAP-implement-07"
    if ctx.declaration is None:
        return [Finding(code, "chưa đọc được lời khai")]
    head = ctx.git.head("HEAD")
    if head is None:
        return []
    patterns = []
    for pattern in ctx.declaration.declaration.inline_suppressions():
        try:
            patterns.append(re.compile(pattern))
        except re.error:
            continue
    declared = {r["Location"].strip("`"): r["Reason"].strip() for r in rows(ctx, "Suppressions")}
    out: List[Finding] = []
    for _, path in ctx.git.changed(ctx.base, head):
        for number, text in ctx.git.added_lines(ctx.base, head, path):
            if any(p.search(text) for p in patterns):
                where = "code:%s#L%d" % (path, number)
                if not declared.get(where):
                    out.append(Finding(code, "chỗ tắt tại chỗ ở `%s` dòng %d chưa khai ở `Suppressions` (Location `%s`, kèm lý do)" % (path, number, where), "change.md"))
    return out


def implement_08(ctx: Context) -> List[Finding]:
    """CAP-implement-08: each new direct dependency exists, is old enough, is not just released and is pinned by
    hash; none that the change adds or moves is marked malicious. What the command did not say blocks. Turned off
    by the declaration: the result says so."""
    code = "CAP-implement-08"
    found, problems = _security(ctx, code)
    if found is None:
        return problems
    state = found.get("groups", {}).get("reputation")
    record = found.get("dependencies", {})
    out: List[Finding] = []
    if state in _BAD_GROUP and not excused(ctx, "group:reputation"):
        why = record.get("why", "")
        out.append(Finding(code, "kiểm danh tiếng phụ thuộc %s (mục `group:reputation`)" % (_BAD_GROUP[state] + (": " + why if why else "")), evidence.SECURITY_FILE))
    for verdict in record.get("verdicts", []):
        if not verdict.get("ok") and not excused(ctx, verdict["item"]):
            out.append(Finding(code, "%s (mục `%s`)" % (verdict.get("why") or "không đạt", verdict["item"]), evidence.SECURITY_FILE))
    return out


def implement_14(ctx: Context) -> List[Finding]:
    """CAP-implement-14: every exception that counts has a reason and the mark of a person that still covers
    exactly the work, the item, the content and the reason."""
    code = "CAP-implement-14"
    out: List[Finding] = []
    for entry in exceptions.of_implement(ctx):
        if not entry["reason"].strip():
            out.append(Finding(code, "`%s` không có lý do" % entry["id"], evidence.SECURITY_FILE))
            continue
        mark = approvals.in_force(ctx.records, entry["id"], ("confirm", "reject"))
        want = exceptions.sign(ctx.work.name, entry["item"], entry["key"], entry["reason"])
        if mark is not None and mark.kind == "confirm" and mark.digest != want:
            out.append(Finding(code, "dấu xác nhận của `%s` không còn khớp mục, nội dung và lý do hiện tại" % entry["id"], evidence.SECURITY_FILE))
    return out


def implement_13(ctx: Context) -> List[Finding]:
    """CAP-implement-13: an exception waits for a person's mark."""
    return [
        Finding("CAP-implement-13", "`%s` chờ người: `aw confirm %s` hay `aw reject %s <lý do>`" % (i, i, i))
        for i in exceptions.pending(ctx)
    ]


# --- the statement of the change: CAP-implement-04, 09, 10, 11, 12; INV-006, 009, 010, 012 -----------


def _reports(ctx: Context) -> Optional[Tuple[Dict[str, str], Dict[str, str]]]:
    """(tests at the starting commit, tests on the change); None while the machine has not run both."""
    found = evidence.load(ctx, "test")
    if found is None or not isinstance(found.get("base"), dict) or not isinstance(found.get("change"), dict):
        return None
    return dict(found["base"].get("tests", {})), dict(found["change"].get("tests", {}))


def _gone(ctx: Context) -> Optional[List[str]]:
    reports = _reports(ctx)
    if reports is None:
        return None
    before, after = reports
    return sorted(n for n in before if n not in after)


def _renamed(ctx: Context, name: str) -> Optional[str]:
    """The new name a row of `Modified tests` gives the test `name`, when it is on the change."""
    reports = _reports(ctx)
    for declared, action in declared_modified(ctx):
        if covers(declared, name) and action.strip().startswith("renamed "):
            new = action.strip()[len("renamed ") :].strip().strip("`")
            if reports is not None and any(n == new or n.endswith("::" + new) for n in reports[1]):
                return new
    return None


def implement_04(ctx: Context) -> List[Finding]:
    """CAP-implement-04: a test of the starting commit that the change deletes or renames, and a file of tests it
    edits, are declared in `Modified tests`."""
    code = "CAP-implement-04"
    reports = _reports(ctx)
    head = ctx.git.head("HEAD")
    if reports is None or head is None or ctx.base is None:
        return []
    before, _ = reports
    out: List[Finding] = []
    modified = declared_modified(ctx)
    for name in _gone(ctx) or []:
        rows_ = [a.strip() for t, a in modified if covers(t, name)]
        if not any(a == "deleted" or a.startswith("renamed ") for a in rows_):
            out.append(Finding(code, "test `%s` có ở điểm xuất phát mà vắng trên thay đổi: khai `deleted` hay `renamed <tên mới>` ở `Modified tests`" % name, CHANGE_FILE))
    edited = {p for s, p in ctx.git.changed(ctx.base, head) if s in ("M", "D")}
    for name in sorted(before):
        classname, _, fn = name.partition("::")
        for path in sorted(edited):
            if not _same_class(classname, path):
                continue
            raw = ctx.git.show(ctx.base, path)
            if raw is not None and fn and fn in raw.decode("utf-8", "replace") and not any(covers(t, name) for t, _ in modified):
                out.append(
                    Finding(
                        code,
                        "file `%s` chứa test `%s` và bị sửa: khai ở `Modified tests` — có thể khai theo file: một dòng "
                        "`Test` ghi đúng đường dẫn file là phủ mọi test trong nó" % (path, name),
                        CHANGE_FILE,
                    )
                )
    return out


def _tree_deps(ctx: Context, commit: Optional[str]) -> Tuple[Dict[str, str], List[str]]:
    """name -> version of the direct dependencies at `commit`, as the `list` command of the declaration says (spec
    SP4d1 §5.4); and what could not be read. No such command is a problem only while the dependency check is on."""
    if commit is None:
        return {}, []
    found, why = deps.listing_at(ctx, commit)
    if found is None:
        quiet = ctx.declaration is not None and not ctx.declaration.declaration.reputation() and "không có lệnh `list`" in why
        return {}, [] if quiet else [why]
    out: Dict[str, str] = {}
    bad: List[str] = []
    ecosystem: Dict[str, str] = {}
    for d in found:
        if not d.direct:
            continue
        name = deps.key(d.name)
        if name in out and ecosystem[name] != d.ecosystem:
            bad.append("`%s` có ở hai hệ sinh thái (`%s`, `%s`) trong danh sách của lệnh `list`; máy không chọn bừa" % (d.name, ecosystem[name], d.ecosystem))
            continue
        out[name] = d.version
        ecosystem[name] = d.ecosystem
    return out, bad


def new_deps(ctx: Context) -> Tuple[Dict[str, str], List[str]]:
    """name -> version of the direct dependencies on the change that the starting commit lacks; and what could not be read."""
    head = ctx.git.head("HEAD")
    now, bad_now = _tree_deps(ctx, head)
    before, bad_before = _tree_deps(ctx, ctx.base)
    # what the command says about the head always counts: with it broken, what is new cannot be known
    return {n: v for n, v in now.items() if n not in before}, bad_now + ["điểm xuất phát: %s" % b for b in bad_before if b not in bad_now]


def _dep_rows(ctx: Context) -> Dict[str, Dict[str, str]]:
    return {deps.key(r["Name"].strip("`")): r for r in rows(ctx, "New dependencies")}


def _names_in(option: str) -> List[str]:
    out: List[str] = []
    for line in option.split("\n"):
        m = re.match(r"\s*[-*]?\s*Dependencies\s*:\s*(.*)", line, re.I)
        if m:
            for part in m.group(1).split(","):
                got = re.match(r"\s*`?([A-Za-z0-9][A-Za-z0-9._-]*)", part)
                if got:
                    out.append(deps.key(got.group(1)))
    return out


def _decision_names(ctx: Context, dec: str, name: str) -> Optional[str]:
    """Why `dec` does not name the dependency `name` in its chosen option; None when it does."""
    doc = ctx.parsed(DESIGN_FILE).doc
    item = doc.item(dec) if doc is not None else None
    if item is None:
        return "`%s` không có trong design.md" % dec
    chosen = item.fields.get("Chosen", "").strip()
    option = item.subsections.get("Option %s" % chosen)
    if not chosen or option is None:
        return "`%s` chưa chọn phương án" % dec
    if name not in _names_in(option):
        return "phương án `%s` của `%s` không nêu `%s` ở dòng `Dependencies:`" % (chosen, dec, name)
    return None


def _points_to_decision(reason: str) -> Optional[str]:
    m = re.fullmatch(r"`?(DEC-[1-9][0-9]*)`?", reason.strip())
    return m.group(1) if m else None


def implement_09(ctx: Context) -> List[Finding]:
    """CAP-implement-09: each new direct dependency has a row in `New dependencies`, with a decision that names it
    or a reason."""
    code = "CAP-implement-09"
    if ctx.git.head("HEAD") is None:
        return []
    new, bad = new_deps(ctx)
    out = [Finding(code, "không đọc được phụ thuộc: %s" % why, "change.md") for why in bad]
    table = _dep_rows(ctx)
    for name in sorted(new):
        row = table.get(name)
        if row is None:
            out.append(Finding(code, "phụ thuộc mới `%s` chưa khai ở `New dependencies` (Name, Version, Decision or reason)" % name, CHANGE_FILE))
            continue
        why = row["Decision or reason"].strip()
        dec = _points_to_decision(why)
        if dec is not None:
            problem = _decision_names(ctx, dec, name)
            if problem is not None:
                out.append(Finding(code, "phụ thuộc `%s`: %s" % (name, problem), CHANGE_FILE))
        elif not why:
            out.append(Finding(code, "phụ thuộc `%s` không có quyết định và không có lý do" % name, CHANGE_FILE))
    return out


def dep_digest(work: str, name: str, version: str, reason: str) -> str:
    """What the mark of a person on a dependency covers: the work, the name, the version in the file, the reason."""
    return digest("\n".join([work, "dep:" + name, version, reason]))


def deps_needing_people(ctx: Context) -> Dict[str, Tuple[str, str]]:
    """name -> (version, reason) of the new dependencies that point to no decision, or to one the person has not read:
    a rule approved the design in their place, and a new dependency is never a rule's to agree to."""
    if ctx.git.head("HEAD") is None:
        return {}
    new, _ = new_deps(ctx)
    table = _dep_rows(ctx)
    out: Dict[str, Tuple[str, str]] = {}
    for name, version in new.items():
        row = table.get(name)
        if row is None:
            continue
        why = row["Decision or reason"].strip()
        if why and _points_to_decision(why) is None:
            out[name] = (version, why)
        elif why and approved_by_rule(ctx, "design") is not None:
            out[name] = (version, "%s (quyết định do luật duyệt thay, chưa ai đọc)" % why)
    return out


def _dep_mark(ctx: Context, name: str, version: str, reason: str) -> Optional[approvals.Record]:
    return approvals.in_force(ctx.records, "dep:" + name, ("confirm", "reject")) if reason else None


def dep_state(ctx: Context, name: str, version: str, reason: str) -> str:
    """`confirmed`, `rejected` or `pending` for the dependency as it is now."""
    mark = _dep_mark(ctx, name, version, reason)
    want = dep_digest(ctx.work.name, name, version, reason)
    if mark is None or mark.digest != want:
        return "pending"
    return "rejected" if mark.kind == "reject" else "confirmed"


def deps_waiting(ctx: Context) -> List[str]:
    return sorted(n for n, (v, r) in deps_needing_people(ctx).items() if dep_state(ctx, n, v, r) == "pending")


def implement_10(ctx: Context) -> List[Finding]:
    """CAP-implement-10: a new dependency with no decision waits for a person."""
    return [Finding("CAP-implement-10", "phụ thuộc `%s` không trỏ tới quyết định nào người đã duyệt, chờ người: `aw confirm dep:%s`" % (n, n)) for n in deps_waiting(ctx)]


def implement_11(ctx: Context) -> List[Finding]:
    """CAP-implement-11: a dependency a person sent back is not counted; the agent drops it or writes the reason again."""
    out: List[Finding] = []
    for name, (version, reason) in sorted(deps_needing_people(ctx).items()):
        if dep_state(ctx, name, version, reason) == "rejected":
            out.append(Finding("CAP-implement-11", "người từ chối phụ thuộc `%s`: bỏ nó, thay nó, hay viết lại lý do ở `New dependencies`" % name, CHANGE_FILE))
    return out


def implement_12(ctx: Context) -> List[Finding]:
    """CAP-implement-12: each requirement and decision a person marked `Durable: yes` has a knowledge document
    the change adds or edits, and a row of `Knowledge` that points to it."""
    code = "CAP-implement-12"
    head = ctx.git.head("HEAD")
    if head is None or ctx.declaration is None:
        return []
    marked: List[str] = []
    for rel in (REQUIREMENTS_FILE, DESIGN_FILE):
        doc = ctx.parsed(rel).doc
        if doc is not None:
            marked += [i.id for i in doc.items if i.fields.get("Durable") == "yes" and i.id.split("-")[0] in ("REQ", "DEC")]
    if not marked:
        return []
    touched = {p for s, p in ctx.git.changed(ctx.base, head) if s in ("A", "M")}
    found = {d.path: d for d in knowledge.documents(ctx.git, head, ctx.declaration.declaration.knowledge_documents())}
    table = {r["Item"].strip("`"): r["Document"].strip().strip("`") for r in rows(ctx, "Knowledge")}
    out: List[Finding] = []
    for item in marked:
        pointer = table.get(item, "")
        path = pointer[len("doc:") :] if pointer.startswith("doc:") else ""
        if not path:
            out.append(Finding(code, "`%s` cần lưu bền: khai ở `Knowledge` một con trỏ `doc:<file>`" % item, CHANGE_FILE))
        elif path not in touched:
            out.append(Finding(code, "`%s` trỏ `%s` mà thay đổi không thêm hay sửa file đó" % (item, path), CHANGE_FILE))
        elif path not in found or found[path].problem is not None:
            out.append(Finding(code, "`%s`: `%s` không đúng khuôn tri thức (%s)" % (item, path, found[path].problem if path in found else "không phải tài liệu tri thức"), CHANGE_FILE))
    return out


def _requirements(ctx: Context) -> List[Any]:
    doc = ctx.parsed(REQUIREMENTS_FILE).doc
    return [i for i in doc.items if i.id.startswith("REQ-")] if doc is not None else []


def _test_rows(ctx: Context) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for r in rows(ctx, "Tests"):
        out.setdefault(r["Requirement"].strip("`"), []).append(r["Test"].strip().strip("`"))
    return out


def _test_pointer(cell: str) -> Tuple[str, str]:
    """(file, test name) of a `test:<file>::<tên>` pointer; empty strings when it is another shape."""
    if not cell.startswith("test:") or "::" not in cell:
        return "", ""
    path, _, name = cell[len("test:") :].partition("::")
    return path, name


def inv_006(ctx: Context) -> List[Finding]:
    """INV-006: each requirement has a row in `Tests` for a test that passed on the change and is in its file, or a
    manual task that serves it with a person's record."""
    code = "INV-006"
    reports = _reports(ctx)
    if reports is None:
        return []
    after = reports[1]
    head = ctx.git.head("HEAD")
    manual = _manual_served(ctx)
    table = _test_rows(ctx)
    out: List[Finding] = []
    for req in _requirements(ctx):
        if req.id in manual:
            continue
        good = False
        for cell in table.get(req.id, []):
            path, name = _test_pointer(cell)
            raw = ctx.git.show(head, path) if head is not None and path else None
            if name and raw is not None and name in raw.decode("utf-8", "replace") and any(
                n.endswith("::" + name) and s == "passed" for n, s in after.items()
            ):
                good = True
        if not good:
            out.append(Finding(code, _inv_006_said(req.id, after), CHANGE_FILE))
    return out


def _inv_006_said(req_id: str, after: Dict[str, str]) -> str:
    """The INV-006 finding: with an example pointer built from the last report's passed tests, when there is one."""
    example = ""
    for name in sorted(after):
        if after[name] != "passed":
            continue
        dotted, _, fn = name.rpartition("::")
        if dotted and fn:
            example = "test:%s::%s" % (dotted.replace(".", "/") + ".py", fn)
            break
    if not example:
        return "`%s` chưa có test `passed` ở lượt cuối ghi ở `Tests` (`test:<file>::<tên>`), cũng chưa có task kiểm tay phục vụ nó" % req_id
    return (
        "`%s` chưa có test `passed` ở lượt cuối ghi ở `Tests` (`test:<file>::<tên>`, ví dụ từ báo cáo cuối: `%s`), "
        "cũng chưa có task kiểm tay phục vụ nó" % (req_id, example)
    )


def _manual_served(ctx: Context) -> Set[str]:
    """The requirements a manual task serves whose record is complete."""
    saved = (evidence.load(ctx, "task") or {}).get("tasks", {})
    served: Set[str] = set()
    for item in tasks.items(ctx):
        if proof_of(item) == MANUAL and tasks.status(ctx, item.id) == tasks.DONE:
            entry = saved.get(item.id)
            if isinstance(entry, dict) and _manual_ok(entry):
                served |= set(re.findall(r"REQ-[1-9][0-9]*", item.fields.get("Serves", "")))
    return served


def inv_009(ctx: Context) -> List[Finding]:
    """INV-009 at `implement`: each requirement that keeps behaviour has a test that was on the starting commit."""
    code = "INV-009"
    reports = _reports(ctx)
    if reports is None:
        return []
    before = reports[0]
    table = _test_rows(ctx)
    out: List[Finding] = []
    for req in _requirements(ctx):
        if req.fields.get("Kind") != "preserve":
            continue
        names = [_test_pointer(c)[1] for c in table.get(req.id, [])]
        if not any(n and any(b.endswith("::" + n) for b in before) for n in names):
            out.append(Finding(code, "`%s` giữ hành vi mà chưa có test có ở điểm xuất phát ghi ở `Tests` (`test:<file>::<tên>`)" % req.id, CHANGE_FILE))
    return out


def inv_010(ctx: Context) -> List[Finding]:
    """INV-010: no test of the starting commit is gone from the change, unless declared as renamed to one that is there."""
    return [
        Finding("INV-010", "test `%s` có ở điểm xuất phát mà vắng trên thay đổi; việc này chỉ được đổi tên (`renamed <tên mới>`, tên mới có trên thay đổi)" % n, CHANGE_FILE)
        for n in _gone(ctx) or []
        if _renamed(ctx, n) is None
    ]


def inv_011(ctx: Context) -> List[Finding]:
    """INV-011 (`perf`): measurements of the starting commit and of the change, taken the same way, by the machine.
    Whether a target is met is for `verify`."""
    code = "INV-011"
    found = evidence.load(ctx, "performance")
    if found is None:
        return [Finding(code, "chưa có số đo do máy ghi (`performance.json`): agent gọi `aw next`")]
    if ctx.base is None:
        return [Finding(code, "việc `perf` có `Base: none`: không đo được số trước")]
    if not evidence.performance_final(ctx):
        return [Finding(code, "số đo đã cũ so với thay đổi hay lời khai: agent gọi `aw next`")]
    out: List[Finding] = []
    sides = {}
    for key, name in (("base", "điểm xuất phát"), ("change", "thay đổi")):
        side = found.get(key)
        side = side if isinstance(side, dict) else {}
        metrics = side.get("metrics")
        if side.get("problem") is not None or not isinstance(metrics, dict) or not metrics:
            out.append(Finding(code, "không có số đo trên %s: %s" % (name, side.get("problem") or "trống")))
            continue
        sides[key] = {str(m): str(v[1]) for m, v in metrics.items()}
    if not out and sides["base"] != sides["change"]:
        out.append(Finding(code, "số đo hai bên khác tập metric hay đơn vị"))
    return out


def inv_012(ctx: Context) -> List[Finding]:
    """INV-012 (`chore`): no file of the change is production code; each library whose version changed is declared."""
    code = "INV-012"
    head = ctx.git.head("HEAD")
    if head is None or ctx.declaration is None:
        return []
    patterns = [pattern_regex(p) for p in ctx.declaration.declaration.production()]
    out: List[Finding] = []
    for _, path in ctx.git.changed(ctx.base, head):
        if any(p.fullmatch(path) for p in patterns):
            out.append(Finding(code, "file `%s` là mã production mà việc `chore` không được đụng" % path))
    before, bad_before = _tree_deps(ctx, ctx.base)
    now, bad_now = _tree_deps(ctx, head)
    out += [Finding(code, "không đọc được phụ thuộc: %s" % why, CHANGE_FILE) for why in bad_now]
    declared = {deps.key(r["Name"].strip("`")): (r["Old"].strip("`").strip(), r["New"].strip("`").strip()) for r in rows(ctx, "Library versions")}
    for name in sorted(n for n in now if n in before and now[n] != before[n]):
        if declared.get(name) != (before[name], now[name]):
            out.append(Finding(code, "thư viện `%s` đổi phiên bản (`%s` → `%s`) mà `Library versions` không ghi đúng cũ, mới" % (name, before[name], now[name]), CHANGE_FILE))
    return out


def inv_008(ctx: Context) -> List[Finding]:
    """INV-008 (`bugfix`): a test that failed at the starting point the work has now (a reproduction run at an earlier
    one, before an `aw sync`, is asked for again: D-203) and passes on this version of the change."""
    code = "INV-008"
    found = evidence.load(ctx, "reproduction")
    if found is None:
        return [Finding(code, "việc `bugfix` chưa khai test tái hiện lỗi: commit test mới rồi `aw repro test:<file>::<tên>`", evidence.REPRODUCTION_FILE)]
    base, change = found.get("base"), found.get("change")
    if not isinstance(base, dict) or base.get("status") != "failure":
        return [Finding(code, "test tái hiện không hỏng (`failure`) ở điểm xuất phát", evidence.REPRODUCTION_FILE)]
    # the starting point of the work moved since (`aw sync`): what was run at the old one says nothing about this one
    was = base.get("commit")
    if ctx.base is not None and was != ctx.base:
        return [
            Finding(
                code,
                "test tái hiện chạy ở điểm xuất phát cũ `%s`; điểm xuất phát hiện thời của việc là `%s`: chạy lại `aw repro %s`"
                % (str(was)[:12] if was else "không rõ", ctx.base[:12], found.get("test", "test:<file>::<tên>")),
                evidence.REPRODUCTION_FILE,
            )
        ]
    if not isinstance(change, dict) or change.get("change_version") != evidence.current_version(ctx):
        return [Finding(code, "chưa có kết quả của test tái hiện trên phiên bản thay đổi hiện tại: gọi `aw next`", evidence.REPRODUCTION_FILE)]
    if change.get("status") != "passed":
        return [Finding(code, "test tái hiện chưa `passed` trên thay đổi (đang `%s`)" % change.get("status"), evidence.REPRODUCTION_FILE)]
    return []


def touched(ctx: Context) -> List[Tuple[str, str, str]]:
    """(target, digest, text) of each part of the declaration and each fence file the change touches."""
    from aw.declaration import PATH, parse_declaration, part_digests

    head = ctx.git.head("HEAD")
    if head is None:
        return []
    out: List[Tuple[str, str, str]] = []
    now_raw = ctx.git.show(head, PATH)
    if now_raw is not None:
        now, _ = parse_declaration(now_raw.decode("utf-8", "replace"))
        old_raw = ctx.git.show(ctx.base, PATH) if ctx.base is not None else None
        before: Dict[str, str] = {}
        if old_raw is not None:
            old, _ = parse_declaration(old_raw.decode("utf-8", "replace"))
            before = part_digests(old.job) if old is not None else {}
        if now is not None:
            digests = part_digests(now.job)
            for part, value in digests.items():
                if before.get(part) != value:
                    out.append(("declaration:%s" % part, value, now.job.text(part)))
    if ctx.declaration is not None:
        fences = [pattern_regex(p) for p in ctx.declaration.declaration.fence_files()]
        for _, path in ctx.git.changed(ctx.base, head):
            if any(f.fullmatch(path) for f in fences):
                raw = ctx.git.show(head, path)
                text = raw.decode("utf-8", "replace") if raw is not None else ""
                out.append(("fence:%s" % path, digest(text), text))
    return out


def unmarked(ctx: Context) -> List[str]:
    """The touched parts that no mark of a person covers as they are now."""
    from aw import declaration as dec

    repo_marks = dec.current_records(dec._records_at(ctx.git, "HEAD"))
    out: List[str] = []
    for target, value, _ in touched(ctx):
        whole = repo_marks.get(target)
        if approvals.valid(ctx.records, target, value, ("confirm",)) is not None:
            continue
        if target.startswith("declaration:") and whole is not None and whole.kind in ("approve", "confirm") and whole.digest == value:
            continue
        out.append(target)
    return out


def inv_018(ctx: Context) -> List[Finding]:
    """INV-018 at `verify`: a report that says `merge` needs every touched part marked."""
    from aw import review

    number = review.current(ctx)
    report = review.doc(ctx, number) if number is not None else None
    if report is None or report.head.get("Merge verdict") != "merge":
        return []
    return [Finding("INV-018", "`%s` bị thay đổi đụng tới mà chưa có dấu duyệt riêng: người chạy `aw approve touched`" % t) for t in unmarked(ctx)]


def inv_018_warn(ctx: Context) -> List[Finding]:
    """INV-018 at `implement`: a warning, the block is at `verify` (SP4c)."""
    return [
        Finding("INV-018", "`%s` bị thay đổi đụng tới mà chưa có dấu duyệt riêng; người chạy `aw approve touched` trước khi merge" % target)
        for target in unmarked(ctx)
    ]
