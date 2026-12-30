"""What the machine checks (spec SP4a §5.3): the context a checker reads, and what it reports.

A checker reads the work as saved (never a draft), the approval records, the declaration at the base,
and git. It never raises on what an agent wrote: unreadable, unknown or ambiguous input is a finding.
Messages hold no secret (`aw.pointers.shown`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List, Optional, Tuple

import aw
from aw import approvals, enginepin, merged
from aw.console import Refused
from aw.contract import Contract, load_contract
from aw.declaration import Loaded, load_at
from aw.formats import spec_for
from aw.formats.read import Doc, parse
from aw.git import Git, GitError
from aw.state import State
from aw.store import APPROVALS_FILE, WORK_ITEM_FILE, WorkDir
from aw.text import normalise
from aw.work import BRANCH_PREFIX, target_refs

NO_BASE = "none"
SYNCED = "SYNC"  # why `plan` is asked again after an `aw sync`
_OBJECT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_SOURCE_FILE = re.compile(r"([1-9][0-9]{0,5})\.md")


@dataclass(frozen=True)
class Finding:
    """One rule not kept: the code of the capability or invariant, why, and where if known."""

    code: str
    message: str
    path: Optional[str] = None
    line: Optional[int] = None

    def __str__(self) -> str:
        where = ""
        if self.path:
            where = "%s:%d: " % (self.path, self.line) if self.line else "%s: " % self.path
        return "%s: %s%s" % (self.code, where, self.message)


@dataclass(frozen=True)
class Parsed:
    """A saved file of the work, read: `doc` None when it is missing or unreadable; `error` the first
    reason it cannot be trusted (missing, not UTF-8, wrong format)."""

    doc: Optional[Doc]
    error: Optional[str]
    missing: bool = False


@dataclass
class Context:
    contract: Contract
    git: Git
    work: WorkDir
    declaration: Optional[Loaded]
    state: State
    records: List[approvals.Record]
    base: Optional[str]  # the commit `code:`, `test:`, `doc:` are read at; None: no base
    # what could not be read, by what: "declaration", "approvals", "base"
    problems: Dict[str, str] = field(default_factory=dict)
    _parsed: Dict[str, Parsed] = field(default_factory=dict, repr=False)
    _base_files: Dict[str, Optional[str]] = field(default_factory=dict, repr=False)
    _deps: Dict[Tuple[str, str], Any] = field(default_factory=dict, repr=False)  # (commit, command) -> `deps.listing`
    view: Optional[str] = None  # when set, pointers read the files of this commit instead of the base
    past_gate: Optional[str] = None  # why the closed declaration gate is passed (D-185); None while it stands

    # --- the work --------------------------------------------------------------------------------

    def parsed(self, rel: str) -> Parsed:
        """A saved Markdown file of the work (path in the work directory), read once."""
        if rel not in self._parsed:
            self._parsed[rel] = self._parse(rel)
        return self._parsed[rel]

    def _parse(self, rel: str) -> Parsed:
        spec = spec_for(rel)
        if spec is None:
            return Parsed(None, "`%s` không phải file có khuôn" % rel)
        try:
            raw = self.work.path.joinpath(*rel.split("/")).read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            return Parsed(None, "chưa có `%s`" % rel, missing=True)
        except OSError as e:
            return Parsed(None, "không đọc được `%s`: %s" % (rel, e.strerror))
        try:
            text = normalise(raw)
        except UnicodeDecodeError:
            return Parsed(None, "`%s` không phải UTF-8" % rel)
        doc, problems = parse(spec, text, rel)
        if problems:
            more = " (và %d chỗ khác)" % (len(problems) - 1) if len(problems) > 1 else ""
            return Parsed(doc, "`%s` sai khuôn: %s%s; lưu lại bằng `aw save`" % (rel, problems[0], more))
        return Parsed(doc, None)

    def source_numbers(self) -> List[int]:
        """The numbers of the files in `sources/`, sorted; a file of another name is not one."""
        folder = self.work.path / "sources"
        if not folder.is_dir():
            return []
        found = []
        for path in folder.iterdir():
            m = _SOURCE_FILE.fullmatch(path.name)
            if m and path.is_file():
                found.append(int(m.group(1)))
        return sorted(found)

    def job_type(self) -> Optional[str]:
        doc = self.parsed("work-item.md").doc
        return doc.head.get("Job type") if doc is not None else None

    def artifact_names(self) -> List[str]:
        """Every artifact the contract names (outputs of all stages)."""
        return [o["artifact"] for s in self.contract.stage_ids() for o in self.contract.stage(s)["outputs"]]

    # --- the base --------------------------------------------------------------------------------

    def base_file(self, path: str) -> Optional[str]:
        """A file as committed at the base, normalised; None when there is none or it is not UTF-8."""
        if self.base is None:
            return None
        return self._file_at(self.base, path)

    def at(self, commit: str) -> "Context":
        """This context with pointers read at `commit` (the version under review); `base` and the
        declaration stay."""
        return replace(self, view=commit, _base_files={})

    def pointed_file(self, path: str) -> Optional[str]:
        """The file a pointer names: at `view` when set, else at the base."""
        return self._file_at(self.view, path) if self.view is not None else self.base_file(path)

    def _file_at(self, commit: str, path: str) -> Optional[str]:
        # the cache belongs to one commit: `at` starts a new one, and `base_file` is not mixed into it
        if commit == self.base and self.view is not None:
            raw = self.git.show(commit, path)
            return normalise(raw) if raw is not None else None
        if path not in self._base_files:
            try:
                raw = self.git.show(commit, path)
                self._base_files[path] = normalise(raw) if raw is not None else None
            except (GitError, UnicodeDecodeError):
                self._base_files[path] = None
        return self._base_files[path]


def need(ctx: Context, rel: str, code: str) -> Tuple[Optional[Doc], List[Finding]]:
    """The saved file `rel` for the checker of `code`: the doc, or a finding saying why it cannot be read.

    A file with format problems is not read further: what it says is not to be trusted.
    """
    parsed = ctx.parsed(rel)
    if parsed.error is None:
        return parsed.doc, []
    return None, [Finding(code, parsed.error, rel)]


def base_of(git: Git, value: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """(commit, None), (None, None) for `none`, or (None, why it is no base)."""
    if value == NO_BASE:
        return None, None
    if value is None or not _OBJECT_ID.fullmatch(value):
        return None, "điểm xuất phát phải là mã commit đầy đủ hoặc `none`"
    try:
        found = git.head(value)
    except GitError as e:
        return None, str(e)
    if found != value:
        return None, "không có commit %s trong repo" % value[:12]
    return value, None


def build(work: WorkDir, contract: Optional[Contract] = None) -> Context:
    """The context of `work` as saved now. StateError when `state.json` cannot be read.

    The base is the `Base` of the saved work item once its approval is in force, else the one
    proposed in `state.json` (also while an `aw sync` waits for `plan` to take the new one). The
    declaration is the one at that base (spec SP3c §5.5); what cannot be read is in `problems`.

    When it cannot be read only because the target moved the engine on, and the change of the approved round is
    already on the target, the declaration is read without the engine check and `past_gate` says why (D-185).
    """
    state = work.state()
    ctx = Context(contract or load_contract(), work.git, work, None, state, [], None)
    try:
        ctx.records = approvals.load(work.path / APPROVALS_FILE)
    except Refused as e:
        ctx.problems["approvals"] = str(e)
    # the Base the agent wrote counts once the person confirmed it; before that, the one `aw start`
    # proposed (as `aw source add` reads the declaration). A malformed work item says nothing.
    item = ctx.parsed(WORK_ITEM_FILE)
    written = item.doc.head.get("Base") if item.doc is not None and item.error is None else None
    if written is None or approval_problem(ctx, "work-item") is not None or _base_moved(state):
        written = state.proposed_base
    ctx.base, problem = base_of(work.git, written)
    if problem is not None:
        ctx.problems["base"] = problem
        return ctx  # no base, no declaration read at it
    try:
        ctx.declaration = load_at(work.git, ctx.base, declaration_refs(work, state))
    except (Refused, GitError) as e:
        ctx.problems["declaration"] = str(e)
        ctx.declaration, ctx.past_gate = _past_gate(ctx, isinstance(e, enginepin.PinDiffers))
    return ctx


def _base_moved(state: State) -> bool:
    """An `aw sync` put the starting point at the new head of the target and `plan` has not answered it yet: the
    approval of the work item is for the old one. Until D-225 the person had to reject the work item by hand to say so."""
    return any(entry.stage == "plan" and entry.because == SYNCED for entry in state.reopen)


def declaration_refs(work: WorkDir, state: State) -> List[str]:
    """The refs whose stamps count next to the base's: the target's, then the work branch's."""
    target = state.other.get("target")
    refs = target_refs(work.git, target) if isinstance(target, str) else []
    refs.append("refs/heads/" + BRANCH_PREFIX + work.name)
    return refs


