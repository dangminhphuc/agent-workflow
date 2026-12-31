"""`aw stats` (spec SP12 §4): what a work cost its people, its judges and the machine.

Two sources, told apart in what is printed. The files of the work, as committed on its branch or on the branch checked
out here: marks of a person, judgements, review rounds. The log of this machine (`aw.journal`): who was waited for, how
long commands ran, what the judges cost. Reads only, writes nothing, and no checker reads it: a number here is no evidence.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aw import approvals, work
from aw.console import Refused
from aw.git import Git
from aw.journal import FOLDER, FORMAT, place_of
from aw.logexport import read
from aw.store import ROOT

WAITS = {"human": "người", "stuck": "người gỡ kẹt", "session": "phiên agent khác", "paused": "người cho tạm dừng"}  # a step of `aw next` -> who it waits for
_FINDING = "review-report:FIND-"
NUMBERS = ("usd", "tokens_in", "tokens_out", "tokens_cached")


@dataclass
class Stats:
    name: str
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    marks: "Counter[str]" = field(default_factory=Counter)  # kind of record -> how many
    ruled: int = 0  # decisions of rules the person set
    findings: "Counter[str]" = field(default_factory=Counter)  # what the person chose for a finding -> how many
    judged: "Counter[str]" = field(default_factory=Counter)  # who ran a judge or a review -> how many
    failed: int = 0  # judgements with a `fail`
    rounds: int = 0
    # of the log of this machine; `logged` False when it holds nothing of the work
    logged: bool = False
    waited: Dict[str, float] = field(default_factory=dict)  # step -> seconds
    judging: float = 0.0  # seconds
    running: float = 0.0
    asked: int = 0  # judge lines of a command that ran
    priced: int = 0  # those that told a cost
    cost: Dict[str, float] = field(default_factory=dict)


# --- the files of the work --------------------------------------------------------------------------


def ref(git: Git, name: str) -> Optional[str]:
    """Where the files of the work are read: its branch here, at origin, or what is checked out."""
    for place in ("refs/heads/%s%s" % (work.BRANCH_PREFIX, name), "refs/remotes/origin/%s%s" % (work.BRANCH_PREFIX, name), "HEAD"):
        commit = git.head(place)
        if commit is not None and git.show(commit, "%s/%s/state.json" % (ROOT, name)) is not None:
            return commit
    return None


def _json(raw: Optional[bytes]) -> Dict[str, Any]:
    try:
        found = json.loads((raw or b"").decode("utf-8"))
    except (ValueError, RecursionError):
        return {}
    return found if isinstance(found, dict) else {}


def records(git: Git, name: str, commit: str) -> List[approvals.Record]:
    """The marks of the person on the work, as `commit` holds them."""
    return approvals.records_in_file(git.show(commit, "%s/%s/approvals.json" % (ROOT, name)) or b"")


def _choice(record: approvals.Record) -> str:
    values = record.extra.get("values")
    chosen = [str(v) for k, v in values.items() if str(k).endswith(".Choice")] if isinstance(values, dict) else []
    return chosen[0] if chosen and chosen[0] in ("fix", "skip") else "khác"


def _from_files(git: Git, found: Stats, commit: str) -> None:
    folder = "%s/%s/" % (ROOT, found.name)
    times: List[datetime] = []
    for record in records(git, found.name, commit):
        if record.kind == approvals.RULE:  # no mark of the person: what a rule of theirs decided
            found.ruled += 1
            continue
        found.marks[record.kind if record.kind in approvals.KINDS else "khác"] += 1
        if record.target.startswith(_FINDING) and record.kind == "set":
            found.findings[_choice(record)] += 1
        at = approvals.moment(record.at)
        if at is not None:
            times.append(at)
    for path in git.ls(commit, folder.rstrip("/")):
        rest = path[len(folder) :]
        if rest.startswith("judgements/") and rest.endswith(".json"):
            judgement = _json(git.show(commit, path))
            by = judgement.get("by")
            found.judged[by if by in ("command", "manual", "machine") else "khác"] += 1
            capabilities = judgement.get("capabilities")
            if isinstance(capabilities, list) and any(isinstance(c, dict) and c.get("verdict") == "fail" for c in capabilities):
                found.failed += 1
        elif rest.startswith("review/") and rest.endswith(".md"):
            found.rounds += 1
    for stamp in git.run("log", "--format=%ct", commit, "--", folder).split():
        times.append(datetime.fromtimestamp(int(stamp), timezone.utc))
    if times:
        found.start, found.end = min(times), max(times)


# --- the log of this machine ------------------------------------------------------------------------


def _at(line: Dict[str, Any]) -> Optional[datetime]:
    try:
        return datetime.strptime(str(line.get("at")), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _seconds(line: Dict[str, Any]) -> float:
    ms = line.get("ms")
    return ms / 1000 if type(ms) is int and ms > 0 else 0.0


def _logged(here: Path, name: str) -> List[Dict[str, Any]]:
    place = place_of(here)
    if place is None:
        return []
    folder = place[0].joinpath(*FOLDER.split("/"))
    out: List[Dict[str, Any]] = []
    for path in (folder / (name + ".1.jsonl"), folder / (name + ".jsonl")):
        try:
            out += read(path)[0] if path.is_file() else []
        except OSError:
            pass
    return [line for line in out if line.get("format") == FORMAT]


def _from_log(found: Stats, lines: Sequence[Dict[str, Any]]) -> None:
    """A wait runs from the answer of `aw next` that asked for it to the start of the next `aw next`; the last one is
    left out while nothing came after it: whether anybody still waits, the log does not say."""
    found.logged = bool(lines)
    open_wait: Optional[Tuple[str, datetime]] = None
    for line in lines:
        kind = line.get("kind")
        if kind == "judge":
            found.judging += _seconds(line)
            if type(line.get("asks")) is int or line.get("outcome") == "judged" or line.get("cause"):
                found.asked += 1
            numbers = {k: line[k] for k in NUMBERS if type(line.get(k)) in (int, float) and line[k] >= 0}
            found.priced += "usd" in numbers
            for key, value in numbers.items():
                found.cost[key] = found.cost.get(key, 0) + value
        elif kind == "run":
            found.running += _seconds(line)
        elif kind == "command" and isinstance(line.get("step"), str):
            at = _at(line)
            if at is None:
                continue
            if open_wait is not None:
                step, since = open_wait
                found.waited[step] = found.waited.get(step, 0.0) + max(0.0, (at - since).total_seconds() - _seconds(line))
            open_wait = (line["step"], at) if line["step"] in WAITS else None


# --- what is asked for ------------------------------------------------------------------------------


def of(git: Git, name: str) -> Stats:
    commit = ref(git, name)
    if commit is None:
        raise Refused("không có việc `%s` ở nhánh `%s%s` hay ở nhánh đang đứng; xem tên bằng `aw status`" % (name, work.BRANCH_PREFIX, name))
    found = Stats(name)
    _from_files(git, found, commit)
    _from_log(found, _logged(git.root, name))
    return found


def every(git: Git) -> List[Stats]:
    return [of(git, s.name) for s in work.status(git) if ref(git, s.name) is not None]


# --- how it is told ---------------------------------------------------------------------------------


def long(seconds: float) -> str:
    whole = int(round(seconds))
    if whole < 60:
        return "%d giây" % whole
    if whole < 3600:
        return "%d phút" % round(whole / 60)
    if whole < 48 * 3600:
        return "%d giờ %02d phút" % divmod(round(whole / 60), 60)
    return "%.1f ngày" % (whole / 86400)


def _tally(counted: "Counter[str]") -> str:
    return ", ".join("%s %d" % pair for pair in sorted(counted.items(), key=lambda x: (-x[1], x[0])))


def money(found: Stats) -> str:
    said = "%.2f USD" % found.cost["usd"]
    if found.priced < found.asked:
        said += " (mới tính %d/%d lượt: các lượt kia không báo giá)" % (found.priced, found.asked)
    return said


def text(found: Stats) -> str:
    """One work, a line for each thing that is known."""
    out = ["việc %s" % found.name]
    if found.start is not None and found.end is not None:
        said = (found.start.strftime("%Y-%m-%d %H:%M"), found.end.strftime("%Y-%m-%d %H:%M"), long((found.end - found.start).total_seconds()))
        out.append("  thời gian     %s → %s UTC (%s, từ hồ sơ đầu tới hồ sơ cuối)" % said)
    marks = sum(found.marks.values())
    out.append("  dấu của người %d%s" % (marks, " (%s)" % _tally(found.marks) if marks else ""))
    if found.findings:
        out.append("                trong đó quyết phát hiện: %s" % _tally(found.findings))
    if found.ruled:
        out.append("  luật đã quyết %d" % found.ruled)
    judged = sum(found.judged.values())
    out.append("  lượt chấm, rà %d%s" % (judged, " (%s); %d lượt có phán không đạt" % (_tally(found.judged), found.failed) if judged else ""))
    out.append("  vòng rà       %d" % found.rounds)
    if not found.logged:
        out.append("  máy này không có log của việc: không biết thời gian chờ và chi phí")
        return "\n".join(out)
    out.append("  theo log của máy này:")
    for step, who in WAITS.items():
        if found.waited.get(step):
            out.append("    chờ %s: %s" % (who, long(found.waited[step])))
    if found.judging:
        out.append("    chấm và rà chạy: %s" % long(found.judging))
    if found.running:
        out.append("    test, quét, e2e chạy: %s" % long(found.running))
    if "usd" in found.cost:
        out.append("    chi phí chấm, rà: %s, ước tính của công cụ agent, không gồm phiên viết mã" % money(found))
    tokens = [(k, w) for k, w in (("tokens_in", "vào"), ("tokens_out", "ra"), ("tokens_cached", "đọc từ đệm")) if found.cost.get(k)]
    if tokens:
        out.append("    token: %s" % ", ".join("%s %s" % ("{:,}".format(int(found.cost[k])).replace(",", "."), w) for k, w in tokens))
    return "\n".join(out)


def table(found: Sequence[Stats]) -> str:
    """Every work in a row, and the median, which one odd work does not move."""
    rows = [["việc", "dấu", "chấm", "vòng rà", "chờ người", "USD"]]
    for s in found:
        waited = s.waited.get("human", 0.0) + s.waited.get("stuck", 0.0)
        rows.append([
            s.name, str(sum(s.marks.values())), str(sum(s.judged.values())), str(s.rounds),
            long(waited) if s.logged else "-", "%.2f" % s.cost["usd"] if "usd" in s.cost else "-",
        ])
    if len(found) > 1:
        middle = [median(sum(s.marks.values()) for s in found), median(sum(s.judged.values()) for s in found), median(s.rounds for s in found)]
        rows.append(["trung vị", *("%g" % m for m in middle), "", ""])
    widths = [max(len(row[n]) for row in rows) for n in range(len(rows[0]))]
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in rows)


def as_json(found: Stats) -> Dict[str, Any]:
    def when(at: Optional[datetime]) -> Optional[str]:
        return at.strftime("%Y-%m-%dT%H:%M:%SZ") if at is not None else None

    log = None
    if found.logged:
        log = {
            "waited_seconds": {k: round(v) for k, v in found.waited.items()}, "judging_seconds": round(found.judging),
            "running_seconds": round(found.running), "asked": found.asked, "priced": found.priced,
            **{k: round(v, 6) for k, v in found.cost.items()},
        }
    return {
        "format": "aw-stats/1", "work": found.name, "start": when(found.start), "end": when(found.end), "marks": dict(found.marks),
        **({"ruled": found.ruled} if found.ruled else {}),
        "findings": dict(found.findings), "judgements": dict(found.judged), "failed": found.failed, "rounds": found.rounds, "log": log,
    }
