"""The runs of the tests, kept in `evidence/test.json` (spec SP4b2 §5.1, §5.4).

One run at the starting commit, in a temporary tree, reused while the starting commit, the declaration and
the engine are the same; one at the head of the work, for the version of the change it was made on.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import aw
from aw import deps, groupscan, measure, reputation, runner, sarif, scan, treesetup
from aw.checks import Context
from aw.console import Refused
from aw.declaration import Command, Declaration, PATH, load_at, split_command
from aw.formats.read import render
from aw.git import Git, GitError
from aw.store import BASE_FILE, save_json
from aw.text import digest

TEST_FILE = "evidence/test.json"
SECURITY_FILE = "evidence/security.json"
TASK_FILE = "evidence/task.json"
REPRODUCTION_FILE = "evidence/reproduction.json"
REVIEW_FILE = "evidence/review.json"
PERFORMANCE_FILE = "evidence/performance.json"
SIGNALS_FILE = "evidence/signals.json"
RELEASE_FILE = "evidence/release.json"
MUTATION_FILE = "evidence/mutation.json"  # information, no gate (spec SP15)
ADAPTER_FILE = "evidence/adapter.json"  # runs that had no hook (spec SP5a §5.6)
FORMAT = 1
SECURITY_FORMAT = 2  # of `security.json` itself (the groups that run a command, SP4d1); an older one counts as not made
_FILES = {"test": TEST_FILE, "security": SECURITY_FILE, "task": TASK_FILE, "reproduction": REPRODUCTION_FILE, "review": REVIEW_FILE, "performance": PERFORMANCE_FILE, "signals": SIGNALS_FILE, "release": RELEASE_FILE, "adapter": ADAPTER_FILE, "mutation": MUTATION_FILE, "base": BASE_FILE}
_RANK = {"passed": 0, "skipped": 1, "failure": 2, "error": 3}


def load(ctx: Context, name: str) -> Optional[Dict[str, Any]]:
    """The evidence file `name` (`test`, `security`, `task`, `reproduction`) of the work; None if there is none."""
    text = ctx.work.read(_FILES[name])
    if text is None:
        return None
    try:
        found = json.loads(text)
    except ValueError:
        return None
    return found if isinstance(found, dict) and found.get("format") == FORMAT else None


def save(ctx: Context, name: str, found: Dict[str, Any], message: str) -> None:
    found = {**found, "format": FORMAT, "work": ctx.work.name}
    result = save_json(ctx.work, _FILES[name], found, message)
    if not result.ok:
        raise Refused("; ".join(result.messages()))


def base_moves(ctx: Context) -> List[Dict[str, Any]]:
    """The moves of the starting point the machine made (`aw.moves`), oldest first."""
    found = (load(ctx, "base") or {}).get("moves")
    return [m for m in found if isinstance(m, dict)] if isinstance(found, list) else []


def dropped_judgements(ctx: Context) -> Set[str]:
    """The judgements a move of the starting point put out of force: their pass is judged again."""
    return {str(path) for move in base_moves(ctx) for path in move.get("dropped", [])}


def note_adapter_gap(ctx: Context, stage: str, reason: str, at: str) -> None:
    """Record that a run went on without the agent's hook; one entry for each (stage, reason)."""
    found = load(ctx, "adapter") or {}
    runs = found.get("runs")
    runs = list(runs) if isinstance(runs, list) else []
    if any(isinstance(r, dict) and r.get("stage") == stage and r.get("reason") == reason for r in runs):
        return
    runs.append({"at": at, "stage": stage, "reason": reason})
    save(ctx, "adapter", {"runs": runs}, "aw: lượt chạy không có hook (%s)" % stage)


def base_key(ctx: Context) -> str:
    """What the run at the starting commit depends on: that commit, the declarations at base and at the work
    branch head, the engine (D-184: the base run runs the `test` commands of the declaration at HEAD)."""
    declared = ""
    if ctx.declaration is not None:
        declared = digest(render(ctx.declaration.declaration.job))
    head_declared = ""
    head = _head_declaration(ctx)
    if head is not None:
        head_declared = digest(render(head.job))
    return digest("%s\n%s\n%s\n%s\n" % (ctx.base or "none", declared, aw.__version__, head_declared))


