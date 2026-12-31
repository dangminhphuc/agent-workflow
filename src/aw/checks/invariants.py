"""The invariants every stage checks (spec SP4a §5.3; `interface/invariants.md`)."""

from __future__ import annotations

import json
import re
from typing import Any, List, Mapping, Optional, Sequence, Set, Tuple

from aw.checks import Context, Finding, approval_problem
from aw.checks.breakdown import optional_skips
from aw.git import GitError
from aw.pointers import ITEM_FILES, resolve, shown
from aw.secrets import scan_secrets
from aw.state import StateError
from aw.store import tampered

JUDGEMENT = re.compile(r"judgements/[^/]+\.json")
_SHOWN_PATHS = 10
# stages whose agent runs no command of the project (permission `run: không`)
_NO_COMMANDS = ("plan", "require", "design", "breakdown")


def _approved_outputs(ctx: Context, stages: Sequence[str]) -> List[str]:
    return [
        o["artifact"] for s in stages for o in ctx.contract.stage(s)["outputs"] if o.get("approval")
    ]


def _before(ctx: Context, stage: str) -> List[str]:
    order = ctx.contract.stage_ids()
    return order[: order.index(stage)]


def leftover_skipped(ctx: Context, stage: str) -> List[str]:
    """Artifacts of stages before `stage` that the work now skips, saved and not approved as they are:
    only the person can clear them."""
    skipped = _approved_outputs(ctx, [s for s in optional_skips(ctx) if s in _before(ctx, stage)])
    return [a for a in skipped if ctx.work.version(a) is not None and approval_problem(ctx, a) is not None]


def leftover_text(artifact: str, why: str) -> str:
    return (
        "việc đã bỏ `%s` nhưng còn bản chưa duyệt: người chạy `aw approve %s`, hoặc mở lại `require` "
        "(`aw reopen require --because <mã> <lý do>`) để không bỏ nữa (%s)" % (artifact, artifact, why)
    )


def inv_001_inputs(ctx: Context, stage: str) -> List[Finding]:
    """Every artifact of an earlier stage that needs approval and exists is approved as it is now."""
    findings = []
    skipped = leftover_skipped(ctx, stage)
    for artifact in _approved_outputs(ctx, _before(ctx, stage)):
        if ctx.work.version(artifact) is None:
            continue
        problem = approval_problem(ctx, artifact)
        if problem is None:
            continue
        if artifact in skipped:
            problem = leftover_text(artifact, problem)
        findings.append(Finding("INV-001", problem))
    return findings


def inv_001_outputs(ctx: Context, stage: str) -> List[Finding]:
    """Every output of `stage` that needs approval is there and approved as it is now."""
    problems = [approval_problem(ctx, a) for a in _approved_outputs(ctx, [stage])]
    return [Finding("INV-001", p) for p in problems if p is not None]


def inv_014(ctx: Context) -> List[Finding]:
    """The declaration is read at the base and every part of it is approved."""
    if ctx.declaration is None:
        why = ctx.problems.get("declaration") or ctx.problems.get("base") or "chưa đọc lời khai"
        return [Finding("INV-014", "không có lời khai đã duyệt để đọc: %s" % why)]
    if ctx.declaration.unapproved_parts:
        parts = ", ".join(ctx.declaration.unapproved_parts)
        return [Finding("INV-014", "lời khai còn phần chưa duyệt: %s; người chạy `aw approve declaration`" % parts)]
    return []


def inv_015(ctx: Context) -> List[Finding]:
    """Nothing saved in the work holds a secret, and every file went through the save path."""
    findings: List[Finding] = []
    root = ctx.work.path
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            try:
                text = path.read_bytes().decode("utf-8")
            except (OSError, UnicodeDecodeError):
                findings.append(Finding("INV-015", "không đọc được để quét secret (không phải UTF-8?)", rel))
                continue
            for hit in scan_secrets(text):
                findings.append(Finding("INV-015", "có secret (%s); bỏ nó ra và lưu lại" % hit.kind, rel, hit.line))
    try:
        changed = tampered(ctx.work)
    except StateError as e:
        return findings + [Finding("INV-015", str(e))]
    for rel in changed:
        way = "lưu nó bằng `aw save`"
        if rel == ITEM_FILES["DIR"]:  # only the engine writes it
            way = "chỉ engine ghi file này, nên khôi phục nó: `git checkout HEAD -- \"%s/%s\"`" % (ctx.work.rel, rel)
        findings.append(Finding("INV-015", "file không đi qua đường lưu (khác bản ghi ở state.json); %s" % way, rel))
    return findings


