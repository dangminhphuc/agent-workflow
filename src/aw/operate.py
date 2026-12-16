"""`operate`: the watch window of a release and the signals the machine takes in it (spec SP4d3 §5.4).

The release time comes from `delivery-result.md` on the records branch (written by the machine); the length of the
window from `Window` of `operational-feedback.md` (set by the person). Every look at the monitoring system is one
round of `evidence/signals.json`; a round is added, never changed.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from aw import approvals, evidence, records, signals
from aw.checks import Context
from aw.checks.deploy import RESULT_FILE
from aw.formats import DELIVERY_RESULT
from aw.formats.read import Doc, Item, parse, render
from aw.git import GitError
from aw.store import save_files
from aw.text import digest

FEEDBACK_FILE = "operational-feedback.md"
_AT = "%Y-%m-%dT%H:%M:%SZ"
_WINDOW = re.compile(r"([1-9][0-9]{0,3})([dh])")
NONE = "none"


def now() -> datetime:
    """The clock of `operate` (UTC); tests replace it."""
    return datetime.now(timezone.utc)


def parse_window(text: str) -> Optional[timedelta]:
    """`7d` or `12h`; None for anything else."""
    m = _WINDOW.fullmatch(text.strip())
    if m is None:
        return None
    count = int(m.group(1))
    return timedelta(days=count) if m.group(2) == "d" else timedelta(hours=count)


def _at(text: str) -> Optional[datetime]:
    try:
        return datetime.strptime(text.strip(), _AT).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _result(ctx: Context) -> Optional[Doc]:
    try:
        text = records.read(ctx.git, ctx.work.name, RESULT_FILE)
    except GitError:
        return None  # no repository to read it from: there is no result
    if text is None:
        return None
    doc, problems = parse(DELIVERY_RESULT, text, RESULT_FILE)
    return None if problems else doc


def released_at(ctx: Context) -> Optional[datetime]:
    doc = _result(ctx)
    return _at(doc.head.get("Released at", NONE)) if doc is not None else None


def rolled_back(ctx: Context) -> bool:
    doc = _result(ctx)
    return doc is not None and doc.head.get("Rolled back", NONE).strip() not in ("", NONE)


def decided_rollback(ctx: Context) -> bool:
    """The person chose to roll the release back (`Rollback: yes` on an item): nothing left to watch (SP4d3 §5.4 step 6)."""
    parsed = ctx.parsed(FEEDBACK_FILE)
    if parsed.doc is None:
        return False
    return any(i.fields.get("Rollback", NONE).strip() == "yes" for i in parsed.doc.items if i.id.startswith("OPS-"))


def closed(ctx: Context) -> bool:
    """No more watching: rolled back at `deploy`, or the person decided to roll back."""
    return rolled_back(ctx) or decided_rollback(ctx)


def content_digest(item: Item) -> str:
    """What the person's word on an item covers: the item without the fields the person or the machine writes."""
    fields = {k: v for k, v in item.fields.items() if k not in ("Rollback", "Decision", "Rolled back at")}
    return digest(json.dumps([item.id, fields, item.body.strip()], sort_keys=True, ensure_ascii=True))


def window(ctx: Context) -> Optional[timedelta]:
    parsed = ctx.parsed(FEEDBACK_FILE)
    if parsed.doc is None:
        return None
    return parse_window(parsed.doc.head.get("Window", NONE))


def ends_at(ctx: Context) -> Optional[datetime]:
    start, length = released_at(ctx), window(ctx)
    return start + length if start is not None and length is not None else None


def in_window(ctx: Context) -> bool:
    """Still watching: not rolled back, and the window has not ended (a clock before the release counts as inside)."""
    if closed(ctx):
        return False
    end = ends_at(ctx)
    return end is None or now() < end


def rounds(ctx: Context) -> List[Dict[str, Any]]:
    found = evidence.load(ctx, "signals") or {}
    listed = found.get("rounds", [])
    return [r for r in listed if isinstance(r, dict)] if isinstance(listed, list) else []


def signal_count(ctx: Context) -> int:
    return sum(len(r.get("signals", [])) for r in rounds(ctx))


def observe(ctx: Context) -> Tuple[Optional[int], Optional[str]]:
    """Run the `signals` command of the declaration and keep what it reports that is new as a round: (the round
    number now, None), or (None, why not). A report that cannot be read is never taken for "no signals"."""
    from aw.machine_runs import run_command

    if ctx.declaration is None:
        return None, "chưa đọc được lời khai"
    command = ctx.declaration.declaration.signals_command()
    if command is None:
        return None, "lời khai không có lệnh `signals` (`## Commands`: Stage `operate`, Kind `signals`)"
    ran, why = run_command(ctx, ctx.git, command)
    if why is not None:
        return None, "lệnh `signals`: %s" % why
    if ran.report is None:
        return None, "lệnh `signals` không ghi báo cáo"
    try:
        found = signals.read(ran.report)
    except signals.SignalsError as e:
        return None, "lệnh `signals`: %s" % e
    stored = evidence.load(ctx, "signals") or {}
    before = rounds(ctx)
    seen = [x for r in before for x in r.get("signals", [])]
    fresh = [asdict(x) for x in found if asdict(x) not in seen]
    if not fresh:  # nothing the machine has not kept already: no new round, so the agent has nothing new to read
        return len(before), None
    n = len(before) + 1
    entry = {"n": n, "at": now().strftime(_AT), "signals": fresh}
    evidence.save(ctx, "signals", {**stored, "rounds": before + [entry]}, "aw: ghi lượt tín hiệu %d" % n)
    return n, None


def note_rollback(ctx: Context) -> Optional[str]:
    """Write `Rolled back at` on every item the person rolled back for, from the report that told it; None when
    done or when there is nothing to write. A save by the agent that drops the field gets it written again."""
    from aw import release

    times = [str(r.get("at")) for r in release.reports(ctx) if r.get("status") == "rolled-back"]
    parsed = ctx.parsed(FEEDBACK_FILE)
    if not times or parsed.doc is None or parsed.error is not None:
        return None
    wanted = [
        i for i in parsed.doc.items
        if i.fields.get("Rollback", NONE).strip() == "yes" and i.fields.get("Rolled back at", NONE).strip() != times[-1]
    ]
    if not wanted:
        return None
    for item in wanted:
        item.fields["Rolled back at"] = times[-1]
    human = approvals.human_values(ctx.records, parsed.doc)
    saved = save_files(ctx.work, {FEEDBACK_FILE: render(parsed.doc)}, "aw: ghi giờ hoàn tác", human, engine=True)
    return None if saved.ok else "; ".join(saved.messages())
