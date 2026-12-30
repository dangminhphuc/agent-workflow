"""What a rule of the person decides in their place (spec SP10 §5.5): small findings and the marks of what is kept.

A decision is a record of its own kind, `rule`, in `approvals.json`: it holds the rule word for word, with the mark of
the person on it, and is never read as a word of the person (`approvals.KINDS`). Only what `rules.ALLOWED` names can be
decided, the word of the person always wins, and the report of the review lists every decision (INV-019).
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from aw import approvals, commands, lessons, loop, review, rules
from aw.approvals import RULE, Record
from aw.checks import Context, Finding, approval_problem
from aw.console import Console, Refused
from aw.formats.read import Doc, Item
from aw.formats.review import DECIDED, NONE, SHOULD_FIX
from aw.rules import DECIDE, DURABLE, FINDING, Rule
from aw.store import WorkDir

CODE = "INV-019"
_FIND = "review-report:FIND"
_SAID = {"skip": "bỏ qua", "fix": "sửa", "durable": "lưu bền"}
_BACK = {"skip": "sửa", "fix": "bỏ qua", "durable": "không lưu bền"}  # what the person types to turn it round
_BY_ITSELF = "luật chọn sẵn, không ai xem riêng mục này"


# --- which decisions stand -------------------------------------------------------------------------------


def _item(record: Record) -> str:
    return record.target.rpartition(":")[2]


def _value(record: Record) -> str:
    """`skip` | `fix` | `durable`; `""` for a record of another shape."""
    values = record.extra.get("values")
    if not isinstance(values, dict) or len(values) != 1:
        return ""
    [(key, value)] = values.items()
    name = str(key).rpartition(".")[2]
    return "durable" if (name, value) == ("Durable", "yes") else str(value) if name == "Choice" else ""


def standing(records: Sequence[Record]) -> List[Record]:
    """The decisions of rules that nobody took back: the person said nothing about that item since, nor before."""
    ordered = approvals.by_time(records)
    said = {r.target for r in ordered if r.kind in approvals.VALUE_KINDS}
    newest = {r.target: r for r in ordered if r.kind == RULE}
    return [r for r in ordered if r.kind == RULE and newest[r.target] is r and r.target not in said]


def _number(record: Record) -> str:
    rule = record.extra.get("rule")
    return str(rule.get("number", "?")) if isinstance(rule, dict) else "?"


def _line(record: Record) -> str:
    rule = record.extra.get("rule")
    return str(rule.get("line", "")) if isinstance(rule, dict) else ""


def rows(records: Sequence[Record]) -> List[Dict[str, str]]:
    """The table of the report: every decision that stands, of any stage, oldest first."""

    def cell(text: str) -> str:
        return " ".join(text.replace("|", "/").split()) or NONE

    return [
        {
            "Item": _item(r),
            "Decision": _value(r) or NONE,
            "Rule": cell("%s. %s" % (_number(r), _line(r))),
            "Reason": cell(r.note or ""),
            "At": r.at,
        }
        for r in standing(records)
    ]


def tell(doc: Doc, records: Sequence[Record]) -> None:
    """Give the report `doc` the table of `records`; none is added to a report that has nothing to list."""
    found = rows(records)
    if DECIDED in doc.sections:
        doc.tables[DECIDED] = found
    elif found:
        doc.sections[DECIDED] = Item(DECIDED, "", {}, {}, "", 0)
        doc.tables[DECIDED] = found
        doc.order.append(DECIDED)


def lines(ctx: Context) -> List[str]:
    """One line for each decision on a finding of the current round, for who approves its report."""
    out = []
    number = review.current(ctx)
    report = review.doc(ctx, number) if number is not None else None
    have = {i.id: i for i in review.finds(report)} if report is not None else {}
    for record in standing(ctx.records):
        item, value = _item(record), _value(record)
        if value not in _SAID or (item.startswith("FIND-") and item not in have):
            continue
        title = " %s" % have[item].title if item in have else ""
        why = " vì %s" % record.note if record.note and record.note != _BY_ITSELF else ""
        out.append("luật %s đã chọn %s: %s%s%s; đổi: `/aw %s %s`" % (_number(record), _SAID[value], item, title, why, item, _BACK[value]))
    return out


# --- deciding --------------------------------------------------------------------------------------------


def _held(ctx: Context) -> List[Rule]:
    """The rules that decide in this work now. Refused when they cannot be read: then none does."""
    return [r for r in rules.standing(rules.load(ctx.git), ctx.work.name) if r.kind == DECIDE]


def _open(ctx: Context) -> List[Item]:
    """The findings of the current round that somebody has to choose on."""
    number = review.current(ctx)
    report = review.doc(ctx, number) if number is not None and "approvals" not in ctx.problems else None
    return [] if report is None else [i for i in review.finds(report) if i.fields.get("Level") == SHOULD_FIX and i.fields.get("Choice", NONE) == NONE]


def _by(rule: Rule) -> Dict[str, str]:
    return {"name": "agent, theo luật %d" % rule.number, "email": NONE}


def _record(ctx: Context, rule: Rule, target: str, digest: str, artifact: str, values: Mapping[str, str], reason: str) -> Record:
    times = [t for t in (approvals.newest_at(ctx.records, target), approvals.moment(rule.at)) if t is not None]
    return approvals.record(
        RULE, target, digest, _by(rule), note=reason,
        extra={"rule": rule.to_dict(), "artifact": artifact, "values": dict(values)}, after=max(times, default=None),
    )


def _outcome(rule: Rule) -> Optional[str]:
    return rules.meaning(rule.line).outcome


def _choose(work: WorkDir, rule: Rule, ident: str, value: str, reason: str) -> None:
    """Write the choice on one finding with its record and the table of the report, in one commit."""
    ctx = commands.build(work)
    number, _, doc = commands.round_of(ctx)
    item = doc.item(ident)
    if item is None or ident not in [i.id for i in _open(ctx)]:
        raise Refused("`%s` không còn chờ ai chọn" % ident)
    found = _record(ctx, rule, "review-report:%s" % ident, review.choice_digest(item), review.ARTIFACT, {"%s.Choice" % ident: value}, reason)
    item.fields["Choice"] = value
    tell(doc, [*ctx.records, found])
    commands.save_report(ctx, number, doc, "aw: luật %d chọn %s" % (rule.number, ident), found)


def decide(work: WorkDir, step: loop.Step) -> List[str]:
    """What the rules decided of what `step` waits on the person for, one line each; [] when nothing. Rules set or dropped on
    another machine count from here on."""
    ctx = commands.build(work)
    if step.kind != "human" or step.stage != loop.STAGE_VERIFY or not _open(ctx):
        return []
    rules.refresh(ctx.git)
    try:
        found = _held(ctx)
    except Refused as e:
        return [str(e)]
    out = []
    for item in _open(ctx):
        rule = rules.for_finding(found, lessons.kind_of(item))
        value = _outcome(rule) if rule is not None else None
        if rule is None or value not in ("skip", "fix"):
            continue
        _choose(work, rule, item.id, value, _BY_ITSELF)
        out.append("luật %d: %s %s. Người đổi được: `/aw %s %s`" % (rule.number, item.id, _SAID[value], item.id, _BACK[value]))
    return out


def choices_for_agent(ctx: Context) -> List[str]:
    """The findings of the current round that a rule leaves to the agent."""
    waiting = _open(ctx)
    try:
        found = _held(ctx) if waiting else []
    except Refused:
        return []
    chosen = [(i.id, rules.for_finding(found, lessons.kind_of(i))) for i in waiting]
    return [ident for ident, rule in chosen if rule is not None and _outcome(rule) == "agent"]


def for_agent(step: loop.Step, left: Sequence[str]) -> loop.Step:
    """`step`, which waited on the person, while `left` is the agent's to choose."""
    text = (
        "luật của người để agent chọn các phát hiện dưới đây. Đọc từng phát hiện rồi gõ, cho mỗi cái một dòng: "
        "`aw rule use <mục> skip: <lý do>` (không sửa) hay `aw rule use <mục> fix: <lý do>` (sửa ở vòng này); xong thì gọi `aw next`. "
        "Lý do vào báo cáo cho người đọc. Không chắc thì hỏi người, đừng chọn"
    )
    return loop.Step(step.stage, "work", list(left), text, list(step.warnings))


