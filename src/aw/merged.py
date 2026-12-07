"""Has the change that `verify` reviewed been merged into the target branch? (spec SP4c2 §5.2.2)

Everything is compared by the version of the change (`Git.change_version`, which leaves `docs/aw/` out), never
by commit id: after a review the branch still gets commits of the engine's own records, and a squash or a rebase
makes new commits that hold the same files.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from aw.formats.delivery import CONTENT, FAST_FORWARD, MERGE_COMMIT
from aw.git import Git


@dataclass(frozen=True)
class Merge:
    """`commit`: the commit on the target that holds the merge; `detected`: how it was recognised;
    `merged_version`: the version of the change as merged; `mismatch`: set when that is not the version reviewed."""

    commit: str
    detected: str
    merged_version: str
    author: Tuple[str, str]
    mismatch: Optional[str] = None


def _mismatch(reviewed: str, merged: str) -> Optional[str]:
    if merged == reviewed:
        return None
    return "phiên bản đã merge %s khác phiên bản đã rà %s" % (merged, reviewed)


def _files(git: Git, base: Optional[str], reviewed: str) -> List[Tuple[str, str]]:
    return git.changed(base, reviewed)


def _holds(git: Git, commit: str, reviewed: str, files: List[Tuple[str, str]]) -> bool:
    """Every file of the change is at `commit` as it is at `reviewed` (a deleted one is absent)."""
    return all(git.blob(commit, path) == (None if status == "D" else git.blob(reviewed, path)) for status, path in files)


def find(git: Git, tip: str, base: Optional[str], reviewed: str, version: str, head: Optional[str] = None) -> Optional[Merge]:
    """The merge of the change, or None.

    `tip`: the head of the target; `base`: the starting point of the work; `reviewed`: the commit the report
    reviewed, whose version is `version`; `head`: the head of the work's branch, when it still exists (what the
    person had in front of them when they merged).
    """
    line = git.first_parent_since(tip, base)  # newest first
    if reviewed in line:  # (0) fast-forward: the branch itself is part of the target's history
        taken = head if head is not None and head in line else reviewed
        merged = git.change_version(taken)
        return Merge(taken, FAST_FORWARD, merged, git.author(taken), _mismatch(version, merged))
    for commit in reversed(line):  # (a) a merge commit that has the reviewed work for a parent
        parents = git.parents(commit)
        if len(parents) < 2:
            continue
        for parent in parents:
            if git.change_version(parent) == version:
                return Merge(commit, MERGE_COMMIT, version, git.author(commit))
        for parent in parents[1:]:
            if git.is_ancestor(reviewed, parent):  # the branch went on after the review
                merged = git.change_version(parent)
                return Merge(commit, MERGE_COMMIT, merged, git.author(commit), _mismatch(version, merged))
    files = _files(git, base, reviewed)
    if files:  # (b) squash, rebase, cherry-pick: the same files, found by content
        for commit in reversed(line):
            if _holds(git, commit, reviewed, files):
                return Merge(commit, CONTENT, version, git.author(commit))
    return None


def differing(git: Git, tip: str, base: Optional[str], reviewed: str) -> List[str]:
    """The files of the change that are not at `tip` as they are at `reviewed`."""
    return [path for status, path in _files(git, base, reviewed) if not _holds(git, tip, reviewed, [(status, path)])]
