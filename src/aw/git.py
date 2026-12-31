"""Spec SP4a §5.1: every git operation of the engine goes through here.

No hook (a script or one defined in config) and no fsmonitor program runs under these calls: the
engine runs only declared commands and git (spec SP3b §5.9), and a hook in the repo is something the
agent can edit. Replace refs are ignored: a commit holds what it holds.
Accepted limit (git >= 2.54): a hook seen only by a child git (conditional include) or set in a
submodule's own config may still run; both need editing git config, which can already run filter drivers.
The hooks listing (the `git config --get-regexp` of every call) is cached per `Git` until a watched
config file changes (D-162); a hook added to a file the stamps do not watch — an `include`d file, say —
stays out of the switch-off until the next watched write, and the blanket switches cover it on newer git.

Paths given to and returned by `Git` are relative to the top of the working tree, use `/`, and are
taken literally (no glob, no pathspec magic).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from contextlib import contextmanager, suppress
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

from aw.text import digest

# inherited from a hook or a shell, these would point git away from `root`, change how it reads
# paths, or make `git config` read one other file
_DROPPED = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_NAMESPACE",
    "GIT_PREFIX",
    "GIT_LITERAL_PATHSPECS",
    "GIT_GLOB_PATHSPECS",
    "GIT_NOGLOB_PATHSPECS",
    "GIT_ICASE_PATHSPECS",
    "GIT_CONFIG",
)
_ENGINE_DIR = ".aw/"
# githooks(5)
_HOOK_EVENTS = """
    applypatch-msg pre-applypatch post-applypatch pre-commit pre-merge-commit prepare-commit-msg commit-msg
    post-commit pre-rebase post-checkout post-merge pre-push pre-receive update proc-receive post-receive
    post-update reference-transaction push-to-checkout pre-auto-gc post-rewrite sendemail-validate
    fsmonitor-watchman p4-changelist p4-prepare-changelist p4-post-changelist p4-pre-submit post-index-change
""".split()
_FALSE_VARIABLE = "AW_GIT_FALSE"
FETCH_TIMEOUT = 120  # seconds for one command that talks to a remote
_OBJECT_ID = re.compile(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}")
_PSEUDO_REF = re.compile(r"@|[A-Z_]*HEAD")
_REF_SUFFIX = re.compile(r"[~^:]")
_HUNK = re.compile(r"@@ -[0-9]+(?:,[0-9]+)? \+([0-9]+)(?:,[0-9]+)? @@")


def _own(path: str) -> bool:
    """A file of the engine's own records, not part of a change."""
    return path.startswith("docs/aw/")


class GitError(Exception):
    """git could not run, or refused."""


@lru_cache(maxsize=None)
def _program() -> str:
    """The absolute path of git, looked up once.

    Only absolute `PATH` entries count: Windows would otherwise run a `git.exe` lying in the current
    directory, which in a repo is a file anyone working there can create.
    """
    name = "git.exe" if os.name == "nt" else "git"
    for entry in os.environ.get("PATH", os.defpath).split(os.pathsep):
        if os.name == "nt":
            entry = entry.strip('"')
            if not os.path.splitdrive(entry)[0]:  # `\dir` is relative to the current drive
                continue
        candidate = os.path.join(entry, name)
        if os.path.isabs(entry) and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    raise GitError("không tìm thấy git trong các thư mục tuyệt đối của PATH")


def _settings() -> List[str]:
    """The options of every invocation; they win over any config file."""
    if not sys.executable:  # an empty hooksPath would send git looking for hooks in `/`
        raise GitError("không chạy được git: không biết đường dẫn trình thông dịch Python để tắt hook")
    # hooksPath is this interpreter: a regular file on every OS, so no hook can exist "inside" it and
    # nobody can create one (unlike a directory name, or `/dev/null` as Windows would read it)
    settings = [
        "core.quotepath=off",
        "core.hooksPath=" + sys.executable,
        "core.fsmonitor=false",
        "gc.auto=0",
        "maintenance.auto=false",
    ]
    # hooks defined in config, by event (git >= 2.55; older ones ignore this): a second net under
    # the switching off by name, for a hook that the listing did not see
    settings += ["hook.%s.enabled=false" % event for event in _HOOK_EVENTS]
    return ["--no-replace-objects", *(arg for setting in settings for arg in ("-c", setting))]