def _durable_rule(ctx: Context) -> Optional[Rule]:
    return next((r for r in _held(ctx) if rules.meaning(r.line).what == (DURABLE,)), None)


def durable_hint(ctx: Context, stage: str) -> List[str]:
    """Said to the agent while the artifact of `stage` waits for its approval: a rule lets it mark what is to be kept."""
    prefix = {"require": "REQ", "design": "DEC"}.get(stage)
    if prefix is None:
        return []
    try:
        rule = _durable_rule(ctx)
    except Refused:
        return []
    if rule is None:
        return []
    return [
        "luật %d để agent đặt dấu lưu bền, trước khi người duyệt: `aw rule use %s-<n> durable: <lý do>`, chỉ cho điều còn đúng sau việc này" % (rule.number, prefix)
    ]


def _mark_durable(console: Console, work: WorkDir, ident: str, reason: str) -> Rule:
    ctx = commands.build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    rule = _durable_rule(ctx)
    if rule is None:
        raise Refused("không có luật nào để agent đặt dấu lưu bền; người đặt: `/aw %s lưu bền`" % ident)
    artifact = "requirements" if ident.startswith("REQ-") else "design"
    target = "%s:%s" % (artifact, ident)
    if any(r.target == target and r.kind in approvals.VALUE_KINDS for r in ctx.records):
        raise Refused("người đã quyết dấu lưu bền của `%s`; agent không đổi" % ident)
    if approval_problem(ctx, artifact) is None:
        raise Refused("`%s` đã được duyệt; dấu lưu bền chỉ đặt được trước khi duyệt" % artifact)
    commands.mark_durable(console, ctx, artifact, ident, lambda digest, values: _record(ctx, rule, target, digest, artifact, values, reason))
    return rule


