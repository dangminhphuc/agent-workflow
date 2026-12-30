"""After the person approved the package of `deploy`: push the branch of the work and open its pull request (spec SP25).

Mechanical only: `commands.send` decides when. Nothing here is forced, no hook of the repo runs, and the forge is known
only to the command declared in `## Pull request`. What came of it is kept in `.aw/publish/<work>.json`, which git
ignores: a record in the work would be one more commit to push. A failure is an answer, never an exception.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import urlsplit

from aw import journal, process, review, target
from aw.checks import Context
from aw.declaration import find_program, split_command
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.state import write_atomic
from aw.work import BRANCH_PREFIX

FORMAT = "aw-pr/1"
TIMEOUT = 60.0  # seconds for the command that opens the pull request
ANSWER_LIMIT = 1 << 16  # bytes of what it answers
_URL_LIMIT = 300
_REASON_LIMIT = 300
_KEPT = ".aw/publish/%s.json"
_NAMED = 5  # commits named when a secret stops the push

_LOGIN = re.compile(r"(://)[^/\s]*@")
_URL = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*)://(?:[^/]*@)?(\[[^\]/]*\]|[^/:]*)(?::[0-9]*)?(/.*)?")
_SCP = re.compile(r"(?:[^/@]*@)?([^/:@\\]{2,}):(.+)")  # two letters at least: `C:\` is a drive
# what git and ssh say around the reason
_NOISE = re.compile(r"(?:hint:|warning:|To |Please make sure|and the repository exists)", re.IGNORECASE)
_GIT_HEAD = re.compile(r"git [a-z-]+ lỗi \(mã -?[0-9]+\): ")


@dataclass(frozen=True)
class Kept:
    """What came of a run: of the version of the change (`Git.change_version`) that was pushed or tried."""

    version: str
    pushed: bool
    url: Optional[str]
    problem: str  # "" when nothing went wrong
    by_hand: bool = False  # the engine may not push here: `problem` says why
    commit: str = ""  # the head of the branch then


# --- what the repo declares, and what is said of it ------------------------------------------------------


def command(ctx: Context) -> Optional[str]:
    """`Open` of `## Pull request`; None too while a part of the declaration is not approved."""
    if ctx.declaration is None or ctx.declaration.unapproved_parts:
        return None
    return ctx.declaration.declaration.pull_request()


def branch(ctx: Context) -> str:
    return BRANCH_PREFIX + ctx.work.name


def place(url: str) -> str:
    """Where a remote is, for a person to read: `github.com/acme/shop`, with no user, password, port or `.git`."""
    url = url.strip()
    at = _URL.fullmatch(url)
    scp = None if at else _SCP.fullmatch(url)
    if at:
        path = at.group(3) or ""
        found = path if at.group(1).lower() == "file" else at.group(2) + path
    elif scp:
        found = "%s/%s" % (scp.group(1), scp.group(2).lstrip("/"))
    else:
        found = url
    found = found.rstrip("/")
    return shown(found[: -len(".git")] if found.endswith(".git") else found)


def by_hand(ctx: Context) -> Optional[str]:
    """Why the person has to push the branch here; None when the engine does. Asks nothing of the network.

    The engine runs no hook of the repo, and a push without the hook of Git LFS leaves its files out while git
    says all went well (spec SP25 §5.5).
    """
    if ctx.git.has_pre_push():
        return "repo có hook `pre-push`, mà engine không chạy hook của repo"
    head = ctx.git.head("HEAD")
    large = ctx.git.lfs_files(ctx.base, head) if head is not None else []
    if large:
        return "thay đổi có file Git LFS (%s), mà engine không đẩy được loại file đó" % shown(large[0])
    return None


def reviewed(ctx: Context) -> str:
    """The commit the approved report was written on; `""` when there is none."""
    number = review.approved(ctx)
    entry = review.rounds(ctx).get(str(number)) if number is not None else None
    commit = entry.get("commit") if isinstance(entry, dict) else None
    return commit if isinstance(commit, str) else ""


# --- secrets that only an older commit holds -------------------------------------------------------------


def _lines(raw: Optional[bytes]) -> List[str]:
    """The lines of a text file; none of what is no text (as `scan.secrets_in` reads it)."""
    if raw is None or b"\0" in raw:
        return []
    try:
        return [line.rstrip("\r") for line in raw.decode("utf-8").split("\n")]
    except UnicodeDecodeError:
        return []


def leaked(ctx: Context, commit: str) -> List[str]:
    """`<commit> <file>` for each commit not on `origin` yet that holds a secret `commit` no longer has: the review
    and `CAP-implement-05` read the change as it is, not the commits between, and a push sends them all.

    A line that still stands in the change was seen there, and one that the target has in the same file is out already.
    """
    git = ctx.git
    suspects: List[Tuple[str, str, Set[str]]] = []
    hit_lines: Dict[str, Set[str]] = {}
    for at, path, blob in git.new_blobs(commit):
        if blob not in hit_lines:
            lines = _lines(git.blob_bytes(blob))
            hit_lines[blob] = {lines[hit.line - 1] for hit in scan_secrets("\n".join(lines)) if 0 < hit.line <= len(lines)}
        if hit_lines[blob]:
            suspects.append((at, path, hit_lines[blob]))
    if not suspects:
        return []
    known: Set[str] = set()
    for status, path in git.changed(ctx.base, commit):
        if status != "D":
            known.update(_lines(git.show(commit, path)))
    there = target.ref(ctx)
    found: List[str] = []
    for at, path, hits in suspects:
        left = hits - known - set(_lines(git.show(commit, path)))
        if left and there is not None:
            left -= set(_lines(git.show(there, path)))
        said = "%s %s" % (at[:7], shown(path))
        if left and said not in found:
            found.append(said)
    return found


# --- what is kept ----------------------------------------------------------------------------------------


def _file(ctx: Context) -> Path:
    return ctx.git.root / (_KEPT % ctx.work.name)


def _version(ctx: Context) -> str:
    head = ctx.git.head("HEAD")
    return ctx.git.change_version(head) if head is not None else ""


def kept(ctx: Context) -> Optional[Kept]:
    """What came of the last run; None when there was none, or it was for another version of the change."""
    found = _last(ctx)
    return found if found is not None and found.version == _version(ctx) else None


def _last(ctx: Context) -> Optional[Kept]:
    try:
        data = json.loads(_file(ctx).read_text(encoding="utf-8"))
        if data["format"] != 1:
            return None
        found = Kept(data["version"], data["pushed"], data["url"], data["problem"], data["by_hand"], data["commit"])
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    right = isinstance(found.problem, str) and type(found.pushed) is bool and type(found.by_hand) is bool
    if not right or not (found.url is None or _usable(found.url)):
        return None
    return found


def _keep(ctx: Context, found: Kept) -> Kept:
    data = {
        "format": 1,
        "version": found.version,
        "pushed": found.pushed,
        "url": found.url,
        "problem": found.problem,
        "by_hand": found.by_hand,
        "commit": found.commit,
    }
    try:
        write_atomic(_file(ctx), json.dumps(data, ensure_ascii=False) + "\n")
    except OSError as e:  # what was done is done: only the next look will not know of it
        journal.unexpected(e)
    return found


# --- the run ---------------------------------------------------------------------------------------------


def _clean(lines: Sequence[str]) -> List[str]:
    """Those of `lines` that may be shown: no secret, no login of a URL, printable, not empty."""
    out = []
    for line in lines:
        line = _LOGIN.sub(r"\1", line)
        if scan_secrets(line):
            continue
        line = "".join(c if c.isprintable() else " " for c in line).strip()
        if line:
            out.append(line[:_REASON_LIMIT])
    return out


def git_reason(said: str) -> str:
    """The line in which git (or ssh, or the server) says why, out of what `Git` answered."""
    lines = _clean(_GIT_HEAD.sub("", said, count=1).splitlines())
    telling = [line for line in lines if not _NOISE.match(line)]
    return (telling or lines or ["git không nói lý do nào in lại được"])[0]


def _push(ctx: Context, commit: str) -> Tuple[str, str]:
    """(`done` | `refused` | `failed` | `by-hand`, why)."""
    git = ctx.git
    if not git.has_origin():
        return "refused", "repo chưa có remote `origin`"
    name = branch(ctx)
    there, why = git.remote_head(name)
    if why is not None:
        return "failed", git_reason(why)
    if there == commit:
        return "done", ""
    if there is not None and (git.head(there) is None or not git.is_ancestor(there, commit)):
        return "refused", "nhánh trên `origin` có commit máy này chưa có (ai đó đã đẩy, hay bấm “Update branch”); engine không ghi đè"
    old = leaked(ctx, commit)
    if old:
        more = " và %d chỗ nữa" % (len(old) - _NAMED) if len(old) > _NAMED else ""
        where = ", ".join(old[:_NAMED]) + more
        return "refused", "commit cũ có chữ giống secret mà bản hiện tại đã bỏ (%s); thu hồi khoá đó trước, báo nhầm thì tự đẩy" % where
    hand = by_hand(ctx)
    if hand is not None:
        return "by-hand", hand
    why = git.push(commit, "refs/heads/" + name)
    return ("done", "") if why is None else ("failed", git_reason(why))


def _usable(url: object) -> bool:
    """A link that may be shown and kept: `http(s)`, one word, no login, nothing like a secret."""
    if not isinstance(url, str) or len(url) > _URL_LIMIT or not url.isprintable() or " " in url or scan_secrets(url):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.netloc) and "@" not in parts.netloc


def _answered(out: bytes) -> Tuple[Optional[str], str]:
    """(the link, "") or (None, why the answer is not one)."""
    if len(out) > ANSWER_LIMIT:
        return None, "lệnh mở PR trả về quá 64 KiB"
    try:
        data = json.loads(out.decode("utf-8"))
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        return None, "lệnh mở PR không trả về JSON `%s`" % FORMAT
    url = data.get("url")
    if not _usable(url):
        return None, "lệnh mở PR trả về `url` không dùng được"
    return str(url), ""


def _spawn(argv: Sequence[str], cwd: Path, given: IO[bytes], out: IO[bytes], err: IO[bytes]) -> "subprocess.Popen[bytes]":
    """Start the command in a process group of its own; no shell."""
    if sys.platform == "win32":
        return subprocess.Popen(
            list(argv), cwd=str(cwd), stdin=given, stdout=out, stderr=err, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )
    return subprocess.Popen(list(argv), cwd=str(cwd), stdin=given, stdout=out, stderr=err, start_new_session=True)


def _open(ctx: Context, request: Dict[str, str]) -> Tuple[Optional[str], str]:
    """Run the declared command: (the link, "") or (None, why there is none)."""
    declared = command(ctx)
    try:
        argv = split_command(declared or "")
    except ValueError:
        argv = []
    program = find_program(ctx.git.root, argv[0]) if argv else None
    if program is None:
        return None, "không tìm thấy chương trình của lệnh mở PR"
    # files, not pipes: nothing has to be read while it runs, and a process it leaves behind holds nothing up
    with tempfile.TemporaryFile() as given, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        given.write(json.dumps(request, ensure_ascii=False).encode("utf-8"))
        given.seek(0)
        try:
            proc = _spawn([program, *argv[1:]], ctx.git.root, given, out, err)
        except OSError as e:
            return None, "không chạy được lệnh mở PR: %s" % (e.strerror or type(e).__name__)
        try:
            code = proc.wait(TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill(proc)
            process.reap(proc)
            return None, "lệnh mở PR chạy quá %g giây" % TIMEOUT
        except BaseException:
            process.kill(proc)
            process.reap(proc)
            raise
        if code != 0:
            size = err.seek(0, os.SEEK_END)
            err.seek(max(0, size - ANSWER_LIMIT))
            said = _clean(err.read().decode("utf-8", "replace").splitlines())
            return None, said[-1] if said else "lệnh mở PR thoát với mã %d" % code
        out.seek(0)
        return _answered(out.read(ANSWER_LIMIT + 1))


def run(ctx: Context, title: str, body: str) -> Kept:
    """Push the head of the branch, then open (or find again) its pull request. What comes back is kept too."""
    commit = ctx.git.head("HEAD") or ""
    version = _version(ctx)
    with journal.timed("publish", "push") as told:
        outcome, why = _push(ctx, commit)
        told["outcome"] = outcome
    if outcome != "done":
        return _keep(ctx, Kept(version, False, None, why, outcome == "by-hand", commit))
    request = {
        "format": FORMAT,
        "base": target.name(ctx) or "",
        "head": branch(ctx),
        "commit": commit,
        "title": title,
        "body": body,
    }
    with journal.timed("publish", "open") as told:
        url, why = _open(ctx, request)
        told["outcome"] = "done" if url is not None else "failed"
    return _keep(ctx, Kept(version, True, url, why, False, commit))


# --- what the person reads -------------------------------------------------------------------------------


def not_pushed(said: str) -> str:
    return "CHƯA đẩy được nhánh: %s" % said


def before(ctx: Context) -> List[str]:
    """What approving the package of `deploy` does with the branch, said in it; `[]` when nothing is declared."""
    if command(ctx) is None:
        return []
    goal = shown(target.name(ctx) or "")
    url = ctx.git.push_url()
    if url is None:
        return ["duyệt gói này thì engine chưa đẩy được: repo chưa có remote `origin`"]
    hand = by_hand(ctx)
    if hand is not None:
        return ["bạn tự đẩy nhánh rồi engine mở PR vào %s, vì %s" % (goal, hand)]
    return ["duyệt gói này là đẩy nhánh %s lên %s" % (branch(ctx), place(url)), "và mở PR vào %s; bạn vẫn là người merge" % goal]


def answer(found: Kept) -> str:
    """One line, for after the command of the person."""
    if found.url is not None:
        return "Đã đẩy nhánh, đã mở PR: %s" % found.url
    if found.by_hand:
        return "Bạn đẩy nhánh rồi gõ `/aw tiếp`: %s" % found.problem
    if found.pushed:
        return "Đã đẩy nhánh, CHƯA mở được PR: %s" % found.problem
    return not_pushed(found.problem)


def lines(ctx: Context) -> List[str]:
    """What stands at the wait for the merge; `[]` when nothing is declared."""
    if command(ctx) is None:
        return []
    paste = "! git push origin %s" % branch(ctx)
    found = kept(ctx)
    if found is not None and found.url is not None:
        said = "PR đã mở: %s (mã đúng bản đã rà ở %s)" % (found.url, reviewed(ctx)[:7])
        return [said, "Merge PR đó xong thì nhắn “tiếp”."]
    if found is not None and found.pushed:
        return [answer(found), "Tự mở PR trên web, hay chạy `aw publish` để engine thử lại."]
    hand = found.problem if found is not None and found.by_hand else by_hand(ctx) if found is None else None
    if hand is not None:
        return ["Bạn tự đẩy nhánh, vì %s:" % hand, paste, "Đẩy xong thì chạy `aw publish` để engine mở PR."]
    if found is None:
        before = _last(ctx)  # of the round before this one
        if before is not None and before.url is not None:
            return ["PR đang mở (%s) chưa có phần mới sửa: chạy `aw publish`." % before.url]
        return ["Chưa đẩy nhánh, chưa mở PR: chạy `aw publish`."]
    return [answer(found), "Sửa xong thì chạy `aw publish` để engine thử lại, hay tự đẩy:", paste]
