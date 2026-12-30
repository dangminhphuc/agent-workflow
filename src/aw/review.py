"""The rounds of review (spec SP4c1 §5.2, §5.3): which report is current, which one the person approved,
what has to be fixed, and the frame the engine puts down when it opens a round."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence, Set, Tuple

from aw import approvals, evidence, mutation
from aw.checks import Context
from aw.console import Refused
from aw.formats import REVIEW, review_number, review_path
from aw.formats.read import Doc, Item
from aw.formats.review import BLOCK, DECIDED, DO_NOT_MERGE, MACHINE, MERGE, NONE, SHOULD_FIX
from aw.pointers import split_list
from aw.store import save_files
from aw.text import digest, nfc

ARTIFACT = "review-report"
_TASKS = "task-plan.md"
_RATIO = "Over-declare ratio"
_OWN = "docs/aw/"

if TYPE_CHECKING:
    from aw.keep import Kept


@dataclass(frozen=True)
class MachineFinding:
    title: str
    location: str
    items: Tuple[str, ...]


def path(number: int) -> str:
    return review_path(number)


def numbers(ctx: Context) -> List[int]:
    return sorted(n for n in (review_number(rel) for rel in ctx.work.texts()) if n is not None)


def current(ctx: Context) -> Optional[int]:
    found = numbers(ctx)
    return found[-1] if found else None


def doc(ctx: Context, number: int) -> Optional[Doc]:
    return ctx.parsed(path(number)).doc


def finds(report: Doc) -> List[Item]:
    return [i for i in report.items if i.id.startswith("FIND-")]


def _stands(ctx: Context, number: int) -> bool:
    """Whether the report of round `number`, as it is now, holds an approval. Only what a person said about
    this very content counts: rejecting a later round takes nothing back from an earlier one."""
    text = ctx.work.read(path(number))
    if text is None:
        return False
    version = digest(text)
    about = [r for r in ctx.records if r.digest == version]
    return approvals.valid(about, ARTIFACT, version, ("approve", "reject")) is not None


def approved(ctx: Context) -> Optional[int]:
    """The newest round whose report, as it is now, a person approved."""
    return next((n for n in reversed(numbers(ctx)) if _stands(ctx, n)), None)


def approved_rounds(ctx: Context) -> List[int]:
    """Every round whose report, as it is now, a person approved."""
    return [n for n in numbers(ctx) if _stands(ctx, n)]


def _must_fix(item: Item) -> bool:
    level = item.fields.get("Level")
    return level == BLOCK or (level == SHOULD_FIX and item.fields.get("Choice") == "fix")


def to_fix(ctx: Context) -> List[str]:
    """The findings of the approved report that the work has to fix."""
    number = approved(ctx)
    report = doc(ctx, number) if number is not None else None
    return [] if report is None else [i.id for i in finds(report) if _must_fix(i)]


def unplanned(ctx: Context) -> List[str]:
    """The findings to fix that no task says it fixes."""
    plan = ctx.parsed(_TASKS).doc
    planned: Set[str] = set()
    for task in plan.items if plan is not None else []:
        planned.update(split_list(task.fields.get("Fixes", "")))
    return [f for f in to_fix(ctx) if f not in planned]


def fixed_version(ctx: Context) -> Optional[str]:
    """The version of the newest approved report that asks for fixes: what `breakdown` is built from. A later
    round with nothing to fix leaves it, so the plan made for those findings stays current."""
    for number in reversed(numbers(ctx)):
        report = doc(ctx, number)
        if report is not None and _stands(ctx, number) and any(_must_fix(i) for i in finds(report)):
            return digest(ctx.work.read(path(number)) or "")
    return None


def inputs(ctx: Context) -> Dict[str, str]:
    """The artifacts a round reads, by version."""
    found: Dict[str, str] = {}
    for entry in ctx.contract.stage("verify")["inputs"]:
        version = ctx.work.version(entry["artifact"])
        if version is not None:
            found[entry["artifact"]] = version
    return found


def rounds(ctx: Context) -> Dict[str, Any]:
    found = (evidence.load(ctx, "review") or {}).get("rounds")
    return found if isinstance(found, dict) else {}


def needed(ctx: Context) -> bool:
    """No round yet, or the change or an input is not the one the current round was opened on."""
    number = current(ctx)
    entry = rounds(ctx).get(str(number))
    if number is None or not isinstance(entry, dict):
        return True
    return entry.get("change_version") != evidence.current_version(ctx) or entry.get("inputs") != inputs(ctx)


# --- the machine's findings (CAP-verify-13) ---------------------------------------------------------


def _scan_findings(ctx: Context) -> List[MachineFinding]:
    grouped: Dict[Tuple[str, str], List[str]] = {}
    for hit in (evidence.load(ctx, "security") or {}).get("findings", []):
        if hit.get("blocking") or hit.get("suppressed") or hit.get("suppressed_by"):
            continue
        where = "%s#L%s (%s %s)" % (hit["file"], hit["line"], hit["group"], hit["kind"])
        grouped.setdefault((str(hit["group"]), str(hit["file"])), []).append(where)
    return [
        MachineFinding("Phát hiện quét không chặn của nhóm %s ở %s" % key, key[1], tuple(items))
        for key, items in sorted(grouped.items())
    ]


def _wide_findings(ctx: Context) -> List[MachineFinding]:
    from aw.checks import breakdown

    plan = ctx.parsed(_TASKS).doc
    head = ctx.git.head("HEAD")
    if plan is None or ctx.base is None or head is None or ctx.declaration is None:
        return []
    ratio = float(ctx.declaration.declaration.limit(_RATIO))
    changed = {nfc(p) for _, p in ctx.git.changed(ctx.base, head)}
    at_base = [nfc(p) for p in ctx.git.ls(ctx.base, "") if not p.startswith(_OWN)]
    found = []
    for task in plan.items:
        if not task.id.startswith("TSK-"):
            continue
        wanted = breakdown.code_patterns(task)
        matched = [p for p in at_base if any(w.fullmatch(p) for w in wanted)]
        touched = sum(1 for p in matched if p in changed)
        if not matched or (touched and len(matched) / touched <= ratio):
            continue
        if approvals.valid(ctx.records, task.id, breakdown.reason_digest(task), ("confirm",)) is not None:
            continue
        title = "%s khai phần mã rộng: khớp %d file, đổi %d" % (task.id, len(matched), touched)
        found.append(MachineFinding(title, task.fields.get("Code", NONE), (task.id,)))
    return found


def _mutation_findings(ctx: Context) -> List[MachineFinding]:
    """One finding for all the mutants that lived (spec SP15): one thing for the person to choose, not one for each."""
    alive = mutation.alive(ctx)
    if not alive:
        return []
    title = "%d đột biến ở dòng thay đổi không test nào bắt" % len(alive)
    return [MachineFinding(title, alive[0].file, tuple(m.item() for m in alive[: mutation.LISTED]))]


def machine_findings(ctx: Context) -> List[MachineFinding]:
    return _scan_findings(ctx) + _wide_findings(ctx) + _mutation_findings(ctx)


# --- what the person still has to do (spec SP4c1 §5.8) ----------------------------------------------

ACCEPTANCE, READERS = "Acceptance", "Sensitive code readers"


def acceptance_digest(ctx: Context) -> str:
    return digest("%s\n%s\n" % (evidence.current_version(ctx), ctx.work.version("requirements")))


def sensitive_digest(ctx: Context) -> str:
    return digest("%s\n" % evidence.current_version(ctx))


def sensitive_files(ctx: Context) -> List[str]:
    """The files of the sensitive part of the code that the change touches."""
    from aw.declaration import pattern_regex

    head = ctx.git.head("HEAD")
    if head is None or ctx.declaration is None:
        return []
    wanted = [pattern_regex(p) for p in ctx.declaration.declaration.sensitive()]
    return sorted(p for _, p in ctx.git.changed(ctx.base, head) if any(w.fullmatch(nfc(p)) for w in wanted))


def recorded(ctx: Context, n: int, table: str) -> bool:
    """Whether the report of round `n` holds a reader or an acceptance that stands: a kept row, or a row
    whose record still covers the change as it is."""
    report = doc(ctx, n)
    rows = report.tables.get(table, []) if report is not None else []
    if any(r.get("Kept from", NONE) != NONE for r in rows):
        return True
    if table == ACCEPTANCE:
        target, wanted = "acceptance:%d" % n, acceptance_digest(ctx)
    else:
        target, wanted = "sensitive:%d" % n, sensitive_digest(ctx)
    return bool(rows) and approvals.valid(ctx.records, target, wanted, ("set",)) is not None


def review_blocking(ctx: Context) -> List[str]:
    """The `review-blocking` questions that have no answer."""
    questions = ctx.parsed("open-questions.md").doc
    return [
        i.id
        for i in (questions.items if questions is not None else [])
        if i.fields.get("Level") == "review-blocking" and i.fields.get("Answer", NONE) in (NONE, "")
    ]


def people(ctx: Context, n: int) -> List[str]:
    """The commands the person still has to run before approving the report of round `n`."""
    from aw import exceptions
    from aw.checks import implement

    report = doc(ctx, n)
    if report is None:
        return []
    out = [
        "aw set %s Choice fix|skip" % i.id
        for i in finds(report)
        if i.fields.get("Level") == SHOULD_FIX and i.fields.get("Choice", NONE) == NONE
    ]
    if report.head.get("Merge verdict") != MERGE:
        return out
    out += ["aw confirm %s" % e for e in exceptions.pending_in_report(ctx)]
    if implement.unmarked(ctx):
        out.append("aw approve touched")
    out += ["aw answer %s" % q for q in review_blocking(ctx)]
    if sensitive_files(ctx) and not recorded(ctx, n, READERS):
        out.append("aw read-sensitive")
    if not recorded(ctx, n, ACCEPTANCE):
        out.append("aw accept")
    return out


# --- opening a round --------------------------------------------------------------------------------


def choice_digest(item: Item) -> str:
    """What a choice on the finding is about: all of it but the choice."""
    return digest(json.dumps([item.title, sorted((k, v) for k, v in item.fields.items() if k != "Choice"), item.body]))


def _find_text(ident: str, title: str, fields: Dict[str, str], body: str) -> List[str]:
    names = ("Level", "Location", "Requirement", "By", "Items", "Choice")
    return ["## %s — %s" % (ident, title)] + ["- %s: %s" % (n, fields.get(n, NONE)) for n in names] + ["", body.strip(), ""]


def _frame(ctx: Context, number: int, kept: Sequence["Kept"]) -> Tuple[str, Dict[str, str]]:
    """The report a round starts from, with the rows `kept`, and the choices of a person it carries over."""
    from aw import ruled

    previous_number = approved(ctx)
    previous = doc(ctx, previous_number) if previous_number is not None else None
    old = finds(previous) if previous is not None else []
    counter = ctx.state.ids.get("FIND", 0)
    human: Dict[str, str] = {}
    parts: List[Tuple[int, List[str]]] = []

    def keep(item: Item) -> None:
        if item.fields.get("Choice", NONE) != NONE:
            human["%s.Choice" % item.id] = item.fields["Choice"]
        parts.append((int(item.id.split("-")[1]), _find_text(item.id, item.title, item.fields, item.body)))

    # an agent's finding that nobody asked to fix is still true until a reviewer says otherwise
    for item in old:
        if item.fields.get("By") != MACHINE and not _must_fix(item):
            keep(item)
    for made in machine_findings(ctx):
        listed = ", ".join("`%s`" % i for i in made.items)
        same = next((i for i in old if i.fields.get("By") == MACHINE and i.fields.get("Items") == listed), None)
        if same is not None:
            keep(same)
            continue
        counter += 1
        fields = {"Level": SHOULD_FIX, "Location": made.location, "Requirement": NONE, "By": MACHINE, "Items": listed}
        parts.append((counter, _find_text("FIND-%d" % counter, made.title, fields, made.title + ".")))

    base = ctx.base or NONE
    version = evidence.current_version(ctx) or NONE
    out = ["# Review %d" % number, "", "- Change version: %s" % version, "- Base: %s" % base]
    out += ["- Merge verdict: %s" % DO_NOT_MERGE, ""]
    for _, lines in sorted(parts):
        out += lines
    decided = [tuple(row.values()) for row in ruled.rows(ctx.records)]
    wanted = ctx.parsed("requirements.md").doc
    reqs = [i.id for i in wanted.items if i.id.startswith("REQ-")] if wanted is not None else []
    for section in REVIEW.sections:
        if section.columns is None or (section.name == DECIDED and not decided):
            continue
        out += ["## " + section.name, "", "| " + " | ".join(section.columns) + " |", "|" + "---|" * len(section.columns)]
        rows = [k.row for k in kept if k.section == section.name] if section.name != DECIDED else decided
        if section.name == "Verdicts":
            done = {row[0]: row for row in rows}
            rows = [done.get(r, (r, "pending", "none", "none", "none")) for r in reqs]
        out += ["| " + " | ".join(row) + " |" for row in rows]
        out.append("")
    return "\n".join(out), human


def open_round(ctx: Context) -> int:
    """Open the next round: its entry in `evidence/review.json`, then its frame."""
    head = ctx.git.head("HEAD")
    if head is None:
        raise Refused("chưa có commit để rà")
    number = (current(ctx) or 0) + 1
    from aw import keep, rules

    rules.refresh(ctx.git)
    held = [r.number for r in rules.constraints(ctx.git, ctx.work.name)]  # Refused when they cannot be read
    kept = keep.candidates(ctx)
    text, human = _frame(ctx, number, kept)
    requirements = ctx.parsed("requirements.md").doc
    parts = requirements.parts if requirements is not None else {}
    entry: Dict[str, Any] = {
        "commit": head,
        "change_version": ctx.git.change_version(head),
        "inputs": inputs(ctx),
        "requirements": {k: v for k, v in parts.items() if k.startswith("REQ-")},
        "parts": {name: dict(ctx.state.artifacts.get(name, {}).get("parts", {})) for name in inputs(ctx)},
        "kept": keep.to_entry(kept),
    }
    if held:
        entry["constraints"] = held
    found = evidence.load(ctx, "review") or {}
    draft_there = (ctx.work.draft / path(number)).is_file()
    said = (
        "aw: mở lượt rà %d (nháp soạn dỡ có sẵn, giữ nguyên)" % number if draft_there else "aw: mở lượt rà %d" % number
    )
    evidence.save(ctx, "review", {**found, "rounds": {**rounds(ctx), str(number): entry}}, said)
    if not draft_there:
        saved = save_files(
            ctx.work, {path(number): text}, "aw: khung báo cáo rà %d" % number,
            human_values=human, built_from=inputs(ctx), keep_drafts=True, engine=True,
        )
        if not saved.ok:
            raise Refused("không ghi được khung báo cáo rà:\n%s" % "\n".join(saved.messages()))
    ctx._parsed.clear()
    ctx.state = ctx.work.state()
    return number