def _head_declaration(ctx: Context) -> Optional[Declaration]:
    """The declaration at the head of the work branch, approved; None when it cannot be read (D-184, Option A).

    The runs at the starting commit use its `test` commands, so a test that is new in the change and named by
    the declaration at HEAD runs at the starting commit too (D-166). Only an approved declaration counts
    (FIND-13): a part without the person's stamp makes the whole head declaration unused, and the run falls
    back to the one at the starting commit — no command of unapproved text is ever executed.
    """
    head = ctx.git.head("HEAD")
    if head is None:
        return None
    try:
        loaded = load_at(ctx.git, head, ["refs/heads/aw/" + ctx.work.name])
    except (Refused, GitError):
        return None
    if loaded is None or loaded.unapproved_parts:
        return None
    return loaded.declaration


def run_tests(ctx: Context, root: Path, decl: Optional[Declaration] = None) -> Dict[str, Any]:
    """Every `test` command of `implement` run at `root`: the runs, the statuses merged, and whether the
    run is broken (a command that gave no result, as against tests that failed). `decl` overrides where the
    commands and the masking come from — the runs at the starting commit use the declaration at HEAD."""
    loaded = decl if decl is not None else (ctx.declaration.declaration if ctx.declaration is not None else None)
    assert loaded is not None
    masking = loaded.masking()
    runs: List[Dict[str, Any]] = []
    merged: Dict[str, str] = {}
    broken: Optional[str] = None
    for command in [c for c in loaded.commands("implement") if c.kind == "test"]:
        ran = runner.execute(root, command, split_command(command.argv_text), masking, git=ctx.git if root == ctx.git.root else None)
        runs.append(ran.to_dict())
        for name, status in (ran.tests or {}).items():
            merged[name] = max(merged.get(name, "passed"), status, key=_RANK.__getitem__)
        failed = any(s in ("failure", "error") for s in (ran.tests or {}).values())
        no_tests = ran.tests is not None and not ran.tests  # a report with no test (pytest exits 5): nothing to run yet
        if ran.problem is not None:
            broken = broken or ran.problem
        elif ran.exit_code != 0 and not failed and not no_tests:
            broken = broken or "lệnh `%s` thoát với mã %s mà không báo test nào hỏng" % (command.argv_text, ran.exit_code)
    if not runs:
        broken = "lời khai không có lệnh `test` nào cho `implement`"
    return {"commands": runs, "tests": merged, "broken": broken is not None, "problem": broken}


def ensure_base(ctx: Context) -> Optional[str]:
    """The run at the starting commit, made unless one with the same key is saved; why it is broken, or None."""
    if ctx.declaration is None:
        return "chưa đọc được lời khai"
    key = base_key(ctx)
    found = load(ctx, "test") or {}
    current = found.get("base")
    if not (isinstance(current, dict) and current.get("key") == key and not current.get("broken")):
        if ctx.base is None:
            current = {"key": key, "commit": None, "status": "none", "tests": {}, "broken": False, "problem": None}
        else:
            try:
                with treesetup.checkout(ctx, ctx.base) as tree:
                    current = {"key": key, "commit": ctx.base, **run_tests(ctx, tree, decl=_head_declaration(ctx) or (ctx.declaration.declaration if ctx.declaration is not None else None))}
            except treesetup.Failed as e:
                return "lượt chạy test ở điểm xuất phát hỏng: %s" % e
        save(ctx, "test", {**found, "base": current}, "aw: ghi lượt chạy test ở điểm xuất phát")
    if current.get("broken"):
        return "lượt chạy test ở điểm xuất phát hỏng: %s" % current.get("problem")
    return None


