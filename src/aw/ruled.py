"""What a rule of the person decides in their place (spec SP10 §5.5): small findings and the marks of what is kept.

A decision is a record of its own kind, `rule`, in `approvals.json`: it holds the rule word for word, with the mark of
the person on it, and is never read as a word of the person (`approvals.KINDS`). Only what `rules.ALLOWED` names can be
decided, the word of the person always wins, and the report of the review lists every decision (INV-019).
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from aw import approvals, commands, directives, lessons, loop, packages, records, review, reviewer, rules
from aw.approvals import RULE, Record
from aw.checks import ARTIFACT_KINDS, DELEGABLE, Context, Finding, approval_problem, approved_by_rule
from aw.checks.deploy import RESULT_FILE
from aw.checks.plan import REDACTED_PII
from aw.checks.require import REQUIREMENTS_FILE, effective_risk
from aw.console import Console, Refused
from aw.formats import source_path
from aw.formats.read import Doc, Item
from aw.formats.review import DECIDED, NONE, SHOULD_FIX
from aw.rules import DECIDE, DELEGATE, DURABLE, FINDING, Rule
from aw.state import write_atomic
from aw.store import WORK_ITEM_FILE, WorkDir, _parts, save_record

CODE = "INV-019"
_FIND = "review-report:FIND"
_STAGE = {"plan": "work-item", "require": "requirements", "design": "design"}  # stage -> what a rule may approve there
_NAMED = {"work-item": rules.SCOPE, "requirements": rules.NEEDS, "design": rules.DESIGN}
_APPROVE = "approve"
_OFFERED = ".aw/rule/%s.%s"  # the agent was told to mark what is to be kept, in this work and stage
_SAID = {"skip": "bỏ qua", "fix": "sửa", "durable": "lưu bền"}
_BACK = {"skip": "sửa", "fix": "bỏ qua", "durable": "không lưu bền"}  # what the person types to turn it round
_BY_ITSELF = "luật chọn sẵn, không ai xem riêng mục này"


# --- which decisions stand -------------------------------------------------------------------------------


def _item(record: Record) -> str:
    return record.target.rpartition(":")[2]


def _value(record: Record) -> str:
    """`skip` | `fix` | `durable` | `approve`; `""` for a record of another shape."""
    if record.target in DELEGABLE:
        return _APPROVE
    values = record.extra.get("values")
    if not isinstance(values, dict) or len(values) != 1:
        return ""
    [(key, value)] = values.items()
    name = str(key).rpartition(".")[2]
    return "durable" if (name, value) == ("Durable", "yes") else str(value) if name == "Choice" else ""


def standing(records: Sequence[Record]) -> List[Record]:
    """The decisions of rules that nobody took back: the person said nothing about that item since, nor before; for a
    whole artifact, nothing since."""
    ordered = approvals.by_time(records)
    said = {r.target for r in ordered if r.kind in approvals.VALUE_KINDS}
    newest = {r.target: r for r in ordered if r.kind in (RULE, *ARTIFACT_KINDS)}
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
    """One line for each decision that stands, for who approves the report of the review."""
    out = []
    number = review.current(ctx)
    report = review.doc(ctx, number) if number is not None else None
    have = {i.id: i for i in review.finds(report)} if report is not None else {}
    for record in standing(ctx.records):
        item, value = _item(record), _value(record)
        if value == _APPROVE:
            where = ctx.work.rel + "/" + loop.FILE_OF[item]
            out.append("luật %s đã duyệt thay %s, bạn chưa đọc: %s; làm lại: `/aw-reject %s: <lý do>`" % (_number(record), _NAMED[item], where, item))
        if value not in _SAID or (item.startswith("FIND-") and item not in have):
            continue
        title = " %s" % have[item].title if item in have else ""
        why = " vì %s" % record.note if record.note and record.note != _BY_ITSELF else ""
        out.append("luật %s đã chọn %s: %s%s%s; đổi: `/aw %s %s`" % (_number(record), _SAID[value], item, title, why, item, _BACK[value]))
    return out


# --- deciding --------------------------------------------------------------------------------------------


def _held(ctx: Context, kind: str = DECIDE) -> List[Rule]:
    """The rules of `kind` that hold in this work now. Refused when they cannot be read: then none does."""
    return [r for r in rules.standing(rules.load(ctx.git), ctx.work.name) if r.kind == kind]


def _open(ctx: Context) -> List[Item]:
    """The findings of the current round that somebody has to choose on. None of a report that changed after a reviewer
    read it: a level the agent lowered there is not a level (`CAP-verify-20` reads it anew first)."""
    number = review.current(ctx)
    if number is None or "approvals" in ctx.problems or not reviewer.done(ctx, number):
        return []
    report = review.doc(ctx, number)
    return [] if report is None else [i for i in review.finds(report) if i.fields.get("Level") == SHOULD_FIX and i.fields.get("Choice", NONE) == NONE]


def _by(rule: Rule) -> Dict[str, str]:
    return {"name": "agent, theo luật %d" % rule.number, "email": NONE}


def _record(
    ctx: Context, rule: Rule, target: str, digest: str, artifact: str, values: Mapping[str, str], reason: str,
    parts: Optional[Mapping[str, str]] = None,
) -> Record:
    times = [t for t in (approvals.newest_at(ctx.records, target), approvals.moment(rule.at)) if t is not None]
    return approvals.record(
        RULE, target, digest, _by(rule), parts, note=reason,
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


def renewed(work: WorkDir, step: loop.Step) -> bool:
    """Whether `origin` had other rules than this machine, asked where a rule decides or has decided: a rule dropped on
    another machine decides nothing more, and what it decided after that does not hold. A repo without a rule asks
    nothing: the first one set elsewhere is heard of with the next round, or with `aw rule`."""
    if step.kind != "human" or step.stage not in (*_STAGE, loop.STAGE_VERIFY):
        return False
    before = records.text(work.git, rules.PATH)
    if before is None:
        return False
    rules.refresh(work.git)
    return records.text(work.git, rules.PATH) != before


def decide(work: WorkDir, step: loop.Step) -> List[str]:
    """What the rules decided of what `step` waits on the person for, one line each; [] when nothing."""
    ctx = commands.build(work)
    if step.kind == "human" and step.stage in _STAGE:
        return _approve(work, ctx, step)
    if step.kind != "human" or step.stage != loop.STAGE_VERIFY or not _open(ctx):
        return []
    try:
        found = _held(ctx)
    except Refused as e:
        return [str(e)]
    out: List[str] = []
    for item in _open(ctx):
        pair = rules.opposed(found, lessons.kind_of(item))
        if pair is not None and rules.opposed_as(pair) not in out:
            out.append(rules.opposed_as(pair))
        rule = rules.for_finding(found, lessons.kind_of(item))
        value = _outcome(rule) if rule is not None else None
        if rule is None or value not in ("skip", "fix"):
            continue
        _choose(work, rule, item.id, value, _BY_ITSELF)
        out.append("luật %d: %s %s. Người đổi được: `/aw %s %s`" % (rule.number, item.id, _SAID[value], item.id, _BACK[value]))
    return out


# --- approving a whole artifact, in one work ---------------------------------------------------------------


def _delegation(found: Sequence[Rule], artifact: str) -> Optional[Rule]:
    return next((r for r in found if any(artifact in rules.ALLOWED[(DELEGATE, w)] for w in rules.meaning(r.line).what)), None)


def _strangers(ctx: Context, artifact: str) -> Optional[str]:
    """Why the sources are for the person to look at. `trusted` on a ticket or a document is a word the agent wrote: it
    counts once the person approved the work item that holds it, never by the rule that it would open."""
    item = ctx.parsed(WORK_ITEM_FILE).doc
    rows = item.tables.get("Sources", []) if item is not None else []
    found = [row.get("Source", "?") for row in rows if row.get("Trust") != "trusted"]
    if found:
        return "nguồn %s do người ngoài viết (không tin cậy)" % ", ".join(found)
    seen = approval_problem(ctx, "work-item") is None and approved_by_rule(ctx, "work-item") is None
    labelled = [row.get("Source", "?") for row in rows if row.get("Kind") != "person"]
    if not labelled or (seen and artifact != "work-item"):
        return None
    return "nguồn %s không phải lời bạn gõ, nhãn tin cậy do agent ghi: bạn duyệt phạm vi thì nhãn mới có giá trị" % ", ".join(labelled)


def stops(ctx: Context, artifact: str, before: Optional[Record] = None) -> Optional[str]:
    """Why no rule may approve `artifact` as it is; None when one may. `before`: a decision made already that is looked
    at: what the person said since does not count, nor a question asked since."""
    if ctx.parsed(WORK_ITEM_FILE).doc is None:
        return "không đọc được work item"
    strangers = _strangers(ctx, artifact)
    if strangers is not None:
        return strangers
    ordered = approvals.by_time(ctx.records)
    earlier = ordered[: ordered.index(before)] if before is not None else ordered
    about = [r.kind for r in earlier if r.target == artifact]
    if "reject" in about:
        return "bạn đã từ chối %s một lần trong việc này" % _NAMED[artifact]
    stage = next(s for s, a in _STAGE.items() if a == artifact)
    if before is None and any(r.stage == stage and r.by == "human" for r in ctx.state.reopen):
        return "bạn đã mở lại bước này để sửa, nên bản mới chờ bạn"
    changed = directives.unapproved(ctx, artifact) if before is None else []
    if changed:
        return "bạn đã đổi ý về phần này (%s), nên bản mới chờ bạn" % ", ".join(d.id for d in changed)
    by_hand = packages.manual_judged(ctx, stage)
    if by_hand:
        return "lượt %s chấm bằng tay dù lời khai có lệnh chấm" % ", ".join(by_hand)
    if artifact == "work-item":
        if any(REDACTED_PII in (ctx.work.read(source_path(n)) or "") for n in ctx.source_numbers()):
            return "nguồn có dữ liệu cá nhân đã che, cần bạn xem chỗ che"
        return "luật chỉ thay được lần xác nhận đầu, mà phạm vi đã được xác nhận một lần rồi" if set(about) & {_APPROVE, RULE} else None
    wanted = ctx.parsed(REQUIREMENTS_FILE).doc
    if wanted is None:
        return "không đọc được yêu cầu"
    if wanted.head.get("Proposed risk") != "normal" or effective_risk(wanted) != "normal":
        return "việc này rủi ro cao (agent đề xuất: %s)" % wanted.head.get("Proposed risk", "?")
    left_out = [row.get("Stage", "?") for row in wanted.tables.get("Skipped stages", [])]
    if artifact == "requirements" and left_out:  # INV-013: the agent does not pick the light way for itself
        return "yêu cầu xin bỏ bước %s, chỉ bạn cho bỏ được" % ", ".join(left_out)
    asked = loop.unanswered(ctx)
    if asked and before is None:
        return "câu hỏi chặn %s chưa có lời bạn" % ", ".join(asked)
    alerts = [i.id for i in wanted.items if i.id.startswith("ALERT-")]
    return "có lời báo %s về nguồn đáng ngờ" % ", ".join(alerts) if alerts else None


def _merged(ctx: Context) -> bool:
    return records.read(ctx.git, ctx.work.name, RESULT_FILE) is not None


def _covering(ctx: Context, step: loop.Step) -> Tuple[Optional[Rule], Optional[str]]:
    """(the rule of this work that covers the artifact `step` waits for, why it may not approve all that waits)."""
    artifact = _STAGE[step.stage]
    beside = [i for i in step.items if i != artifact and not (artifact == "design" and i.startswith("DEC-"))]
    if "declaration" in step.items or "approvals" in ctx.problems or _merged(ctx):
        return None, None
    rule = _delegation(_held(ctx, DELEGATE), artifact)
    if rule is None:
        return None, None
    return rule, stops(ctx, artifact) or ("%s chờ lời bạn" % ", ".join(beside) if beside else None)


def _approve(work: WorkDir, ctx: Context, step: loop.Step) -> List[str]:
    """Approve the artifact `step` waits for, when a rule of this work covers it: all that waits, or nothing."""
    artifact = _STAGE[step.stage]
    try:
        rule, why = _covering(ctx, step)
    except Refused as e:
        return [str(e)]
    if rule is None:
        return []
    if why is not None:
        return ["luật %d uỷ quyền duyệt %s, nhưng lần này vẫn chờ người: %s" % (rule.number, _NAMED[artifact], why)]
    version = ctx.work.version(artifact)
    if version is None or artifact not in step.items or loop.not_ready(ctx, step.stage):
        return []
    found = _record(ctx, rule, artifact, version, artifact, {}, "luật uỷ quyền, không ai đọc", _parts(work.texts(), artifact))
    commands._refuse_unless(save_record(work, found, "aw: luật %d duyệt thay %s" % (rule.number, artifact)), "không ghi được dấu")
    return ["luật %d: duyệt thay %s. Người làm lại được: `/aw-reject %s: <lý do>`" % (rule.number, _NAMED[artifact], artifact)]


def about(ctx: Context, artifact: str) -> List[str]:
    """For the package of `artifact`: that a rule covers it, and why it still waits for the person."""
    if "approvals" in ctx.problems:
        return []
    decided = approved_by_rule(ctx, artifact)
    try:
        if decided is not None:
            why = _problem(ctx, decided, rules.load(ctx.git))
            return ["luật %s đã duyệt thay mà không có hiệu lực: %s" % (_number(decided), why)] if why is not None else []
        rule = _delegation(_held(ctx, DELEGATE), artifact)
    except Refused:
        return []
    why = stops(ctx, artifact) if rule is not None else None
    return ["luật %d uỷ quyền duyệt %s, nhưng lần này vẫn cần bạn: %s" % (rule.number, _NAMED[artifact], why)] if rule is not None and why is not None else []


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


def marks_first(work: WorkDir, step: loop.Step) -> Optional[loop.Step]:
    """The agent's turn to mark what is to be kept, once for each artifact, when a rule would approve it at once: there
    is no wait for the person in which it could."""
    if step.kind != "human" or step.stage not in _STAGE:
        return None
    ctx = commands.build(work)
    path = work.git.root / (_OFFERED % (work.name, step.stage))
    try:
        rule, why = _covering(ctx, step)
    except Refused:
        return None
    hint = durable_hint(ctx, step.stage)
    if rule is None or why is not None or not hint or path.exists():
        return None
    write_atomic(path, "\n")
    text = "%s. Không có điều nào như vậy thì không đặt. Xong thì gọi `aw next`: luật %d duyệt thay ngay ở lần đó" % (hint[0], rule.number)
    return loop.Step(step.stage, "work", [_STAGE[step.stage]], text, list(step.warnings))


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
    if records.text(work.git, rules.PATH) is not None:
        rules.refresh(work.git)
    if value == "durable" and ident.split("-")[0] in ("REQ", "DEC"):
        rule = _mark_durable(console, work, ident, reason)
    elif value in ("skip", "fix") and ident.startswith("FIND-"):
        ctx = commands.build(work)
        number = review.current(ctx)
        if number is not None and not reviewer.done(ctx, number):
            raise Refused("báo cáo đã đổi mà chưa ai rà lại bản này, nên chưa chọn được mục nào; agent gọi `aw next`")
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
    if new.kind != DELEGATE:
        return []
    out = []
    for what in new.what:
        [artifact] = rules.ALLOWED[(DELEGATE, what)]
        why = stops(ctx, artifact) if ctx.work.version(artifact) is not None else _strangers(ctx, artifact)
        if approval_problem(ctx, artifact) is None:
            out.append("%s của việc này đã được duyệt rồi" % what)
        elif why is not None:
            out.append("%s vẫn sẽ chờ bạn: %s" % (what, why))
        elif ctx.work.version(artifact) is not None:
            out.append("%s sẽ được duyệt thay ngay khi máy và bước chấm đạt" % what)
    if ctx.declaration is not None and not ctx.declaration.unapproved_parts and ctx.declaration.declaration.judge is None:
        out.append("lời khai chưa có lệnh chấm: agent tự chấm bài của nó, và phần uỷ quyền thì không ai khác đọc")
    return out


# --- INV-019 ---------------------------------------------------------------------------------------------


def _problem(ctx: Context, record: Record, found: Sequence[Rule]) -> Optional[str]:
    """Why a decision does not hold; None when it does, or when it no longer bears on anything: a finding the current
    report does not hold (its number is never used again), which the person could not choose on either."""
    number = review.current(ctx)
    report = review.doc(ctx, number) if number is not None else None
    if record.target.startswith(_FIND + "-") and report is not None and report.item(_item(record)) is None:
        return None
    if record.target in DELEGABLE and record.digest != ctx.work.version(record.target):
        return None  # it is no approval of what is there now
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
    if record.target in DELEGABLE:
        covered = meant.kind == DELEGATE and rule.work is not None and _delegation([rule], record.target) is not None
        return stops(ctx, record.target, record) if covered else outside
    if not number.isdigit() or not any(kind in rules.ALLOWED.get((meant.kind, what), ()) for what in meant.what):
        return outside
    if kind != _FIND:
        return None if value == "durable" else outside
    if value not in ("skip", "fix") or meant.outcome not in (value, "agent"):
        return "luật %d không cho chọn `%s`" % (rule.number, value or "?")
    number_now = review.current(ctx)
    report = review.doc(ctx, number_now) if number_now is not None else None
    item = report.item(_item(record)) if report is not None else None
    if item is not None and review.choice_digest(item) == record.digest:  # a finding raised to `block` since must be fixed, whatever was chosen
        if item.fields.get("Level") != SHOULD_FIX:
            return "phát hiện mức chặn, không luật nào quyết được"
        if rules.for_finding([rule], lessons.kind_of(item)) is None:
            return "luật %d chỉ nói về loại phát hiện khác" % rule.number
    return None


def unheld(ctx: Context, stage: str) -> List[str]:
    """The artifacts of `stage` that a rule approved without being able to: the person reads them whole."""
    made = [r for r in standing(ctx.records) if _STAGE.get(stage) == r.target]
    try:
        return [r.target for r in made if _problem(ctx, r, rules.load(ctx.git)) is not None]
    except Refused:
        return []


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
    if report is not None and [r for r in rows(ctx.records) if r not in report.tables.get(DECIDED, [])]:
        out.append(Finding(CODE, "bảng `%s` của báo cáo không khớp các quyết định theo luật đã ghi; người chọn lại một mục: `/aw FIND-<n> sửa`, `/aw FIND-<n> bỏ qua`, thì máy ghi lại cả bảng" % DECIDED, review.path(number or 0)))
    return out
