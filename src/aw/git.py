"""Spec SP4a §5.1: every git operation of the engine goes through here.

No repo hook and no fsmonitor program runs under these calls: the engine runs only declared commands
and git (spec SP3b §5.9), and a hook script in the repo is a file the agent can edit.

Paths given to and returned by `Git` are relative to the top of the working tree, use `/`, and are
taken literally (no glob, no pathspec magic).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import List, Optional, Sequence, Tuple

# inherited from a hook or a shell, any of these would point git away from `root`
_REDIRECTS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_NAMESPACE",
    "GIT_PREFIX",
)
_ENGINE_DIR = ".aw/"


class GitError(Exception):
    """git could not run, or refused."""


def _settings() -> List[str]:
    """The `-c` options of every invocation; they win over any config file."""
    if not sys.executable:  # an empty hooksPath would send git looking for hooks in `/`
        raise GitError("không chạy được git: không biết đường dẫn trình thông dịch Python để tắt hook")
    # hooksPath is this interpreter: a regular file on every OS, so no hook can exist "inside" it and
    # nobody can create one (unlike a directory name, or `/dev/null` as Windows would read it)
    settings = ("core.quotepath=off", "core.hooksPath=" + sys.executable, "core.fsmonitor=false")
    return [arg for setting in settings for arg in ("-c", setting)]


def _literal(paths: Sequence[str]) -> List[str]:
    # per path rather than --literal-pathspecs, so that callers of `run` keep ordinary pathspecs
    return [":(top,literal)" + p for p in paths]


class Git:
    def __init__(self, root: Path) -> None:
        """`root` is the top of a working tree."""
        self.root = Path(root)

    def run(self, *args: str) -> str:
        """The standard output of `git <args>`; bytes that are not UTF-8 survive as surrogates."""
        return self._checked(args).decode("utf-8", "surrogateescape")

    def _call(self, args: Sequence[str]) -> "subprocess.CompletedProcess[bytes]":
        env = {k: v for k, v in os.environ.items() if k not in _REDIRECTS}
        try:
            return subprocess.run(
                ["git", *_settings(), *args],
                cwd=str(self.root),
                env=env,
                stdin=subprocess.DEVNULL,  # git must not eat what the person is about to type
                capture_output=True,
            )
        except OSError as e:
            raise GitError("không chạy được git ở %s: %s" % (self.root, e)) from e

    def _failure(self, args: Sequence[str], proc: "subprocess.CompletedProcess[bytes]") -> GitError:
        said = (proc.stderr.strip() or proc.stdout.strip()).decode("utf-8", "replace")
        return GitError("git %s lỗi (mã %d): %s" % (args[0], proc.returncode, said))

    def _checked(self, args: Sequence[str]) -> bytes:
        proc = self._call(args)
        if proc.returncode != 0:
            raise self._failure(args, proc)
        return proc.stdout

    def _names(self, *args: str) -> List[str]:
        """The entries of a `-z` listing."""
        return [name for name in self.run(*args).split("\0") if name]

    def head(self, ref: str) -> Optional[str]:
        """The commit `ref` points at; None when there is no such commit (an unborn HEAD included)."""
        if ref.startswith("-"):
            return None
        args = ("rev-parse", "--verify", "--quiet", ref + "^{commit}")
        proc = self._call(args)
        if proc.returncode == 1:
            return None
        if proc.returncode != 0:
            raise self._failure(args, proc)
        return proc.stdout.decode("ascii").strip()

    def show(self, ref: str, path: str) -> Optional[bytes]:
        """The stored bytes of the file at `ref` (no end-of-line conversion); None when there is none."""
        commit = self.head(ref)
        if commit is None or not path:
            return None
        for entry in self._names("ls-tree", "-z", "--full-tree", commit, "--", path):
            meta, name = entry.split("\t", 1)
            _, kind, blob = meta.split(" ")
            if name == path and kind == "blob":
                return self._checked(("cat-file", "blob", blob))
        return None

    def ls(self, ref: str, prefix: str) -> List[str]:
        """The files at `ref` under the directory (or at the file) `prefix`; `""` means all of them."""
        commit = self.head(ref)
        if commit is None:
            return []
        only = ["--", prefix] if prefix else []
        return sorted(self._names("ls-tree", "-r", "-z", "--name-only", "--full-tree", commit, *only))

    def branches(self, pattern: str) -> List[str]:
        """Local branches matching `pattern` (such as `aw/*`), without `refs/heads/`."""
        refs = self.run("for-each-ref", "--format=%(refname)", "refs/heads/" + pattern)
        return sorted(line[len("refs/heads/") :] for line in refs.splitlines())

    def dirty(self) -> List[str]:
        """Changed or untracked files, the engine's `.aw/` left out; a rename counts as both its paths."""
        entries = self._names("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames")
        paths = {entry[3:] for entry in entries}  # "XY path"
        return sorted(p for p in paths if not p.startswith(_ENGINE_DIR))

    def commit(self, paths: Sequence[str], message: str) -> str:
        """Commit the working tree state of exactly these files; whatever else is staged stays staged.

        A named file is committed even if it is ignored; a deleted one is committed as deleted.
        """
        # with no path, `git commit` would take the whole index
        if not paths or not all(paths):
            raise GitError("không commit được: phải nêu từng file")
        named = [PurePosixPath(p).as_posix() for p in paths]
        for p in named:
            if p == "." or ((self.root / p).is_dir() and not (self.root / p).is_symlink()):
                raise GitError("không commit được: %s là thư mục, phải nêu từng file" % p)
        tracked = set(self._names("ls-files", "-z", "--full-name", "--", *_literal(named)))
        under = sorted(tracked.difference(named))
        if under:
            raise GitError("không commit được: đường dẫn nêu ra gồm cả %s, phải nêu từng file" % under[0])
        new = [p for p in named if p not in tracked and os.path.lexists(self.root / p)]
        if new:
            self._checked(("add", "--force", "--", *_literal(new)))
        try:
            self._checked(("commit", "--quiet", "--only", "-m", message, "--", *_literal(named)))
        except GitError:
            if new:  # a failed commit leaves the index as it found it
                self._checked(("rm", "--cached", "--quiet", "--force", "--", *_literal(new)))
            raise
        return self._checked(("rev-parse", "--verify", "HEAD")).decode("ascii").strip()

    def user(self) -> Optional[Tuple[str, str]]:
        """Name and email from git config; None unless both are set."""
        found = []
        for key in ("user.name", "user.email"):
            args = ("config", "--get", key)
            proc = self._call(args)
            if proc.returncode not in (0, 1):  # 1: not set
                raise self._failure(args, proc)
            found.append(proc.stdout.decode("utf-8", "replace").strip())
        name, email = found
        return (name, email) if name and email else None

    def add_worktree(self, path: Path, branch: str, start: str) -> None:
        """A new worktree at `path`, on the new branch `branch` made at `start`."""
        self._checked(("worktree", "add", "--quiet", "--no-track", "-b", branch, "--", str(path), start))

    def exclude(self, pattern: str) -> None:
        """Add `pattern` once to `info/exclude`, which all worktrees of the repo share."""
        common = self.run("rev-parse", "--git-common-dir").rstrip("\r\n")
        target = self.root / common / "info" / "exclude"
        line = pattern.encode("utf-8")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            old = target.read_bytes() if target.exists() else b""
            if line in old.splitlines():
                return
            if old and not old.endswith(b"\n"):
                old += b"\n"
            target.write_bytes(old + line + b"\n")
        except OSError as e:
            raise GitError("không ghi được %s: %s" % (target, e)) from e