def use(console: Console, work: WorkDir, said: str) -> str:
    """`aw rule use <mục> <giá trị>: <lý do>`: the agent decides one item that a rule leaves to it."""
    left, colon, reason = said.partition(":")
    words, reason = left.split(), " ".join(reason.split())
    if len(words) != 2 or not colon or not reason:
        raise Refused("gõ: `aw rule use FIND-2 skip: <lý do>`, `aw rule use FIND-2 fix: <lý do>` hay `aw rule use REQ-1 durable: <lý do>`")
    ident, value = words
    if value == "durable" and ident.split("-")[0] in ("REQ", "DEC"):
        rule = _mark_durable(console, work, ident, reason)
    elif value in ("skip", "fix") and ident.startswith("FIND-"):
        ctx = commands.build(work)
        item = next((i for i in _open(ctx) if i.id == ident), None)
        if item is None:
            raise Refused("`%s` không phải phát hiện mức nên sửa đang chờ chọn: người đã chọn, luật đã chọn, hay không có mục đó" % ident)
        found = rules.for_finding(_held(ctx), lessons.kind_of(item))
        if found is None or _outcome(found) != "agent":
            raise Refused("không có luật nào để agent chọn `%s`; người chọn: `/aw %s sửa` hay `/aw %s bỏ qua`" % (ident, ident, ident))
        rule = found
        _choose(work, rule, ident, value, reason)
    else:
        raise Refused("luật chỉ để agent chọn `skip`, `fix` cho `FIND-<n>`, và `durable` cho `REQ-<n>`, `DEC-<n>`")
    return "theo luật %d: `%s` %s; agent gọi `aw next`" % (rule.number, ident, _SAID[value])


def trial(ctx: Context, line: str) -> List[str]:
    """What `line` would decide in this work as it is, for the person who sets it. Nothing is written."""
    new = rules.meaning(line)
    if new.what == (FINDING,):
        rule = Rule(1, new.kind, new.line, line, None, {}, "", None)
        about = [i.id for i in _open(ctx) if rules.for_finding([rule], lessons.kind_of(i)) is not None]
        said = "để agent chọn" if new.outcome == "agent" else _SAID.get(new.outcome or "", "")
        return ["trong việc này nó sẽ %s: %s" % (said, ", ".join(about))] if about else ["trong việc này chưa có phát hiện nào nó quyết"]
    return []


# --- INV-019 ---------------------------------------------------------------------------------------------