# what `_merge_on_target` found, by what it was found from: the target is walked once per process
_MERGED: Dict[Tuple[str, ...], Any] = {}


def _merge_on_target(git: Git, base: str, tip: str, reviewed: str, version: str, head: str) -> Any:
    """`merged.find` with the arguments `_deploy_gate` gives it, remembered for the same commits (D-185).

    Not asked when it cannot find anything. Of the three ways of `merged.find`, a fast-forward or a merge commit
    of the branch needs the reviewed commit among the ancestors of the tip, and the same files by content need a
    commit of the tip that holds every file of the change. So a work that is not merged pays four git calls when
    the tip never touched one of its files, not a walk of the tip (the guard builds the context on every command).
    A cheaper test on the paths the tip changed since the base alone was tried, and is wrong (finding 15 of the
    first review): after a squash merge, a file the tip later put back as it was at the base leaves that set, and
    `merged.find` still sees the merge.
    """
    key = (str(git.root), base, tip, reviewed, version, head)
    if key in _MERGED:
        return _MERGED[key]
    found = None
    if git.is_ancestor(reviewed, tip) or _holds_somewhere(git, base, tip, reviewed):
        found = merged.find(git, tip, base, reviewed, version, head)
    _MERGED[key] = found
    return found


def _holds_somewhere(git: Git, base: str, tip: str, reviewed: str) -> bool:
    """Whether a commit of the tip since `base` can hold the change of `reviewed` by content: false only when a
    file of the change that the tip does not hold changed was touched by no commit of the tip since the base."""
    there = {path for _, path in git.changed(base, reviewed)}
    here = {path for _, path in git.changed(base, tip)}
    missing = sorted(there - here)
    return not missing or bool(git.history("%s..%s" % (base, tip), missing))