def _measured(ctx: Context, git: Git) -> Dict[str, Any]:
    assert ctx.declaration is not None
    declaration = ctx.declaration.declaration
    commands = [c for c in declaration.commands("implement") if c.kind == "performance"]
    values, problem = measure.run(git, commands, declaration.masking())
    return {"metrics": {name: [str(value), unit] for name, (value, unit) in values.items()}, "problem": problem}


def run_performance(ctx: Context) -> None:
    """The measurements of a `perf` work (INV-011): the same commands, at the starting commit and at the head."""
    head = ctx.git.head("HEAD")
    if head is None or ctx.declaration is None:
        raise Refused("chưa có commit hay chưa đọc được lời khai để đo")
    if ctx.base is None:
        base: Dict[str, Any] = {"metrics": {}, "problem": "việc có `Base: none`: không có điểm xuất phát để đo"}
    else:
        with treesetup.checkout(ctx, ctx.base) as tree:
            base = _measured(ctx, Git(tree))
    found = {"base": base, "change": _measured(ctx, ctx.git), "change_version": ctx.git.change_version(head), "key": base_key(ctx)}
    save(ctx, "performance", found, "aw: ghi số đo trên điểm xuất phát và trên thay đổi")


def performance_final(ctx: Context) -> bool:
    """Whether the saved measurements are of the change, base, declaration and engine as they are."""
    found = load(ctx, "performance") or {}
    return found.get("change_version") == current_version(ctx) and found.get("key") == base_key(ctx)


def current_version(ctx: Context) -> Optional[str]:
    """The version of the change at the head of the work; None before there is a commit."""
    head = ctx.git.head("HEAD")
    return ctx.git.change_version(head) if head is not None else None


def final(ctx: Context) -> bool:
    """Whether a run at the head of the work, for its version of the change, is saved."""
    change = (load(ctx, "test") or {}).get("change")
    return isinstance(change, dict) and change.get("change_version") == current_version(ctx)


def run_final_tests(ctx: Context) -> None:
    """The run at the head of the work (the tree of the work, clean of code that no task owns)."""
    head = ctx.git.head("HEAD")
    if head is None or ctx.declaration is None:
        raise Refused("chưa có commit hay chưa đọc được lời khai để chạy test")
    found = load(ctx, "test") or {}
    change = {"commit": head, "change_version": ctx.git.change_version(head), **run_tests(ctx, ctx.git.root)}
    save(ctx, "test", {**found, "change": change}, "aw: ghi lượt chạy test trên thay đổi")


def forget_final(ctx: Context) -> None:
    """Drop the run on the change (the plan changed under it): the next `aw next` makes it again."""
    found = load(ctx, "test") or {}
    if "change" in found:
        save(ctx, "test", {k: v for k, v in found.items() if k != "change"}, "aw: kế hoạch đổi, bỏ lượt chạy cuối")


RULE_TIMEOUT = 600.0


def security_final(ctx: Context) -> bool:
    """Whether a scan of the head of the work, for its version of the change and by this engine, is saved."""
    found = load(ctx, "security") or {}
    return (
        found.get("change_version") == current_version(ctx)
        and found.get("scanner") == aw.__version__
        and found.get("scan_format") == SECURITY_FORMAT
        and current_version(ctx) is not None
    )


def security_retry(ctx: Context) -> bool:
    """Whether the scan is to be made again though one is saved for this version: a group did not run (the next
    `aw next` tries again: a tool that was missing, a network that was down), or the verdicts on dependencies are
    those of another day (a package that was too young is not too young for ever)."""
    if not security_final(ctx):
        return True
    found = load(ctx, "security") or {}
    if any(state == "failed" for state in found.get("groups", {}).values()):
        return True
    record = found.get("dependencies", {})
    return any(not v.get("ok") for v in record.get("verdicts", [])) and record.get("today") != date.today().isoformat()


