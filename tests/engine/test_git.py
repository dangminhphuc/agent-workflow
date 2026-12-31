"""The git wrapper (spec SP4a §5.1): exact commits, reads at a commit, worktrees, odd paths."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

import pytest

import aw.git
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


def test_frozen_keeps_refs_inside_its_block_only(repo: Git) -> None:
    first = repo.head("HEAD")
    with repo.frozen(), repo.frozen():  # nested blocks share one set of refs
        assert repo.head("HEAD") == first
    put(repo, "x", b"1\n")
    second = repo.commit(["x"], "next")
    assert repo.head("HEAD") == second  # outside a block nothing is kept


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
    assert not marker.exists(), marker.read_text(encoding="utf-8")

    put(repo, "control")
    plain_git(repo, "add", "control")
    plain_git(repo, "commit", "-q", "-m", "control")
    plain_git(repo, "worktree", "add", "-q", "-b", "control", str(tmp_path / "wt2"))
    ran = set(marker.read_text(encoding="utf-8").split())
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


# --- hooks defined in config (git >= 2.54) ---

# friendly names are free text: spaces, dots, non-ASCII and `=` (which `-c name=value` cannot carry)
HOOK_NAMES = ("linter", "my hook.v2", "kiểm tra", "a=b")


def record_git(monkeypatch: pytest.MonkeyPatch) -> List[Tuple[List[str], Dict[str, str]]]:
    calls: List[Tuple[List[str], Dict[str, str]]] = []
    real = subprocess.run

    def run(argv: List[str], **kwargs: Any) -> "subprocess.CompletedProcess[bytes]":
        calls.append((list(argv), dict(kwargs["env"])))
        return real(argv, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def test_every_configured_hook_is_switched_off(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    included = repo.root / ".git" / "more"
    included.write_bytes(b'[hook "included"]\n\tcommand = false\n')
    repo.run("config", "include.path", "more")
    for i, name in enumerate(HOOK_NAMES):
        repo.run("config", "hook.%s.%s" % (name, "command" if i % 2 else "event"), "pre-commit")
    calls = record_git(monkeypatch)
    repo.run("status")
    argv, env = calls[-1]
    assert argv[-1] == "status"
    for name in (*HOOK_NAMES, "included"):
        key = "hook.%s.enabled" % name
        if "=" in name:
            option = next(a for a in argv if a.startswith("--config-env=" + key + "="))
            assert env[option.rsplit("=", 1)[1]] == "false"
        else:
            assert argv[argv.index(key + "=false") - 1] == "-c"
        # git itself reads the switch back as off
        assert repo.run("config", "--get", key) == "false\n"


@pytest.mark.parametrize("event", ["pre-commit", "post-checkout", "reference-transaction", "post-index-change"])
def test_every_hook_event_is_switched_off(repo: Git, monkeypatch: pytest.MonkeyPatch, event: str) -> None:
    # covers a hook that only a new worktree's config includes, which no listing made here can see
    calls = record_git(monkeypatch)
    repo.run("status")
    assert "hook.%s.enabled=false" % event in calls[-1][0]


def test_a_hook_defined_after_the_first_call_is_still_switched_off(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    """(D-162) The hooks listing is cached between calls; a hook the config gains later still gets its
    switch: writing config touches a stamped file, so the next call lists again."""
    repo.run("status")  # the cache is built here, with no hook defined
    repo.run("config", "hook.later.command", "pre-commit")
    calls = record_git(monkeypatch)
    repo.run("status")
    argv, _env = calls[-1]
    assert "hook.later.enabled=false" in argv


def test_the_hooks_listing_is_not_repeated_for_every_call(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    """(D-162) One listing serves the calls that follow, until a config file changes: it used to be one
    of the two spawns of every call."""
    repo.run("status")
    calls = record_git(monkeypatch)
    repo.run("status")
    repo.run("status")
    listed = [argv for argv, _env in calls if "--get-regexp" in argv]
    assert listed == []


def test_the_new_worktree_is_filled_with_its_own_hooks_off(
    repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # git 2.54 has no per-event switch, so the hooks must be listed from inside the new worktree
    (repo.root / ".git" / "later.cfg").write_bytes(b'[hook "later"]\n\tevent = post-checkout\n\tcommand = false\n')
    repo.run("config", "includeIf.onbranch:aw/x.path", "later.cfg")
    calls = record_git(monkeypatch)
    repo.add_worktree(tmp_path / "wt", "aw/x", "HEAD")
    added = next(argv for argv, _ in calls if "worktree" in argv)
    assert "--no-checkout" in added and "hook.later.enabled=false" not in added
    filled = next(argv for argv, _ in calls if "reset" in argv)
    assert "hook.later.enabled=false" in filled
    assert (tmp_path / "wt" / "README.md").read_bytes() == b"repo\n"


def test_a_worktree_that_cannot_be_filled_is_removed(repo: Git, tmp_path: Path) -> None:
    put(repo, ".gitattributes", b"README.md filter=broken\n")
    repo.commit([".gitattributes"], "attributes")
    repo.run("config", "filter.broken.smudge", "false")
    repo.run("config", "filter.broken.required", "true")
    with pytest.raises(GitError):
        repo.add_worktree(tmp_path / "wt", "aw/x", "HEAD")
    assert not (tmp_path / "wt").exists()


def test_add_worktree_with_a_submodule_and_recurse_on(repo: Git, tmp_path: Path) -> None:
    sub = init_repo(tmp_path / "sub")
    put(sub, "inner")
    sub.commit(["inner"], "inner")
    repo.run("-c", "protocol.file.allow=always", "submodule", "--quiet", "add", sub.root.as_posix(), "sm")
    repo.run("commit", "--quiet", "-m", "submodule")
    repo.run("config", "submodule.recurse", "true")
    repo.add_worktree(tmp_path / "wt", "aw/x", "main")
    assert Git(tmp_path / "wt").head("HEAD") == repo.head("main")
    assert (tmp_path / "wt" / "README.md").exists()


def test_a_failed_add_worktree_can_be_retried(repo: Git, tmp_path: Path) -> None:
    put(repo, ".gitattributes", b"README.md filter=broken\n")
    repo.commit([".gitattributes"], "attributes")
    repo.run("config", "filter.broken.smudge", "false")
    repo.run("config", "filter.broken.required", "true")
    with pytest.raises(GitError):
        repo.add_worktree(tmp_path / "wt", "aw/x", "HEAD")
    assert repo.branches("aw/*") == []
    repo.run("config", "filter.broken.required", "false")
    repo.add_worktree(tmp_path / "wt", "aw/x", "HEAD")
    assert repo.branches("aw/*") == ["aw/x"]


def test_a_refused_add_worktree_keeps_a_branch_it_did_not_make(repo: Git, tmp_path: Path) -> None:
    repo.run("branch", "aw/x")
    with pytest.raises(GitError):
        repo.add_worktree(tmp_path / "wt", "aw/x", "HEAD")
    assert repo.branches("aw/*") == ["aw/x"]


@pytest.mark.parametrize("ref", ["main@{u}", "main@{upstream}", "main@{push}", "@{u}", "main@{u}~1"])
def test_upstream_forms_still_resolve(repo: Git, tmp_path: Path, ref: str) -> None:
    old, new = two_commits(repo)
    remote = tmp_path / "remote.git"
    repo.run("init", "--quiet", "--bare", str(remote))
    repo.run("remote", "add", "origin", remote.as_posix())
    repo.run("push", "--quiet", "--set-upstream", "origin", "main")
    assert repo.head(ref) == (old if ref.endswith("~1") else new)


def git_version() -> Tuple[int, int]:
    words = subprocess.run(["git", "--version"], capture_output=True, encoding="utf-8", check=True).stdout.split()
    major, minor = words[2].split(".")[:2]
    return int(major), int(minor)


@pytest.mark.skipif(git_version() < (2, 54), reason="hook khai trong config có từ git 2.54")
@pytest.mark.parametrize("where", ["config", "new-worktree-include"])
def test_configured_hooks_do_not_run(repo: Git, tmp_path: Path, where: str) -> None:
    marker = tmp_path / "ran"
    config = repo.root / ".git" / "hooks.cfg"
    sections = []
    for i, name in enumerate((*HOOK_NAMES, "last")):
        events = "".join("\tevent = %s\n" % e for e in HOOKS)
        sections.append('[hook "%s"]\n\tcommand = "echo %d >> \'%s\'; :"\n%s' % (name, i, marker.as_posix(), events))
    config.write_bytes("".join(sections).encode())
    key = "include.path" if where == "config" else "includeIf.onbranch:aw/x.path"
    repo.run("config", key, "hooks.cfg")
    use_everything(repo, tmp_path / "wt")
    assert not marker.exists(), marker.read_text(encoding="utf-8")

    plain_git(repo, "config", "include.path", "hooks.cfg")
    plain_git(repo, "commit", "-q", "--allow-empty", "-m", "control")
    assert marker.exists()


# --- which git runs ---


@pytest.fixture
def fresh_git_lookup() -> Iterator[None]:
    aw.git._program.cache_clear()
    yield
    aw.git._program.cache_clear()


def fake_git(directory: Path) -> None:
    for name in ("git", "git.exe"):
        put(Git(directory), name, b"#!/bin/sh\nexit 99\n")
        os.chmod(directory / name, 0o755)


def test_git_is_never_taken_from_a_relative_path_entry(
    repo: Git, monkeypatch: pytest.MonkeyPatch, fresh_git_lookup: None
) -> None:
    fake_git(repo.root)
    fake_git(repo.root / "bin")
    monkeypatch.chdir(repo.root)
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", "bin", os.environ["PATH"]]))
    calls = record_git(monkeypatch)
    assert repo.head("HEAD") is not None
    program = Path(calls[-1][0][0])
    assert program.is_absolute()
    assert repo.root not in program.parents


def test_git_is_resolved_once(repo: Git, monkeypatch: pytest.MonkeyPatch, fresh_git_lookup: None) -> None:
    calls = record_git(monkeypatch)
    repo.run("status")
    monkeypatch.setenv("PATH", "")
    repo.run("status")
    assert calls[0][0][0] == calls[-1][0][0]


def test_no_git_on_an_absolute_path_raises(
    repo: Git, monkeypatch: pytest.MonkeyPatch, fresh_git_lookup: None
) -> None:
    fake_git(repo.root)
    monkeypatch.chdir(repo.root)
    monkeypatch.setenv("PATH", os.pathsep.join(["", "."]))
    with pytest.raises(GitError, match="không tìm thấy git"):
        repo.run("status")


# --- replace refs, shadowed branch names, inherited switches ---


def test_replace_refs_are_ignored(repo: Git) -> None:
    put(repo, "f", b"true\n")
    real = repo.commit(["f"], "real")
    put(repo, "f", b"forged\n")
    put(repo, "g")
    forged = repo.commit(["f", "g"], "forged")
    plain_git(repo, "replace", real, forged)
    shown = subprocess.run(["git", "show", real + ":f"], cwd=str(repo.root), capture_output=True, check=True)
    assert shown.stdout == b"forged\n"
    assert repo.show(real, "f") == b"true\n"
    assert repo.ls(real, "") == ["README.md", "f"]


def two_commits(repo: Git) -> Tuple[str, str]:
    """(an old commit, a newer one that adds `f`)."""
    old = repo.head("HEAD")
    assert old is not None
    put(repo, "f", b"branch\n")
    return old, repo.commit(["f"], "new")


@pytest.mark.parametrize("shadow", ["refs/tags/aw/x", "refs/aw/x", "refs/tags/aw/x refs/aw/x"])
def test_a_branch_name_means_the_branch(repo: Git, tmp_path: Path, shadow: str) -> None:
    old, new = two_commits(repo)
    repo.run("branch", "aw/x")
    for ref in shadow.split():
        repo.run("update-ref", ref, old)
    assert repo.head("aw/x") == new
    assert repo.head("aw/x~1") == old
    assert repo.head("aw/x^") == old
    assert repo.show("aw/x", "f") == b"branch\n"
    assert repo.ls("aw/x", "f") == ["f"]
    repo.add_worktree(tmp_path / "wt", "next", "aw/x")
    assert Git(tmp_path / "wt").head("HEAD") == new


def test_full_refs_hashes_and_remotes_keep_their_meaning(repo: Git) -> None:
    old, new = two_commits(repo)
    repo.run("update-ref", "refs/remotes/origin/x", old)
    repo.run("update-ref", "refs/tags/v1", old)
    # branches named like other things must not capture them
    for name in (new, "HEAD"):
        repo.run("update-ref", "refs/heads/" + name, old)
    assert repo.head(new) == new
    assert repo.head(new + "~1") == old
    assert repo.head("HEAD") == new
    assert repo.head("origin/x") == old
    assert repo.head("refs/remotes/origin/x") == old
    assert repo.head("refs/tags/v1") == old
    assert repo.head("v1") == old
    assert repo.head("refs/heads/main") == new
    assert repo.head("main@{0}") == new


def test_a_branch_pointing_nowhere_is_not_replaced_by_its_tag(repo: Git) -> None:
    repo.run("tag", "broken")
    (repo.root / ".git" / "refs" / "heads" / "broken").write_bytes(b"1" * 40 + b"\n")
    with pytest.raises(GitError):
        repo.head("broken")


@pytest.mark.parametrize(
    "name",
    ["GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS", "GIT_CONFIG"],
)
def test_inherited_switches_are_dropped(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.setenv(name, str(tmp_path / "elsewhere") if name == "GIT_CONFIG" else "1")
    calls = record_git(monkeypatch)
    put(repo, "a")
    repo.commit(["a"], "a")
    assert repo.ls("HEAD", "a") == ["a"]
    assert repo.user() == ("Người Thử", "thu@example.invalid")
    assert all(name not in env for _, env in calls)


@pytest.mark.skipif(os.name == "nt", reason="Windows không cho dấu : trong tên file")
def test_a_leading_colon_is_part_of_the_name(repo: Git) -> None:
    put(repo, ":d/:f", b"colon\n")
    repo.commit([":d/:f"], "colon")
    assert repo.show("HEAD", ":d/:f") == b"colon\n"
    assert repo.ls("HEAD", ":d") == [":d/:f"]
    assert repo.ls("HEAD", ":d/:f") == [":d/:f"]


def test_a_leading_colon_is_not_magic(repo: Git) -> None:
    assert repo.show("HEAD", ":(top)README.md") is None
    assert repo.ls("HEAD", ":(top)README.md") == []
    assert repo.ls("HEAD", ":/") == []


@pytest.mark.parametrize("setting", ["gc.auto=0", "maintenance.auto=false"])
def test_no_background_maintenance(repo: Git, monkeypatch: pytest.MonkeyPatch, setting: str) -> None:
    calls = record_git(monkeypatch)
    repo.run("status")
    argv = calls[-1][0]
    assert argv[argv.index(setting) - 1] == "-c"



def test_add_worktree_leaves_a_branch_it_did_not_create(
    repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = repo.head("HEAD")
    assert first is not None
    put(repo, "later")
    later = repo.commit(["later"], "sau")
    real = Git._checked

    def someone_else_first(self: Git, args: Any) -> bytes:
        if args[0] == "branch" or (args[0] == "worktree" and args[1] == "add"):
            real(self, ("update-ref", "refs/heads/aw/x", later))
        return real(self, args)

    monkeypatch.setattr(Git, "_checked", someone_else_first)
    with pytest.raises(GitError):
        repo.add_worktree(tmp_path / "wt", "aw/x", first)
    assert repo.head("refs/heads/aw/x") == later
    assert not (tmp_path / "wt").exists()


def test_a_failed_add_deletes_the_branch_it_made_unless_it_moved(
    repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = repo.head("HEAD")
    assert first is not None
    (tmp_path / "taken").mkdir()
    put(repo, "later")
    later = repo.commit(["later"], "sau")
    (tmp_path / "taken" / "file").write_bytes(b"x")
    with pytest.raises(GitError):
        repo.add_worktree(tmp_path / "taken", "aw/x", first)
    assert repo.branches("aw/*") == []
    assert (tmp_path / "taken" / "file").read_bytes() == b"x"

    real = Git._checked

    def moved_meanwhile(self: Git, args: Any) -> bytes:
        if args[0] == "worktree" and args[1] == "add":
            real(self, ("update-ref", "refs/heads/aw/x", later))
        return real(self, args)

    monkeypatch.setattr(Git, "_checked", moved_meanwhile)
    with pytest.raises(GitError):
        repo.add_worktree(tmp_path / "taken", "aw/x", first)
    assert repo.head("refs/heads/aw/x") == later


def test_add_worktree_needs_a_commit_to_start_from(repo: Git, tmp_path: Path) -> None:
    with pytest.raises(GitError):
        repo.add_worktree(tmp_path / "wt", "aw/x", "không-có")
    assert repo.branches("aw/*") == []


def test_worktrees_lists_paths_and_branches(repo: Git, tmp_path: Path) -> None:
    path = tmp_path / "việc một"
    repo.add_worktree(path, "aw/x", "HEAD")
    assert repo.worktrees() == [(repo.root.resolve(), "main"), (path.resolve(), "aw/x")]


# --- SP4b2: the version of a change, what changed between two commits ------------------------------


def commit_files(git: Git, files: Dict[str, bytes], message: str = "c") -> str:
    for path, data in files.items():
        put(git, path, data)
    return git.commit(sorted(files), message)


def test_change_version_ignores_docs_aw(repo: Git) -> None:
    first = commit_files(repo, {"src/a.py": b"a\n"})
    version = repo.change_version(first)
    second = commit_files(repo, {"docs/aw/x/state.json": b"{}\n"})
    assert repo.change_version(second) == version
    third = commit_files(repo, {"src/a.py": b"b\n"})
    assert repo.change_version(third) != version
    assert version.startswith("sha256:") and len(version) == len("sha256:") + 64


def test_changed_lists_add_modify_delete_with_odd_names(repo: Git) -> None:
    base = commit_files(repo, {"src/old.py": b"x\n", "src/gone.py": b"y\n"})
    (repo.root / "src/gone.py").unlink()
    put(repo, "src/old.py", b"z\n")
    put(repo, "src/b c.py", b"1\n")
    put(repo, "src/ủa.py", b"2\n")
    put(repo, "docs/aw/w/state.json", b"{}\n")
    head = repo.commit(["src/gone.py", "src/old.py", "src/b c.py", "src/ủa.py", "docs/aw/w/state.json"], "d")
    assert sorted(repo.changed(base, head)) == sorted(
        [("D", "src/gone.py"), ("M", "src/old.py"), ("A", "src/b c.py"), ("A", "src/ủa.py")]
    )
    # no base: every file is an addition (the engine's own directory left out)
    everything = dict((p, s) for s, p in repo.changed(None, head))
    assert everything["src/old.py"] == "A" and "docs/aw/w/state.json" not in everything


def test_added_lines_numbers_on_the_new_side(repo: Git) -> None:
    base = commit_files(repo, {"src/a.py": b"one\ntwo\nthree\n"})
    head = commit_files(repo, {"src/a.py": b"one\nTWO\nthree\nfour\n"})
    assert repo.added_lines(base, head, "src/a.py") == [(2, "TWO"), (4, "four")]
    assert repo.added_lines(None, head, "src/a.py") == [(1, "one"), (2, "TWO"), (3, "three"), (4, "four")]
    assert repo.added_lines(base, head, "src/missing.py") == []


# --- SP4c2: remote, ancestry, merge, push ----------------------------------------------------------


def with_origin(repo: Git, tmp_path: Path) -> Git:
    """`repo` gets an `origin` that is a bare repo; `main` is pushed."""
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    subprocess.run(["git", "-C", str(bare), "symbolic-ref", "HEAD", "refs/heads/main"], check=True)
    repo.run("remote", "add", "origin", str(bare))
    assert repo.push("refs/heads/main", "refs/heads/main") is None
    return Git(bare)


def test_fetch_without_origin_says_so(repo: Git) -> None:
    assert repo.has_origin() is False
    assert "origin" in (repo.fetch("main") or "")


def test_fetch_from_bare_origin(repo: Git, tmp_path: Path) -> None:
    with_origin(repo, tmp_path)
    assert repo.has_origin() is True
    assert repo.fetch("main") is None
    assert repo.head("refs/remotes/origin/main") == repo.head("main")


def test_fetch_branch_with_slash(repo: Git, tmp_path: Path) -> None:
    with_origin(repo, tmp_path)
    repo.run("branch", "release/1.2")
    assert repo.push("refs/heads/release/1.2", "refs/heads/release/1.2") is None
    assert repo.fetch("release/1.2") is None
    assert repo.head("refs/remotes/origin/release/1.2") == repo.head("main")


def test_fetch_missing_branch_returns_text(repo: Git, tmp_path: Path) -> None:
    with_origin(repo, tmp_path)
    assert repo.fetch("không-có") is not None


def test_is_ancestor_and_parents(repo: Git) -> None:
    first = repo.head("HEAD")
    assert first is not None
    second = commit_files(repo, {"a.txt": b"1\n"})
    assert repo.is_ancestor(first, second) and not repo.is_ancestor(second, first)
    assert repo.parents(second) == [first]
    assert repo.parents(first) == []


def test_first_parent_since_stops_at_base(repo: Git) -> None:
    base = repo.head("HEAD")
    c1 = commit_files(repo, {"a.txt": b"1\n"})
    c2 = commit_files(repo, {"a.txt": b"2\n"})
    assert repo.first_parent_since(c2, base) == [c2, c1]
    assert repo.first_parent_since(c2, None)[:2] == [c2, c1] and len(repo.first_parent_since(c2, None)) == 3


def test_blob_and_author(repo: Git) -> None:
    c = commit_files(repo, {"a.txt": b"1\n"})
    found = repo.blob(c, "a.txt")
    assert found is not None and found[0] == "100644" and len(found[1]) == 40
    assert repo.blob(c, "không.txt") is None
    assert repo.author(c) == ("Người Thử", "thu@example.invalid")


def diverge(repo: Git, mine: Dict[str, bytes], theirs: Dict[str, bytes]) -> None:
    """`main` gets `theirs`, branch `work` (checked out) gets `mine`, both from the same commit."""
    repo.run("checkout", "-q", "-b", "work")
    commit_files(repo, mine, "mine")
    repo.run("checkout", "-q", "main")
    commit_files(repo, theirs, "theirs")
    repo.run("checkout", "-q", "work")


def test_merge_clean_makes_merge_commit(repo: Git) -> None:
    diverge(repo, {"a.txt": b"a\n"}, {"b.txt": b"b\n"})
    assert repo.merge("refs/heads/main") == []
    head = repo.head("HEAD")
    assert head is not None and len(repo.parents(head)) == 2
    assert repo.merging() is False


def test_merge_conflict_lists_files_and_leaves_merge_head(repo: Git) -> None:
    diverge(repo, {"README.md": b"mine\n"}, {"README.md": b"theirs\n"})
    assert repo.merge("refs/heads/main") == ["README.md"]
    assert repo.merging() is True
    assert repo.unmerged() == ["README.md"]


def test_unmerged_then_commit(repo: Git) -> None:
    diverge(repo, {"README.md": b"mine\n"}, {"README.md": b"theirs\n"})
    repo.merge("refs/heads/main")
    put(repo, "README.md", b"both\n")
    repo.run("add", "--", "README.md")
    assert repo.unmerged() == []
    commit = repo.merge_commit("aw: sync")
    assert len(repo.parents(commit)) == 2 and repo.merging() is False


def test_merge_abort(repo: Git) -> None:
    diverge(repo, {"README.md": b"mine\n"}, {"README.md": b"theirs\n"})
    before = repo.head("HEAD")
    repo.merge("refs/heads/main")
    repo.merge_abort()
    assert repo.merging() is False and repo.head("HEAD") == before and repo.dirty() == []


def test_push_rejected_non_fast_forward_returns_text(repo: Git, tmp_path: Path) -> None:
    with_origin(repo, tmp_path)
    other = copy_clone(tmp_path, "other")
    commit_files(other, {"x.txt": b"x\n"})
    assert other.push("refs/heads/main", "refs/heads/main") is None
    commit_files(repo, {"y.txt": b"y\n"})
    said = repo.push("refs/heads/main", "refs/heads/main")
    assert said is not None and "git" in said


def copy_clone(tmp_path: Path, name: str) -> Git:
    subprocess.run(["git", "clone", "-q", str(tmp_path / "origin.git"), str(tmp_path / name)], check=True)
    git = Git(tmp_path / name)
    git.run("config", "user.name", "Người Khác")
    git.run("config", "user.email", "khac@example.invalid")
    return git


# --- SP25: what the engine asks before it pushes a branch ------------------------------------------


def test_push_url(repo: Git, tmp_path: Path) -> None:
    assert repo.push_url() is None
    with_origin(repo, tmp_path)
    assert repo.push_url() == str(tmp_path / "origin.git")
    repo.run("config", "remote.origin.pushurl", "git@example.invalid:o/r.git")
    assert repo.push_url() == "git@example.invalid:o/r.git" and repo.fetch_url() == str(tmp_path / "origin.git")
    repo.run("config", "--add", "remote.origin.pushurl", "git@example.invalid:o/bak.git")
    assert repo.push_urls() == ["git@example.invalid:o/r.git", "git@example.invalid:o/bak.git"]


def test_a_push_sends_nothing_else(repo: Git, tmp_path: Path) -> None:
    """Whatever the config of the person adds to a push."""
    with_origin(repo, tmp_path)
    repo.run("config", "push.followTags", "true")
    repo.run("config", "push.recurseSubmodules", "only")  # would send the submodules and not the branch
    repo.run("tag", "-a", "v9", "-m", "thử")
    repo.run("branch", "aw/x")
    assert repo.push("refs/heads/aw/x", "refs/heads/aw/x") is None
    there = Git(tmp_path / "origin.git")
    assert there.head("refs/heads/aw/x") == repo.head("main") and there.run("tag", "--list") == ""


def test_remote_head(repo: Git, tmp_path: Path) -> None:
    with_origin(repo, tmp_path)
    repo.run("branch", "aw/x")
    assert repo.remote_head("aw/x") == (None, None)
    assert repo.push("refs/heads/aw/x", "refs/heads/aw/x") is None
    # another branch whose name ends the same way is not it
    repo.run("push", "-q", "origin", "main:refs/heads/khac/aw/y")
    assert repo.remote_head("aw/x") == (repo.head("main"), None)
    assert repo.remote_head("aw/y") == (None, None)
    # what is read from may be behind what is pushed to
    repo.run("clone", "-q", "--bare", str(tmp_path / "origin.git"), str(tmp_path / "gương.git"))
    repo.run("config", "remote.origin.url", str(tmp_path / "gương.git"))
    repo.run("config", "remote.origin.pushurl", str(tmp_path / "origin.git"))
    repo.run("commit", "-q", "--allow-empty", "-m", "nữa")
    assert repo.push("refs/heads/main", "refs/heads/aw/x") is None
    assert repo.remote_head("aw/x") == (repo.head("main"), None)
    repo.run("config", "--unset", "remote.origin.pushurl")
    repo.run("config", "remote.origin.url", str(tmp_path / "khong-co.git"))
    found, why = repo.remote_head("aw/x")
    assert found is None and why is not None and "git ls-remote" in why


def test_new_blobs_see_what_was_added_then_removed(repo: Git, tmp_path: Path) -> None:
    commit_files(repo, {"c.txt": b"1\n2\n3\n", "old.txt": b"a\n"})
    with_origin(repo, tmp_path)
    assert repo.fetch("main") is None
    repo.run("checkout", "-q", "-b", "aw/x")
    first = commit_files(repo, {"k b.py": b"KEY\n"})
    (repo.root / "k b.py").unlink()
    repo.commit(["k b.py"], "bỏ")
    mine = commit_files(repo, {"c.txt": b"1\nmine\n3\n"})
    # the target goes on, and is merged with one conflict settled by hand
    repo.run("checkout", "-q", "main")
    commit_files(repo, {"c.txt": b"1\ntheirs\n3\n", "target.txt": b"t\n"})
    assert repo.push("refs/heads/main", "refs/heads/main") is None and repo.fetch("main") is None
    repo.run("checkout", "-q", "aw/x")
    assert repo.merge("main") == ["c.txt"]
    put(repo, "c.txt", b"1\nby hand\n3\n")
    repo.add(["c.txt"])
    merged = repo.merge_commit("gộp")

    found = repo.new_blobs(merged)
    assert [(commit, path) for commit, path, _ in found] == [(merged, "c.txt"), (mine, "c.txt"), (first, "k b.py")]
    assert [repo.blob_bytes(blob) for _, _, blob in found] == [b"1\nby hand\n3\n", b"1\nmine\n3\n", b"KEY\n"]
    # once pushed, nothing of it is new
    assert repo.push("refs/heads/aw/x", "refs/heads/aw/x") is None and repo.fetch("aw/x") is None
    assert repo.new_blobs(merged) == []


def test_the_hook_of_the_repo_is_seen_though_the_engine_turns_it_off(repo: Git, tmp_path: Path) -> None:
    assert repo.has_pre_push() is False
    hook(repo, "pre-push", "exit 0")
    assert repo.has_pre_push() is True
    tree = tmp_path / "cây"
    repo.add_worktree(tree, "aw/w", "main")
    assert Git(tree).has_pre_push() is True  # a worktree shares the hooks
    if os.name != "nt":
        os.chmod(repo.root / ".git" / "hooks" / "pre-push", 0o644)
        assert repo.has_pre_push() is False  # git does not run it either
    (repo.root / ".git" / "hooks" / "pre-push").unlink()

    put(repo, "tools/hooks/pre-push", b"#!/bin/sh\n")
    os.chmod(repo.root / "tools" / "hooks" / "pre-push", 0o755)
    assert repo.has_pre_push() is False
    repo.run("config", "core.hooksPath", "tools/hooks")  # relative: to the top of the tree
    assert repo.has_pre_push() is True
    repo.run("config", "core.hooksPath", "tools/none")
    assert repo.has_pre_push() is False


def test_a_hook_defined_in_config_counts(repo: Git) -> None:
    repo.run("config", "hook.kiem.command", "true")
    repo.run("config", "hook.kiem.event", "pre-commit")
    assert repo.has_pre_push() is False
    repo.run("config", "--add", "hook.kiem.event", "pre-push")
    assert repo.has_pre_push() is True


def test_a_config_that_cannot_be_read_counts_as_a_hook(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    real = Git._call

    def old_git(self: Git, args: Any) -> Any:  # before 2.26 there is no `--show-scope`
        done = real(self, args)
        if "--show-scope" in args:
            done.returncode = 129
        return done

    monkeypatch.setattr(Git, "_call", old_git)
    assert repo.has_pre_push() is True


def test_lfs_files(repo: Git) -> None:
    base = repo.head("main")
    head = commit_files(repo, {"a.txt": b"1\n"})
    assert repo.lfs_files(base, head) == [] and repo.lfs_files(None, head) == []
    head = commit_files(repo, {".gitattributes": b"*.bin filter=lfs diff=lfs merge=lfs -text\n", "to b.bin": b"x\n"})
    assert repo.lfs_files(base, head) == ["to b.bin"]
    assert repo.lfs_files(None, head) == ["to b.bin"]
    assert repo.lfs_files(head, commit_files(repo, {"a.txt": b"2\n"})) == []
