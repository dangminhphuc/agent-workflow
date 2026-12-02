"""The tree at the starting commit, made for a run and removed after it (spec SP4b2 §5.4).

The tests and the scans of the starting point run here, so that the working tree the agent is editing is
never touched. It is a worktree on no branch, in a temporary directory of the system, made without hooks.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Iterator, Mapping, Optional

from aw.git import Git

PREFIX = "aw-base-"
SUFFIX = ".alive"
STALE_AFTER = 7200.0  # seconds: a tree of a run that left no sign of life for this long was left by a run that was killed


def _marker(tree: Path) -> Path:
    return tree.with_name(tree.name + SUFFIX)


def _abandoned(tree: Path, now: float) -> bool:
    """Whether the run that made `tree` is gone: its sign of life (touched at checkout) is old, or the tree is."""
    for path in (_marker(tree), tree):
        try:
            return now - path.stat().st_mtime > STALE_AFTER
        except OSError:
            continue
    return True  # neither the tree nor its sign is there: git still lists a directory that is gone


def sweep(git: Git) -> None:
    """Remove what a run that was killed left: worktrees named `aw-base-*` that no run is using any more, and
    any whose directory is gone. A tree another run (another work of the repo) is using stays."""
    now = time.time()
    for path, _ in git.worktrees()[1:]:
        if path.name.startswith(PREFIX) and _abandoned(path, now):
            git.remove_worktree(path)
            shutil.rmtree(path, ignore_errors=True)
            try:
                _marker(path).unlink()
            except OSError:
                pass
    git.prune_worktrees()


def _checked(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if not name or path.is_absolute() or any(part in ("", "..", ".") for part in name.split("/")):
        raise ValueError("đường dẫn chép thêm phải nằm trong cây: %r" % name)
    return path


@contextmanager
def checkout(git: Git, commit: str, extra: Optional[Mapping[str, bytes]] = None) -> Iterator[Path]:
    """A tree with `commit` checked out, and the files of `extra` (path with `/` -> content) written over it."""
    wanted = {_checked(name): data for name, data in (extra or {}).items()}
    sweep(git)
    tree = Path(tempfile.mkdtemp(prefix=PREFIX)).resolve()
    _marker(tree).write_bytes(b"")  # the sign that this run is alive
    try:
        git.add_detached_worktree(tree, commit)
        for rel, data in wanted.items():
            target = tree.joinpath(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        yield tree
    finally:
        git.remove_worktree(tree)
        shutil.rmtree(tree, ignore_errors=True)
        try:
            _marker(tree).unlink()
        except OSError:
            pass
        git.prune_worktrees()
