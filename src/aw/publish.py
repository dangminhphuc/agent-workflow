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
from dataclasses import dataclass, replace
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
_KEY_END = re.compile(r"-{4,5} ?END ")
_FOREIGN = "nhánh trên `origin` có commit máy này chưa có (ai đó đã đẩy, hay bấm “Update branch”)"
_NOWHERE = "`origin`"  # said for a place that cannot be shown
_FRAME = ("scm", "_git", "v3")  # words of the path of one form of an address and not of the other (Bitbucket, Azure)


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


def _address(url: str) -> Tuple[str, str]:
    """(host, path) of a remote, with no user, password, port or `.git`; the host of a local one is empty."""
    url = url.strip()
    at = _URL.fullmatch(url)
    scp = None if at else _SCP.fullmatch(url)
    if at:
        host, path = "" if at.group(1).lower() == "file" else at.group(2), at.group(3) or ""
    elif scp:
        host, path = scp.group(1), "/" + scp.group(2).lstrip("/")
    else:
        host, path = "", url
    path = path.rstrip("/")
    return host, path[: -len(".git")] if path.endswith(".git") else path


def place(url: str) -> str:
    """Where a remote is, for a person to read: `github.com/acme/shop`."""
    found = "%s%s" % _address(url)
    # a password written with `/` in it, or a token after `?`: what is left of the address may hold it
    return _NOWHERE if re.search(r"[@?#]", found) else shown(found)


def same_repo(one: str, other: str) -> bool:
    """Whether two addresses are of one repo, by their paths: the host may be an alias of ssh or a mirror to read from."""
    first, second = ([w for w in _address(url)[1].lower().replace("\\", "/").split("/") if w and w not in _FRAME] for url in (one, other))
    short = min(len(first), len(second))
    return short > 0 and first[-short:] == second[-short:]


def elsewhere(ctx: Context) -> Optional[str]:
    """Why no pull request can be opened from here: `origin` sends to a repo that is not the one it reads (a fork)."""
    there, here = ctx.git.push_urls(), ctx.git.fetch_url()
    if here is None or any(same_repo(url, here) for url in there):
        return None
    return "`origin` đẩy tới một repo khác (%s) với repo nó lấy về (%s), mà engine chưa mở PR từ fork: bạn tự đẩy và tự mở PR" % (
        place(there[0]) if there else _NOWHERE,
        place(here),
    )


def by_hand(ctx: Context) -> Optional[str]:
    """Why the person has to push the branch here; None when the engine does. Asks nothing of the network.

    The engine runs no hook of the repo, and a push without the hook of Git LFS leaves its files out while git
    says all went well (spec SP25 §5.5).
    """
    places = len(ctx.git.push_urls())
    if places > 1:
        return "`origin` có %d địa chỉ đẩy, mà engine chỉ đẩy tới một nơi" % places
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


def _secrets(lines: Sequence[str]) -> Set[str]:
    """What the scanner points at. All private keys start with the same line, so one of them is its whole block."""
    found: Set[str] = set()
    for hit in scan_secrets("\n".join(lines)):
        start = end = hit.line - 1
        if hit.kind == "private-key":
            end = next((k for k in range(start, len(lines)) if _KEY_END.search(lines[k])), len(lines) - 1)
        found.add("\n".join(lines[start : end + 1]))
    return found


def _seen(raw: Optional[bytes]) -> Set[str]:
    """Every line of a text file, and each private key it holds."""
    lines = _lines(raw)
    return {*lines, *_secrets(lines)}


def leaked(ctx: Context, commit: str) -> List[str]:
    """`<commit> <file>` for each commit not on `origin` yet that holds a secret `commit` no longer has: the review
    and `CAP-implement-05` read the change as it is, not the commits between, and a push sends them all.

    What still stands in the change was seen there, and what the target has in the same file is out already.
    """
    git = ctx.git
    suspects: List[Tuple[str, str, Set[str]]] = []
    held: Dict[str, Set[str]] = {}
    for at, path, blob in git.new_blobs(commit):
        if blob not in held:
            held[blob] = _secrets(_lines(git.blob_bytes(blob)))
        if held[blob]:
            suspects.append((at, path, held[blob]))
    if not suspects:
        return []
    known: Set[str] = set()
    for status, path in git.changed(ctx.base, commit):
        if status != "D":
            known |= _seen(git.show(commit, path))
    there = target.ref(ctx)
    found: List[str] = []
    for at, path, hits in suspects:
        left = hits - known - _seen(git.show(commit, path))
        if left and there is not None:
            left -= _seen(git.show(there, path))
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


def opened(ctx: Context) -> Optional[str]:
    """The pull request opened for the work, whatever was committed since; whether it is still open is not asked."""
    found = _last(ctx)
    return found.url if found is not None else None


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