def _declared_groups(ctx: Context) -> Dict[str, Command]:
    """The groups to run: each that has a command and is not turned off, the ones a repo adds among them."""
    assert ctx.declaration is not None
    declaration = ctx.declaration.declaration
    off = declaration.disabled_groups()
    found = {name: c for name, c in declaration.group_commands().items() if name not in off}
    for name, command, report in declaration.added_groups():
        if name not in off:
            found[name] = Command("implement", "scan", command, report)
    return found


def _run_groups(ctx: Context, root: Path, files: List[str], only: Optional[List[str]] = None) -> Tuple[List[scan.Hit], Dict[str, groupscan.GroupRun]]:
    """Each declared group at `root` (`iac`, `container` only where such code is), its hits and how it went."""
    assert ctx.declaration is not None
    patterns = ctx.declaration.declaration.inline_suppressions()
    git = ctx.git if root == ctx.git.root else Git(root)
    applies = scan.kinds(root, files)
    hits: List[scan.Hit] = []
    runs: Dict[str, groupscan.GroupRun] = {}
    for name, command in sorted(_declared_groups(ctx).items()):
        if (only is not None and name not in only) or applies.get(name) is False:
            continue
        runs[name] = groupscan.run_group(ctx, git, name, command, patterns)
        hits += runs[name].hits
    return hits, runs


def _tools(runs: Dict[str, groupscan.GroupRun]) -> Dict[str, Dict[str, str]]:
    return {n: {"tool": r.tool, "command_digest": r.command_digest, "state": r.state, "why": r.why} for n, r in runs.items()}


def _signature(ctx: Context) -> Dict[str, str]:
    """group -> digest of its declared command: what the run at the starting commit depends on besides its tree."""
    return {name: digest(command.argv_text) for name, command in _declared_groups(ctx).items()}


def _scan_tree(ctx: Context, root: Path) -> Dict[str, Any]:
    """The hits of the secret scan, of every rule of the repo and of every group that runs a command, at `root`,
    each with its switch in place."""
    assert ctx.declaration is not None
    declaration = ctx.declaration.declaration
    patterns = declaration.inline_suppressions()
    files = scan.tracked(root)
    off = "secret" in declaration.disabled_groups()
    hits = [] if off else scan.with_suppression(root, scan.secrets_in(root, files), patterns)
    broken: List[Dict[str, str]] = []
    ran: List[str] = []
    for name, _, command in declaration.rules():
        found, problem = scan.rule_hits(root, name, command, RULE_TIMEOUT)
        if problem is not None:
            broken.append({"name": name, "problem": problem})
            continue
        ran.append(name)
        hits += scan.with_suppression(root, found, patterns)
    more, runs = _run_groups(ctx, root, files)
    return {"files": files, "hits": hits + more, "broken": broken, "ran": ran, "runs": runs}


def _same_tools(saved: Dict[str, Dict[str, str]], now: Dict[str, groupscan.GroupRun]) -> bool:
    """The groups that ran at the starting commit ran with the tool and version they run with now."""
    return all(now[n].tool == t.get("tool") for n, t in saved.items() if t.get("state") == "run" and n in now and now[n].state == "run")


def _base_scan(ctx: Context, found: Dict[str, Any], now: Dict[str, groupscan.GroupRun]) -> Optional[Dict[str, Any]]:
    """The scan at the starting commit, reused while its key, its commands and its tools are the same (`sca` is made
    again each time: the data on known flaws changes without the report saying so); None without a starting commit."""
    if ctx.base is None:
        return None
    key = base_key(ctx)
    signature = _signature(ctx)
    saved = found.get("base")
    ran_all = isinstance(saved, dict) and all(t.get("state") == "run" for t in saved.get("tools", {}).values())  # one that failed is tried again
    if isinstance(saved, dict) and ran_all and saved.get("key") == key and saved.get("signature") == signature and _same_tools(saved.get("tools", {}), now):
        reused = {
            "files": saved["files"],
            "hits": [scan.Hit.of(h) for h in saved["hits"]],
            "broken": saved["broken"],
            "ran": saved["ran"],
            "key": key,
            "signature": signature,
            "tools": dict(saved.get("tools", {})),
        }
        if "sca" not in signature:
            return reused
        with treesetup.checkout(ctx, ctx.base) as tree:
            hits, runs = _run_groups(ctx, tree, list(reused["files"]), only=["sca"])
        reused["hits"] = [h for h in reused["hits"] if h.group != "sca"] + hits
        reused["tools"] = {**{n: t for n, t in reused["tools"].items() if n != "sca"}, **_tools(runs)}
        return reused
    with treesetup.checkout(ctx, ctx.base) as tree:
        made = _scan_tree(ctx, tree)
    return {**made, "key": key, "signature": signature, "tools": _tools(made["runs"])}