def _switch_off(hook: str) -> List[str]:
    key = "hook.%s.enabled" % hook
    if "=" in hook:  # `-c` cuts at the first `=`, `--config-env` at the last
        return ["--config-env=%s=%s" % (key, _FALSE_VARIABLE)]
    return ["-c", key + "=false"]


def _literal(paths: Sequence[str]) -> List[str]:
    # per path rather than --literal-pathspecs, so that callers of `run` keep ordinary pathspecs
    return [":(top,literal)" + p for p in paths]


class Git:
    def __init__(self, root: Path) -> None:
        """`root` is the top of a working tree."""
        self.root = Path(root)
        # (D-162) the hooks listing is cached until one of the config files it reads changes; see `_hooks_off_now`
        self._hooks_off: Optional[Tuple[Tuple[Tuple[int, int], ...], List[str]]] = None
        # what `show` read, by (commit, path): a commit id always names the same content, so it can be kept
        self._shown: Dict[Tuple[str, str], Optional[bytes]] = {}
        self._heads: Optional[Dict[str, Optional[str]]] = None  # set only inside `frozen()`

    def run(self, *args: str) -> str:
        """The standard output of `git <args>`; bytes that are not UTF-8 survive as surrogates."""
        return self._checked(args).decode("utf-8", "surrogateescape")

    def _common(self) -> Path:
        """The common git directory: `.git` itself, or the one a linked worktree points at."""
        dot_git = self.root / ".git"
        if not dot_git.is_file():
            return dot_git
        with suppress(OSError, ValueError):
            said = dot_git.read_text(encoding="utf-8", errors="surrogateescape").strip()
            gitdir = Path(said.split("gitdir:", 1)[1].strip())
            if not gitdir.is_absolute():
                gitdir = self.root / gitdir
            said = (gitdir / "commondir").read_text(encoding="utf-8", errors="surrogateescape").strip()
            common = Path(said)
            if common.is_absolute():
                return common
            return (gitdir / common).resolve()
        return dot_git  # on any doubt the ordinary place: the listing runs as it always did

    @staticmethod
    def _stamp(path: Path) -> Tuple[int, int]:
        """mtime and size of `path`, or `(0, 0)` when it is missing (creating it changes the stamp)."""
        with suppress(OSError):
            st = path.stat()
            return (st.st_mtime_ns, st.st_size)
        return (0, 0)

    def _config_files(self) -> List[Path]:
        """The config files the hooks listing reads: the common one, the worktree's own one, the global
        ones. An `include`d file is not watched (an accepted limit, like the listing's own blind spots);
        writing the watched ones — what `git config` does — re-lists."""
        files = [self._common() / "config", self._common() / "config.worktree"]
        global_ = os.environ.get("GIT_CONFIG_GLOBAL")
        if global_:
            files.append(Path(global_))
        else:
            home = Path.home()
            files += [home / ".gitconfig", Path(os.environ.get("XDG_CONFIG_HOME", str(home / ".config"))) / "git" / "config"]
        return files

    def _hooks_off_now(self) -> List[str]:
        """What `_configured_hooks_off` answers as of now, cached until a config file changes (D-162).

        The listing is one of the two spawns of every git call, and on a busy tree half of all of them;
        it is the same until a watched file changes, which `git config` does on every write. A hook added
        to a file the stamps do not watch stays out until the next write or a new `Git`."""
        key = tuple(self._stamp(path) for path in self._config_files())
        cached = self._hooks_off
        if cached is not None and cached[0] == key:
            return cached[1]
        options = self._configured_hooks_off()
        self._hooks_off = (key, options)
        return options

    def _spawn(
        self, options: Sequence[str], args: Sequence[str], timeout: Optional[int] = None, prompt: bool = True
    ) -> "subprocess.CompletedProcess[bytes]":
        env = {k: v for k, v in os.environ.items() if k not in _DROPPED}
        env[_FALSE_VARIABLE] = "false"
        if not prompt:
            env["GIT_TERMINAL_PROMPT"] = "0"
            env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")  # a key that needs a passphrase fails, it does not ask
        try:
            return subprocess.run(
                [_program(), *_settings(), *options, *args],
                cwd=str(self.root),
                env=env,
                stdin=subprocess.DEVNULL,  # git must not eat what the person is about to type
                capture_output=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as e:
            raise GitError("git %s quá %d giây nên bị dừng" % (args[0], e.timeout)) from e
        except OSError as e:
            raise GitError("không chạy được git ở %s: %s" % (self.root, e)) from e

    def _call(self, args: Sequence[str]) -> "subprocess.CompletedProcess[bytes]":
        return self._spawn(self._hooks_off_now(), args)

    def _configured_hooks_off(self) -> List[str]:
        """Switch off, by name, every hook the config defines now."""
        args = ("config", "-z", "--name-only", "--get-regexp", r"^hook\..*\.(command|event)$")
        proc = self._spawn((), args)
        if proc.returncode not in (0, 1):  # 1: none
            raise self._failure(args, proc)
        keys = proc.stdout.decode("utf-8", "surrogateescape").split("\0")
        names = {key[len("hook.") : key.rfind(".")] for key in keys if key}
        return [option for name in sorted(names) for option in _switch_off(name)]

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

    def _full_name(self, ref: str) -> str:
        """`ref` with a leading branch name spelled out, so that no tag or `refs/<name>` shadows it."""
        if "@{" in ref:  # `@{u}` and `@{push}` take a branch's short name only
            return ref
        suffix = _REF_SUFFIX.search(ref)
        name = ref[: suffix.start()] if suffix else ref
        if not name or name.startswith("refs/") or _OBJECT_ID.fullmatch(name) or _PSEUDO_REF.fullmatch(name):
            return ref
        args = ("show-ref", "--verify", "--quiet", "refs/heads/" + name)
        proc = self._call(args)
        if proc.returncode == 1:  # no such branch
            return ref
        if proc.returncode != 0:
            raise self._failure(args, proc)
        return "refs/heads/" + ref

    def head(self, ref: str) -> Optional[str]:
        """The commit `ref` points at; None when there is no such commit (an unborn HEAD included)."""
        if ref.startswith("-"):
            return None
        if self._heads is None:
            return self._resolve(ref)
        if ref not in self._heads:
            self._heads[ref] = self._resolve(ref)
        return self._heads[ref]

    @contextmanager
    def frozen(self) -> Iterator[None]:
        """For a block that moves no ref: each ref is resolved once inside it. Nested blocks share the set."""
        if self._heads is not None:
            yield
            return
        self._heads = {}
        try:
            yield
        finally:
            self._heads = None

    def _resolve(self, ref: str) -> Optional[str]:
        args = ("rev-parse", "--verify", "--quiet", self._full_name(ref) + "^{commit}")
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
        if (commit, path) not in self._shown:
            self._shown[(commit, path)] = self._blob_at(commit, path)
        return self._shown[(commit, path)]

    def _blob_at(self, commit: str, path: str) -> Optional[bytes]:
        # the usual case in one call: `<commit>:<path>` names a blob. Anything else (a directory, a submodule,
        # no such path) fails here and is looked up in the listing of the commit, which says what it is.
        found = self._call(("cat-file", "blob", "%s:%s" % (commit, path)))
        if found.returncode == 0:
            return found.stdout
        for entry in self._names("ls-tree", "-z", "--full-tree", commit, "--", *_literal([path])):
            meta, name = entry.split("\t", 1)
            _, kind, blob = meta.split(" ")
            if name == path and kind == "blob":
                return self._checked(("cat-file", "blob", blob))
        return None

    def tree(self, commit: str, path: str) -> Optional[str]:
        """The id of the directory `path` in `commit` (a full commit id); None when it is no directory there."""
        for entry in self._names("ls-tree", "-z", "--full-tree", commit, "--", *_literal([path])):
            meta, name = entry.split("\t", 1)
            _, kind, oid = meta.split(" ")
            if name == path and kind == "tree":
                return oid
        return None

    def ls(self, ref: str, prefix: str) -> List[str]:
        """The files at `ref` under the directory (or at the file) `prefix`; `""` means all of them."""
        commit = self.head(ref)
        if commit is None:
            return []
        only = ["--", *_literal([prefix])] if prefix else []
        return sorted(self._names("ls-tree", "-r", "-z", "--name-only", "--full-tree", commit, *only))

    def change_version(self, commit: str) -> str:
        """The version of the change at `commit` (spec SP4b2 §5.1): a digest of its tree without `docs/aw/`,
        so that saving an artifact or a mark does not change it."""
        entries = [e for e in self._names("ls-tree", "-r", "-z", "--full-tree", commit) if not _own(e.split("\t", 1)[1])]
        return digest("".join(e + "\n" for e in sorted(entries)))

    def changed(self, base: Optional[str], commit: str) -> List[Tuple[str, str]]:
        """`(A|M|D, path)` for each file that `commit` changed from `base`, `docs/aw/` left out; every file
        of `commit` is an `A` when there is no base. A rename counts as a deletion and an addition."""
        if base is None:
            return [("A", p) for p in self.ls(commit, "") if not _own(p)]
        fields = self._names("diff", "--name-status", "-z", "--no-renames", base, commit)
        return [(fields[i], fields[i + 1]) for i in range(0, len(fields) - 1, 2) if not _own(fields[i + 1])]

    def added_lines(self, base: Optional[str], commit: str, path: str) -> List[Tuple[int, str]]:
        """The lines `commit` adds to `path` over `base`: (line number in `commit`, text); all of them
        without a base. A file that is binary or missing has none."""
        if base is None:
            raw = self.show(commit, path)
            if raw is None:
                return []
            lines = raw.decode("utf-8", "surrogateescape").split("\n")
            if lines and lines[-1] == "":
                lines.pop()
            return list(enumerate(lines, 1))
        out = self.run("diff", "-U0", "--no-renames", "--no-color", base, commit, "--", *_literal([path]))
        found: List[Tuple[int, str]] = []
        number = 0
        for line in out.split("\n"):
            m = _HUNK.match(line)
            if m:
                number = int(m.group(1))
            elif number and line.startswith("+"):
                found.append((number, line[1:]))
                number += 1
        return found

    def log_since(self, base: Optional[str]) -> List[Tuple[str, str]]:
        """(commit, subject) of the commits after `base` up to HEAD, oldest first; all of them without a base."""
        span = "%s..HEAD" % base if base is not None else "HEAD"
        out = self.run("log", "--reverse", "--format=%H %s", span)
        return [(line[:40], line[41:]) for line in out.splitlines() if len(line) > 41]

    def history(self, span: str, paths: Sequence[str]) -> List[str]:
        """The commits of `span` (a revision or range) that changed any of `paths`, oldest first.

        Merges count when they differ from any parent, and no side of a merge is left out
        (`--full-history -m`): a record a merge dropped must still be seen where it was added.
        """
        out = self.run("log", "--full-history", "-m", "--reverse", "--format=%H", span, "--", *_literal(paths))
        seen: Dict[str, None] = {}
        for line in out.split():
            seen.setdefault(line)
        return list(seen)

    def commit_changes(self, commit: str) -> List[Tuple[str, str]]:
        """`(A|M|D, path)` for each file the commit itself changed, `docs/aw/` left out."""
        fields = self._names("diff-tree", "--no-commit-id", "--name-status", "-r", "-z", "--no-renames", "--root", commit)
        return [(fields[i], fields[i + 1]) for i in range(0, len(fields) - 1, 2) if not _own(fields[i + 1])]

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
        made_at = self.head(start)
        if made_at is None:
            raise GitError("không tạo được worktree: không có commit nào ở `%s`" % start)
        # made on its own, so that git itself fails if the branch is there: only a branch that this
        # call created is ever deleted
        self._checked(("branch", "--quiet", "--no-track", "--", branch, made_at))
        added = False
        try:
            self._checked(("worktree", "add", "--quiet", "--no-checkout", "--", str(path), branch))
            added = True
            # filled from inside: config included only there may define hooks not visible from here.
            # No recursion: the new tree has no submodule repos yet, as after a plain `worktree add`
            Git(self.root / path).run("reset", "--hard", "--quiet", "--no-recurse-submodules")
        except BaseException:
            # leave nothing of this call behind, so that it can be tried again
            if added:
                self.drop_worktree(path, branch, made_at)
            else:
                with suppress(GitError):
                    self._delete_branch(branch, made_at)
            raise

    def add_detached_worktree(self, path: Path, commit: str) -> None:
        """A worktree at `path` (an empty directory or none) with `commit` checked out, on no branch."""
        found = self.head(commit)
        if found is None:
            raise GitError("không tạo được worktree: không có commit nào ở `%s`" % commit)
        self._checked(("worktree", "add", "--quiet", "--detach", "--no-checkout", "--", str(path), found))
        try:
            # filled from inside, as `add_worktree` does
            Git(path).run("reset", "--hard", "--quiet", "--no-recurse-submodules")
        except BaseException:
            self.remove_worktree(path)
            raise

    def remove_worktree(self, path: Path) -> None:
        """Remove the worktree at `path` (best effort)."""
        with suppress(GitError):
            self._checked(("worktree", "remove", "--force", "--", str(path)))

    def prune_worktrees(self) -> None:
        """Forget the worktrees whose directory is gone (best effort)."""
        with suppress(GitError):
            self._checked(("worktree", "prune"))

    def drop_worktree(self, path: Path, branch: str, made_at: str) -> None:
        """Undo `add_worktree`, best effort: remove the worktree, then the branch if it is still at `made_at`."""
        with suppress(GitError):
            self._checked(("worktree", "remove", "--force", "--", str(path)))
            self._delete_branch(branch, made_at)

    def _delete_branch(self, branch: str, made_at: str) -> None:
        """Delete the branch only while it points at `made_at`."""
        self._checked(("update-ref", "-d", "refs/heads/" + branch, made_at))

    def worktrees(self) -> List[Tuple[Path, Optional[str]]]:
        """Every worktree of the repo with the branch checked out there (None: none), the main one first."""
        found: List[Tuple[Path, Optional[str]]] = []
        for line in self.run("worktree", "list", "--porcelain").split("\n"):
            key, _, value = line.rstrip("\r").partition(" ")
            if key == "worktree":
                found.append((Path(value), None))
            elif key == "branch" and found and value.startswith("refs/heads/"):
                found[-1] = (found[-1][0], value[len("refs/heads/") :])
        return found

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

    # --- SP4c2: the remote, ancestry, merging ---------------------------------------------------------

    def has_origin(self) -> bool:
        return "origin" in self.run("remote").split()

    def _network(self, args: Sequence[str], timeout: int) -> Optional[str]:
        """None when git succeeded; else what it said, the lines with a secret left out."""
        return self._asked(args, timeout)[1]

    def _asked(self, args: Sequence[str], timeout: int) -> Tuple[bytes, Optional[str]]:
        """(what git printed, None), or (nothing, why it failed), for a command that talks to a remote."""
        from aw.secrets import scan_secrets

        try:
            proc = self._spawn(self._configured_hooks_off(), args, timeout=timeout, prompt=False)
        except GitError as e:
            return b"", str(e)
        if proc.returncode == 0:
            return proc.stdout, None
        said = (proc.stderr.strip() or proc.stdout.strip()).decode("utf-8", "replace")
        hits = {hit.line for hit in scan_secrets(said)}
        kept = [line for k, line in enumerate(said.split("\n"), start=1) if k not in hits]
        return b"", "git %s lỗi (mã %d): %s" % (args[0], proc.returncode, "\n".join(kept))

    def fetch(self, ref: str, timeout: int = FETCH_TIMEOUT) -> Optional[str]:
        """`git fetch origin <branch>` into `refs/remotes/origin/<branch>`. None when it worked."""
        if not self.has_origin():
            return "repo không có remote `origin`"
        if not ref or ref.startswith("-") or self._call(("check-ref-format", "--branch", ref)).returncode != 0:
            return "tên nhánh không dùng được: %s" % ascii(ref)
        spec = "+refs/heads/%s:refs/remotes/origin/%s" % (ref, ref)
        return self._network(("fetch", "--quiet", "--no-tags", "origin", spec), timeout)

    def push(self, local: str, remote: str, timeout: int = FETCH_TIMEOUT) -> Optional[str]:
        """`git push origin <local>:<remote>`, both full ref names. None when it worked.

        That and nothing else, whatever the config of the person says: no tag goes along, and no submodule. One whose
        commit is on no remote stops the push, as what is pushed would point to nothing.
        """
        if not self.has_origin():
            return "repo không có remote `origin`"
        return self._network(("push", "--quiet", "--no-follow-tags", "--recurse-submodules=check", "origin", "%s:%s" % (local, remote)), timeout)

    def is_ancestor(self, old: str, new: str) -> bool:
        args = ("merge-base", "--is-ancestor", old, new)
        proc = self._call(args)
        if proc.returncode not in (0, 1):
            raise self._failure(args, proc)
        return proc.returncode == 0

    def merge_base(self, one: str, other: str) -> Optional[str]:
        """The newest commit both go on from; None when they share none."""
        proc = self._call(("merge-base", self._full_name(one), self._full_name(other)))
        return proc.stdout.decode("ascii").strip() or None if proc.returncode == 0 else None

    def parents(self, commit: str) -> List[str]:
        return self.run("rev-list", "--parents", "-n", "1", commit).split()[1:]

    def author(self, commit: str) -> Tuple[str, str]:
        name, _, email = self.run("log", "-1", "--format=%an%x00%ae", commit).rstrip("\r\n").partition("\0")
        return name, email

    def first_parent_since(self, tip: str, base: Optional[str]) -> List[str]:
        """The commits on the first-parent line of `tip` after `base` (not included), newest first."""
        args = ["rev-list", "--first-parent", tip]
        if base is not None:
            args.append("^" + base)
        return self.run(*args).split()

    def blob(self, commit: str, path: str) -> Optional[Tuple[str, str]]:
        """`(mode, blob id)` of the file at `commit`; None when there is none."""
        for entry in self._names("ls-tree", "-z", "--full-tree", commit, "--", *_literal([path])):
            meta, name = entry.split("\t", 1)
            mode, kind, sha = meta.split()
            if name == path and kind == "blob":
                return mode, sha
        return None

    def add(self, paths: Sequence[str]) -> None:
        """Stage these files as they are in the working tree (a deleted one as deleted)."""
        if paths:
            self._checked(("add", "--all", "--", *_literal(list(paths))))

    def merging(self) -> bool:
        proc = self._call(("rev-parse", "-q", "--verify", "MERGE_HEAD"))
        return proc.returncode == 0

    def unmerged(self) -> List[str]:
        """The files an unfinished merge has not settled."""
        found = []
        for entry in self._names("ls-files", "-u", "-z", "--full-name"):
            name = entry.split("\t", 1)[1]
            if name not in found:
                found.append(name)
        return found

    def merge(self, ref: str) -> List[str]:
        """`git merge --no-ff --no-edit <ref>`. The files in conflict (the merge stays open); none when it is done."""
        args = ("merge", "--no-ff", "--no-edit", "--quiet", ref)
        proc = self._call(args)
        if proc.returncode == 0:
            return []
        if self.merging():
            return self.unmerged()
        raise self._failure(args, proc)

    def merge_commit(self, message: str) -> str:
        """Finish an open merge with everything staged."""
        self._checked(("commit", "--quiet", "-m", message))
        return self._checked(("rev-parse", "--verify", "HEAD")).decode("ascii").strip()

    def commit_merge(self, tree_of: str, parents: Sequence[str], message: str) -> str:
        """A merge commit with the files of `tree_of`, by the person of git's config. No branch, no index and no file
        of a working tree changes: the commit is there, and nothing points at it."""
        args = ["commit-tree", "%s^{tree}" % tree_of]
        for parent in parents:
            args += ["-p", parent]
        return self._checked([*args, "-m", message]).decode("ascii").strip()

    def merge_abort(self) -> None:
        self._checked(("merge", "--abort"))

    # --- SP25: before a branch is pushed ---------------------------------------------------------------

    def push_url(self) -> Optional[str]:
        """Where `git push origin` sends to; None without an `origin`. It may hold a password: never show it as it is."""
        if not self.has_origin():
            return None
        return self.push_urls()[0]

    def push_urls(self) -> List[str]:
        """Every place `git push origin` sends to: more than one when `pushurl` (or `url`) is set more than once."""
        if not self.has_origin():
            return []
        return self.run("remote", "get-url", "--push", "--all", "origin").rstrip("\r\n").splitlines()

    def fetch_url(self) -> Optional[str]:
        """Where `git fetch origin` reads from; None without an `origin`. As `push_url`, not to be shown as it is."""
        return self.run("remote", "get-url", "origin").rstrip("\r\n") if self.has_origin() else None

    def remote_head(self, branch: str, timeout: int = FETCH_TIMEOUT) -> Tuple[Optional[str], Optional[str]]:
        """(the commit `branch` is at on `origin`, why it could not be asked); both None: no such branch there.

        Asked where a push goes: what `origin` is read from may be a mirror that is behind."""
        ref, places = "refs/heads/" + branch, self.push_urls()
        where = places[0] if len(places) == 1 and places[0] != self.fetch_url() else "origin"
        out, why = self._asked(("ls-remote", "--", where, ref), timeout)
        for line in out.decode("utf-8", "surrogateescape").splitlines():
            commit, _, name = line.partition("\t")
            if name == ref:  # the argument is a pattern: it also finds `refs/heads/x/refs/heads/<branch>`
                return commit, None
        return None, why

    def has_pre_push(self) -> bool:
        """Whether git, run by a person here, would run a `pre-push` hook. The engine runs none, so a push of
        its own could leave out what the hook sends (Git LFS). Any doubt counts as yes."""
        asked = self._call(("config", "--show-scope", "-z", "--get-all", "core.hooksPath"))
        events = self._call(("config", "-z", "--get-regexp", r"^hook\..*\.event$"))
        if asked.returncode not in (0, 1) or events.returncode not in (0, 1):  # 1: not set
            return True
        said = asked.stdout.decode("utf-8", "surrogateescape").split("\0")
        ours = ("command", sys.executable)  # of `_settings`
        paths = [value for scope, value in zip(said[::2], said[1::2]) if (scope, value) != ours]
        if paths:
            hooks = self.root / os.path.expanduser(paths[-1])  # a relative one starts at the top of the tree
        else:
            hooks = self._common() / "hooks"
        script = hooks / "pre-push"
        if script.is_file() and os.access(str(script), os.X_OK):
            return True
        entries = events.stdout.decode("utf-8", "surrogateescape").split("\0")
        return any(entry.partition("\n")[2] == "pre-push" for entry in entries)

    def new_blobs(self, commit: str) -> List[Tuple[str, str, str]]:
        """`(commit, path, blob)` for each file that a commit not yet on `origin` added or changed, newest first.

        Of a merge only what differs from every parent counts (`-c`): what a person settled by hand, not
        what came whole from the target.
        """
        args = ("log", "-c", "--raw", "--no-abbrev", "--no-renames", "-z", "--format=%x01%H", commit, "--not", "--remotes=origin")
        found: List[Tuple[str, str, str]] = []
        at = ""
        fields = iter(self.run(*args).split("\0"))
        for entry in fields:
            entry = entry.lstrip("\n")
            if entry.startswith("\x01"):
                at = entry[1:].strip()
            elif entry.startswith(":"):  # one colon, mode and blob for each parent, then those of the result
                parents = len(entry) - len(entry.lstrip(":"))
                words = entry[parents:].split(" ")
                mode, blob, path = words[parents], words[2 * parents + 1], next(fields)
                if mode not in ("000000", "160000"):  # deleted; a submodule
                    found.append((at, path, blob))
        return found

    def blob_bytes(self, blob: str) -> bytes:
        return self._checked(("cat-file", "blob", blob))

    def lfs_files(self, base: Optional[str], commit: str) -> List[str]:
        """The files `commit` adds or changes that git keeps outside the repo (`filter=lfs`)."""
        only = ("--", ":(top,attr:filter=lfs)")
        if base is None:
            return sorted(self._names("ls-files", "-z", "--full-name", *only))
        return sorted(self._names("diff", "--name-only", "-z", "--no-renames", "--diff-filter=d", base, commit, *only))
