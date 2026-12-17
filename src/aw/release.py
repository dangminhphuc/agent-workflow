"""The result of a release, as a command of the repo tells it (spec SP6a §4.3): the contract `aw-release/1`.
The engine reads the JSON; which deployment system it comes from is the command's.

`look` runs the command and keeps each report that differs from the one before in `evidence/release.json`;
`record` writes a success or a rollback into `delivery-result.md` on the records branch.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from aw import evidence, records, target
from aw.checks import Context
from aw.checks.deploy import RESULT_FILE
from aw.formats import DELIVERY_RESULT
from aw.formats.read import Doc, parse, render
from aw.git import GitError
from aw.secrets import scan_secrets

NONE = "none"

FORMAT = "aw-release/1"
STATUSES = ("pending", "success", "failed", "rolled-back")
MAX_BYTES = 64 * 1024
MAX_VERSION = 80
MAX_NOTE = 300
_AT = "%Y-%m-%dT%H:%M:%SZ"
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


class ReleaseError(Exception):
    pass


@dataclass(frozen=True)
class Report:
    status: str
    commit: Optional[str] = None
    version: Optional[str] = None
    at: Optional[str] = None
    note: Optional[str] = None


def _text(value: Any, what: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ReleaseError("`%s` phải là chữ không rỗng" % what)
    if len(value) > limit or not value.isprintable():
        raise ReleaseError("`%s` quá dài hay có ký tự điều khiển" % what)
    if scan_secrets(value):
        raise ReleaseError("`%s` giống một secret; không ghi" % what)
    return value.strip()


def read(raw: bytes) -> Report:
    """An `aw-release/1` report; ReleaseError when it is anything else. Each status says which fields it needs."""
    if len(raw) > MAX_BYTES:
        raise ReleaseError("báo cáo phát hành quá %d byte" % MAX_BYTES)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        raise ReleaseError("báo cáo phát hành không phải JSON") from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ReleaseError("báo cáo phát hành phải có `format` là `%s`" % FORMAT)
    status = data.get("status")
    if status not in STATUSES:
        raise ReleaseError("`status` phải là một trong %s" % ", ".join(STATUSES))
    if status == "pending":
        return Report(status)
    needed = ("at", "note") if status == "rolled-back" else ("commit", "version", "at")
    found = {}
    for name, limit in (("commit", 64), ("version", MAX_VERSION), ("at", 20), ("note", MAX_NOTE)):
        if name in needed or data.get(name) is not None:
            found[name] = _text(data.get(name), name, limit)
    if "commit" in found and _COMMIT.fullmatch(found["commit"]) is None:
        raise ReleaseError("`commit` phải là sha đầy đủ, chữ thường")
    if "at" in found:
        try:
            datetime.strptime(found["at"], _AT)
        except ValueError:
            raise ReleaseError("`at` phải là giờ UTC dạng `2026-12-16T08:00:00Z`") from None
    return Report(status, **found)


def _result(ctx: Context) -> Optional[Doc]:
    try:
        text = records.read(ctx.git, ctx.work.name, RESULT_FILE)
    except GitError:
        return None
    if text is None:
        return None
    doc, problems = parse(DELIVERY_RESULT, text, RESULT_FILE)
    return None if problems else doc


def reports(ctx: Context) -> List[Dict[str, Any]]:
    """The reports kept so far, oldest first; `looked` is when each was first seen."""
    found = evidence.load(ctx, "release") or {}
    listed = found.get("reports", [])
    return [r for r in listed if isinstance(r, dict)] if isinstance(listed, list) else []


def _not_of_this_work(ctx: Context, merge: str, commit: str) -> Optional[str]:
    """Why the released commit is not one that holds the merge; None when it is."""
    if ctx.git.head(commit) is None:
        target.refresh(ctx)
        if ctx.git.head(commit) is None:
            return "không có commit %s trong repo sau khi fetch" % commit[:12]
    if not ctx.git.is_ancestor(merge, commit):
        return "bản phát hành %s không chứa commit đã merge %s" % (commit[:12], merge[:12])
    return None


def same_report(before: Dict[str, Any], now: Dict[str, Any]) -> bool:
    """Whether `now` says what `before` said. `at` of a `failed` or `rolled-back` report is when the command ran, not
    a time the world fixed, so it does not make a report new (a success keeps it: it is the release time)."""
    ignored = ("at",) if now.get("status") in ("failed", "rolled-back") else ()
    return all(before.get(k) == v for k, v in now.items() if k not in ignored)


def look(ctx: Context) -> Tuple[Optional[Report], Optional[str]]:
    """Run the `release` command of the declaration on the merge commit: (its report, None), or (None, why not).
    A report that cannot be read, or is about another commit, is never kept and never taken for a result."""
    from aw.machine_runs import run_command

    if ctx.declaration is None:
        return None, "chưa đọc được lời khai"
    command = ctx.declaration.declaration.release_command()
    if command is None:
        return None, "lời khai không có lệnh `release` (`## Commands`: Stage `deploy`, Kind `release`)"
    doc = _result(ctx)
    merge = doc.head.get("Merge commit", "") if doc is not None else ""
    if _COMMIT.fullmatch(merge) is None:
        return None, "`%s` chưa có `Merge commit` đọc được" % RESULT_FILE
    ran, why = run_command(ctx, ctx.git, command, extra=[merge])
    if why is not None:
        return None, "lệnh `release`: %s" % why
    if ran.report is None:
        return None, "lệnh `release` không ghi báo cáo"
    try:
        report = read(ran.report)
    except ReleaseError as e:
        return None, "lệnh `release`: %s" % e
    if report.commit is not None:
        why = _not_of_this_work(ctx, merge, report.commit)
        if why is not None:
            return None, "lệnh `release`: %s" % why
    before = reports(ctx)
    now = asdict(report)
    if not before or not same_report(before[-1], now):
        entry = {"looked": datetime.now(timezone.utc).strftime(_AT), **now}
        stored = evidence.load(ctx, "release") or {}
        evidence.save(ctx, "release", {**stored, "reports": before + [entry]}, "aw: ghi báo cáo phát hành")
    return report, None


def record(ctx: Context, report: Report) -> Optional[str]:
    """Write what `report` says into `delivery-result.md`; None when done, or when there is nothing to write."""
    if report.status not in ("success", "rolled-back"):
        return None
    doc = _result(ctx)
    if doc is None:
        return "không đọc được `%s`" % RESULT_FILE
    before = render(doc)
    released = (("Released version", report.version), ("Released commit", report.commit), ("Released at", report.at))
    wanted: Dict[str, str] = {}
    if report.status == "success":
        wanted = {name: value for name, value in released if value is not None}
    else:
        wanted["Rolled back"] = report.note or "yes"
        # when the release was never seen as a success, keep what the rollback report says of it; `at` is then
        # the time of the rollback, not of the release, so it is not taken for `Released at`
        wanted.update({n: v for n, v in released[:2] if v is not None and doc.head.get(n, NONE) == NONE})
    doc.head.update(wanted)
    text = render(doc)
    checked, problems = parse(DELIVERY_RESULT, text, RESULT_FILE)
    if problems or any(checked.head.get(n) != v for n, v in wanted.items()):
        return "báo cáo làm `%s` sai khuôn; chưa ghi gì" % RESULT_FILE
    if text == before:
        return None
    return records.write(ctx.git, ctx.work.name, {RESULT_FILE: text}, "aw: kết quả phát hành của %s" % ctx.work.name)