def _reputation(ctx: Context, head: str) -> Tuple[str, Dict[str, Any]]:
    """(the state of the `reputation` group, what is recorded of it): the dependencies the change adds or moves,
    asked about with the `check` command of the declaration and judged by the limits of the declaration."""
    assert ctx.declaration is not None
    declaration = ctx.declaration.declaration
    if not declaration.reputation():
        return "disabled", {}

    def refused(state: str, why: str) -> Tuple[str, Dict[str, Any]]:
        return state, {"today": date.today().isoformat(), "verdicts": [], "why": why}

    now, why = deps.listing_at(ctx, head)
    if now is None:
        return refused("not-declared" if "không có lệnh" in why else "failed", why)
    before: Optional[List[deps.Dep]] = None
    if ctx.base is not None:
        before, why = deps.listing_at(ctx, ctx.base)
        if before is None:
            return refused("not-declared" if "không có lệnh" in why else "failed", "điểm xuất phát: " + why)
    new, changed = deps.changes(before, now)
    today = date.today()
    if not new and not changed:
        return "run", {"today": today.isoformat(), "verdicts": [], "why": ""}
    answers, why = reputation.ask(ctx, ctx.git, new + changed)
    if answers is None:
        return refused("not-declared" if "không có lệnh" in why else "failed", why)
    found = reputation.check_all(today, new, changed, answers, int(declaration.limit("Minimum package age")), int(declaration.limit("Minimum version age")))
    return "run", {"today": today.isoformat(), "verdicts": [{"item": v.item, "ok": v.ok, "why": v.why} for v in found], "why": ""}


def run_final_security(ctx: Context) -> None:
    """The scan at the head of the work against the one at the starting commit, saved in `security.json`."""
    head = ctx.git.head("HEAD")
    if head is None or ctx.declaration is None:
        raise Refused("chưa có commit hay chưa đọc được lời khai để quét")
    found = load(ctx, "security") or {}
    now = _scan_tree(ctx, ctx.git.root)
    base = _base_scan(ctx, found, now["runs"])
    touched = {p for _, p in ctx.git.changed(ctx.base, head)}
    trees = [(ctx.git.root, now["files"])]
    status = scan.groups(ctx, trees + ([(ctx.git.root, base["files"])] if base is not None else []), now["runs"])
    status["reputation"], dependencies = _reputation(ctx, head)
    declaration = ctx.declaration.declaration
    limit = sarif.SEVERITIES.index(declaration.limit("Blocking severity"))
    saved: Dict[str, Any] = {
        "format": FORMAT,
        "scan_format": SECURITY_FORMAT,
        "work": ctx.work.name,
        "change_version": ctx.git.change_version(head),
        "scanner": aw.__version__,
        "groups": status,
        "tools": _tools(now["runs"]),
        "dependencies": dependencies,
        "disabled": declaration.disabled_groups(),
        "findings": scan.compare(base["hits"] if base is not None else None, now["hits"], touched, limit),
        "rules": {"declared": [n for n, _, _ in declaration.rules()], "ran": now["ran"], "broken": now["broken"]},
        "exceptions": found.get("exceptions", []),
    }
    if base is not None:
        saved["base"] = {
            "key": base["key"],
            "signature": base["signature"],
            "tools": base["tools"],
            "files": base["files"],
            "hits": [h.to_dict() for h in base["hits"]],
            "broken": base["broken"],
            "ran": base["ran"],
        }
    save(ctx, "security", saved, "aw: ghi kết quả quét trên thay đổi")