def unresolved_passes(ctx: Context, result: Any, path: Optional[str] = None) -> List[Finding]:
    """INV-016 over one judgement: every `pass` has pointers and each of them resolves.

    For `aw.judge` (Task 9) too. A result of the wrong shape is a finding, not a pass.
    """
    capabilities = result.get("capabilities") if isinstance(result, Mapping) else None
    if not isinstance(capabilities, list):
        return [Finding("INV-016", "kết quả chấm không có danh sách `capabilities`", path)]
    findings: List[Finding] = []
    for entry in capabilities:
        if not isinstance(entry, Mapping) or not isinstance(entry.get("id"), str):
            findings.append(Finding("INV-016", "kết quả chấm có mục sai hình", path))
            continue
        if entry.get("verdict") not in ("pass", "fail"):
            findings.append(Finding("INV-016", "`%s` có `verdict` lạ: phải là `pass` hoặc `fail`" % shown(entry["id"]), path))
            continue
        if entry.get("verdict") != "pass":
            continue
        name = shown(entry["id"])
        pointers = entry.get("pointers")
        if not isinstance(pointers, list) or not pointers or not all(isinstance(p, str) for p in pointers):
            findings.append(Finding("INV-016", "`%s` phán đạt mà không có con trỏ" % name, path))
            continue
        for pointer in pointers:
            error = resolve(pointer, ctx)
            if error is not None:
                findings.append(Finding("INV-016", "`%s` phán đạt với con trỏ không giải được: %s" % (name, error), path))
    return findings


def current(ctx: Context, result: Any) -> bool:
    """A judgement counts only while every artifact version it names is the one saved now."""
    versions = result.get("versions") if isinstance(result, Mapping) else None
    if not isinstance(versions, Mapping) or not versions:
        return False
    return all(isinstance(v, str) and ctx.work.version(str(a)) == v for a, v in versions.items())


def _reviewed(ctx: Context, result: Any) -> Optional[Context]:
    """The context at the commit under review when `result` is of the current round and report; else None."""
    from aw import review, reviewer

    number = review.current(ctx)
    if number is None or result.get("round") != number:
        return None
    found = reviewer.verdicts(ctx, number)
    entry = review.rounds(ctx).get(str(number)) or {}
    if found is None or found.get("number") != result.get("number") or not entry.get("commit"):
        return None
    return ctx.at(str(entry["commit"]))


def _no_fail(result: Mapping[str, Any]) -> bool:
    """Whether no capability of `result` is `fail` (as `judge._no_fail`)."""
    capabilities = result.get("capabilities")
    return isinstance(capabilities, list) and not any(isinstance(c, Mapping) and c.get("verdict") == "fail" for c in capabilities)


def inv_016(ctx: Context) -> List[Finding]:
    """Over `judgements/*.json`: each judgement still current has every `pass` resolved."""
    findings: List[Finding] = []
    folder = ctx.work.path / "judgements"
    if not folder.is_dir():
        return findings
    for path in sorted(folder.iterdir()):
        rel = path.relative_to(ctx.work.path).as_posix()
        if not JUDGEMENT.fullmatch(rel) or not path.is_file():
            findings.append(Finding("INV-016", "`judgements/` chỉ chứa file `.json` của kết quả chấm", rel))
            continue
        try:
            result = json.loads(path.read_bytes().decode("utf-8"))
        except (OSError, UnicodeDecodeError, ValueError, RecursionError):
            findings.append(Finding("INV-016", "kết quả chấm không đọc được", rel))
            continue
        if not isinstance(result, Mapping) or "versions" not in result:
            findings.append(Finding("INV-016", "kết quả chấm sai hình (thiếu `versions`)", rel))
            continue
        if result.get("stage") == "verify":
            at = _reviewed(ctx, result)
            if at is not None:
                lost = unresolved_passes(at, result, rel)
                if lost and _no_fail(result):
                    continue  # no verdict that counts (D-205, as D-197): the round is judged again, nothing here to fix
                findings += lost
        elif current(ctx, result):
            from aw import judge  # here: `judge` imports this module

            if judge.no_verdict(ctx, result):
                continue  # no verdict that counts: the pass is judged again (D-197), nothing here to fix
            findings += unresolved_passes(ctx, result, rel)
    return findings


def _outside(ctx: Context, paths: Sequence[str]) -> List[str]:
    inside = ctx.work.rel + "/"
    return sorted(p for p in set(paths) if not p.startswith(inside))


