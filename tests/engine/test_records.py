"""The records branch (SP4c2 Task 7)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from aw import records
from aw.console import Refused
from aw.git import Git, GitError

from .test_git import copy_clone, with_origin

WORK = "2026-12-07-x"
FILE = "delivery-result.md"
REMOTE = "refs/remotes/origin/aw-records"
LOCAL = "refs/heads/aw-records"


@pytest.fixture
def origin(repo: Git, tmp_path: Path) -> Git:
    with_origin(repo, tmp_path)
    return repo


def files_at(git: Git, ref: str) -> Any:
    head = git.head(ref)
    assert head is not None
    return git.ls(head, "")


def test_creates_orphan_branch_first_time(origin: Git, tmp_path: Path) -> None:
    assert records.write(origin, WORK, {FILE: "# Delivery result\n"}, "aw: xong") is None
    head = origin.head(LOCAL)
    assert head is not None and origin.parents(head) == []
    assert files_at(origin, LOCAL) == ["docs/aw/%s/%s" % (WORK, FILE)]  # nothing of `main` is on it
    assert records.pushed(origin, WORK, FILE) is True and records.read(origin, WORK, FILE) == "# Delivery result\n"
    bare = Git(tmp_path / "origin.git")
    assert bare.head(LOCAL) == head


def test_writes_on_top_of_origin_branch(origin: Git, tmp_path: Path) -> None:
    other = copy_clone(tmp_path, "other")
    assert records.write(other, "2026-12-06-khác", {FILE: "một\n"}, "aw: khác") is None
    assert records.write(origin, WORK, {FILE: "hai\n"}, "aw: xong") is None
    assert origin.head(LOCAL) is not None
    assert sorted(files_at(origin, LOCAL)) == ["docs/aw/2026-12-06-khác/" + FILE, "docs/aw/%s/%s" % (WORK, FILE)]
    assert len(origin.parents(origin.head(LOCAL) or "")) == 1


def test_retries_once_after_rejected_push(origin: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert records.write(origin, WORK, {FILE: "một\n"}, "aw: một") is None
    other = copy_clone(tmp_path, "other")
    real = Git.push
    calls: list[int] = []

    def racing(self: Git, local: str, remote: str, timeout: int = 120) -> Any:
        if not calls:
            calls.append(1)
            assert records.write(other, "2026-12-06-khác", {FILE: "người khác\n"}, "aw: khác") is None
        return real(self, local, remote, timeout)

    monkeypatch.setattr(Git, "push", racing)
    assert records.write(origin, WORK, {"phụ.md": "hai\n"}, "aw: hai") is None
    assert records.pushed(origin, "2026-12-06-khác", FILE) and records.pushed(origin, WORK, "phụ.md")


def test_push_fails_keeps_local_commit_and_says_why(origin: Git) -> None:
    origin.run("remote", "set-url", "origin", "/không/có/repo.git")
    said = records.write(origin, WORK, {FILE: "một\n"}, "aw: xong")
    assert said is not None and "git" in said
    assert records.read(origin, WORK, FILE) == "một\n" and records.pushed(origin, WORK, FILE) is False


def test_without_origin_keeps_local_commit(repo: Git) -> None:
    said = records.write(repo, WORK, {FILE: "một\n"}, "aw: xong")
    assert said is not None and "origin" in said and records.read(repo, WORK, FILE) == "một\n"


def test_temp_worktree_removed_on_error(origin: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(self: Git, paths: Any, message: str) -> str:
        raise GitError("hỏng")

    monkeypatch.setattr(Git, "commit", boom)
    assert records.write(origin, WORK, {FILE: "một\n"}, "aw: xong") == "hỏng"
    assert [w for w, _ in origin.worktrees()] == [origin.root.resolve()]
    assert not (origin.root / ".aw" / "records" / WORK).exists()


def test_refuses_secret_in_file(origin: Git) -> None:
    secret = "-----BEGIN RSA PRIVATE KEY-----"
    said = records.write(origin, WORK, {FILE: secret + "\n"}, "aw: xong")
    assert said is not None and secret not in said and origin.head(LOCAL) is None


def test_work_tree_untouched(origin: Git) -> None:
    before = origin.head("HEAD")
    assert records.write(origin, WORK, {FILE: "một\n"}, "aw: xong") is None
    assert origin.head("HEAD") == before and origin.dirty() == [] and not (origin.root / "docs").exists()
    assert subprocess.run(["git", "-C", str(origin.root), "branch", "--show-current"], capture_output=True, text=True).stdout.strip() == "main"


def test_same_files_again_after_failed_push_makes_no_empty_commit(origin: Git) -> None:
    origin.run("remote", "set-url", "origin", "/không/có/repo.git")
    assert records.write(origin, WORK, {FILE: "một\n"}, "aw: xong") is not None
    first = origin.head(LOCAL)
    assert records.write(origin, WORK, {FILE: "một\n"}, "aw: xong") is not None
    assert origin.head(LOCAL) == first


def test_what_a_failed_push_left_here_goes_with_the_next_one(origin: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """SP10c: someone else wrote in between, so the next commit goes on from theirs; a file only this machine has goes too."""
    monkeypatch.setattr(Git, "push", lambda self, local, remote, timeout=120: "mạng đứt")
    assert records.write(origin, WORK, {FILE: "một\n"}, "một") == "mạng đứt"
    monkeypatch.undo()
    assert records.write(copy_clone(tmp_path, "other"), "2026-12-06-khác", {FILE: "người khác\n"}, "khác") is None
    assert records.write(origin, "2026-12-08-y", {FILE: "hai\n"}, "hai") is None
    assert [records.pushed(origin, name, FILE) for name in (WORK, "2026-12-06-khác", "2026-12-08-y")] == [True, True, True]


def test_an_update_is_asked_again_on_what_the_other_wrote(origin: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    other = copy_clone(tmp_path, "other")
    real = Git.push
    seen: list[Any] = []

    def line(old: Any) -> str:
        seen.append(old)
        return (old or "") + "mình\n"

    def racing(self: Git, local: str, remote: str, timeout: int = 120) -> Any:
        if len(seen) == 1:
            seen.append("đua")
            assert records.update(other, "aw/x.txt", lambda old: (old or "") + "họ\n", "họ") is None
        return real(self, local, remote, timeout)

    monkeypatch.setattr(Git, "push", racing)
    assert records.update(origin, "aw/x.txt", line, "mình") is None
    assert seen == [None, "đua", "họ\n"] and records.text(origin, "aw/x.txt") == "họ\nmình\n"


def test_an_update_that_is_refused_writes_nothing(origin: Git) -> None:
    def no(old: Any) -> str:
        raise Refused("không")

    with pytest.raises(Refused):
        records.update(origin, "aw/x.txt", no, "x")
    assert origin.head(LOCAL) is None and records.text(origin, "aw/x.txt") is None


def test_a_newer_version_that_did_not_get_to_origin_is_not_pushed(origin: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fix pass: `pushed` meant "a file of that name is on origin", so a second write that failed to push counted."""
    assert records.write(origin, WORK, {FILE: "a\n"}, "một") is None
    monkeypatch.setattr(Git, "push", lambda self, local, remote, timeout=120: "mạng đứt")
    assert records.write(origin, WORK, {FILE: "b\n"}, "hai") == "mạng đứt"
    assert records.pushed(origin, WORK, FILE, fetch=False) is False
    monkeypatch.undo()
    assert records.write(origin, WORK, {FILE: "b\n"}, "hai") is None
    assert records.pushed(origin, WORK, FILE) is True
