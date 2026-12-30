"""Spec SP5a §5.1: the rules `aw guard` applies before an agent's tool call.

This module knows no agent: an adapter turns its agent's tool call into a neutral `kind` and a few
fields, and turns the `Decision` back. A denial is one instruction in Vietnamese that says what to do
instead; anything it quotes goes through `pointers.shown` (INV-015).
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union
from urllib.parse import unquote, urlsplit

from aw import commands, journal, judge, loop, reviewer, spelled, work
from aw.declaration import PATH as DECLARATION
from aw.git import Git
from aw.pointers import shown
from aw.store import WorkDir
from aw.state import RESCUE, write_atomic
from aw.text import digest
from aw.store import WORK_ITEM_FILE


@dataclass(frozen=True)
class Allow:
    pass


@dataclass(frozen=True)
class Deny:
    reason: str
    # the line of this file that made it: what the log can say of a denial without a word of the repo (SP11 §4)
    at: str = field(default_factory=lambda: journal.caller(3), compare=False, repr=False)


@dataclass(frozen=True)
class Rewrite:
    command: str


Decision = Union[Allow, Deny, Rewrite]

AW_FORMS = (("aw",), ("python3", "aw/aw.py"), ("python", "aw/aw.py"))
GIT_SUBCOMMANDS = ("status", "diff", "log", "show")
GIT_NEEDS_FLAGS = ("diff", "log", "show")
GIT_ADDED_FLAGS = ("--no-textconv", "--no-ext-diff")
_GIT_LONG_BANNED = ("--output", "--ext-diff", "--textconv")
# commands that only read, whatever their flags: as good as the reading tool, which is never refused (D-225)
_OPEN_READERS = ("ls", "cat", "head", "tail", "wc", "grep", "stat", "pwd")
# these read too, but a flag makes them write or run something (`-i`, `-delete`, `-exec`, `--pre`, `-C`)
_READERS = ("less", "more", "rg", "find", "sed", "awk", "file")
_OPERATORS = ";&|<>()`\n"

_HOW = "chạy lệnh của dự án bằng `aw run -- <lệnh>`, đọc file bằng tool đọc, sửa file bằng tool sửa"


def _operator(command: str) -> Optional[str]:
    """The first shell operator outside quotes (inside double quotes only `$` and a backtick count);
    `"?"` for a quote that never closes."""
    quote = ""
    i = 0
    while i < len(command):
        c = command[i]
        if quote == "'":
            if c == "'":
                quote = ""
        elif quote == '"':
            if c == "\\":
                i += 1
            elif c == '"':
                quote = ""
            elif c in "$`":
                return c
        elif c == "\\":
            i += 1
        elif c in "'\"":
            quote = c
        elif c == "$" or c in _OPERATORS:
            return "\\n" if c == "\n" else c
        i += 1
    return "?" if quote else None



def _banned_git_flag(tokens: List[str]) -> Optional[str]:
    for t in tokens:
        if t == "-o" or (t.startswith("-o") and not t.startswith("--")):
            return t
        for flag in _GIT_LONG_BANNED:
            if t == flag or t.startswith(flag + "="):
                return t
    return None


def _git(tokens: List[str]) -> Decision:
    if len(tokens) < 2 or tokens[1] not in GIT_SUBCOMMANDS:
        return Deny("git chỉ được `status`, `diff`, `log`, `show`, và tên lệnh con phải đứng ngay sau `git`; lệnh khác do người làm")
    banned = _banned_git_flag(tokens[2:])
    if banned is not None:
        return Deny("cờ `%s` của git không được dùng (nó ghi file hay chạy lệnh ngoài); bỏ cờ đó" % shown(banned))
    if tokens[1] in GIT_NEEDS_FLAGS:
        missing = [f for f in GIT_ADDED_FLAGS if f not in tokens[2:]]
        if missing:
            return Rewrite(shlex.join(tokens[:2] + missing + tokens[2:]))
    return Allow()


def shell_rule(command: str) -> Decision:
    """Judge a shell command from its text alone (spec §5.1.1). It does not know the stage."""
    if not command.strip():
        return Deny("lệnh rỗng; chạy `aw next` để biết việc kế")
    op = _operator(command)
    if op == "?":
        return Deny("lệnh có dấu nháy không đóng; viết lại một lệnh đơn")
    if op is not None:
        return Deny("lệnh có toán tử shell `%s` ngoài dấu nháy; mỗi lần gọi một lệnh đơn, không nối, không chuyển hướng" % op)
    try:
        tokens = shlex.split(command)
    except ValueError:
        return Deny("lệnh có dấu nháy không đóng; viết lại một lệnh đơn")
    if not tokens:
        return Deny("lệnh rỗng; chạy `aw next` để biết việc kế")
    for form in AW_FORMS:
        if tuple(tokens[: len(form)]) == form:
            said = [t for t in tokens[len(form) :] if not t.startswith("-")]
            called = said[0] if said else ""
            if called == "person":
                return Deny("`aw person` chỉ hook gọi: nó ghi dấu của người. Dừng lại và chờ người gõ lệnh")
            if called == "say":
                return Deny("`aw say` ghi lời của người: chỉ người gõ. Dừng lại và chờ người gõ lệnh")
            if called in ("publish", "forge"):
                return Deny("`aw %s` đẩy nhánh hay mở PR: chỉ lệnh của người gọi tới nó. Dừng lại và chờ người gõ lệnh" % called)
            if called == "merge":
                return Deny("`aw merge` merge việc này: chỉ người gõ. Dừng lại và chờ người gõ lệnh")
            if called == "rule" and said[1:2] and said[1] not in ("propose", "use"):
                return Deny("`aw rule %s` là lệnh của người: chỉ người đặt và thu hồi luật. Agent chỉ trình (`aw rule propose`) hay quyết mục luật để cho agent (`aw rule use`)" % shown(said[1]))
            return Allow()
    if tokens[0] == "git":
        return _git(tokens)
    if tokens[0] == "cd":
        return Deny("không đổi thư mục: mọi lệnh chạy ở gốc worktree; " + _HOW)
    if tokens[0] in _OPEN_READERS:
        return Allow()
    if tokens[0] in _READERS:
        return Deny("đọc và tìm file bằng tool đọc, tool tìm, `ls` hay `grep`, không bằng `%s`; " % shown(tokens[0]) + _HOW)
    return Deny("lệnh `%s` không được chạy trực tiếp: " % shown(tokens[0]) + _HOW)


# --- the rule of the whole tool call (spec §5.1) ----------------------------------------------------

KINDS = ("read", "write", "shell", "fetch", "search", "subagent", "inert", "other")
WAITING = ("human", "stuck", "done", *loop.SAID)  # steps in which the agent changes nothing
_REVIEW_DRAFT = re.compile(r"review/[^/]+\.md")
_PROTECTED_FIRST = (".claude", "aw", ".git", ".aw")
_WAIT = "Máy đang chờ người. Dừng lại, chạy `aw show` và in cho người các lệnh cần gõ."
# the words of the person come first (`loop.SAID`): what the agent is told instead of `_WAIT`
HELD = {
    "directive": "Người vừa nói thêm (%s): chạy `aw next` rồi xếp loại trước.",
    "paused": "Người cho việc này tạm dừng. Dừng lại, đừng sửa gì; người gõ `/aw tiếp` thì việc chạy tiếp.",
    "cancelled": "Người đã huỷ việc này. Dừng lại, đừng sửa gì; việc mới thì người mở ở checkout chính.",
}
_OVER = "Việc này đã xong, không chờ ai duyệt gì. Dừng lại, chạy `aw next` và nói cho người những dòng còn lại; việc mới thì người mở ở checkout chính."

# the declaration in force is the one at the base of the work (spec SP3c §5.5), not the file of the worktree
_REDECLARE = (
    "sửa `%s` trên nhánh đích, chạy `aw approve declaration` ở đó, đẩy lên `origin`, rồi `aw sync` ở việc này (việc quay về `plan`); "
    "sửa trong worktree này không có tác dụng" % DECLARATION
)


def PROTECTED(rel: Sequence[str], name: str) -> bool:  # noqa: N802 — read as a constant table
    """Is the path (parts, relative to the worktree root) one that no write may touch (spec §5.1)?"""
    parts = [p.casefold() for p in rel]
    if any(p == ".git" for p in parts):
        return True
    if parts[:3] == [".aw", "draft", name.casefold()]:
        return False
    return bool(parts) and (parts[0] in _PROTECTED_FIRST or parts[:2] == ["docs", "aw"])


def _is_result(parts: Sequence[str], name: str) -> bool:
    """Is it the file in which a judge or review session hands in its result? The package names this path and
    `aw save` takes the result from no other (D-223); whether that pass was asked of a session is checked there."""
    folder = (*judge.PACKAGES.split("/"), name)
    if tuple(parts[:-1]) != folder:
        return False
    return parts[-1] == reviewer.RESULT_NAME or judge.pass_of_result(parts[-1]) is not None


def _is_aw(command: str) -> bool:
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    return any(tuple(tokens[: len(form)]) == form for form in AW_FORMS)


def _only_reads(command: str) -> bool:
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    return bool(tokens) and tokens[0] in _OPEN_READERS


def _pinned(command: str, root: Path) -> Decision:
    """An allowed `aw …`, run by the engine the repo pins: a bare `aw` on `PATH` may be another one (D-161, D-225)."""
    said = command.strip()
    if said.split(None, 1)[0] != "aw" or not spelled.pinned(root):
        return Allow()
    return Rewrite(spelled.CALL + said[len("aw") :])


def _write_rule(raw: str, cwd: Path, root: Path, name: str, stage: str) -> Decision:
    path = Path(raw)
    if not path.is_absolute():
        path = cwd / path
    try:
        real = Path(os.path.realpath(path))
        rel = real.relative_to(Path(os.path.realpath(root)))
    except (ValueError, OSError):
        return Deny("không ghi ra ngoài worktree của việc: %s; ghi nháp ở `.aw/draft/%s/` rồi `aw save <file>`" % (shown(raw), name))
    parts = rel.parts
    where = shown(rel.as_posix())
    if _is_result(parts, name):
        return Allow()
    if rel.as_posix() == DECLARATION:
        return Deny("`%s` do người giữ, agent không sửa. Nếu cần đổi, báo người: %s" % (DECLARATION, _REDECLARE))
    if not parts or PROTECTED(parts, name):
        return Deny("`%s` do engine giữ, không ghi trực tiếp; nháp ở `.aw/draft/%s/`, lưu bằng `aw save <file>`" % (where, name))
    draft = parts[:3] == (".aw", "draft", name)
    if draft and stage == "verify":
        inner = "/".join(parts[3:])
        if _REVIEW_DRAFT.fullmatch(inner):
            return Allow()
        return Deny("ở `verify` chỉ ghi bản rà `.aw/draft/%s/review/<n>.md`, rồi `aw save` nó" % name)
    if draft or stage == "implement":
        return Allow()
    return Deny("ở stage `%s` chỉ ghi nháp ở `.aw/draft/%s/`; lưu bằng `aw save <file>`" % (stage, name))


def _same_site(url: str, prefix: str) -> bool:
    try:
        u, p = urlsplit(url), urlsplit(prefix)
        if u.scheme not in ("http", "https") or u.scheme != p.scheme:
            return False
        if "@" in u.netloc or u.hostname is None or u.hostname != p.hostname or u.port != p.port:
            return False
    except ValueError:
        return False
    lowered = u.path.lower()
    if "\\" in u.path or ";" in u.path or "%5c" in lowered or "%2f" in lowered:  # a parser may read these as `/` (finding I3)
        return False
    if any(seg in ("..", ".") for seg in unquote(u.path).split("/")):
        return False
    base = p.path or "/"
    return u.path == base or u.path.startswith(base if base.endswith("/") else base + "/")


def _fetch_rule(url: str, prefixes: List[str]) -> Decision:
    if any(_same_site(url, prefix) for prefix in prefixes):
        return Allow()
    return Deny("chỉ lấy được URL nằm dưới một nguồn do người thêm (`aw source add`, hay từ `operate`) hay `## Extra sources` của lời khai: %s" % shown(url))


def _matches(tool: str, patterns: List[str]) -> bool:
    return any(fnmatch.fnmatchcase(tool, pattern) for pattern in patterns)


def _sources_of(ctx: Any) -> List[str]:
    """`Ref` of the sources only the engine lets a person add: `person` rows come from `aw source add`,
    `operate` rows from `aw start --ops`; what the agent writes itself (`ticket`, `document`, …) grants
    nothing (finding I2)."""
    prefixes: List[str] = []
    doc = ctx.parsed(WORK_ITEM_FILE).doc
    for row in doc.tables.get("Sources", []) if doc is not None else []:
        if row.get("Kind", "") not in ("person", "operate"):
            continue
        ref = row.get("Ref", "")
        if ref.startswith(("http://", "https://")):
            prefixes.append(ref)
    return prefixes


def _has_git(path: Path) -> bool:
    """Is `path` in a tree that has a `.git` (a directory, or the file of a worktree)?"""
    try:
        here = path.resolve()
    except OSError:
        return True  # cannot tell: treat as a repo, so that a failure is a denial
    return any((p / ".git").exists() for p in (here, *here.parents))


def _inside(path: Path, root: Path) -> bool:
    try:
        Path(os.path.realpath(path)).relative_to(Path(os.path.realpath(root)))
    except (ValueError, OSError):
        return False
    return True


def reads_only(kind: str, command: str) -> Optional[Deny]:
    """Why a judge or review the engine started may not make this call; None when it only reads. It runs under the
    settings of the worktree, which let the session that writes run `aw …` without asking (D-225)."""
    if kind in ("read", "inert"):
        return None
    if kind == "shell" and not _is_aw(command) and not isinstance(shell_rule(command), Deny):
        return None
    return Deny("phiên chấm do engine gọi chỉ đọc: tool đọc, `git status`, `diff`, `log`, `show`; trả kết quả ở câu trả lời")


_CACHE = ".aw/guard-step.json"


def _cache_key(item: WorkDir, git: Git) -> str:
    """What the computed step depends on: every file of the work (`state.json`, where the stage
    moves by `aw next`, plus the saved artifacts and evidence the checks read) and the declaration
    text. A commit without a save moves neither, so it does not invalidate the cache (D-163 finding 2)."""
    parts = []
    for path in sorted(item.path.rglob("*")):
        if path.is_file():
            rel = path.relative_to(item.path).as_posix()
            parts.append(rel + "\x00" + path.read_bytes().decode("utf-8", "surrogateescape"))
    declared = git.root / "aw" / "repo.md"
    parts.append(declared.read_bytes().decode("utf-8", "surrogateescape") if declared.is_file() else "")
    return digest("\x00".join(parts))


def _cached_step(git: Git, key: str) -> Optional[Dict[str, Any]]:
    """The cached step data for `key`, or None (missing, stale, broken: compute and store again).
    The agent cannot forge it through guarded tools: the write rule allows drafts only, inside
    `.aw/draft/<work>/`, and this file sits at `.aw/guard-step.json`."""
    try:
        data = json.loads((git.root / _CACHE).read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("format") != 2 or data.get("key") != key:
        return None
    if not isinstance(data.get("stage"), str) or "why" not in data or not isinstance(data["why"], (str, type(None))):
        return None
    if not isinstance(data.get("patterns"), list) or not isinstance(data.get("prefixes"), list):
        return None
    return data


def _store_step(git: Git, key: str, stage: str, why: Optional[str], patterns: List[str], prefixes: List[str]) -> None:
    payload = {
        "format": 2,
        "key": key,
        "stage": stage,
        "why": why,
        "patterns": patterns,
        "prefixes": prefixes,
    }
    write_atomic(git.root / _CACHE, json.dumps(payload, ensure_ascii=False) + "\n")


def _held(step: loop.Step) -> Optional[str]:
    """What the agent is told when `step` is not its own to do; None when it is."""
    if step.kind in HELD:
        return HELD[step.kind] % shown(", ".join(step.items)) if "%s" in HELD[step.kind] else HELD[step.kind]
    return _OVER if step.kind == "done" else _WAIT if step.kind in WAITING else None


def _unread(e: Exception) -> str:
    what, mark, way = str(e).partition(RESCUE)
    return "không đọc được trạng thái của việc (%s). Dừng lại và báo người; người chạy `aw next` ở terminal để xem lỗi%s" % (shown(what), mark + way)


def decide(kind: str, tool: str, payload: Mapping[str, Any], cwd: Path, root: Optional[Path] = None) -> Decision:
    """The rule for one tool call. `kind` is neutral (see `KINDS`); `payload` holds what the adapter
    drew out of the call: `path` (write), `command` (shell), `url` (fetch). `root` is the project the
    agent was started in, when the adapter knows it: the work is looked up there, and a call whose
    `cwd` is outside it (a subagent in a worktree of its own) is not free (review finding C1)."""
    if kind in ("read", "inert"):
        return Allow()
    base = cwd if root is None else root
    try:
        git = Git(Path(Git(base).run("rev-parse", "--show-toplevel").rstrip("\r\n")))
        name = work._work_of(git.run("branch", "--show-current").strip())
    except Exception as e:  # noqa: BLE001
        journal.unexpected(e)
        if _has_git(base):  # git is there but fails: never let a call through (spec §5.1.2)
            return Deny("`aw guard` không chạy được (git: %s). Dừng lại và báo người; người chạy `aw next` ở terminal để xem lỗi." % shown(str(e)))
        return Allow()  # not a repo at all: not the worktree of a work
    if name is None:
        return Allow()
    if root is not None and not _inside(cwd, git.root):
        return Deny("lệnh gọi này chạy ngoài worktree của việc (%s); chỉ làm việc trong worktree đó" % shown(str(cwd)))
    if kind == "shell":
        # the stage cannot change the answer for a command that is refused anyway or is `aw …` itself;
        # only `git …` depends on it, and finding the stage costs well over a second (SP5a Task 8)
        command = str(payload.get("command", ""))
        first = shell_rule(command)
        if isinstance(first, Deny) or _only_reads(command):
            return first
        if _is_aw(command):
            return _pinned(command, git.root)
    stage = ""
    patterns: List[str] = []
    prefixes: List[str] = []
    why: Optional[str] = None
    key = ""
    try:
        item = work.current(git)
        key = _cache_key(item, git)
        cached = _cached_step(git, key)
    except Exception as e:  # noqa: BLE001
        journal.unexpected(e)
        cached = None
        why = _unread(e)
    if cached is None and why is None:
        try:
            ctx = commands.build(item)
            step = loop.peek(lambda: ctx)
            stage = step.stage
            why = _held(step)
            declared = ctx.declaration
            patterns = []
            prefixes = _sources_of(ctx)
            if declared is not None:
                if "Agent tools" not in declared.unapproved_parts:
                    patterns = list(declared.declaration.agent_tools(stage))
                if "Extra sources" not in declared.unapproved_parts:
                    prefixes += [w for w in declared.declaration.extra_sources() if w.startswith(("http://", "https://"))]
            _store_step(git, key, stage, why, patterns, prefixes)
        except loop.NotImplementedStage as e:
            stage, why = e.stage, "stage `%s` thuộc lát sau của engine nên chưa có luật; chỉ chạy `aw …` và đọc file" % shown(e.stage)
        except Exception as e:  # noqa: BLE001 — state.json or something else unreadable: the narrow rule, never the wide one
            journal.unexpected(e)
            why = _unread(e)
    if cached is not None:
        stage = str(cached.get("stage", ""))
        why = cached.get("why")
        patterns = [str(p) for p in cached.get("patterns") or []]
        prefixes = [str(p) for p in cached.get("prefixes") or []]
    if why is not None:  # only `read`, `inert`, and what was answered above: `aw …` and the commands that only read
        return Deny(why)
    if kind == "shell":
        return shell_rule(str(payload.get("command", "")))
    if kind == "write":
        return _write_rule(str(payload.get("path", "")), Path(cwd), git.root, name, stage)
    if kind == "subagent":
        return Allow()
    if kind == "fetch":
        return _fetch_rule(str(payload.get("url", "")), prefixes)
    if _matches(tool, patterns):  # `search` and `other` only
        return Allow()
    return Deny(
        "tool `%s` chưa được cho ở stage `%s`; làm tiếp không có nó. Người muốn mở thì thêm dòng `| %s | %s |` vào `## Agent tools`: %s"
        % (shown(tool), stage, stage, shown(tool), _REDECLARE)
    )
