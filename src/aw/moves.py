"""The machine moves the starting point of a work after an `aw sync` (`CAP-plan-03`, spec SP17).

Only when nothing the target brought in touches what the work rests on: then the work item keeps the approval it has,
the artifacts stay built from it, and a judgement that passed stays in force while the places it points at are as they
were. Any doubt gives a reason, and the work goes the long way: `plan` again. The tests, the end-to-end run and the
review are never kept here: the code that is merged is the one that was run and read.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from aw import approvals, evidence, judge, knowledge, packages
from aw.checks import Context, _base_moved, approval_problem
from aw.checks.breakdown import TASKS_FILE, code_patterns
from aw.checks.design import DESIGN_FILE
from aw.checks.design import code_patterns as existing_code
from aw.console import Refused
from aw.declaration import PATH, pattern_regex
from aw.git import GitError
from aw.pointers import section, shown
from aw.state import State, dumps
from aw.store import BASE_FILE, WORK_ITEM_FILE, SaveResult, save_files
from aw.text import nfc, normalise

STAGES = ("plan", "require", "design", "breakdown")  # whose judgements a move looks at; a review has its own rounds
_POINTER = re.compile(r"\b(?:code|test|doc):[^\s`,|)\]]+")
_LINES = re.compile(r"L([1-9][0-9]{0,8})(?:-L([1-9][0-9]{0,8}))?")


@dataclass(frozen=True)
class Move:
    """`kept`, `dropped`: the judgements (paths in the work directory) in force that stay, and those that do not."""

    old: str
    new: str
    merge: str
    kept: Tuple[str, ...]
    dropped: Tuple[str, ...]


# --- whether the machine may ------------------------------------------------------------------------


def _paths(ctx: Context, old: str, new: str) -> Set[str]:
    return {nfc(path) for _, path in ctx.git.changed(old, new)}


def _first(paths: Sequence[str]) -> str:
    more = " và %d file nữa" % (len(paths) - 3) if len(paths) > 3 else ""
    return ", ".join("`%s`" % shown(p) for p in paths[:3]) + more


def _knowledge(ctx: Context, commits: Sequence[str], patterns: Sequence[str]) -> Set[str]:
    """The knowledge documents, at any of `commits`, about the code the design says it touches."""
    assert ctx.declaration is not None
    wanted = [pattern_regex(p) for p in patterns]
    declared = ctx.declaration.declaration.knowledge_documents()
    found: Set[str] = set()
    for commit in commits:
        files = [f for f in ctx.git.ls(commit, "") if any(w.fullmatch(nfc(f)) for w in wanted)]
        found |= {nfc(d.path) for d in knowledge.relevant(knowledge.documents(ctx.git, commit, declared), files)}
    return found


def _rests_on(ctx: Context, head: str) -> Tuple[List[Tuple[str, List["re.Pattern[str]"], Set[str]]], Optional[str]]:
    """([(what, patterns, paths)], None), or why it cannot be told."""
    assert ctx.declaration is not None and ctx.base is not None
    declared = ctx.declaration.declaration
    documents = {nfc(d) for stage in ctx.contract.stage_ids() for d in packages.stage_documents(ctx, stage)}
    out: List[Tuple[str, List["re.Pattern[str]"], Set[str]]] = [
        ("lời khai của repo", [], {PATH}),
        ("tài liệu lời khai giao cho stage", [], documents),
        ("file hàng rào", [pattern_regex(p) for p in declared.fence_files()], set()),
    ]
    plan = ctx.parsed(TASKS_FILE)
    if not plan.missing:
        if plan.doc is None or plan.error is not None:
            return [], "không đọc được `%s`" % TASKS_FILE
        for task in plan.doc.items:
            out.append(("phần mã của `%s`" % task.id, code_patterns(task), set()))
    design = ctx.parsed(DESIGN_FILE)
    if not design.missing:
        patterns = existing_code(design.doc) if design.doc is not None and design.error is None else None
        if design.doc is None or patterns is None:
            return [], "không đọc được `%s`" % DESIGN_FILE
        out.append(("mã hiện có mà thiết kế nêu", [pattern_regex(p) for p in patterns], set()))
        about = design.doc.sections.get("Knowledge")
        said = nfc(about.body) if about is not None else ""
        named = {p for p in _paths(ctx, ctx.base, head) if p in said}
        out.append(("tài liệu tri thức mà thiết kế dựa vào", [], named | _knowledge(ctx, (ctx.base, head), patterns)))
    return out, None


def why_not(ctx: Context, head: str) -> Optional[str]:
    """Why the machine may not move the starting point to `head`, the head of the target just merged into the work;
    None when it may. `ctx` is read before anything of the sync is recorded: its base is the old one."""
    git, base = ctx.git, ctx.base
    if base is None:
        return "việc chưa có điểm xuất phát dùng được"
    if _base_moved(ctx.state):
        return "điểm xuất phát của lần `aw sync` trước còn chờ người xác nhận"
    item = ctx.parsed(WORK_ITEM_FILE)
    if approval_problem(ctx, "work-item") is not None or item.doc is None or item.doc.head.get("Base") != base:
        return "work item chưa được người xác nhận"
    if ctx.declaration is None or ctx.declaration.unapproved_parts:
        return "lời khai của repo chưa dùng được"
    parents = git.parents("HEAD")
    if len(parents) != 2 or parents[1] != head or not git.is_ancestor(base, head):
        return "lịch sử nhánh đích không nối tiếp điểm xuất phát"
    own, coming = _paths(ctx, base, parents[0]), _paths(ctx, base, head)
    both = sorted(own & coming)
    if both:
        return "nhánh đích đổi file của thay đổi: %s" % _first(both)
    # the merge is exactly the two put together: nobody settled anything in it
    if _paths(ctx, parents[0], "HEAD") != coming or _paths(ctx, head, "HEAD") != own:
        return "bản ghép có chỗ được giải bằng tay"
    rests, unread = _rests_on(ctx, head)
    if unread is not None:
        return unread
    for what, patterns, paths in rests:
        hit = sorted(p for p in coming if p in paths or any(w.fullmatch(p) for w in patterns))
        if hit:
            return "nhánh đích đổi %s: %s" % (what, _first(hit))
    return None


# --- the judgements ---------------------------------------------------------------------------------


def _place(ctx: Context, commit: str, ref: str) -> Optional[str]:
    """What a `code:`, `test:` or `doc:` pointer points at in `commit`; None when that cannot be told. A test is its
    whole file: the engine knows no language, so not where a test ends."""
    kind, _, rest = ref.partition(":")
    path, sep, where = rest.partition("::" if kind == "test" else "#")
    if not sep:
        return None
    try:
        raw = ctx.git.show(commit, path)
        text = normalise(raw) if raw is not None else None
    except (GitError, UnicodeDecodeError):
        return None
    if text is None or kind == "test":
        return text
    if kind == "doc":
        return section(text, where)
    m = _LINES.fullmatch(where)
    lines = text.split("\n")
    first, last = (int(m.group(1)), int(m.group(2) or m.group(1))) if m is not None else (0, 0)
    return "\n".join(lines[first - 1 : last]) if 1 <= first <= last <= len(lines) else None


def _stands(ctx: Context, obj: Mapping[str, Any], new: str) -> bool:
    """Every verdict of the judgement is `pass`, and the places it and the artifacts it judged point at are the same."""
    assert ctx.base is not None
    from aw.loop import FILE_OF

    capabilities = [c for c in obj.get("capabilities") or [] if isinstance(c, dict)]
    if not capabilities or any(c.get("verdict") != "pass" for c in capabilities):
        return False
    refs = {str(p).strip() for c in capabilities for p in c.get("pointers") or []}
    for artifact in obj.get("versions") or {}:
        refs |= set(_POINTER.findall(ctx.work.read(FILE_OF.get(str(artifact), "")) or ""))
    for ref in refs:
        if ref.partition(":")[0] in ("code", "test", "doc"):
            before = _place(ctx, ctx.base, ref)
            if before is None or before != _place(ctx, new, ref):
                return False
    return True


def _judgements(ctx: Context, new: str) -> Tuple[List[str], List[str]]:
    gone = evidence.dropped_judgements(ctx)
    kept: List[str] = []
    dropped: List[str] = []
    for stage in STAGES:
        now = [judge.current(ctx, p) for p in judge.passes(ctx, stage)]
        in_force = {int(str(obj["number"])) for obj in now if obj is not None}
        for number, recorded in reversed(judge._recorded(ctx, stage)):
            path = judge.record_path(stage, number)
            obj = judge._read_record(ctx, stage, number, recorded)
            if obj is None or path in gone:
                continue
            if not _stands(ctx, obj, new):
                dropped.append(path)  # one out of force too: its artifacts may come back to the version it judged
            elif number in in_force:
                kept.append(path)
    return kept, dropped


# --- the move ---------------------------------------------------------------------------------------


def make(ctx: Context, head: str, merge: str) -> Move:
    """Move the starting point to `head`: the work item, the record of the move and `state.json` in one commit."""
    assert ctx.base is not None
    old = ctx.base
    kept, dropped = _judgements(ctx, head)
    before: Dict[str, Any] = evidence.load(ctx, "base") or {}
    confirmed = before.get("confirmed") if before.get("now") == old else old
    moves = evidence.base_moves(ctx) + [{"from": old, "to": head, "merge": merge, "kept": kept, "dropped": dropped}]
    record = {"format": evidence.FORMAT, "work": ctx.work.name, "confirmed": confirmed, "now": head, "moves": moves}
    item = ctx.parsed(WORK_ITEM_FILE).doc
    assert item is not None
    text = (ctx.work.read(WORK_ITEM_FILE) or "").replace("\n- Base: %s\n" % old, "\n- Base: %s\n" % head, 1)

    def change(state: State) -> None:
        state.proposed_base = head
        state.other["sync"] = {"target_head": head, "merge": merge}

    saved: SaveResult = save_files(
        ctx.work, {WORK_ITEM_FILE: text}, "aw: sync xong, máy dời điểm xuất phát",
        human_values=approvals.human_values(ctx.records, item), keep_drafts=True, change=change, engine=True,
        records={BASE_FILE: dumps(record)},
    )
    if not saved.ok:
        raise Refused("đã merge nhưng không ghi được điểm xuất phát mới: %s" % "; ".join(saved.messages()))
    return Move(old, head, merge, tuple(kept), tuple(dropped))


def lines(ctx: Context) -> List[str]:
    """For the person who reads a report or a judgement: each move, and what was kept through it."""
    out = []
    for move in evidence.base_moves(ctx):
        said = "máy dời điểm xuất phát %s → %s" % (str(move.get("from"))[:7], str(move.get("to"))[:7])
        kept = [str(k) for k in move.get("kept", [])]
        out.append(said + ("; giữ phán chấm: %s" % ", ".join(kept) if kept else "; không giữ phán chấm nào"))
    return out