def _fork(ctx: Context, synced: Optional[str] = None) -> Optional[str]:
    """Where the work branch left its target: the common ancestor of the parents of every commit
    reachable from HEAD that added the work's `state.json` (`aw start` is one of them).

    No commit is picked by its place in the history, which an agent shapes with ordinary commands
    (a branch merged in, a fast-forward, dates): another adder can only move the fork older, so more
    is reported, never less; `-m` counts a merge that adds it beside one parent. `--full-history`: path
    simplification at a merge must not hide the side holding the real start. None when there is no such commit or no common ancestor (a root commit).

    `synced` (`_synced`): a merge adds `state.json` beside the target too; a parent of a merge that is a commit of the
    target is no start of the work, so it does not count.
    """
    rel = ctx.work.rel + "/state.json"
    log = ("log", "--full-history", "-m", "--format=%H %P", "--diff-filter=A", "HEAD", "--", ":(top,literal)" + rel)
    parents: List[str] = []
    for line in ctx.git.run(*log).splitlines():
        _, *above = line.split()
        if not above:
            return None  # a root commit added it: nothing to diff from
        if synced is not None and len(above) > 1:
            above = [p for p in above if not ctx.git.is_ancestor(p, synced)]
        parents += above
    if not parents:
        return None
    try:
        return ctx.git.run("merge-base", "--octopus", *sorted(set(parents))).strip() or None
    except GitError:
        return None


def _synced(ctx: Context) -> Optional[str]:
    """The head of the target the last `aw sync` brought in (spec SP26 §3); None when there was none, or when what
    `state.json` records is not a commit of the target that the branch holds: then nothing is taken off."""
    from aw import target  # here: `target` imports `work`, which imports the checks

    found = ctx.state.other.get("sync")
    head = found.get("target_head") if isinstance(found, dict) else None
    ref = target.ref(ctx)
    tip = ctx.git.head(ref) if ref is not None else None
    if not isinstance(head, str) or tip is None or ctx.git.head(head) != head:
        return None
    return head if ctx.git.is_ancestor(head, "HEAD") and ctx.git.is_ancestor(head, tip) else None


def _committed(ctx: Context, fork: str, synced: Optional[str]) -> Tuple[List[str], List[str]]:
    """(files the commits of the work changed, those of them the target changed too since the branches parted).

    A file the target changed is a change of the work only when it is not as the target has it: edited further, or put
    back as it was. Any other file is compared with the fork.
    """

    def differ(old: str, new: str) -> Set[str]:
        return {p for p in ctx.git.run("diff", "--name-only", "-z", "--no-renames", old, new).split("\0") if p}

    changed = differ(fork, "HEAD")
    met = ctx.git.merge_base(fork, synced) if synced is not None else None
    if synced is None or met is None:
        return _outside(ctx, sorted(changed)), []
    came = differ(met, synced)
    own = _outside(ctx, sorted((changed - came) | (differ(synced, "HEAD") & came)))
    return own, sorted(set(own) & came & differ(met, fork))


_SET_ASIDE = (  # the guard keeps an agent from removing files; `git stash` loses nothing (spec SP13 §5)
    "Không phải của việc này thì nhờ người cất đi, ở worktree của việc: `git stash push --include-untracked -- <file>`"
)


def _listed(paths: Sequence[str]) -> str:
    more = " (và %d file khác)" % (len(paths) - _SHOWN_PATHS) if len(paths) > _SHOWN_PATHS else ""
    return ", ".join("`%s`" % shown(p) for p in paths[:_SHOWN_PATHS]) + more


