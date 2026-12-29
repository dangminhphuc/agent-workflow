"""`aw sync`: bring the head of the target branch into the branch of the work (spec SP4c2 §5.4).

`git merge --no-ff`, never a rebase: the commits that were reviewed stay readable. A clean merge is finished
here. A conflicted one stays open (git cannot commit anything else meanwhile): the agent settles each file
and declares it in a draft of `change.md`, and `--continue` checks both, makes the merge commit, saves the
declaration, and reopens `plan` with the head of the target as the new starting point. After a clean merge that
touches nothing the work rests on, the machine moves the starting point itself and `plan` stays closed (`aw.moves`).
"""

from __future__ import annotations

import json
import re
from contextlib import suppress
from typing import Any, Dict, List, Optional

from aw import checks, commands, loop, moves, target
from aw.console import Refused
from aw.formats import CHANGE
from aw.formats.read import parse
from aw.formats.scaffold import skeleton
from aw.pointers import shown
from aw.state import State, dumps, write_atomic
from aw.store import WorkDir, save_files, save_state, write_draft

CHANGE_FILE = "change.md"
_MARKER = re.compile(r"(?:<{7}|>{7})(?: |$)")  # `=======` alone is also a heading underline


def _scratch(work: WorkDir) -> Any:
    return work.git.root / ".aw" / "sync" / (work.name + ".json")


def _remember(work: WorkDir, data: Dict[str, Any]) -> None:
    write_atomic(_scratch(work), dumps(data))


