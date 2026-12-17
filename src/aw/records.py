"""The records branch `aw-records` (spec SP3a §5.1, SP4c2 §5.7): what the engine writes after the merge.

An orphan branch of its own, so that nothing the engine writes lands on the target branch. Each write is a
commit made in a temporary worktree (the worktree of the work is not touched), then pushed to `origin`.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Mapping, Optional

from aw.git import Git, GitError
from aw.secrets import scan_secrets

RECORDS_BRANCH = "aw-records"
_LOCAL = "refs/heads/" + RECORDS_BRANCH
_REMOTE = "refs/remotes/origin/" + RECORDS_BRANCH
_TEMP = ".aw/records"
_ATTEMPTS = 2


def path_of(work_name: str, rel: str) -> str:
    return "docs/aw/%s/%s" % (work_name, rel)


def _parent(git: Git) -> Optional[str]:
    """The commit a new one goes on: the newer of the local and the remote branch (the remote when they differ)."""
    local, remote = git.head(_LOCAL), git.head(_REMOTE)
    if local is None or remote is None:
        return local or remote
    return local if git.is_ancestor(remote, local) else remote


def _commit(git: Git, work_name: str, files: Mapping[str, str], message: str, parent: Optional[str]) -> str:
    """Make the commit in a temporary worktree and point the local branch at it."""
    if parent is not None and all(
        git.show(parent, path_of(work_name, rel)) == (text.rstrip("\n") + "\n").encode("utf-8") for rel, text in files.items()
    ):
        return parent  # already there: a call that goes on after a failed push
    tree = git.root / _TEMP / work_name
    shutil.rmtree(tree, ignore_errors=True)
    tree.parent.mkdir(parents=True, exist_ok=True)
    git.prune_worktrees()
    try:
        if parent is None:
            git._checked(("worktree", "add", "--quiet", "--detach", "--no-checkout", "--", str(tree), "HEAD"))
            inside = Git(tree)
            inside.run("checkout", "--quiet", "--orphan", RECORDS_BRANCH)
            inside.run("rm", "-rf", "--quiet", "--ignore-unmatch", ".")
        else:
            git.add_detached_worktree(tree, parent)
            inside = Git(tree)
        written = []
        for rel, text in sorted(files.items()):
            target = path_of(work_name, rel)
            out = tree.joinpath(*target.split("/"))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes((text.rstrip("\n") + "\n").encode("utf-8"))
            written.append(target)
        commit = inside.commit(written, message)
    finally:
        git.remove_worktree(tree)
        git.prune_worktrees()
        shutil.rmtree(tree, ignore_errors=True)
    args = ["update-ref", _LOCAL, commit] + ([parent] if parent is not None and git.head(_LOCAL) == parent else [])
    git._checked(args)
    return commit


def write(git: Git, work_name: str, files: Mapping[str, str], message: str) -> Optional[str]:
    """Put `files` (path under the work's folder -> text) on the records branch and push it.

    None when it is pushed; else why not (the commit stays on the local branch, and the next call goes on from it).
    """
    for rel, text in files.items():
        if scan_secrets(text):
            return "`%s` có secret nên không ghi lên `%s`" % (rel, RECORDS_BRANCH)
    said: Optional[str] = None
    for _ in range(_ATTEMPTS):
        if git.has_origin():
            git.fetch(RECORDS_BRANCH)  # a branch not there yet is no error to care about
        try:
            _commit(git, work_name, files, message, _parent(git))
        except GitError as e:
            return str(e)
        said = git.push(_LOCAL, _LOCAL)
        if said is None or not git.has_origin():
            break  # a push that was refused is tried once more, after a fetch (someone else pushed first)
    return said


def pushed(git: Git, work_name: str, rel: str, fetch: bool = True) -> bool:
    """The file is on `origin`'s records branch as it is on the local one (a newer version that was not pushed is
    not pushed). `fetch=False`: as of the last fetch (a check never uses the network)."""
    if not git.has_origin():
        return False
    if fetch:
        git.fetch(RECORDS_BRANCH)
    head = git.head(_REMOTE)
    if head is None:
        return False
    there = git.blob(head, path_of(work_name, rel))
    here = git.blob(_LOCAL, path_of(work_name, rel)) if git.head(_LOCAL) is not None else None
    return there is not None and (here is None or there == here)


def read(git: Git, work_name: str, rel: str) -> Optional[str]:
    data = git.show(_LOCAL, path_of(work_name, rel))
    return None if data is None else data.decode("utf-8", "replace")