def _problem(ctx: Context, record: Record, found: Sequence[Rule]) -> Optional[str]:
    """Why a decision does not hold; None when it does, or when it no longer bears on anything: a finding the current
    report does not hold (its number is never used again), which the person could not choose on either."""
    number = review.current(ctx)
    report = review.doc(ctx, number) if number is not None else None
    if record.target.startswith(_FIND + "-") and report is not None and report.item(_item(record)) is None:
        return None
    try:
        rule = rules.from_dict(record.extra.get("rule"))
    except ValueError:
        return "không ghi kèm nguyên văn một luật có dấu của người duyệt"
    kept = next((r for r in found if _frozen(r) == _frozen(rule)), None)
    if kept is None:
        return "ở nhánh `aw-records` không có luật nào đúng như luật %d ghi kèm" % rule.number
    at, since = approvals.moment(record.at), approvals.moment(kept.at)
    until = approvals.moment(kept.dropped["at"]) if kept.dropped is not None else None
    if at is None or since is None or at < since:
        return "quyết trước khi có luật %d" % rule.number
    if kept.dropped is not None and (until is None or at >= until):
        return "quyết sau khi luật %d đã thu hồi" % rule.number
    if rule.work not in (None, ctx.work.name):
        return "luật %d là uỷ quyền của việc khác (`%s`)" % (rule.number, rule.work)
    return _beyond(ctx, record, rule)


def _frozen(rule: Rule) -> Dict[str, Any]:
    """The rule but for whether it was dropped since, and for its number: that changes when the rules of two machines
    that did not know of each other are joined."""
    return {k: v for k, v in rule.to_dict().items() if k not in ("dropped", "number")}


def _beyond(ctx: Context, record: Record, rule: Rule) -> Optional[str]:
    """Why the rule does not reach what was decided."""
    meant, value = rules.meaning(rule.line), _value(record)
    kind, _, number = record.target.rpartition("-")
    outside = "luật %d không quyết được mục này" % rule.number
    if not number.isdigit() or not any(kind in rules.ALLOWED.get((meant.kind, what), ()) for what in meant.what):
        return outside
    if kind != _FIND:
        return None if value == "durable" else outside
    if value not in ("skip", "fix") or meant.outcome not in (value, "agent"):
        return "luật %d không cho chọn `%s`" % (rule.number, value or "?")
    number_now = review.current(ctx)
    report = review.doc(ctx, number_now) if number_now is not None else None
    item = report.item(_item(record)) if report is not None else None
    if item is not None and review.choice_digest(item) == record.digest:  # what was read then: a later version is judged anew
        if item.fields.get("Level") != SHOULD_FIX:
            return "phát hiện mức chặn, không luật nào quyết được"
        if rules.for_finding([rule], lessons.kind_of(item)) is None:
            return "luật %d chỉ nói về loại phát hiện khác" % rule.number
    return None


def inv_019(ctx: Context, stage: str) -> List[Finding]:
    """Each decision of a rule that stands holds the rule as the person set it, was made while it was in force, is of the
    closed list, and is in the report when there is one. A stage looks at what was decided on its own output, `verify`
    at all: a decision that does not hold must not stop a stage before the one where the person decides again."""
    made = [r for r in standing(ctx.records) if stage in (loop.STAGE_VERIFY, loop.stage_of(ctx, r.target.partition(":")[0]))]
    if not made:
        return []
    try:
        found = rules.load(ctx.git)
    except Refused as e:
        return [Finding(CODE, str(e))]
    out = []
    for record in made:
        why = _problem(ctx, record, found)
        if why is not None:
            ident = _item(record)
            how = "người tự duyệt lại `%s`" % ident
            if ident.split("-")[0] in ("FIND", "REQ", "DEC"):
                words = ("sửa", "bỏ qua") if ident.startswith("FIND-") else ("lưu bền", "không lưu bền")
                how = "người quyết lại: `/aw %s %s` hay `/aw %s %s`" % (ident, words[0], ident, words[1])
            out.append(Finding(CODE, "quyết định theo luật cho `%s` không có hiệu lực: %s; %s" % (ident, why, how)))
    number = review.current(ctx)
    report = review.doc(ctx, number) if number is not None and stage == loop.STAGE_VERIFY else None
    if report is not None and report.tables.get(DECIDED, []) != rows(ctx.records):
        out.append(Finding(CODE, "bảng `%s` của báo cáo không khớp các quyết định theo luật đã ghi" % DECIDED, review.path(number or 0)))
    return out