def _past_gate(ctx: Context, on_pin: bool) -> Tuple[Optional[Loaded], Optional[str]]:
    """(D-185) The declaration of the starting commit read without the engine check, and why the closed gate is
    passed: only when the engine alone closes the gate, every part of that declaration is approved, and the
    change of the approved round is already on the target with the work branch still holding it. `(None, None)`
    in every other case: the gate stands as before. `on_pin`: the engine closed it on the hash of the `.pyz`
    running, not on the version — the reason says so.

    Nothing is fetched here; `loop` fetches first and builds again. `review` and `target` import this module,
    so they are imported where they are used.
    """
    from aw import review, target

    if "approvals" in ctx.problems or ctx.base is None:
        return None, None
    number = review.approved(ctx)
    entry = review.rounds(ctx).get(str(number)) if number is not None else None
    commit = entry.get("commit") if isinstance(entry, dict) else None
    version = entry.get("change_version") if isinstance(entry, dict) else None
    if not isinstance(commit, str) or not isinstance(version, str):
        return None, None
    try:
        loaded = load_at(ctx.git, ctx.base, declaration_refs(ctx.work, ctx.state), check_engine=False)
    except (Refused, GitError):
        return None, None  # not the engine: the text itself is not to be used
    if loaded.unapproved_parts:
        return None, None
    head = ctx.git.head("HEAD")
    if head is None or ctx.git.change_version(head) != version:
        return None, None  # the branch went on after the review (an `aw sync`, D-186): not this way
    try:
        tip = target.refresh(ctx, fetch=False).head
        found = _merge_on_target(ctx.git, ctx.base, tip, commit, version, head) if tip is not None else None
    except GitError:
        return None, None
    if found is None or found.mismatch is not None:
        return None, None
    declared = (loaded.declaration.job.head.get("Engine") or "").split(" ")[0]
    return loaded, _gate_closed_because(on_pin, declared, found.commit[:12], found.detected)


