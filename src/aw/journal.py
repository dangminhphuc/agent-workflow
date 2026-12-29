"""The diagnostic log of the engine where it runs (spec SP11, D-226): what the repo of the engine learns from.

A command of the CLI, a hook, a judge, a command of the project: each leaves one line in
`.aw/log/<work>.jsonl` of the main checkout. The log is no evidence: no checker reads it. Nothing here raises, prints
or changes what a command does; what cannot be written is lost.

What a person typed, code and the output of a command never go in. The free text there is (`text`, the engine's own
words; `said`, the end of the stderr of a judge) is scanned and masked first (INV-015).
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

from aw import __version__
from aw.console import Refused
from aw.git import GitError
from aw.secrets import DEFAULT_PII, mask_pii, scan_secrets
from aw.spelled import root_of
from aw.state import StateError
from aw.text import digest

FORMAT = "aw-log/1"
FOLDER = ".aw/log"
LIMIT = 4 << 20  # bytes of one file; the one before it is kept, so a work takes at most about twice this
TEXT_LIMIT = 2000  # characters of `text` and of `said`
OFF = "AW_LOG"  # `0` switches the log off
OUTSIDE = "repo"  # the name of the file for what runs outside a work

_SCANNED = 1 << 16  # characters of a text that are looked at
_CODES = 20
_FRAMES = 12
_FREE = {"text": False, "said": True}  # the free texts; whether it is their end that is kept
_HIDDEN = "(một dòng bị ẩn: giống secret)"
_ENCODED = re.compile(r"\s*[A-Za-z0-9+/=]{40,}\s*")  # a line of a key whose head was cut off
_BRANCH = re.compile(r"ref: refs/heads/aw/([0-9A-Za-z][0-9A-Za-z-]{0,99})\s*")
_SOURCE = os.path.dirname(os.path.dirname(__file__))  # a folder, or the `.pyz`
# a `where` is a line of the released version; a run from the source tree says it is not that
_ENGINE = __version__ + ("+src" if os.path.isdir(_SOURCE) else "")

# a code of the interface, the id of an item, or the engine's own name of something: nothing of the repo
_CODE = re.compile(
    r"\b(?:CAP-[a-z]+-\d{2}|INV-\d{3}|(?:REQ|ALERT|Q|NOTICE|DEC|DES|TSK|FIND|EXC|CMT|OPS)-\d{1,6})\b"
    r"|\b(?:plan|require|design|breakdown|operate)-(?:stage|isolated)\b"
)
_NAMES = frozenset(
    ("declaration", "touched", "work-item", "requirements", "design", "task-plan", "review-report", "open-questions", "merge", "signals")
)


# what the default export keeps: codes, numbers, places in the engine; a field added later stays out until it is put here
_KEPT = frozenset(
    ("format", "at", "engine", "run", "work", "kind", "name", "ms", "exit", "stage", "step", "codes", "items", "sig", "error", "where", "frames")
    + ("decision", "tool", "event", "asked", "outcome", "cause", "tests", "failed", "problem")
)


class _Run:
    """One process of the engine: where its lines go, and the measures that are open."""

    def __init__(self, here: Path, quiet: bool) -> None:
        self.id = uuid.uuid4().hex[:10]
        self.quiet = quiet
        self.place = _place(here)
        self.open: List[Dict[str, Any]] = []


_run: Optional[_Run] = None


# --- where the lines go -----------------------------------------------------------------------------


def _place(here: Path) -> Optional[Tuple[Path, str]]:
    """(the main checkout, the work of this worktree or `repo`), read without starting git; None outside a repo."""
    try:
        root = root_of(here)
        if root is None:
            return None
        gitdir = common = root / ".git"
        if gitdir.is_file():
            gitdir = common = root / gitdir.read_text(encoding="utf-8").split("gitdir:", 1)[1].strip()
            shared = gitdir / "commondir"
            if shared.is_file():
                common = (gitdir / shared.read_text(encoding="utf-8").strip()).resolve()
        branch = _BRANCH.fullmatch((gitdir / "HEAD").read_text(encoding="utf-8"))
        return common.parent if common.name == ".git" else root, branch.group(1) if branch else OUTSIDE
    except (OSError, ValueError, IndexError):
        return None


def _append(main: Path, name: str, line: bytes) -> None:
    """Add one line with one write, so that processes writing at once do not mix; put a full file aside."""
    folder = main.joinpath(*FOLDER.split("/"))
    if folder.parent.is_symlink() or folder.is_symlink():
        return
    folder.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"  # git leaves the folder alone in any repo, set up or not (D-226)
    if not ignore.is_file():
        ignore.write_bytes(b"*\n")
    path = folder / (name + ".jsonl")
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    handle = os.open(str(path), flags, 0o600)
    try:
        os.write(handle, line)
        stat = os.fstat(handle)
    finally:
        os.close(handle)
    if stat.st_size > LIMIT and path.stat().st_ino == stat.st_ino:  # else another process did it already
        os.replace(path, folder / (name + ".1.jsonl"))


def _clean(text: str, end: bool) -> str:
    """At most `TEXT_LIMIT` characters of `text`, from its `end` or its start, with no secret and no personal data.
    A line cut in two is dropped: half a secret does not look like one."""
    if len(text) > _SCANNED:
        text = text[-_SCANNED:].partition("\n")[2] if end else text[:_SCANNED].rpartition("\n")[0]
    kept: List[str] = []
    for line in text.split("\n"):
        hits = scan_secrets(line)
        kept.append(_HIDDEN if hits or _ENCODED.fullmatch(line) else line)
        if any(hit.kind == "private-key" for hit in hits):
            break  # the lines after it are the key
    said = mask_pii("\n".join(kept), DEFAULT_PII, True)
    return said[-TEXT_LIMIT:] if end else said[:TEXT_LIMIT]


def _write(run: _Run, kind: str, name: str, fields: Dict[str, Any]) -> None:
    try:
        if run.place is None or os.environ.get(OFF) == "0":
            return
        main, work = run.place
        line: Dict[str, Any] = {
            "format": FORMAT,
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "engine": _ENGINE,
            "run": run.id,
            "work": work,
            "kind": kind,
            "name": name,
        }
        for key, value in fields.items():
            if key not in _FREE:
                line[key] = value
            elif value and not run.quiet:
                line[key] = _clean(str(value), _FREE[key])
        _append(main, work, (json.dumps(line, ensure_ascii=False) + "\n").encode("utf-8", "replace"))
    except Exception:  # noqa: BLE001 — the log is never why something fails
        pass


# --- what the engine tells --------------------------------------------------------------------------


@contextmanager
def timed(kind: str, name: str, here: Optional[Path] = None, quiet: bool = False) -> Iterator[Dict[str, Any]]:
    """Measure what runs inside and write one line at its end, with what is put into the dict or `attach`ed. `here` is
    for the outermost one, which opens the log of this process: with none open nothing is written. `quiet`: a run in
    which a person speaks; no free text of it is kept."""
    global _run
    outermost = here is not None and _run is None
    if outermost and here is not None:
        _run = _Run(here, quiet)
    run = _run
    fields: Dict[str, Any] = {}
    if run is not None:
        run.open.append(fields)
    started = time.monotonic()
    try:
        yield fields
    except BaseException as e:
        fields.setdefault("error", type(e).__name__)
        raise
    finally:
        if run is not None:
            run.open.pop()
            _write(run, kind, name, {"ms": round((time.monotonic() - started) * 1000), **fields})
        if outermost:
            _run = None


def move(here: Path) -> None:
    """The run is about the repo of `here` (a hook is told of it after it started)."""
    if _run is not None:
        _run.place = _place(here)


def attach(**fields: Any) -> None:
    """Add to the line of the innermost measure that is open."""
    if _run is not None and _run.open:
        _run.open[-1].update(fields)


def codes(texts: Sequence[str]) -> List[str]:
    """What of `texts` is a code or a name of the engine, in order, each once."""
    found: Dict[str, None] = {}
    for text in texts:
        for code in [text] if text in _NAMES else _CODE.findall(text):
            found[code] = None
    return list(found)[:_CODES]


def step(stage: str, kind: str, items: Sequence[str], text: str) -> None:
    """The step `aw next` answered. Its words are kept when the engine wrote them all: a step of another kind may
    quote what a person said (why an artifact was sent back)."""
    attach(stage=stage, step=kind, codes=codes(items), items=len(items))
    if items:
        attach(sig=digest("\n".join(items)).split(":", 1)[1][:8])
    if kind in ("fix", "stuck", "session"):
        attach(text="\n".join([*items, text]))


def _shown(filename: str) -> str:
    """The file of a frame: from the package on for the engine, else its bare name (a path may tell who runs it)."""
    if filename.startswith(_SOURCE + os.sep):
        inside = filename[len(_SOURCE) + 1 :].replace(os.sep, "/")
        if inside.startswith(("aw/", "aw_compiler/")):
            return inside
    return re.split(r"[\\/]", filename)[-1]


def caller(depth: int = 1) -> str:
    """The line of the engine that calls the function calling this one, `depth` frames up."""
    frame = sys._getframe(depth)
    return "%s:%d" % (_shown(frame.f_code.co_filename), frame.f_lineno)


def _frames(error: BaseException) -> List[str]:
    """Where `error` passed, outermost first: file, line and function, nothing it says."""
    found: List[str] = []
    trace = error.__traceback__
    while trace is not None:
        code = trace.tb_frame.f_code
        found.append("%s:%d %s" % (_shown(code.co_filename), trace.tb_lineno, code.co_name))
        trace = trace.tb_next
    return found


def refused(error: BaseException) -> None:
    """The command ends with `error`, which the engine raised on purpose."""
    frames = _frames(error)
    inside = [f for f in frames if f.startswith(("aw/", "aw_compiler/"))] or frames
    attach(error=type(error).__name__, codes=codes([str(error)]), text=str(error))
    if inside:
        attach(where=inside[-1].split(" ")[0])


def crash(error: BaseException, name: str = "") -> None:
    """One line of its own for an error the engine did not expect, whatever becomes of the command."""
    if _run is not None:
        _write(_run, "crash", name, {"error": type(error).__name__, "frames": _frames(error)[-_FRAMES:], "text": str(error)})


def unexpected(error: BaseException) -> None:
    """For an error that is turned into an answer: `crash`, or only its name when the engine raised it on purpose."""
    if isinstance(error, (Refused, GitError, StateError)):
        attach(error=type(error).__name__)
    else:
        crash(error)


# --- taking it home ---------------------------------------------------------------------------------


def _read(path: Path) -> Tuple[List[Dict[str, Any]], int]:
    """The lines of a log file, and how many could not be read."""
    found: List[Dict[str, Any]] = []
    bad = 0
    for raw in path.read_bytes().split(b"\n"):
        if not raw.strip():
            continue
        try:
            line = json.loads(raw.decode("utf-8"))
        except ValueError:
            line = None
        if isinstance(line, dict) and line.get("format") == FORMAT:
            found.append(line)
        else:
            bad += 1
    return found, bad


def _pared(line: Dict[str, Any], work: str) -> Dict[str, Any]:
    return {**{k: v for k, v in line.items() if k in _KEPT}, "work": work}


def export(here: Path, full: bool) -> str:
    """Put the log of the repo of `here` into one file, beside the log and as unseen by git; what to tell the person.
    Unless `full`, no word but the engine's codes: free text and names of works stay here (D-226)."""
    place = _place(here)
    folder = place[0].joinpath(*FOLDER.split("/")) if place is not None else None
    names = sorted({p.name.split(".")[0] for p in folder.glob("*.jsonl")}) if folder is not None else []
    if folder is None or not names:
        raise Refused("chưa có log nào của repo này (biến `%s=0` tắt log)" % OFF)
    works = [name for name in names if name != OUTSIDE]
    out: List[Dict[str, Any]] = []
    dropped = 0
    try:
        for name in names:
            for path in (folder / (name + ".1.jsonl"), folder / (name + ".jsonl")):
                if path.is_file():
                    found, bad = _read(path)
                    dropped += bad
                    out += found if full else [_pared(x, "w%d" % (works.index(name) + 1) if name in works else OUTSIDE) for x in found]
        head = {
            "format": FORMAT,
            "kind": "export",
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "engine": _ENGINE,
            "python": "%d.%d.%d" % sys.version_info[:3],
            "os": sys.platform,
            "full": full,
            "works": len(works),
            "lines": len(out),
            "dropped": dropped,
        }
        target = folder / "export" / ("aw-log-%s%s.jsonl" % (time.strftime("%Y%m%d-%H%M%S"), "-full" if full else ""))
        target.parent.mkdir(exist_ok=True)
        target.write_bytes("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in [head, *out]).encode("utf-8"))
        target.chmod(0o600)
    except OSError as e:
        raise Refused("không xuất được log: %s" % (e.strerror or type(e).__name__)) from e
    said = ["đã xuất %d dòng của %d việc:" % (len(out), len(works)), "  %s" % target]
    if dropped:
        said.append("bỏ %d dòng không đọc được" % dropped)
    if full:
        said.append("bản đầy đủ: có lời engine đã nói, có thể có đường dẫn file và tên yêu cầu. Đọc lại trước khi đưa cho ai.")
    else:
        said.append("chỉ có mã, số đo và chỗ trong mã engine. Cần cả lời engine đã nói thì thêm `--full`.")
    said.append("Ở repo engine: `python tools/log_report.py <file>`. Đừng đưa file này vào git.")
    return "\n".join(said)
