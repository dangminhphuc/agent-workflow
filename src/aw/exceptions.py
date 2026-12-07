"""Exceptions to what blocks `implement` (spec SP4b2 §5.6): the agent asks for one (`aw exception add`), a person
confirms it or sends it back. A confirmation covers the work, the item, the reason and the digest of the line it
is about, so a line that changes (a secret replaced in place) takes the mark with it (CAP-implement-14)."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from aw import approvals, evidence, scan
from aw.checks import Context
from aw.console import Console, Refused, require_human
from aw.secrets import scan_secrets
from aw.store import WorkDir, save_json, save_record
from aw.text import digest

EXC = re.compile(r"EXC-[1-9][0-9]{0,8}")
_SNIPPET = 2
_HIDDEN_LINE = "(dòng có secret, không in)"


_PART_KEYS = ("group", "file", "line", "kind", "line_hash")


def _normal(entry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """An exception as stored (the parts of the finding, or the item of a group) with its item and key."""
    if not (isinstance(entry.get("id"), str) and isinstance(entry.get("reason"), str)):
        return None
    if isinstance(entry.get("item"), str):
        item = entry["item"]
        key = entry["key"] if isinstance(entry.get("key"), str) else item  # a group or a dependency: what it blocked on
    elif all(k in entry for k in _PART_KEYS):
        item, key = scan.item_of(entry), key_of(entry)
    else:
        return None
    return {"id": entry["id"], "reason": entry["reason"], "item": item, "key": key}


def listed(ctx: Context) -> List[Dict[str, Any]]:
    """The exceptions of `security.json` and of the current report, each with its item and key; anything of
    another shape is left out."""
    return of_implement(ctx) + _in_report(ctx)


def of_implement(ctx: Context) -> List[Dict[str, Any]]:
    """The exceptions of `security.json` only: what `implement` asks of the person."""
    found = evidence.load(ctx, "security") or {}
    out = [_normal(e) for e in found.get("exceptions", []) if isinstance(e, dict)]
    return [e for e in out if e is not None]


_AT_LINE = re.compile(r"(?P<path>.+)#L(?P<line>[1-9][0-9]{0,8})")


def _in_report(ctx: Context) -> List[Dict[str, Any]]:
    """The `EXC-n` of the current report of review: only `dast:…` and `notes:<phụ thuộc>`, about what they
    say now."""
    from aw import review

    number = review.current(ctx)
    report = review.doc(ctx, number) if number is not None else None
    wanted = [i for i in (report.items if report is not None else []) if i.id.startswith("EXC-")]
    if not wanted:
        return []
    now = _verify_blocking(ctx)
    out = []
    for item in wanted:
        name = item.fields.get("Item", "").strip().strip("`")
        if name.startswith(("dast:", "notes:")):
            key = now.get(name, "")
            out.append({"id": item.id, "reason": item.fields.get("Reason", ""), "item": name, "key": key})
    return out


def _verify_blocking(ctx: Context) -> Dict[str, str]:
    """item -> content, of what an exception of `verify` may be about: new findings of the dynamic scan (or
    that it did not run), and each library of a `chore` whose version changed."""
    from aw import review
    from aw.checks import implement

    number = review.current(ctx)
    if number is None:
        return {}
    version = evidence.current_version(ctx)
    stored = (review.rounds(ctx).get(str(number)) or {}).get("machine") or {}
    out: Dict[str, str] = {}
    for code, why in (stored.get("blocking") or {}).items():
        if not code.startswith("dast:"):
            continue
        finding = (stored.get("findings") or {}).get(code)
        at = _AT_LINE.fullmatch(str((finding or {}).get("location")))
        lines = scan._lines_of(ctx.git.root, at.group("path")) if at is not None else None
        if at is not None and lines is not None and int(at.group("line")) <= len(lines):
            out[code] = "%s %s" % (code, digest(lines[int(at.group("line")) - 1]))
        else:
            out[code] = digest("%s\n%s\n%s\n" % (json.dumps(finding, sort_keys=True), why, version))
    if ctx.job_type() == "chore":
        head = ctx.git.head("HEAD")
        before = implement._tree_deps(ctx, ctx.base)[0]
        after = implement._tree_deps(ctx, head)[0]
        for name in after:
            if name in before and before[name] != after[name]:
                out["notes:%s" % name] = "%s %s -> %s" % (name, before[name], after[name])
    return out


def sign(work_name: str, item: str, key: str, reason: str) -> str:
    """What a confirmation covers: the work, the item, the content it is about, and the reason."""
    return digest("\n".join([work_name, item, key, reason]))


def key_of(found: Dict[str, Any]) -> str:
    """The content of a finding that an exception is about: where it is by file and kind, and its line."""
    return "%s|%s|%s" % (found["file"], found["kind"], found["line_hash"])


def _parts(ctx: Context) -> Dict[str, Dict[str, Any]]:
    """item -> how an exception for it is stored, for what blocks now in the latest scan: secrets, rule violations,
    groups not done, rules that could not run, the dependency check."""
    found = evidence.load(ctx, "security")
    if found is None or not evidence.security_final(ctx):
        return {}
    items: Dict[str, Dict[str, Any]] = {}
    for name, state in found.get("groups", {}).items():
        if state in ("pending", "not-declared", "failed"):
            item = "group:%s" % name
            why = found.get("dependencies", {}).get("why", "") if name == "reputation" else found.get("tools", {}).get(name, {}).get("why", "")
            # what the person confirmed is the item and why it blocked: "not installed" does not cover "edited the tree"
            items[item] = {"item": item, "key": digest("%s\n%s\n%s" % (item, state, why))}
    for verdict in found.get("dependencies", {}).get("verdicts", []):
        if not verdict.get("ok"):
            items[verdict["item"]] = {"item": verdict["item"], "key": digest("%s\n%s" % (verdict["item"], verdict.get("why", "")))}
    for broken in found.get("rules", {}).get("broken", []):
        items["group:rule:%s" % broken["name"]] = {"item": "group:rule:%s" % broken["name"]}
    for hit in found.get("findings", []):
        if hit.get("blocking"):
            items[scan.item_of(hit)] = {k: hit[k] for k in _PART_KEYS}
    return items


def blocking(ctx: Context) -> Dict[str, str]:
    """item -> key of the content that blocks now."""
    found = {item: (p.get("key", p["item"]) if "item" in p else key_of(p)) for item, p in _parts(ctx).items()}
    return {**found, **_verify_blocking(ctx)}


def state_of(ctx: Context, entry: Dict[str, Any], key: str) -> str:
    """`confirmed`, `rejected`, `pending` (no word of a person yet) or `stale` (about other content than now)."""
    if entry["key"] != key:
        return "stale"
    want = sign(ctx.work.name, entry["item"], entry["key"], entry["reason"])
    newest = approvals.in_force(ctx.records, entry["id"], ("confirm", "reject"))
    if newest is None or newest.digest != want:
        return "pending"
    return "rejected" if newest.kind == "reject" else "confirmed"


def status(ctx: Context, item: str, key: str) -> Tuple[str, Optional[str]]:
    """What the exceptions say about `item` as it is now: `confirmed` (with the id), `pending`, or `none`."""
    pending: Optional[str] = None
    for entry in listed(ctx):
        if entry["item"] != item:
            continue
        found = state_of(ctx, entry, key)
        if found == "confirmed":
            return "confirmed", entry["id"]
        if found == "pending":
            pending = entry["id"]
    return ("pending", pending) if pending else ("none", None)


def in_force(ctx: Context, item: str, key: str) -> Optional[str]:
    """The `EXC-n` a person confirmed for exactly this item and content; None otherwise."""
    found, ident = status(ctx, item, key)
    return ident if found == "confirmed" else None


def pending(ctx: Context) -> List[str]:
    """The exceptions of `implement` that wait for a person, by id (those of a report: `pending_in_report`)."""
    now = blocking(ctx)
    return sorted(
        (e["id"] for e in of_implement(ctx) if e["item"] in now and state_of(ctx, e, now[e["item"]]) == "pending"),
        key=lambda i: int(i.split("-")[1]),
    )


def pending_in_report(ctx: Context) -> List[str]:
    """The exceptions of the current report that wait for a person."""
    now = _verify_blocking(ctx)
    return [e["id"] for e in _in_report(ctx) if e["item"] in now and state_of(ctx, e, now[e["item"]]) == "pending"]


# --- the agent -------------------------------------------------------------------------------------


def add(work: WorkDir, item: str, reason: str) -> str:
    """`aw exception add <mục> <lý do>`: ask for an exception to an item that blocks now."""
    from aw.commands import _typed, build, factory
    from aw import loop

    if loop.current_stage(factory(work)) != "implement":
        raise Refused("đề nghị ngoại lệ chỉ ở stage `implement`; ở `verify` agent rà ghi `EXC-n` trong báo cáo")
    ctx = build(work)
    reason = _typed(reason, "lý do")
    now = blocking(ctx)
    if item not in now:
        raise Refused(
            "`%s` không phải mục đang chặn ở kết quả quét hiện tại; mục đang chặn: %s"
            % (scan_safe(item), ", ".join("`%s`" % i for i in sorted(now)) or "không có")
        )
    if status(ctx, item, now[item])[0] != "none":
        raise Refused("`%s` đã có ngoại lệ chờ người hay đã được xác nhận" % scan_safe(item))
    number = work.state().ids.get("EXC", 0) + 1
    ident = "EXC-%d" % number
    found = evidence.load(ctx, "security") or {}
    rows = list(found.get("exceptions", [])) + [{"id": ident, "reason": reason, **_parts(ctx)[item]}]

    def bump(state: Any) -> None:
        state.ids["EXC"] = number

    saved = save_json(work, evidence.SECURITY_FILE, {**found, "exceptions": rows}, "aw: đề nghị ngoại lệ %s" % ident, change=bump)
    if not saved.ok:
        raise Refused("không ghi được ngoại lệ:\n%s" % "\n".join(saved.messages()))
    return "đã ghi %s cho `%s`; người xem rồi chạy `aw confirm %s`" % (ident, item, ident)


def scan_safe(value: str) -> str:
    from aw.pointers import shown

    return shown(value)


# --- the person ------------------------------------------------------------------------------------


def _snippet(ctx: Context, item: str) -> List[str]:
    """The lines around a code item, a line that holds a secret never printed."""
    if item.startswith(("dast:", "notes:")):
        return ["nội dung: %s" % scan_safe(blocking(ctx).get(item, "không còn"))]
    m = re.fullmatch(r"(?:secret:(?P<f1>.+?)#L(?P<n1>[0-9]+):.+|rule:.+?:(?P<f2>.+?)#L(?P<n2>[0-9]+))", item)
    if m is None:
        return ["(không phải một dòng mã)"]
    path = m.group("f1") or m.group("f2")
    number = int(m.group("n1") or m.group("n2"))
    lines = (scan._lines_of(ctx.git.root, path) or [])
    out = []
    for n in range(max(1, number - _SNIPPET), min(len(lines), number + _SNIPPET) + 1):
        text = lines[n - 1]
        shown_text = _HIDDEN_LINE if scan_secrets(text) or (n == number and item.startswith("secret:")) else text
        out.append("%s%4d  %s" % (">" if n == number else " ", n, shown_text))
    return out or ["(không đọc được file)"]


def _target(work: WorkDir, ident: str) -> Tuple[Context, Dict[str, Any], str]:
    from aw.commands import build

    if EXC.fullmatch(ident) is None:
        raise Refused("ngoại lệ phải viết `EXC-<số>`")
    ctx = build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    entry = next((e for e in listed(ctx) if e["id"] == ident), None)
    if entry is None:
        raise Refused("không có `%s` trong kết quả quét hay báo cáo rà (ở `verify` chỉ nhận mục `dast:…`, `notes:…`)" % ident)
    now = blocking(ctx)
    if entry["item"] not in now or state_of(ctx, entry, now[entry["item"]]) == "stale":
        raise Refused("`%s` nói về nội dung đã đổi hay không còn chặn; agent đề nghị lại sau `aw next`" % ident)
    return ctx, entry, sign(ctx.work.name, entry["item"], entry["key"], entry["reason"])


def _show(console: Console, ctx: Context, entry: Dict[str, Any]) -> None:
    from aw.packages import shown_text

    console.write("\n".join([
        "%s — mục `%s`" % (entry["id"], scan_safe(entry["item"])),
        "lý do của agent: %s" % shown_text(entry["reason"]),
        *_snippet(ctx, entry["item"]),
    ]))


def confirm(console: Console, work: WorkDir, ident: str) -> str:
    """`aw confirm EXC-n`: the person agrees to the exception for this item as it is now."""
    require_human(console)
    approvals.identity(work.git)
    ctx, entry, want = _target(work, ident)
    if state_of(ctx, entry, entry["key"]) == "confirmed":
        return "`%s` đã được xác nhận cho đúng nội dung này; không có gì để xác nhận" % ident
    _show(console, ctx, entry)
    console.write("\nXác nhận ngoại lệ `%s`: nội dung chặn này được qua, kèm lý do trên" % ident)
    by = approvals.confirm(console, work.git)
    from aw.commands import build

    fresh = build(work)
    now = blocking(fresh)
    if now.get(entry["item"]) != entry["key"]:
        raise Refused("nội dung đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh")
    found = approvals.record("confirm", ident, want, by, after=approvals.newest_at(fresh.records, ident))
    saved = save_record(work, found, "aw: người xác nhận %s" % ident)
    if not saved.ok:
        raise Refused("không ghi được dấu:\n%s" % "\n".join(saved.messages()))
    return "đã xác nhận `%s`; agent gọi `aw next`" % ident


def reject(console: Console, work: WorkDir, ident: str, reason: str) -> str:
    """`aw reject EXC-n <lý do>`: the exception is not granted; the agent fixes the item or asks again with a better reason."""
    from aw.commands import _typed, build

    require_human(console)
    approvals.identity(work.git)
    reason = _typed(reason, "lý do")
    ctx, entry, want = _target(work, ident)
    _show(console, ctx, entry)
    console.write("\nTừ chối `%s`, lý do: %s" % (ident, scan_safe(reason)))
    by = approvals.confirm(console, work.git)
    fresh = build(work)
    if blocking(fresh).get(entry["item"]) != entry["key"]:
        raise Refused("nội dung đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh")
    found = approvals.record("reject", ident, want, by, note=reason, after=approvals.newest_at(fresh.records, ident))
    saved = save_record(work, found, "aw: người từ chối %s" % ident)
    if not saved.ok:
        raise Refused("không ghi được dấu:\n%s" % "\n".join(saved.messages()))
    return "đã từ chối `%s`; agent sửa mục đó hay đề nghị lại với lý do khác (`aw next`)" % ident