def _gate_closed_because(on_pin: bool, declared: str, commit: str, detected: str) -> str:
    """Why the closed gate was passed (D-185), starting with why the engine closed it: another version, or the
    same version in another `.pyz` (spec SP3c §5.5, SP4d4 §5)."""
    if on_pin:
        cause = "`aw/repo.md` ở điểm xuất phát ghim engine %s với mã băm khác mã băm của bản `.pyz` đang chạy" % declared
    else:
        cause = "`aw/repo.md` ở điểm xuất phát khai engine %s, khác bản đang chạy %s" % (declared, aw.__version__)
    return (
        "cổng lời khai đóng vì %s; thay đổi của việc đã nằm trên nhánh đích (merge %s, nhận ra bằng `%s`), nên máy "
        "chỉ chạy `deploy` và `operate` bằng lời khai đã duyệt ở điểm xuất phát, không chạy lại stage nào trước đó"
    ) % (cause, commit, detected)


ARTIFACT_KINDS = ("approve", "reject")  # the records about a whole artifact (spec SP3a §5.7)
DELEGABLE = ("work-item", "requirements", "design")  # what a rule of the person may approve in their place (INV-019)


def approval_of(ctx: Context, artifact: str) -> Optional[approvals.Record]:
    """The newest word about the whole of `artifact`: the person's `approve` or `reject`, or the approval of a rule of
    theirs for what one may approve. Whether a rule could decide it is INV-019's to say (`aw.ruled`)."""
    return approvals.in_force(ctx.records, artifact, (*ARTIFACT_KINDS, approvals.RULE) if artifact in DELEGABLE else ARTIFACT_KINDS)


def approved_by_rule(ctx: Context, artifact: str) -> Optional[approvals.Record]:
    """The record of the rule that approved `artifact` as it is now; None when the person did, or nobody."""
    found = approval_of(ctx, artifact)
    return found if found is not None and found.kind == approvals.RULE and found.digest == ctx.work.version(artifact) else None


def approval_problem(ctx: Context, artifact: str) -> Optional[str]:
    """Why `artifact` as saved now has no approval in force (the newest word about it is no `reject` and its
    digest is the current version); None when it has one."""
    version = ctx.work.version(artifact)
    if version is None:
        return "chưa có `%s`" % artifact
    if "approvals" in ctx.problems:
        return ctx.problems["approvals"]
    newest = approval_of(ctx, artifact)
    if newest is not None and newest.kind != "reject" and newest.digest == version:
        return None
    if newest is None:
        return "`%s` chưa được người duyệt" % artifact
    if newest.kind == "reject":
        return "người duyệt đã từ chối `%s`" % artifact
    return "`%s` đã đổi sau lần duyệt gần nhất; người duyệt lại" % artifact
