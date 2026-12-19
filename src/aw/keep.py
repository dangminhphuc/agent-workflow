"""Conclusions a new round takes over from the last approved report instead of making them again
(`CAP-verify-18`, spec SP4c1 §5.7): only while everything they rest on is unchanged.

The agent capabilities themselves are judged again every round: keeping a row of the report does not
stand in for looking at what is new.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from aw import review
from aw.checks import Context, breakdown
from aw.declaration import pattern_regex
from aw.formats import REVIEW, review_path
from aw.formats.read import Doc, Problem, parse, render
from aw.formats.review import NONE
from aw.git import Git
from aw.pointers import split_list
from aw.store import save_files
from aw.text import nfc, normalise_str

VERDICTS, POINTS, CATALOGUE, CHANGES = "Verdicts", "Security points", "Security catalogue", "Behaviour changes"
READERS, ACCEPTANCE = "Sensitive code readers", "Acceptance"
AGENT_TABLES = (VERDICTS, POINTS, CATALOGUE, CHANGES)
_POINTER_COLUMN = {VERDICTS: "Pointers", POINTS: "Pointers", CATALOGUE: "Pointers or reason", CHANGES: "Pointers"}
_FROM = "Kept from"
_ROUND = re.compile(r"[1-9][0-9]{0,8}")


@dataclass(frozen=True)
class Kept:
    """A row of `section`; `round` is the round that made it; `row` its cells with `Kept from` that round."""

    section: str
    key: str
    round: int
    row: Tuple[str, ...]


def columns(section: str) -> Tuple[str, ...]:
    found = next(s.columns for s in REVIEW.sections if s.name == section)
    assert found is not None
    return found


def label(section: str, key: str) -> str:
    """How `## Not kept` names a conclusion."""
    return "%s: %s" % (section, key)


class _Commits:
    """The blobs of the commits looked at."""

    def __init__(self, git: Git) -> None:
        self.git = git
        self._read: Dict[str, Dict[str, str]] = {}

    def blobs(self, commit: str) -> Dict[str, str]:
        if commit not in self._read:
            found = {}
            for entry in self.git.run("ls-tree", "-r", "-z", "--full-tree", commit).split("\0"):
                meta, tab, name = entry.partition("\t")
                if tab and not name.startswith("docs/aw/"):
                    found[nfc(name)] = meta
            self._read[commit] = found
        return self._read[commit]

    def same(self, old: str, new: str, patterns: Sequence["re.Pattern[str]"]) -> bool:
        """Whether the files the patterns match are the same at both commits, none added or gone."""

        def matched(commit: str) -> Dict[str, str]:
            return {p: b for p, b in self.blobs(commit).items() if any(w.fullmatch(p) for w in patterns)}

        return matched(old) == matched(new)


def _same_pointer(ctx: Context, ref: str, entry: Mapping[str, Any], commits: _Commits, head: str) -> bool:
    """Whether `ref` is a pointer and what it points at is as it was in the round `entry`."""
    old = str(entry["commit"])
    kind, sep, rest = ref.partition(":")
    if sep and kind in ("code", "test", "doc"):
        path = nfc(rest.partition("::")[0] if kind == "test" else rest.rpartition("#")[0])
        before = commits.blobs(old).get(path)
        return before is not None and commits.blobs(head).get(path) == before
    if sep and kind == "artifact":
        was = entry.get("inputs", {}).get(rest)
        return was is not None and ctx.work.version(rest) == was
    if sep and kind == "src":
        was = entry.get("inputs", {}).get("work-item")
        return was is not None and ctx.work.version("work-item") == was
    for artifact, parts in entry.get("parts", {}).items():
        if ref in parts:
            return bool(ctx.state.artifacts.get(artifact, {}).get("parts", {}).get(ref) == parts[ref])
    return False  # a finding, an exception, or no pointer at all: judged again


def _requirement_parts(ctx: Context) -> Dict[str, str]:
    doc = ctx.parsed("requirements.md").doc
    return {k: v for k, v in doc.parts.items() if k.startswith("REQ-")} if doc is not None else {}


def _task_patterns(ctx: Context, req: str) -> List["re.Pattern[str]"]:
    """The `Code` of every task that serves `req` or fixes a finding naming it."""
    findings: Set[str] = set()
    for number in review.numbers(ctx):
        report = review.doc(ctx, number)
        findings.update(i.id for i in (review.finds(report) if report is not None else []) if i.fields.get("Requirement") == req)
    plan = ctx.parsed("task-plan.md").doc
    out: List["re.Pattern[str]"] = []
    for task in plan.items if plan is not None else []:
        serves = set(split_list(task.fields.get("Serves", "")))
        if req in serves or findings & set(split_list(task.fields.get("Fixes", ""))):
            out += breakdown.code_patterns(task)
    return out


def _sensitive_same(ctx: Context, old: str, head: str, commits: _Commits) -> bool:
    assert ctx.declaration is not None
    wanted = [pattern_regex(p) for p in ctx.declaration.declaration.sensitive()]
    touched = {nfc(p) for commit in (old, head) for _, p in ctx.git.changed(ctx.base, commit)}
    return all(commits.blobs(old).get(p) == commits.blobs(head).get(p) for p in touched if any(w.fullmatch(p) for w in wanted))


def _stands(
    ctx: Context, section: str, row: Mapping[str, str], entry: Mapping[str, Any], commits: _Commits, head: str
) -> bool:
    old = str(entry["commit"])
    if section == ACCEPTANCE:
        return _requirement_parts(ctx) == entry.get("requirements")
    if section == READERS:
        return _sensitive_same(ctx, old, head, commits)
    if section == VERDICTS and row.get("Verdict") != "met":
        return False
    if section == CATALOGUE and row.get("Result") != "pass":
        return False
    refs = [r for r in split_list(row.get(_POINTER_COLUMN[section], "")) if r and r != NONE]
    if not refs or not all(_same_pointer(ctx, r, entry, commits, head) for r in refs):
        return False
    if section == VERDICTS:
        req = row.get("Requirement", "")
        was = entry.get("requirements", {}).get(req)
        if was is None or _requirement_parts(ctx).get(req) != was:
            return False
        return commits.same(old, head, _task_patterns(ctx, req))
    return True


def candidates(ctx: Context) -> List[Kept]:
    """What a round opened now may take over from the last approved report."""
    number = review.approved(ctx)
    report = review.doc(ctx, number) if number is not None else None
    head = ctx.git.head("HEAD")
    if number is None or report is None or head is None or ctx.declaration is None:
        return []
    rounds = review.rounds(ctx)
    commits = _Commits(ctx.git)
    found: List[Kept] = []
    for section in AGENT_TABLES + (READERS, ACCEPTANCE):
        names = columns(section)
        for row in report.tables.get(section, []):
            said = row.get(_FROM, "")
            origin = int(said) if _ROUND.fullmatch(said) else number
            entry = rounds.get(str(origin))
            if not isinstance(entry, dict) or ctx.git.head(str(entry.get("commit"))) is None:
                continue
            if not _stands(ctx, section, row, entry, commits, head):
                continue
            cells = tuple(str(origin) if c == _FROM else row.get(c, "") for c in names)
            found.append(Kept(section, row.get(names[0], ""), origin, cells))
    return found


def to_entry(kept: Sequence[Kept]) -> List[Dict[str, Any]]:
    return [{"section": k.section, "key": k.key, "round": k.round, "row": list(k.row)} for k in kept]


def from_entry(found: Any) -> List[Kept]:
    out = []
    for item in found if isinstance(found, list) else []:
        out.append(Kept(str(item["section"]), str(item["key"]), int(item["round"]), tuple(str(c) for c in item["row"])))
    return out


def check(doc: Doc, wanted: Sequence[Kept], rel: str) -> List[Problem]:
    """Each kept row of the agent's tables is there as it was, or in `Not kept` with a reason; no row says
    it was kept unless the engine listed it."""
    problems: List[Problem] = []
    dropped = {
        (r.get("Conclusion", ""), r.get("Round", ""))
        for r in doc.tables.get("Not kept", [])
        if r.get("Reason", "") not in ("", NONE)
    }
    for section in AGENT_TABLES:
        names = columns(section)
        rows = [tuple(r.get(c, "") for c in names) for r in doc.tables.get(section, [])]
        listed = [k for k in wanted if k.section == section]
        for kept in listed:
            if kept.row not in rows and (label(section, kept.key), str(kept.round)) not in dropped:
                message = "dòng được giữ `%s` (lượt %d) phải còn nguyên, hoặc ghi ở `## Not kept` kèm lý do"
                problems.append(Problem(rel, 0, message % (label(section, kept.key), kept.round)))
        allowed = {k.row for k in listed}
        for row in rows:
            if row[-1] != NONE and row not in allowed:
                if not listed:
                    message = (
                        "dòng `%s` ghi `Kept from` mà danh sách được giữ rỗng (báo cáo trước đã bị từ chối hay "
                        "artifact đã đổi): bỏ dòng `Kept from` này và chấm lại từ đầu"
                    )
                else:
                    message = "dòng `%s` ghi `Kept from` mà không có trong danh sách được giữ"
                problems.append(Problem(rel, 0, message % label(section, row[0])))
    return problems


def drop_acceptance(ctx: Context, n: int) -> None:
    """Take the kept acceptance out of round `n`: `CAP-verify-19` failed, a new one is needed."""
    from aw import reviewer

    rel = review_path(n)
    text = ctx.work.read(rel)
    if text is None:
        return
    doc, problems = parse(REVIEW, text, rel)
    rows = doc.tables.get(ACCEPTANCE, [])
    left = [r for r in rows if not _ROUND.fullmatch(r.get(_FROM, ""))]
    if problems or left == rows:
        return
    doc.tables[ACCEPTANCE] = left
    new = normalise_str(render(doc))
    saved = save_files(
        ctx.work, {rel: new}, "aw: bỏ lời chấp nhận được giữ ở lượt rà %d" % n,
        human_values=reviewer.human_values(ctx, n, new), keep_drafts=True, engine=True,
    )
    if saved.ok:
        ctx._parsed.clear()
        ctx.state = ctx.work.state()
