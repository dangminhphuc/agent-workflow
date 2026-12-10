"""Approval records that were committed must stay (spec SP4d2 §5.2).

A record names itself by `approvals.record_id`. One that was in a commit in the history of `HEAD`
and is no longer where the engine reads it is a loss: deleting the newest record of a person would
bring an older one back to force. Withdrawing a record is a `reject` record, never a deletion.

Two places hold records: `docs/aw/<work>/approvals.json` (read from the disk, as the engine does)
and the files of `docs/aw/repo/approvals/` (read at `HEAD`, as the engine does).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from aw import approvals
from aw.declaration import APPROVALS_DIR, record_of
from aw.git import Git
from aw.state import dumps, write_atomic

WORK_FILE = "approvals.json"
CHECKED_FILE = ".aw/records-checked.json"  # beside the drafts: git ignores `.aw/`
_COMMIT = re.compile(r"[0-9a-f]{40}")

Held = Dict[str, Tuple[approvals.Record, str]]  # record id -> record, the file it is in


@dataclass(frozen=True)
class Missing:
    """A record that was committed and is gone. Holds no word of the person (`by`, `note`, `values`)."""

    target: str
    kind: str
    at: str
    file: str

    def label(self) -> str:
        return "%s@%s" % (self.target, self.at)


# a directory's content is fixed by its id, a blob's by its id: these never go stale
_DIRS: Dict[str, List[Tuple[approvals.Record, str]]] = {}
_BLOBS: Dict[str, List[approvals.Record]] = {}


def _declaration_records(git: Git, commit: str) -> List[Tuple[approvals.Record, str]]:
    tree = git.tree(commit, APPROVALS_DIR)
    if tree is None:
        return []
    if tree not in _DIRS:
        found = []
        for path in git.ls(commit, APPROVALS_DIR):
            name = path.rsplit("/", 1)[1]
            raw = git.show(commit, path)
            record = record_of(raw, name) if raw is not None and name.endswith(".json") else None
            if record is not None:
                found.append((record, name))
        _DIRS[tree] = found
    return _DIRS[tree]


def _work_records(git: Git, commit: str, work_rel: str) -> List[approvals.Record]:
    blob = git.blob(commit, work_rel + "/" + WORK_FILE)
    if blob is None:
        return []
    if blob[1] not in _BLOBS:
        raw = git.show(commit, work_rel + "/" + WORK_FILE)
        _BLOBS[blob[1]] = approvals.records_in_file(raw) if raw is not None else []
    return _BLOBS[blob[1]]


def _at_commit(git: Git, commit: str, work_rel: str) -> Held:
    held: Held = {}
    for found in _work_records(git, commit, work_rel):
        held.setdefault(approvals.record_id(found), (found, WORK_FILE))
    for found, name in _declaration_records(git, commit):
        held.setdefault(approvals.record_id(found), (found, name))
    return held


def _now(git: Git, head: str, work_rel: str) -> Held:
    """What the engine reads now: the `approvals.json` on the disk, the declaration records at `head`."""
    held: Held = {}
    try:
        raw: Optional[bytes] = (git.root / work_rel / WORK_FILE).read_bytes()
    except OSError:
        raw = None
    for found in approvals.records_in_file(raw) if raw is not None else []:
        held.setdefault(approvals.record_id(found), (found, WORK_FILE))
    for found, name in _declaration_records(git, head):
        held.setdefault(approvals.record_id(found), (found, name))
    return held


def check(git: Git, work_rel: str, since: Optional[str] = None) -> Tuple[List[Missing], str]:
    """The records of the history of `HEAD` that are gone (oldest first), and the commit checked.

    `work_rel` is the directory of the work, `docs/aw/<name>`. A history cut short (a shallow clone)
    only makes fewer records to miss. `since`: a commit that is an ancestor of `HEAD` and was checked
    clean; only the commits after it are read, with the records it holds taken as having been there.
    """
    head = git.head("HEAD")
    if head is None:
        return [], ""
    paths = [work_rel + "/" + WORK_FILE, APPROVALS_DIR]
    ever: Held = _at_commit(git, since, work_rel) if since is not None else {}
    for commit in git.history(head if since is None else "%s..%s" % (since, head), paths):
        for key, held in _at_commit(git, commit, work_rel).items():
            ever[key] = held  # the later commit names the file the record was last in
    now = _now(git, head, work_rel)
    lost = [Missing(r.target, r.kind, r.at, name) for key, (r, name) in ever.items() if key not in now]
    return sorted(lost, key=lambda m: (m.at, m.target, m.file)), head


# --- the last clean check, kept on this machine (spec SP4d2 §5.3; plan: not in `state.json`) ---------


def checked(git: Git) -> Optional[str]:
    """The commit last checked clean here; None when there is none or the file cannot be trusted to be one."""
    try:
        data = json.loads((git.root / CHECKED_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    commit = data.get("commit") if isinstance(data, dict) else None
    if not isinstance(commit, str) or _COMMIT.fullmatch(commit) is None or git.head(commit) is None:
        return None
    return commit


def remember(git: Git, commit: str) -> None:
    """Keep `commit` as checked clean. A failed write only means the next check reads more."""
    try:
        write_atomic(git.root / CHECKED_FILE, dumps({"commit": commit}))
    except OSError:
        pass


def forget(git: Git) -> None:
    try:
        (git.root / CHECKED_FILE).unlink()
    except OSError:
        pass


def verify(git: Git, work_rel: str) -> List[Missing]:
    """`check` from the commit last checked clean when it is still behind `HEAD`, else from the start;
    a clean result is remembered. This is the entry point of the loop."""
    head = git.head("HEAD")
    since = checked(git)
    if since is not None and head is not None and since != head and not git.is_ancestor(since, head):
        since = None
    lost, done = check(git, work_rel, since)
    if not lost and done:
        remember(git, done)
    return lost
