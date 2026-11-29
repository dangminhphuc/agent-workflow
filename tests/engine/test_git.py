"""The git wrapper (spec SP4a §5.1): exact commits, reads at a commit, worktrees, odd paths."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import List

import pytest

from aw.git import Git, GitError

from .conftest import init_repo


def put(git: Git, path: str, data: bytes = b"x\n") -> None:
    target = git.root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def in_commit(git: Git, ref: str = "HEAD") -> List[str]:
    out = git.run("diff-tree", "--root", "--no-commit-id", "--name-only", "--no-renames", "-r", "-z", ref)
    return sorted(p for p in out.split("\0") if p)


def hook(git: Git, name: str, script: str) -> None:
    put(git, ".git/hooks/" + name, ("#!/bin/sh\n" + script).encode())
    os.chmod(git.root / ".git" / "hooks" / name, 0o755)


def test_run_failure_raises(repo: Git) -> None:
    with pytest.raises(GitError, match="git no-such-command"):
        repo.run("no-such-command")


def test_outside_a_repo_raises_instead_of_answering_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    git = Git(tmp_path)
    with pytest.raises(GitError):
        git.head("HEAD")
    with pytest.raises(GitError):
        git.show("HEAD", "a")
    with pytest.raises(GitError):
        git.dirty()
    assert git.user() is None  # config can be read anywhere


def test_missing_root_raises(tmp_path: Path) -> None:
    with pytest.raises(GitError):
        Git(tmp_path / "không có").run("status")


def test_repo_variables_in_the_environment_do_not_redirect(
    repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = init_repo(tmp_path / "other")
    head = repo.head("HEAD")
    monkeypatch.setenv("GIT_DIR", str(other.root / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other.root))
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "index"))
    assert repo.head("HEAD") == head
    assert repo.dirty() == []


def test_head(repo: Git) -> None:
    sha = repo.head("HEAD")
    assert sha is not None and len(sha) == 40
    assert repo.head("main") == sha
    assert repo.head("no-such-branch") is None
    assert repo.head("--all") is None


def test_unborn_head(tmp_path: Path) -> None:
    git = init_repo(tmp_path / "empty")
    assert git.head("HEAD") is None
    assert git.show("HEAD", "a") is None
    assert git.ls("HEAD", "") == []
    assert git.branches("*") == []
    put(git, "a")
    put(git, "b")
    assert git.dirty() == ["a", "b"]
    sha = git.commit(["a"], "first")
    assert git.head("HEAD") == sha
    assert in_commit(git) == ["a"]
    assert git.dirty() == ["b"]


def test_detached_head(repo: Git) -> None:
    repo.run("checkout", "-q", "--detach")
    put(repo, "a")
    sha = repo.commit(["a"], "detached")
    assert repo.head("HEAD") == sha
    assert repo.head("main") != sha
    assert repo.dirty() == []


def test_show_reads_the_bytes_of_the_commit(repo: Git) -> None:
    put(repo, "d/f", b"one\r\ntwo\xff")
    first = repo.commit(["d/f"], "one")
    put(repo, "d/f", b"changed\n")
    assert repo.show(first, "d/f") == b"one\r\ntwo\xff"
    assert repo.show("HEAD", "d/f") == b"one\r\ntwo\xff"
    assert repo.show("HEAD~1", "d/f") is None
    assert repo.show("no-such-ref", "d/f") is None
    for path in ("d", "d/", "missing", ""):
        assert repo.show("HEAD", path) is None, path


def test_show_and_ls_take_paths_literally(repo: Git) -> None:
    put(repo, "d/[a]", b"bracket\n")
    put(repo, "d/a", b"plain\n")
    repo.commit(["d/[a]", "d/a"], "two")
    assert repo.show("HEAD", "d/[a]") == b"bracket\n"
    assert repo.ls("HEAD", "d/[a]") == ["d/[a]"]
    assert repo.show("HEAD", "d/?") is None


def test_ls(repo: Git) -> None:
    for path in ("docs/aw/w/state.json", "docs/aw/w/sources/1.md", "docs/awx"):
        put(repo, path)
    repo.commit(["docs/aw/w/state.json", "docs/aw/w/sources/1.md", "docs/awx"], "docs")
    expected = ["docs/aw/w/sources/1.md", "docs/aw/w/state.json"]
    assert repo.ls("HEAD", "docs/aw") == expected
    assert repo.ls("HEAD", "docs/aw/") == expected
    assert repo.ls("HEAD", "") == ["README.md", *expected, "docs/awx"]
    assert repo.ls("HEAD", "nothing") == []
    assert repo.ls("no-such-ref", "docs") == []


def test_branches(repo: Git) -> None:
    for name in ("aw/b", "aw/a", "other"):
        repo.run("branch", name)
    repo.run("tag", "aw/tag")
    assert repo.branches("aw/*") == ["aw/a", "aw/b"]
    assert repo.branches("main") == ["main"]
    assert repo.branches("none/*") == []


def test_dirty(repo: Git) -> None:
    put(repo, "gone")
    put(repo, "kept")
    repo.commit(["gone", "kept"], "two")
    assert repo.dirty() == []
    (repo.root / "gone").unlink()
    repo.run("mv", "kept", "moved")
    put(repo, "README.md", b"edited\n")
    put(repo, "new dir/tệp mới.md")
    put(repo, ".aw/draft/x")
    put(repo, "sub/.aw/x")
    assert repo.dirty() == ["README.md", "gone", "kept", "moved", "new dir/tệp mới.md", "sub/.aw/x"]


def test_dirty_ignores_user_status_settings(repo: Git) -> None:
    repo.run("config", "status.showUntrackedFiles", "no")
    repo.run("config", "core.quotepath", "true")
    put(repo, "thư mục/á")
    assert repo.dirty() == ["thư mục/á"]


def test_commit_only_named_paths(repo: Git) -> None:
    put(repo, "a")
    put(repo, "b")
    sha = repo.commit(["a"], "thêm a")
    assert sha == repo.head("HEAD")
    assert repo.dirty() == ["b"]
    assert in_commit(repo) == ["a"]
    assert repo.run("log", "-1", "--format=%s").strip() == "thêm a"


def test_commit_leaves_other_staged_changes_staged(repo: Git) -> None:
    put(repo, "staged")
    put(repo, "README.md", b"staged edit\n")
    repo.run("add", "staged", "README.md")
    put(repo, "a")
    repo.commit(["a"], "a")
    assert in_commit(repo) == ["a"]
    assert repo.run("diff", "--cached", "--name-only").split() == ["README.md", "staged"]


def test_commit_modification_and_deletion(repo: Git) -> None:
    put(repo, "a")
    put(repo, "b")
    repo.commit(["a", "b"], "two")
    (repo.root / "a").unlink()
    put(repo, "b", b"new\n")
    repo.commit(["a", "b"], "change")
    assert in_commit(repo) == ["a", "b"]
    assert repo.show("HEAD", "a") is None
    assert repo.show("HEAD", "b") == b"new\n"


def test_commit_staged_deletion(repo: Git) -> None:
    repo.run("rm", "-q", "README.md")
    repo.commit(["README.md"], "rm")
    assert repo.ls("HEAD", "") == []


def test_commit_takes_paths_literally(repo: Git) -> None:
    put(repo, "[a]")
    put(repo, "a")
    put(repo, "-n")
    put(repo, "dự án/tệp có dấu.md")
    repo.commit(["[a]", "-n", "dự án/tệp có dấu.md"], "odd")
    assert in_commit(repo) == ["-n", "[a]", "dự án/tệp có dấu.md"]
    assert repo.dirty() == ["a"]


def test_commit_includes_a_named_ignored_file(repo: Git) -> None:
    repo.exclude("*.json")
    put(repo, "state.json")
    repo.commit(["state.json"], "state")
    assert in_commit(repo) == ["state.json"]


def test_commit_refuses_empty_and_directories(repo: Git) -> None:
    put(repo, "staged")
    repo.run("add", "staged")
    put(repo, "d/a")
    head = repo.head("HEAD")
    for paths in ([], ["d"], ["."], [""]):
        with pytest.raises(GitError):
            repo.commit(paths, "no")
    repo.commit(["d/a"], "a")
    (repo.root / "d" / "a").unlink()
    (repo.root / "d").rmdir()
    with pytest.raises(GitError):
        repo.commit(["d"], "no")
    assert repo.head("HEAD~1") == head


def test_commit_of_unchanged_or_unknown_path_raises(repo: Git) -> None:
    for path in ("README.md", "missing"):
        with pytest.raises(GitError):
            repo.commit([path], "no")


def test_failed_commit_leaves_the_index_as_before(repo: Git) -> None:
    put(repo, "staged")
    repo.run("add", "staged")
    put(repo, "README.md", b"edited\n")
    put(repo, "new")
    before = repo.run("status", "--porcelain=v1", "-z")
    with pytest.raises(GitError):
        repo.commit(["README.md", "new"], "")  # git refuses an empty message
    assert repo.run("status", "--porcelain=v1", "-z") == before


def test_autocrlf_stores_lf(repo: Git) -> None:
    repo.run("config", "core.autocrlf", "true")
    put(repo, "lf", b"a\nb\n")
    put(repo, "crlf", b"a\r\nb\r\n")
    repo.commit(["lf", "crlf"], "eol")
    assert repo.show("HEAD", "lf") == b"a\nb\n"
    assert repo.show("HEAD", "crlf") == b"a\nb\n"
    assert repo.dirty() == []


def test_user(repo: Git) -> None:
    assert repo.user() == ("Người Thử", "thu@example.invalid")


@pytest.mark.parametrize("key", ["user.name", "user.email"])
def test_user_incomplete(repo: Git, key: str) -> None:
    repo.run("config", "--unset", key)
    assert repo.user() is None
    repo.run("config", key, "  ")
    assert repo.user() is None


def test_add_worktree_with_spaces_and_vietnamese(tmp_path: Path) -> None:
    git = init_repo(tmp_path / "dự án mẫu")
    put(git, "tệp.md", b"n\n")
    start = git.commit(["tệp.md"], "đầu")
    put(git, "later")
    git.commit(["later"], "sau")
    path = tmp_path / "dự án mẫu.aw" / "việc một"
    git.add_worktree(path, "aw/viec", start)
    tree = Git(path)
    assert tree.head("HEAD") == start
    assert tree.run("symbolic-ref", "--short", "HEAD").strip() == "aw/viec"
    assert tree.dirty() == []
    assert git.branches("aw/*") == ["aw/viec"]
    put(tree, "mới")
    sha = tree.commit(["mới"], "trong worktree")
    assert git.head("aw/viec") == sha
    with pytest.raises(GitError):
        git.add_worktree(tmp_path / "again", "aw/viec", start)


def test_exclude_writes_once_into_the_shared_file(repo: Git, tmp_path: Path) -> None:
    target = repo.root / ".git" / "info" / "exclude"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(b"# mine\r\n*.log")  # no final newline
    repo.add_worktree(tmp_path / "wt", "aw/x", "HEAD")
    tree = Git(tmp_path / "wt")
    tree.exclude(".aw/")
    repo.exclude(".aw/")
    tree.exclude("*.log")
    assert target.read_bytes() == b"# mine\r\n*.log\n.aw/\n"


def test_exclude_creates_the_file(repo: Git) -> None:
    info = repo.root / ".git" / "info"
    for child in info.glob("*"):
        child.unlink()
    if info.is_dir():
        info.rmdir()
    repo.exclude(".aw/")
    assert (info / "exclude").read_bytes() == b".aw/\n"


@pytest.mark.skipif(sys.platform in ("win32", "darwin"), reason="tên file không phải UTF-8 chỉ tạo được trên Linux")
def test_non_utf8_file_name_round_trips(repo: Git) -> None:
    name = os.fsdecode(b"bad\xff")
    put(repo, name)
    assert repo.dirty() == [name]
    repo.commit([name], "bytes")
    assert repo.ls("HEAD", name) == [name]
    assert repo.show("HEAD", name) == b"x\n"


HOOKS = (
    "pre-commit",
    "prepare-commit-msg",
    "commit-msg",
    "post-commit",
    "post-checkout",
    "post-index-change",
    "reference-transaction",
)


def plain_git(git: Git, *args: str) -> None:
    """git without the wrapper: the control showing that the traps below are live."""
    subprocess.run(["git", *args], cwd=str(git.root), check=True, capture_output=True)


def trap_hooks(git: Git, directory: str, marker: Path) -> None:
    for name in HOOKS:
        target = git.root / directory / name
        put(git, directory + "/" + name, ("#!/bin/sh\necho %s >> '%s'\n" % (name, marker.as_posix())).encode())
        os.chmod(target, 0o755)


def use_everything(git: Git, tree: Path) -> None:
    """Every method of the wrapper."""
    put(git, "a")
    git.commit(["a"], "a")
    git.head("HEAD")
    git.show("HEAD", "a")
    git.ls("HEAD", "")
    git.branches("*")
    git.dirty()
    git.user()
    git.exclude("*.tmp")
    git.run("update-ref", "refs/heads/side", "HEAD")
    git.add_worktree(tree, "aw/x", "HEAD")


@pytest.mark.parametrize("configured", [False, True], ids=["git-dir-hooks", "tracked-hooksPath"])
def test_no_hook_runs(repo: Git, tmp_path: Path, configured: bool) -> None:
    marker = tmp_path / "ran"
    if configured:
        trap_hooks(repo, "tracked-hooks", marker)
        repo.run("config", "core.hooksPath", "tracked-hooks")
    else:
        trap_hooks(repo, ".git/hooks", marker)
    use_everything(repo, tmp_path / "wt")
    assert not marker.exists(), marker.read_text()

    put(repo, "control")
    plain_git(repo, "add", "control")
    plain_git(repo, "commit", "-q", "-m", "control")
    plain_git(repo, "worktree", "add", "-q", "-b", "control", str(tmp_path / "wt2"))
    ran = set(marker.read_text().split())
    assert {"pre-commit", "prepare-commit-msg", "commit-msg", "post-commit", "post-checkout"} <= ran


def test_fsmonitor_program_does_not_run(repo: Git, tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    put(repo, ".git/fsm", ("#!/bin/sh\necho fsm >> '%s'\nexit 1\n" % marker.as_posix()).encode())
    os.chmod(repo.root / ".git" / "fsm", 0o755)
    repo.run("config", "core.fsmonitor", ".git/fsm")
    use_everything(repo, tmp_path / "wt")
    assert not marker.exists()

    plain_git(repo, "status")
    assert marker.exists()


@pytest.mark.parametrize("name", ["pre-commit", "prepare-commit-msg"])
def test_a_hook_cannot_add_files_to_the_commit(repo: Git, name: str) -> None:
    hook(repo, name, "echo x > extra && git add extra\n")
    put(repo, "a")
    repo.commit(["a"], "a")
    assert in_commit(repo) == ["a"]
    assert not (repo.root / "extra").exists()


def test_unknown_interpreter_path_refuses(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "executable", "")
    with pytest.raises(GitError):
        repo.run("status")