def _status_of(tests: Dict[str, str], name: str) -> Optional[str]:
    """The status of the test called `name` (`<file>::<name>` points to it) in a report; None when absent."""
    found = [s for n, s in tests.items() if n == name or n.endswith("::" + name)]
    return max(found, key=_RANK.__getitem__) if found else None


def _job(ctx: Context) -> Optional[str]:
    return ctx.job_type()


def repro(work: Any, pointer: str) -> str:
    """`aw repro test:<file>::<tên>`: the test that reproduces the bug is new in the change and fails at the
    starting commit (a `failure`, not an `error`); saved in `reproduction.json` (INV-008)."""
    from aw import loop
    from aw.commands import build, factory

    if loop.current_stage(factory(work)) != "implement":
        raise Refused("`aw repro` chỉ ở stage `implement`")
    ctx = build(work)
    if _job(ctx) != "bugfix":
        raise Refused("`aw repro` chỉ cho việc `bugfix`")
    if ctx.base is None or ctx.declaration is None:
        raise Refused("không có điểm xuất phát để tái hiện lỗi")
    if not pointer.startswith("test:") or "::" not in pointer:
        raise Refused("con trỏ phải có dạng `test:<file>::<tên>`")
    path, _, name = pointer[len("test:") :].partition("::")
    head = ctx.git.head("HEAD")
    assert head is not None
    if ("A", path) not in ctx.git.changed(ctx.base, head):
        raise Refused(
            "`%s` phải là file mới của thay đổi (đã commit, chưa có ở điểm xuất phát). Lưu ý: lượt base chạy đúng "
            "lệnh test đã khai, nên file test tái hiện phải nằm trong lệnh đó — với việc bugfix, lời khai nên khai "
            "lệnh test dạng thư mục (ví dụ `tests/engine *`) để phủ file test mới" % path
        )
    content = ctx.git.show(head, path)
    if content is None or not name:
        raise Refused("không đọc được `%s` ở commit hiện tại" % path)
    with treesetup.checkout(ctx, ctx.base, {path: content}) as tree:
        run = run_tests(ctx, tree, decl=_head_declaration(ctx) or ctx.declaration.declaration)
    status = _status_of(dict(run["tests"]), name)
    if run["broken"] and status is None:
        raise Refused("lượt chạy ở điểm xuất phát hỏng: %s" % run["problem"])
    if status != "failure":
        raise Refused(
            "test `%s` ở điểm xuất phát có trạng thái `%s`, phải là `failure` (một `error` không phải tái hiện lỗi; "
            "vắng thì tên sai — lệnh test khai báo phải chạy tới file chứa test tái hiện)"
            % (name, status or "vắng")
        )
    save(ctx, "reproduction", {"test": pointer, "base": {"status": status, "commit": ctx.base}, "change": None}, "aw: ghi tái hiện lỗi")
    fill_repro(build(work))
    return (
        "đã ghi tái hiện lỗi: `%s` hỏng ở điểm xuất phát; lượt cuối phải cho nó `passed`. Lưu ý: lượt tái hiện "
        "chạy cả bộ lệnh `test` đã khai ở điểm xuất phát, có thể mất hàng chục phút" % pointer
    )


def fill_repro(ctx: Context) -> None:
    """Put the status of the reproducing test on the last run on the change into `reproduction.json`."""
    found = load(ctx, "reproduction")
    tests = (load(ctx, "test") or {}).get("change")
    if found is None or not isinstance(tests, dict) or not final(ctx):
        return
    name = str(found.get("test", "")).partition("::")[2]
    want = {"status": _status_of(dict(tests.get("tests", {})), name) or "absent", "change_version": tests.get("change_version")}
    if found.get("change") != want:
        save(ctx, "reproduction", {**found, "change": want}, "aw: ghi kết quả của test tái hiện trên thay đổi")
