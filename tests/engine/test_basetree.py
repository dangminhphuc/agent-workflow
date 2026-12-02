"""The temporary tree at the starting commit (spec SP4b2 §5.4): made, used, and always removed."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from aw import basetree
from aw.git import Git


def commit_file(git: Git, rel: str, data: bytes) -> str:
    target = git.root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return git.commit([rel], "thêm " + rel)


def other_trees(git: Git) -> list[Path]:
    return [p for p, _ in git.worktrees()[1:]]


def test_checkout_has_the_base_files_and_the_extra(repo: Git) -> None:
    base = commit_file(repo, "src/a b.py", b"old\n")
    commit_file(repo, "src/a b.py", b"new\n")
    with basetree.checkout(repo, base, {"tests/test_new.py": b"x\n"}) as tree:
        assert (tree / "src" / "a b.py").read_bytes() == b"old\n"
        assert (tree / "tests" / "test_new.py").read_bytes() == b"x\n"
        assert tree != repo.root and len(other_trees(repo)) == 1
    assert other_trees(repo) == [] and not tree.exists()
    assert (repo.root / "src" / "a b.py").read_bytes() == b"new\n"  # the working tree was not touched


def test_checkout_is_removed_when_the_body_fails(repo: Git) -> None:
    base = repo.head("HEAD")
    assert base is not None
    with pytest.raises(RuntimeError):
        with basetree.checkout(repo, base) as tree:
            raise RuntimeError("lỗi")
    assert other_trees(repo) == [] and not tree.exists()


def test_checkout_runs_no_hook(repo: Git) -> None:
    hooks = repo.root / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    (hooks / "post-checkout").write_text("#!/bin/sh\ntouch %s\n" % (repo.root / "hook-ran"))
    (hooks / "post-checkout").chmod(0o755)
    base = repo.head("HEAD")
    assert base is not None
    with basetree.checkout(repo, base):
        pass
    assert not (repo.root / "hook-ran").exists()


def test_sweep_cleans_what_a_killed_run_left(repo: Git, tmp_path: Path) -> None:
    base = repo.head("HEAD")
    assert base is not None
    left = tmp_path / (basetree.PREFIX + "left")
    repo.add_detached_worktree(left, base)
    gone = tmp_path / (basetree.PREFIX + "gone")
    repo.add_detached_worktree(gone, base)
    import shutil

    shutil.rmtree(gone)  # the directory of this one was lost
    assert len(other_trees(repo)) == 2
    old = time.time() - basetree.STALE_AFTER - 60
    os.utime(left, (old, old))  # the run that made it is long gone
    basetree.sweep(repo)
    assert other_trees(repo) == [] and not left.exists()


def test_sweep_leaves_other_worktrees_alone(repo: Git, tmp_path: Path) -> None:
    base = repo.head("HEAD")
    assert base is not None
    mine = tmp_path / "việc"
    repo.add_worktree(mine, "aw/thử", base)
    basetree.sweep(repo)
    assert other_trees(repo) == [mine.resolve()] or [p.resolve() for p in other_trees(repo)] == [mine.resolve()]


@pytest.mark.parametrize("name", ["../x", "/abs", "a/../../x", "", "a//b"])
def test_extra_refuses_paths_that_leave_the_tree(repo: Git, name: str) -> None:
    base = repo.head("HEAD")
    assert base is not None
    with pytest.raises(ValueError):
        with basetree.checkout(repo, base, {name: b"x"}):
            pass
    assert other_trees(repo) == []
