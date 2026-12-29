"""Read a log that `aw log export` made in a repo that uses the engine (spec SP11 §6): what cost time, what came back,
where the work stood still, what was refused, what broke. Prints to the screen only.

A log is never to be pushed with the engine (D-226): a file inside this repo that git does not ignore is refused.
Imports nothing of the engine: the log may come from another version of it.

    python tools/log_report.py <aw-log-….jsonl>
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
FORMAT = "aw-log/1"
TOP = 12  # rows of a section
REPEAT = 3
WAITING = ("human", "session", "stuck")
STOPPED = ("KeyboardInterrupt", "SystemExit")

Line = Dict[str, Any]
Lookup = Callable[[str, str], Optional[str]]
_WHERE = re.compile(r"(aw(?:_compiler)?/[\w/]+\.py):([1-9][0-9]{0,5})")
_PIN = re.compile(r"^- Engine: (\S+) sha256:([0-9a-f]{64})\s*$", re.MULTILINE)
_VERSION = re.compile(r"[0-9][0-9A-Za-z.+-]{0,40}")


class Source:
    """The line of the engine a place names, read at the tag of its version; None when there is no such tag, or when
    the engine that made the export (`head`) has another sha256 than the release that tag pins in `aw/repo.md`."""

    def __init__(self, root: Path, head: Optional[Line] = None) -> None:
        self._root = root
        self._files: Dict[Tuple[str, str], List[str]] = {}
        self.unreleased = ""  # a version whose number the engine of the log bears without being it
        engine, sha256 = str((head or {}).get("engine")), (head or {}).get("sha256")
        if isinstance(sha256, str) and _VERSION.fullmatch(engine):
            pinned = _PIN.search(_git(root, "show", "v%s:aw/repo.md" % engine).stdout)
            if pinned is not None and pinned.groups() != (engine, sha256):
                self.unreleased = engine

    def __call__(self, engine: str, where: str) -> Optional[str]:
        found = _WHERE.fullmatch(where)
        if found is None or not _VERSION.fullmatch(engine) or engine == self.unreleased:
            return None
        key = (engine, found.group(1))
        if key not in self._files:
            done = _git(self._root, "show", "v%s:src/%s" % key)
            self._files[key] = done.stdout.split("\n") if done.returncode == 0 else []
        lines, at = self._files[key], int(found.group(2)) - 1
        if at >= len(lines):
            return None
        said = lines[at].strip()
        if said.endswith("(") and at + 1 < len(lines):
            said += " " + lines[at + 1].strip()
        return said or None


def _git(where: Path, *argv: str) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(["git", *argv], cwd=str(where), capture_output=True, text=True, encoding="utf-8", errors="replace")


# --- one line of the log, which may hold anything ---------------------------------------------------


def _shown(value: Any, limit: int = 160) -> str:
    """One printable line: the log comes from another machine."""
    text = " ".join("".join(c if c.isprintable() else " " for c in str(value)).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _word(line: Line, key: str) -> str:
    value = line.get(key)
    return _shown(value) if isinstance(value, (str, int)) else ""


def _words(line: Line, key: str) -> List[str]:
    value = line.get(key)
    return [_shown(x) for x in value] if isinstance(value, list) else []


def _ms(line: Line) -> int:
    value = line.get("ms")
    return value if isinstance(value, int) else 0


def _time(line: Line) -> Optional[datetime]:
    try:
        return datetime.strptime(str(line.get("at")), "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def _clock(line: Line) -> str:
    at = _time(line)
    return at.strftime("%m-%d %H:%M") if at is not None else "?"


def _long(ms: float) -> str:
    seconds = ms / 1000
    if seconds < 1:
        return "%dms" % ms
    if seconds < 60:
        return "%.1fs" % seconds
    minutes, left = divmod(int(round(seconds)), 60)
    return "%dm%02ds" % (minutes, left) if minutes < 60 else "%dh%02dm" % divmod(minutes, 60)


def _step(line: Line) -> str:
    return "%s/%s" % (_word(line, "stage"), _word(line, "step")) if line.get("step") else ""


# --- the sections: a title and its rows; no row, no section -----------------------------------------


def _costs(lines: Sequence[Line]) -> List[str]:
    spent: Dict[str, List[int]] = {}
    for line in lines:
        kind = _word(line, "kind")
        if kind == "crash":
            continue
        name = " ".join(x for x in ([] if kind == "command" else [kind]) + [_word(line, "tool" if kind == "guard" else "event" if kind == "person" else "name"), _step(line)] if x)
        spent.setdefault(name, []).append(_ms(line))
    rows = sorted(spent.items(), key=lambda x: -sum(x[1]))[:TOP]
    head = ["%8s %5s %8s %8s  %s" % ("tổng", "lần", "giữa", "lâu nhất", "lệnh (gồm cả thứ nó chạy bên trong)")] if rows else []
    return head + ["%8s %5d %8s %8s  %s" % (_long(sum(ms)), len(ms), _long(median(ms)), _long(max(ms)), name) for name, ms in rows]


def _prices(lines: Sequence[Line]) -> List[str]:
    """What the judges and the reviews cost, by pass; how many told it, since a command need not (spec SP12 §3)."""
    asked: Dict[str, List[Line]] = {}
    for line in lines:
        if line.get("kind") == "judge" and (line.get("asks") or line.get("outcome") == "judged" or line.get("cause")):
            asked.setdefault(_word(line, "name"), []).append(line)

    def total(found: Sequence[Line], key: str) -> float:
        return float(sum(x[key] for x in found if type(x.get(key)) in (int, float)))

    if not any("usd" in x or "tokens_out" in x for found in asked.values() for x in found):
        return []
    rows = ["%8s %5s %8s %10s %10s %10s  %s" % ("USD", "lượt", "có giá", "vào", "ra", "từ đệm", "lượt chấm, rà")]
    for name, found in sorted(asked.items(), key=lambda x: -total(x[1], "usd"))[:TOP]:
        tokens = " ".join("%10d" % total(found, k) for k in ("tokens_in", "tokens_out", "tokens_cached"))
        rows.append("%8.3f %5d %8d %s  %s" % (total(found, "usd"), len(found), sum("usd" in x for x in found), tokens, name))
    return rows


def _steps(lines: Sequence[Line]) -> List[List[Line]]:
    """The answers of `aw next`, cut into runs in which one work stood at the same step with the same codes."""
    runs: List[List[Line]] = []
    last: Dict[str, List[Line]] = {}
    for line in lines:
        if line.get("kind") != "command" or not line.get("step"):
            continue
        work = _word(line, "work")
        before = last.get(work)
        if before is not None and (_step(before[0]), _words(before[0], "codes")) == (_step(line), _words(line, "codes")):
            before.append(line)
        else:
            last[work] = [line]
            runs.append(last[work])
    return runs


def _repeats(lines: Sequence[Line]) -> List[str]:
    runs = [r for r in _steps(lines) if r[0].get("step") in ("fix", "stuck") and len(r) >= REPEAT]
    rows = []
    for run in sorted(runs, key=len, reverse=True)[:TOP]:
        same = Counter(_word(x, "sig") for x in run).most_common(1)[0][1]
        codes = ", ".join(_words(run[0], "codes")) or "(không có mã)"
        said = "%s  %s  %s  %d lần, cùng một nội dung %d  (%s → %s)"
        rows.append(said % (_word(run[0], "work"), _word(run[0], "stage"), codes, len(run), same, _clock(run[0]), _clock(run[-1])))
    return rows


def _waits(lines: Sequence[Line]) -> List[str]:
    runs = _steps(lines)
    found: List[Tuple[float, str]] = []
    for n, run in enumerate(runs):
        if run[0].get("step") not in WAITING:
            continue
        after = next((r[0] for r in runs[n + 1 :] if r[0].get("work") == run[0].get("work")), None)
        start, end = _time(run[0]), _time(after) if after is not None else None
        what = "%s  %s  %s  " % (_word(run[0], "work"), _step(run[0]), ", ".join(_words(run[0], "codes")) or "-")
        if start is None or (after is not None and end is None):
            continue
        if end is None:
            found.append((float("inf"), what + "chưa đi tiếp (từ %s)" % _clock(run[0])))
        else:
            seconds = (end - start).total_seconds()
            found.append((seconds, what + "%s (từ %s)" % (_long(seconds * 1000), _clock(run[0]))))
    return [row for _, row in sorted(found, key=lambda x: -x[0])[:TOP]]


def _places(lines: Sequence[Line], source: Lookup, name: str, note: str) -> List[str]:
    """How many lines say the same from the same place, and the words of the engine there."""
    counted = Counter((_word(x, name), _word(x, "engine"), _word(x, "where"), _word(x, note) if note else "") for x in lines)
    rows = []
    for (what, engine, where, more), count in counted.most_common(TOP):
        rows.append("%4d  %s" % (count, "  ".join(x for x in (what, where, more, _shown(source(engine, where) or "")) if x)))
    return rows


def _denials(lines: Sequence[Line], source: Lookup) -> List[str]:
    return _places([x for x in lines if x.get("kind") == "guard" and x.get("decision") in ("deny", "broken")], source, "tool", "")


def _refusals(lines: Sequence[Line], source: Lookup) -> List[str]:
    failed = [x for x in lines if x.get("kind") == "command" and x.get("error") and x.get("error") not in STOPPED]
    wrong = Counter(_word(x, "name") for x in failed if x.get("error") == "usage")
    rows = _places([x for x in failed if x.get("where")], source, "name", "error")
    return rows + ["%4d  %s  gọi sai cú pháp" % (n, name) for name, n in wrong.most_common(TOP)]


def _judges(lines: Sequence[Line], source: Lookup) -> List[str]:
    failed = [x for x in lines if x.get("kind") == "judge" and x.get("outcome") != "judged"]
    counted: Counter[Tuple[str, str, str]] = Counter()
    said: Dict[Tuple[str, str, str], str] = {}
    for x in failed:
        key = (_word(x, "name"), _word(x, "engine"), _word(x, "cause") or _word(x, "where") or _word(x, "error"))
        counted[key] += 1
        last = [part for part in str(x.get("said") or "").split("\n") if part.strip()]
        if last:
            said[key] = _shown(last[-1])
    rows = []
    for key, count in counted.most_common(TOP):
        name, engine, why = key
        rows.append("%4d  %s" % (count, "  ".join(x for x in (name, why, said.get(key) or _shown(source(engine, why) or "")) if x)))
    return rows


def _crashes(lines: Sequence[Line], source: Lookup) -> List[str]:
    counted: Counter[Tuple[str, str, str, Tuple[str, ...]]] = Counter()
    text: Dict[Tuple[str, str, str, Tuple[str, ...]], str] = {}
    for x in lines:
        if x.get("kind") == "crash" and x.get("error") not in STOPPED:
            key = (_word(x, "error"), _word(x, "name"), _word(x, "engine"), tuple(_words(x, "frames")))
            counted[key] += 1
            text[key] = _word(x, "text")
    rows = []
    for key, count in counted.most_common(TOP):
        error, name, engine, frames = key
        rows.append("%4d  %s" % (count, "  ".join(x for x in (error, name, text[key]) if x)))
        for frame in reversed(frames[-5:]):
            rows.append("        %s  %s" % (frame, _shown(source(engine, frame.split(" ")[0]) or "")))
    return [row.rstrip() for row in rows]


def _cut(lines: Sequence[Line]) -> List[str]:
    runs: Dict[str, List[Line]] = {}
    for line in lines:
        runs.setdefault(_word(line, "run"), []).append(line)
    rows = []
    for run in runs.values():
        stopped = next((x for x in run if x.get("kind") == "crash" and x.get("error") in STOPPED), None)
        inner = [x for x in run if x.get("kind") in ("judge", "run", "crash")]
        if stopped is not None:
            rows.append("%s  %s  người hay harness dừng  %s" % (_word(stopped, "work"), _clock(stopped), " ← ".join(_words(stopped, "frames")[-1:-4:-1])))
        elif len(inner) == len(run):  # the line of the command itself never came
            last = inner[-1]
            rows.append("%s  %s  bị giết sau %s %s" % (_word(last, "work"), _clock(last), _word(last, "kind"), _word(last, "name")))
    return rows[-TOP:]


def report(lines: Sequence[Line], source: Lookup) -> str:
    """What the lines of an export say. `source` gives the line of the engine at a place, if it can."""
    head = next((x for x in lines if x.get("kind") == "export"), {})
    lines = [x for x in lines if x.get("kind") != "export"]
    versions = sorted({_word(x, "engine") for x in lines if _word(x, "engine")})
    times = [t for t in (_time(x) for x in lines) if t is not None]
    works = {_word(x, "work") for x in lines} - {"repo", ""}
    out = [
        "Engine %s · Python %s · %s · %s" % (", ".join(versions) or "?", _word(head, "python") or "?", _word(head, "os") or "?", "bản đầy đủ" if head.get("full") else "bản rút gọn"),
        "%d việc · %d dòng%s%s" % (
            len(works), len(lines), " · %s → %s (UTC)" % (min(times).strftime("%Y-%m-%d %H:%M"), max(times).strftime("%Y-%m-%d %H:%M")) if times else "",
            " · bỏ %s dòng hỏng" % _word(head, "dropped") if head.get("dropped") else "",
        ),
    ]
    sections = (
        ("Tốn thời gian", _costs(lines)),
        ("Chi phí chấm, rà (ước tính)", _prices(lines)),
        ("Phát hiện lặp (từ %d lần liền)" % REPEAT, _repeats(lines)),
        ("Dừng ở đâu, chờ bao lâu", _waits(lines)),
        ("Guard chặn", _denials(lines, source)),
        ("Engine từ chối", _refusals(lines, source)),
        ("Lệnh chấm, rà hỏng", _judges(lines, source)),
        ("Engine lỗi", _crashes(lines, source)),
        ("Bị cắt ngang", _cut(lines)),
    )
    for title, rows in sections:
        if rows:
            out += ["", title] + ["  " + row for row in rows]
    empty = [title.split(" (")[0] for title, rows in sections if not rows]
    if empty:
        out += ["", "Không có: %s." % "; ".join(empty)]
    return "\n".join(out)


# --- the file ---------------------------------------------------------------------------------------


def exposed(path: Path) -> bool:
    """The file lies in a checkout of the engine and git tracks it or would take it."""
    top = _git(path.parent, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or not (Path(top.stdout.strip()) / "tools" / "log_report.py").is_file():
        return False
    tracked = _git(path.parent, "ls-files", "--error-unmatch", "--", path.name).returncode == 0
    return tracked or _git(path.parent, "check-ignore", "-q", "--", path.name).returncode != 0


def read(path: Path) -> List[Line]:
    found: List[Line] = []
    for raw in path.read_bytes().split(b"\n"):
        try:
            line = json.loads(raw.decode("utf-8"))
        except ValueError:
            continue
        if isinstance(line, dict) and line.get("format") == FORMAT:
            found.append(line)
    return found


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="log_report.py", description="Đọc log do `aw log export` xuất ở repo đích.")
    parser.add_argument("file", type=Path, help="file aw-log-….jsonl")
    path: Path = parser.parse_args(argv).file
    if not path.is_file():
        print("log_report: không có file %s" % path, file=sys.stderr)
        return 1
    if exposed(path.resolve()):
        print(
            "log_report: %s nằm trong repo engine mà git không bỏ qua, nên có thể bị đẩy lên GitHub (D-226).\n"
            "Chuyển nó ra ngoài repo, vào `.aw/`, hay trả lại tên `aw-log-….jsonl`; đã `git add` thì `git rm --cached` nó." % path,
            file=sys.stderr,
        )
        return 1
    lines = read(path)
    if not lines:
        print("log_report: %s không có dòng log nào đọc được" % path, file=sys.stderr)
        return 1
    source = Source(ROOT, next((x for x in lines if x.get("kind") == "export"), None))
    print(report(lines, source))
    if source.unreleased:
        print("\nBản `.pyz` này không phải bản phát hành v%s (khác sha256), nên không kèm được dòng mã của engine." % source.unreleased)
    return 0


if __name__ == "__main__":
    sys.exit(main())