def _recall(work: WorkDir) -> Dict[str, Any]:
    try:
        data = json.loads(_scratch(work).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused("không thấy bản ghi của lần `aw sync` đang dở; `aw sync --abort` rồi chạy lại `aw sync`") from None
    if not isinstance(data, dict) or not isinstance(data.get("conflicts"), list) or not isinstance(data.get("target_head"), str):
        raise Refused("bản ghi của lần `aw sync` đang dở hỏng; `aw sync --abort` rồi chạy lại `aw sync`")
    return data


def refuse_while_merging(work: WorkDir) -> None:
    """Every command but `aw sync` stops while a merge is open: it would commit into the middle of it."""
    if work.git.merging():
        raise Refused("đang `aw sync` dở: giải các file xung đột rồi `aw sync --continue`, hay bỏ bằng `aw sync --abort`")


def start(work: WorkDir) -> str:
    git = work.git
    if git.merging():
        raise Refused("đang `aw sync` dở: `aw sync --continue` hay `aw sync --abort`")
    if not git.has_origin():
        raise Refused("repo không có remote `origin`; `aw sync` kéo nhánh đích từ đó (người đặt remote, máy không tự đặt)")
    dirty = git.dirty()
    if dirty:
        raise Refused("cây làm việc chưa sạch (%s…): commit hay bỏ thay đổi trước khi `aw sync`" % shown(dirty[0]))
    ctx = commands.build(work)
    found = target.refresh(ctx)
    if found.error is not None and not found.fetched:
        raise Refused("không lấy được nhánh đích: %s" % found.error)
    ref = target.ref(ctx)
    if found.head is None or ref is None:
        raise Refused("không thấy nhánh đích")
    if not target.behind(ctx, found):
        recorded = ctx.state.other.get("sync", {}).get("target_head") if isinstance(ctx.state.other.get("sync"), dict) else None
        tip = git.head("HEAD") or ""
        if recorded != found.head and found.head in git.parents(tip)[1:]:  # the merge was made, its record was not
            return _finish(work, found.head, " (hoàn tất lần sync trước bị dừng giữa chừng)")
        return "nhánh việc đã chứa đầu nhánh đích `%s`; không cần sync" % target.name(ctx)
    conflicts = git.merge(ref)
    if not conflicts:
        return _finish(work, found.head, "")
    _remember(work, {"conflicts": conflicts, "target_head": found.head})
    if not (work.draft / CHANGE_FILE).exists():
        saved = work.read(CHANGE_FILE)
        write_draft(work, CHANGE_FILE, saved if saved is not None else skeleton(CHANGE))
    lines = ["merge nhánh đích bị xung đột ở %d file:" % len(conflicts)] + ["- %s" % shown(f) for f in conflicts]
    lines.append(
        "giải từng file, rồi khai mỗi file ở `## Outside plan` của bản nháp `%s` (file, task cuối, lý do) và chạy `aw sync --continue`"
        % (work.draft / CHANGE_FILE)
    )
    return "\n".join(lines)


def _declared(work: WorkDir) -> str:
    draft = work.draft / CHANGE_FILE
    if draft.exists():
        return draft.read_text(encoding="utf-8")
    return work.read(CHANGE_FILE) or ""


def continue_(work: WorkDir) -> str:
    git = work.git
    if not git.merging():
        raise Refused("không có lần `aw sync` nào đang dở")
    data = _recall(work)
    names: List[str] = [str(f) for f in data["conflicts"]]
    waiting = [f for f in git.unmerged() if f not in names]
    marked = []
    for name in names:
        try:
            text = (git.root / name).read_text(encoding="utf-8", errors="surrogateescape")
        except OSError:
            continue  # settled by deleting it
        if any(_MARKER.match(line.rstrip("\r")) for line in text.split("\n")):
            marked.append(name)
    if marked:
        raise Refused("còn dấu xung đột (`<<<<<<<`, `=======`, `>>>>>>>`) ở: %s" % ", ".join(shown(f) for f in marked))
    text = _declared(work)
    doc, problems = parse(CHANGE, text, CHANGE_FILE) if text else (None, [])
    if doc is None or problems:
        why = "; ".join(str(p) for p in problems) if problems else "chưa có bản nháp `change.md`"
        raise Refused("`change.md` chưa dùng được để khai file đã giải: %s" % why)
    rows = {row.get("File", "").strip() for row in doc.tables.get("Outside plan", [])}
    missing = [f for f in names if f not in rows or not _row(doc, f).get("Task", "").strip()]
    if missing:
        raise Refused("file đã giải mà chưa khai ở `## Outside plan` (file, task cuối, lý do): %s" % ", ".join(shown(f) for f in missing))
    git.add(names)
    left = git.unmerged()
    if left or waiting:
        raise Refused("còn file chưa giải: %s" % ", ".join(shown(f) for f in (left or waiting)))
    git.merge_commit("aw: merge nhánh đích vào nhánh việc")
    saved = save_files(work, {CHANGE_FILE: text}, "aw: khai file giải xung đột khi sync")
    note = "" if saved.ok else "; chưa lưu được `change.md` (%s): sửa bản nháp rồi `aw save change.md`" % "; ".join(saved.messages())
    _scratch(work).unlink(missing_ok=True)
    return _finish(work, str(data["target_head"]), note, "nhánh đích và nhánh việc xung đột")


def _row(doc: Any, name: str) -> Dict[str, str]:
    for row in doc.tables.get("Outside plan", []):
        if row.get("File", "").strip() == name:
            return dict(row)
    return {}


def abort(work: WorkDir) -> str:
    if not work.git.merging():
        raise Refused("không có lần `aw sync` nào đang dở")
    work.git.merge_abort()
    _scratch(work).unlink(missing_ok=True)
    return "đã bỏ lần `aw sync`; nhánh việc về như trước"


def _finish(work: WorkDir, head: str, note: str, conflicted: Optional[str] = None) -> str:
    """The merge is made: the head of the target is the new starting point. The machine moves the work there when it
    may (spec SP17); else `plan` is asked again."""
    ctx = commands.build(work)
    merge = work.git.head("HEAD") or ""
    why = conflicted or moves.why_not(ctx, head)
    if why is None:
        return _moved(moves.make(ctx, head, merge)) + note
    reason = (
        "nhánh đích đi tiếp tới %s: agent đặt `Base` của work-item.md là %s, lưu lại và xin người duyệt phần đổi"
        % (head[:12], head)
    )
    entry = loop.reopen_entry(ctx, "plan", checks.SYNCED, reason, "machine")

    def change(state: State) -> None:
        state.proposed_base = head
        state.other["sync"] = {"target_head": head, "merge": merge}
        state.reopen.append(entry)
        # the pending of every visited stage is re-recorded with the versions as of the sync, so a
        # later re-save of one of its outputs (a `delivery` at `verify`, say) records `built_from`
        # that INV-005 accepts — the old-run deadlock of the trial 2 (2026-12-15)
        for stage in list(state.pending):
            with suppress(Refused):
                state.pending[stage] = loop.input_versions(ctx, stage)

    saved = save_state(work, change, "aw: sync xong, mở lại plan")
    if not saved.ok:
        raise Refused("đã merge nhưng không ghi được trạng thái: %s" % "; ".join(saved.messages()))
    return (
        "đã kéo nhánh đích về (commit %s); `plan` mở lại, điểm xuất phát mới là %s; agent gọi `aw next`, đặt `Base` "
        "của work-item.md là %s, lưu và trình người duyệt lại%s\nmáy không tự dời được điểm xuất phát vì: %s"
        % (merge[:12], head[:12], head, note, why)
    )


def _moved(move: moves.Move) -> str:
    said = [
        "đã kéo nhánh đích về (commit %s); nó không đụng gì mà việc dựa vào, nên máy đã dời điểm xuất phát tới %s và "
        "giữ dấu duyệt của work item; agent gọi `aw next`" % (move.merge[:12], move.new[:12])
    ]
    if move.kept:
        said.append("- phán chấm còn hiệu lực: %s" % ", ".join("`%s`" % p for p in move.kept))
    if move.dropped:
        said.append("- phán chấm bỏ, sẽ chấm lại nếu còn cần: %s" % ", ".join("`%s`" % p for p in move.dropped))
    said.append("- vẫn làm lại: test ở điểm xuất phát mới và trên bản đã ghép, lượt rà, e2e, người duyệt báo cáo rà")
    return "\n".join(said)
