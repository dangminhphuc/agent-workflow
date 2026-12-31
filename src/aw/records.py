"""The records branch `aw-records` (spec SP3a §5.1, SP4c2 §5.7): what the engine writes after the merge.

An orphan branch of its own, so that nothing the engine writes lands on the target branch. Each write is a
commit made in a temporary worktree (the worktree of the work is not touched), then pushed to `origin`.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable, Dict, Mapping, Optional

from aw.console import Refused
from aw.git import FETCH_TIMEOUT, Git, GitError
from aw.secrets import scan_secrets

RECORDS_BRANCH = "aw-records"
_LOCAL = "refs/heads/" + RECORDS_BRANCH
_REMOTE = "refs/remotes/origin/" + RECORDS_BRANCH
_TEMP = ".aw/records"
_ATTEMPTS = 2
_RULES = "aw/rules.json"  # `rules.PATH`


def path_of(work_name: str, rel: str) -> str:
    return "docs/aw/%s/%s" % (work_name, rel)


def _parent(git: Git) -> Optional[str]:
    """The commit a new one goes on: the newer of the local and the remote branch (the remote when they differ)."""
    local, remote = git.head(_LOCAL), git.head(_REMOTE)
    if local is None or remote is None:
        return local or remote
    return local if git.is_ancestor(remote, local) else remote


def _unsent(git: Git, parent: Optional[str]) -> Dict[str, bytes]:
    """What only this machine has, where the new commit goes on from `origin`'s branch: files a push did not take
    before someone else wrote. A file that both wrote is theirs, but for the rules, which are joined."""
    local = git.head(_LOCAL)
    if parent is None or local is None or git.is_ancestor(local, parent):
        return {}
    base = git.merge_base(local, parent)
    out: Dict[str, bytes] = {}
    for path in git.ls(local, ""):
        mine, theirs = git.show(local, path), git.show(parent, path)
        before = git.show(base, path) if base is not None else None
        if mine is None or mine in (theirs, before):
            continue
        if path == _RULES and theirs is not None:
            from aw import rules

            try:
                out[path] = rules.join(mine.decode("utf-8", "replace"), theirs.decode("utf-8", "replace")).encode("utf-8")
            except Refused:
                pass  # one of them cannot be read: theirs stays as it is, for `rules.load` to refuse
        elif theirs == before:
            out[path] = mine
    return out


def _commit(git: Git, name: str, files: Mapping[str, bytes], message: str, parent: Optional[str]) -> str:
    """Make the commit in a temporary worktree and point the local branch at it. `files`: path on the branch -> bytes."""
    if parent is not None and all(git.show(parent, path) == data for path, data in files.items()):
        git._checked(["update-ref", _LOCAL, parent])
        return parent  # already there: a call that goes on after a failed push
    tree = git.root / _TEMP / name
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
        for path, data in sorted(files.items()):
            out = tree.joinpath(*path.split("/"))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
        commit = inside.commit(sorted(files), message)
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
    wanted = {path_of(work_name, rel): _bytes(text) for rel, text in files.items()}
    return _send(git, work_name, lambda parent: wanted, message, _ATTEMPTS)


def update(git: Git, path: str, change: Callable[[Optional[str]], str], message: str) -> Optional[str]:
    """Write one file the whole repo shares (`path` on the branch): `change` gets its text as it is now, None when
    there is none, and is asked again on the newer one when someone else pushed first. What it raises goes to the
    caller, with nothing written. The answer is that of `write`."""

    def made(parent: Optional[str]) -> Dict[str, bytes]:
        old = _unsent(git, parent).get(path) if parent is not None else None
        if old is None and parent is not None:
            old = git.show(parent, path)
        return {path: _bytes(change(None if old is None else old.decode("utf-8", "replace")))}

    return _send(git, "repo", made, message, _ATTEMPTS + 1)


def _bytes(text: str) -> bytes:
    return (text.rstrip("\n") + "\n").encode("utf-8")


def _send(git: Git, name: str, made: Callable[[Optional[str]], Mapping[str, bytes]], message: str, attempts: int) -> Optional[str]:
    said: Optional[str] = None
    before = git.head(_LOCAL)
    for attempt in range(attempts):
        if attempt:  # the commit that did not get there is made anew, on what is there now
            git._checked(["update-ref", _LOCAL, before] if before is not None else ["update-ref", "-d", _LOCAL])
        if git.has_origin():
            git.fetch(RECORDS_BRANCH)  # a branch not there yet is no error to care about
        parent = _parent(git)
        files = {**_unsent(git, parent), **made(parent)}
        for path, data in files.items():
            if scan_secrets(data.decode("utf-8", "replace")):
                return "`%s` có secret nên không ghi lên `%s`" % (path, RECORDS_BRANCH)
        try:
            _commit(git, name, files, message, parent)
        except GitError as e:
            return str(e)
        said = git.push(_LOCAL, _LOCAL)
        if said is None or not git.has_origin():
            break  # a push that was refused is tried again, after a fetch (someone else pushed first)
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


def refresh(git: Git, timeout: int = FETCH_TIMEOUT) -> Optional[str]:
    """Get `origin`'s records branch; why it could not be had, None when it is there or was never made."""
    if not git.has_origin():
        return None
    head, said = git.remote_head(RECORDS_BRANCH, timeout)
    return said if said is not None or head is None else git.fetch(RECORDS_BRANCH, timeout)


def text(git: Git, path: str) -> Optional[str]:
    """A file the whole repo shares, as of the last fetch: of the newer of the two branches, with what only this
    machine has; None when there is none."""
    parent = _parent(git)
    if parent is None:
        return None
    data = _unsent(git, parent).get(path) or git.show(parent, path)
    return None if data is None else data.decode("utf-8", "replace")


def read(git: Git, work_name: str, rel: str) -> Optional[str]:
    data = git.show(_LOCAL, path_of(work_name, rel))
    return None if data is None else data.decode("utf-8", "replace")