def told(said: str) -> str:
    """The last line a command gave as its reason, fit to be shown."""
    return (_clean(said.splitlines()) or ["lệnh không nói lý do nào in lại được"])[-1]


def _foreign(ctx: Context, there: str, commit: str) -> bool:
    """Whether the branch on `origin`, now at `there`, holds what `commit` does not."""
    return ctx.git.head(there) is None or not ctx.git.is_ancestor(there, commit)


def held(ctx: Context, commit: str) -> Optional[Tuple[str, str]]:
    """(`refused` | `by-hand`, why) when the engine may not send `commit` and what it goes on from; None when it may."""
    old = leaked(ctx, commit)
    if old:
        more = " và %d chỗ nữa" % (len(old) - _NAMED) if len(old) > _NAMED else ""
        where = ", ".join(old[:_NAMED]) + more
        return "refused", "commit cũ có chữ giống secret mà bản hiện tại đã bỏ (%s); thu hồi khoá đó trước, báo nhầm thì tự đẩy" % where
    hand = by_hand(ctx)
    return ("by-hand", hand) if hand is not None else None


def _push(ctx: Context, commit: str) -> Tuple[str, str]:
    """(`done` | `refused` | `failed` | `by-hand`, why)."""
    git = ctx.git
    if not git.has_origin():
        return "refused", "repo chưa có remote `origin`"
    name = branch(ctx)
    other = elsewhere(ctx)
    if other is not None:
        return "refused", other
    there, why = git.remote_head(name)
    if why is not None:
        return "failed", git_reason(why)
    if there == commit:
        return "done", ""
    if there is not None and _foreign(ctx, there, commit):
        return "refused", _FOREIGN + "; engine không ghi đè"
    stopped = held(ctx, commit)
    if stopped is not None:
        return stopped
    why = git.push(commit, "refs/heads/" + name)
    return ("done", "") if why is None else ("failed", git_reason(why))


def out(ctx: Context) -> bool:
    """The branch of the work is on `origin`, as far as this clone knows: nothing is asked of the network."""
    return opened(ctx) is not None or ctx.git.head("refs/remotes/origin/" + branch(ctx)) is not None


def follows(ctx: Context) -> bool:
    """The engine sends the end of the work after a pull request it opened: only while the code is what it sent then,
    for later code nobody reviewed."""
    found = kept(ctx)
    return found is not None and found.url is not None and command(ctx) is not None and by_hand(ctx) is None and elsewhere(ctx) is None


def follow(ctx: Context, ends: bool) -> str:
    """The work ended (`ends`), or goes on after all: tell the gate of its pull request, which reads what is on `origin`.
    One line for the person; `""` when the branch never left this machine."""
    found = kept(ctx)
    if found is None or not follows(ctx):
        if not out(ctx):
            return ""
        if ends and opened(ctx) is not None:
            return "Engine không đẩy thay được ở đây nên cổng của PR vẫn mở: đóng PR đó, hay tự đẩy: " + _paste(ctx)
        return "Cổng của PR chỉ %s khi bạn đẩy: %s" % ("đóng" if ends else "mở lại", _paste(ctx))
    commit = ctx.git.head("HEAD") or ""
    outcome, why = _push(ctx, commit)
    if outcome != "done":
        return not_followed(ctx, ends, why)
    _keep(ctx, replace(found, pushed=True, commit=commit, problem=""))
    return "Đã đẩy dấu huỷ: cổng của PR đóng." if ends else "Đã đẩy lên nhánh: cổng của PR xét lại."


def not_followed(ctx: Context, ends: bool, why: str) -> str:
    return "CHƯA đẩy được nên cổng của PR vẫn %s: %s. Tự đẩy: %s" % ("mở" if ends else "đóng", why, _paste(ctx))


def _paste(ctx: Context) -> str:
    return "! git push origin %s" % branch(ctx)


def _usable(url: object) -> bool:
    """A link that may be shown and kept: `http(s)`, one word, no login, nothing like a secret."""
    if not isinstance(url, str) or len(url) > _URL_LIMIT or not url.isprintable() or " " in url or scan_secrets(url):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.netloc) and "@" not in parts.netloc


def _answered(out: bytes, named: str, form: str) -> Tuple[Optional[Dict[str, object]], str]:
    """(the answer, "") or (None, why it is none)."""
    if len(out) > ANSWER_LIMIT:
        return None, "%s trả về quá 64 KiB" % named
    try:
        data = json.loads(out.decode("utf-8"))
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict) or data.get("format") != form:
        return None, "%s không trả về JSON `%s`" % (named, form)
    return data, ""