def _ran_commands(ctx: Context, stage: str) -> List[Finding]:
    """`plan` and `require` run no command of the project: the log of commands shows none for them."""
    findings: List[Finding] = []
    if stage in _NO_COMMANDS:
        log = ctx.work.path / "evidence" / "commands.json"
        if log.exists():
            try:
                data = json.loads(log.read_bytes().decode("utf-8"))
                entries = data.get("commands") if isinstance(data, Mapping) else None
                ran = [e for e in entries if isinstance(e, Mapping) and e.get("stage") in _NO_COMMANDS] if isinstance(entries, list) else None
            except (OSError, UnicodeDecodeError, ValueError, RecursionError):
                ran = None
            if ran is None:
                findings.append(Finding("INV-017", "nhật ký lệnh không đọc được", "evidence/commands.json"))
            elif ran:
                findings.append(Finding("INV-017", "`plan`, `require` không được chạy lệnh dự án; nhật ký ghi %d lệnh" % len(ran), "evidence/commands.json"))
    if stage == "implement" and ctx.declaration is not None:
        from aw import runner
        from aw.declaration import PATH, parse_declaration

        declared = list(ctx.declaration.declaration.commands("implement"))
        # (D-166) lời khai có thể đổi giữa work (sync mang bản duyệt mới về): một mục nhật ký được
        # chấp nhận khi khớp lệnh của lời khai ở điểm xuất phát hay ở đầu nhánh việc.
        head = ctx.git.head("HEAD")
        if head is not None:
            raw = ctx.git.show(head, PATH)
            if raw is not None:
                parsed, _problems = parse_declaration(raw.decode("utf-8", "replace"))
                if parsed is not None:
                    declared = declared + list(parsed.commands("implement"))
        log = ctx.work.path / "evidence" / "commands.json"
        try:
            data = json.loads(log.read_bytes().decode("utf-8")) if log.exists() else {}
            ran = [e for e in data.get("commands", []) if isinstance(e, Mapping) and e.get("stage") == "implement"]
        except (OSError, UnicodeDecodeError, ValueError, RecursionError, AttributeError):
            return findings + [Finding("INV-017", "nhật ký lệnh không đọc được", "evidence/commands.json")]
        for e in ran:
            argv = e.get("argv")
            if not isinstance(argv, list) or runner.match(declared, [str(a) for a in argv]) is None:
                findings.append(Finding("INV-017", "nhật ký ghi một lệnh không thuộc danh sách lệnh `implement` của lời khai", "evidence/commands.json"))
                break
    return findings


def _changed_under_review(ctx: Context) -> List[Finding]:
    """At `verify` no code changes: nothing dirty outside the work, and the change is the one of the round."""
    from aw import review

    try:
        dirty = _outside(ctx, ctx.git.dirty())
        head = ctx.git.head("HEAD")
        version = ctx.git.change_version(head) if head is not None else None
    except GitError as e:
        return [Finding("INV-017", "không đọc được git: %s" % e)]
    if dirty:
        return [Finding("INV-017", "stage `verify` không được đổi mã; file đổi ngoài thư mục việc: %s. %s" % (_listed(dirty), _SET_ASIDE))]
    number = review.current(ctx)
    entry = review.rounds(ctx).get(str(number)) if number is not None else None
    if isinstance(entry, dict) and entry.get("change_version") != version:
        return [Finding("INV-017", "mã đã đổi từ lúc mở lượt rà: agent gọi `aw next` để mở lượt mới")]
    return []


def inv_017(ctx: Context, stage: str) -> List[Finding]:
    """A stage without `run` writes only the work directory and run no command of the project: nothing is
    changed outside `docs/aw/<work>/` (but `.aw/`), in the worktree or in commits since the branch
    left its target, and no command of the project is recorded for them."""
    findings: List[Finding] = []
    if stage == "verify":
        return _changed_under_review(ctx)
    if (ctx.work.path / "evidence" / "test.json").exists():
        # `implement` began: the code that changes under it is for CAP-implement-03 (a stage that is done
        # does not judge it); what a stage may not do — run a command of the project — is still read below
        return findings + _ran_commands(ctx, stage)
    try:
        dirty = _outside(ctx, ctx.git.dirty())
        synced = _synced(ctx)
        fork = _fork(ctx, synced)
        committed, both = _committed(ctx, fork, synced) if fork else ([], [])
    except GitError as e:
        dirty, fork, committed, both = [], "", [], []
        findings.append(Finding("INV-017", "không đọc được git: %s" % e))
    if dirty:
        findings.append(Finding("INV-017", "stage `%s` chỉ được ghi thư mục việc; file đổi ngoài nó: %s. %s" % (stage, _listed(dirty), _SET_ASIDE)))
    if fork is None and not findings:
        findings.append(Finding("INV-017", "không tìm được chỗ nhánh việc rẽ khỏi nhánh đích, nên không kiểm được commit"))
    if committed:
        said = "nhánh việc có commit đổi file ngoài thư mục việc: %s; bỏ các thay đổi đó" % _listed(committed)
        if both:
            said += (
                ". Nhánh nguồn của `--from` và nhánh đích cùng đổi %s nên máy không tách được phần của ai: người bỏ việc này, "
                "gộp nhánh đích vào nhánh nguồn rồi mở lại việc" % _listed(both)
            )
        findings.append(Finding("INV-017", said))
    findings += _ran_commands(ctx, stage)
    return findings
