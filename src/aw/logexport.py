"""`aw log export` (spec SP11 §5): the log of a repo as one file, to be carried to the repo of the engine.

Apart from `aw.journal`, which every hook loads: a `.pyz` compiles what it loads each time.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

from aw.console import Refused
from aw.enginepin import running_sha256
from aw.journal import ENGINE, FOLDER, FORMAT, OFF, OUTSIDE, place_of

# what the default export keeps: codes, numbers, places in the engine; a field added later stays out until it is put here
_KEPT = frozenset(
    ("format", "at", "engine", "run", "work", "kind", "name", "ms", "exit", "stage", "step", "codes", "items", "sig", "error", "where", "frames")
    + ("decision", "tool", "event", "asked", "outcome", "cause", "tests", "failed", "problem")
    + ("tries", "asks", "usd", "tokens_in", "tokens_out", "tokens_cached")
)


def read(path: Path) -> Tuple[List[Dict[str, Any]], int]:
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
    place = place_of(here)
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
                    found, bad = read(path)
                    dropped += bad
                    out += found if full else [_pared(x, "w%d" % (works.index(name) + 1) if name in works else OUTSIDE) for x in found]
        head = {
            "format": FORMAT,
            "kind": "export",
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "engine": ENGINE,
            "sha256": running_sha256(),  # builds tried before a release bear its number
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