def _spawn(argv: Sequence[str], cwd: Path, given: IO[bytes], out: IO[bytes], err: IO[bytes]) -> "subprocess.Popen[bytes]":
    """Start the command in a process group of its own; no shell."""
    if sys.platform == "win32":
        return subprocess.Popen(
            list(argv), cwd=str(cwd), stdin=given, stdout=out, stderr=err, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )
    return subprocess.Popen(list(argv), cwd=str(cwd), stdin=given, stdout=out, stderr=err, start_new_session=True)


def ask(ctx: Context, declared: str, request: Dict[str, str], named: str) -> Tuple[Optional[Dict[str, object]], str]:
    """Run a declared command with `request` on its stdin: (what it answers, of the same `format`, "") or (None, why
    there is no answer). `named`: what the command is, for the person."""
    try:
        argv = split_command(declared)
    except ValueError:
        argv = []
    program = find_program(ctx.git.root, argv[0]) if argv else None
    if program is None:
        return None, "không tìm thấy chương trình của %s" % named
    # files, not pipes: nothing has to be read while it runs, and a process it leaves behind holds nothing up
    with tempfile.TemporaryFile() as given, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        given.write(json.dumps(request, ensure_ascii=False).encode("utf-8"))
        given.seek(0)
        try:
            proc = _spawn([program, *argv[1:]], ctx.git.root, given, out, err)
        except OSError as e:
            return None, "không chạy được %s: %s" % (named, e.strerror or type(e).__name__)
        try:
            code = proc.wait(TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill(proc)
            process.reap(proc)
            return None, "%s chạy quá %g giây" % (named, TIMEOUT)
        except BaseException:
            process.kill(proc)
            process.reap(proc)
            raise
        if code != 0:
            size = err.seek(0, os.SEEK_END)
            err.seek(max(0, size - ANSWER_LIMIT))
            said = _clean(err.read().decode("utf-8", "replace").splitlines())
            return None, said[-1] if said else "%s thoát với mã %d" % (named, code)
        out.seek(0)
        return _answered(out.read(ANSWER_LIMIT + 1), named, request["format"])


def _open(ctx: Context, request: Dict[str, str]) -> Tuple[Optional[str], str]:
    """(the link, "") or (None, why there is none)."""
    said, why = ask(ctx, command(ctx) or "", request, "lệnh mở PR")
    if said is None:
        return None, why
    url = said.get("url")
    return (str(url), "") if _usable(url) else (None, "lệnh mở PR trả về `url` không dùng được")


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


def still_open(ctx: Context, found: Kept) -> Optional[str]:
    """What to say of the pull request opened for this very commit, after a look at its branch on `origin`; None when the
    branch lacks some of it: then it has to be pushed again. A branch that is gone was merged, or closed, by the person."""
    there, why = ctx.git.remote_head(branch(ctx))
    said = "PR đang mở: %s" % found.url
    if why is not None:
        return "%s; chưa hỏi được `origin`: %s" % (said, git_reason(why))
    strange = there not in (None, found.commit)
    if there is not None and strange and not _foreign(ctx, there, found.commit):
        return None
    if bool(found.problem) != strange:
        _keep(ctx, replace(found, problem=_FOREIGN if strange else ""))
    return "%s, nhưng %s. Phần đó CHƯA rà, đừng merge trước khi xem" % (said, _FOREIGN) if strange else said + "; chưa thấy merge."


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
    other = elsewhere(ctx)
    if other is not None:
        return ["duyệt gói này thì engine chưa đẩy được: " + other]
    hand = by_hand(ctx)
    if hand is not None:
        return ["bạn tự đẩy nhánh rồi engine mở PR vào %s, vì %s" % (goal, hand)]
    apart = ctx.declaration is not None and ctx.declaration.declaration.merge() is not None
    after = "việc merge bạn duyệt riêng sau đó" if apart else "bạn vẫn là người merge"
    return ["duyệt gói này là đẩy nhánh %s lên %s" % (branch(ctx), place(url)), "và mở PR vào %s; %s" % (goal, after)]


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
    paste = _paste(ctx)
    found = kept(ctx)
    if found is not None and found.url is not None and found.problem:
        name = branch(ctx)
        return [
            "PR đang mở: %s, nhưng %s." % (found.url, found.problem),
            "Phần đó CHƯA rà, đừng merge trước khi xem:",
            "! git fetch origin && git log --oneline %s..origin/%s" % (name, name),
            "Trả nhánh về bản đã rà bằng dòng dưới, rồi chạy `aw publish`:",
            "! git push --force-with-lease origin %s" % name,
        ]
    if found is not None and found.url is not None:
        said = "PR đã mở: %s (đã đẩy đúng bản đã rà ở %s)" % (found.url, reviewed(ctx)[:7])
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
