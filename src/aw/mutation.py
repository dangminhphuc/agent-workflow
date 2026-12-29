"""Mutation testing of the change (spec SP15): which small faults, put into the changed lines, no test notices.

The repo declares the command (`Commands`, kind `mutation`) and may leave it out: then nothing here runs. The engine
adds the changed production files to the command, runs it in a tree of its own (a tool that is stopped halfway may leave
broken code behind) and reads the report it writes, a `mutation-testing-elements` JSON (schema 1 and 2). It knows no
tool. What it keeps (`evidence/mutation.json`) are places, names of mutators and counts:
never a piece of the code (INV-015), so not the `replacement` or `source` of the report.

Information, not a gate: a run that fails is kept with its reason and stops nothing.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from aw import evidence, groupscan, runner, treesetup
from aw.checks import Context
from aw.console import Refused
from aw.declaration import Command, pattern_regex, split_command
from aw.git import Git
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.text import digest, nfc

NAME = "mutation"
KIND = "mutation"
RUN, FAILED = "run", "failed"
# statuses of the report -> what they count as here; any other word makes the report unreadable
_ALIVE = {"Survived": "survived", "NoCoverage": "no_coverage"}
_DEAD = {"Killed": "killed", "Timeout": "killed", "RuntimeError": "invalid", "CompileError": "invalid", "Ignored": "ignored", "Pending": "ignored"}
_WORD = re.compile(r"[^0-9A-Za-z_.-]+")
_MOST = 100_000  # mutants read of one report
TIMEOUT = 3600.0  # seconds
LISTED = 30  # places named in the finding and in what is told; all of them are in the evidence


class ReportError(ValueError):
    """The report cannot be read as a `mutation-testing-elements` report."""


@dataclass(frozen=True, order=True)
class Mutant:
    file: str
    line: int
    mutator: str
    status: str

    def item(self) -> str:
        """As a finding lists it: no comma, no backtick."""
        return "%s#L%d (%s %s)" % (self.file, self.line, self.status, self.mutator)


def _name(value: Any) -> str:
    """The name of a mutator, which is the tool's to give: a short word, never a secret."""
    word = _WORD.sub("-", value).strip("-")[:60] if isinstance(value, str) else ""
    return "mutant" if not word or scan_secrets(word) else word


def read(raw: bytes, root: Path) -> List[Mutant]:
    """Every mutant of the report, each file as a path in the tree at `root`; a file outside it is left out."""
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise ReportError("báo cáo đột biến không phải JSON") from None
    if not isinstance(data, dict) or re.match(r"[12](\.|$)", str(data.get("schemaVersion"))) is None or not isinstance(data.get("files"), dict):
        raise ReportError("báo cáo đột biến không theo khuôn `mutation-testing-elements` (`schemaVersion` 1 hay 2, `files`)")
    base = str(data["projectRoot"]).replace("\\", "/").rstrip("/") + "/" if isinstance(data.get("projectRoot"), str) else None
    found: List[Mutant] = []
    for uri, entry in data["files"].items():
        name = str(uri).replace("\\", "/")
        if base is not None and name.startswith(base):
            name = name[len(base) :]
        file = nfc(groupscan.relative_file(name, root))
        mutants = entry.get("mutants") if isinstance(entry, dict) else None
        if not isinstance(mutants, list):
            raise ReportError("báo cáo đột biến có file không kèm `mutants`")
        for mutant in mutants:
            try:
                line, status = mutant["location"]["start"]["line"], mutant["status"]
                known = _ALIVE.get(status) or _DEAD.get(status)
            except (KeyError, TypeError):
                raise ReportError("báo cáo đột biến có mục thiếu `location` hay `status`") from None
            if type(line) is not int or line < 1 or known is None:
                raise ReportError("báo cáo đột biến có mục sai `location` hay `status`")
            if file:
                found.append(Mutant(file, line, _name(mutant.get("mutatorName")), known))
            if len(found) > _MOST:
                raise ReportError("báo cáo đột biến có hơn %d mục: khai lệnh chỉ chạy trên các file được truyền vào" % _MOST)
    return found


def command(ctx: Context) -> Optional[Command]:
    if ctx.declaration is None:
        return None
    return next((c for c in ctx.declaration.declaration.commands("implement") if c.kind == KIND), None)


def targets(ctx: Context, head: str) -> List[str]:
    """The production files the change added or changed."""
    assert ctx.declaration is not None
    wanted = [pattern_regex(p) for p in ctx.declaration.declaration.production()]
    return sorted(p for status, p in ctx.git.changed(ctx.base, head) if status != "D" and any(w.fullmatch(nfc(p)) for w in wanted))


def saved(ctx: Context) -> Optional[Dict[str, Any]]:
    """The run kept for the change as it is now and the command as it is declared; None when there is none."""
    declared = command(ctx)
    found = evidence.load(ctx, NAME)
    if declared is None or found is None or found.get("command") != digest(declared.argv_text):
        return None
    return found if found.get("change_version") == evidence.current_version(ctx) else None


def due(ctx: Context) -> bool:
    """Declared, not made yet for this change, and the tests pass (with a red test a mutant tells nothing)."""
    return command(ctx) is not None and saved(ctx) is None and _green(ctx)


def _green(ctx: Context) -> bool:
    change = (evidence.load(ctx, "test") or {}).get("change")
    if not isinstance(change, dict) or not evidence.final(ctx) or change.get("broken"):
        return False
    tests = change.get("tests")
    return isinstance(tests, dict) and not any(s in ("failure", "error") for s in tests.values())


def run(ctx: Context) -> None:
    """Run the declared command on the changed production files and keep what lived on the changed lines."""
    head, declared = ctx.git.head("HEAD"), command(ctx)
    if head is None or declared is None:
        return
    files = targets(ctx, head)
    kept: Dict[str, Any] = {
        "change_version": ctx.git.change_version(head), "command": digest(declared.argv_text), "files": files,
        "state": RUN, "why": "", "counts": {}, "alive": [],
    }
    if files:
        try:
            kept.update(_of_change(ctx, head, _report(ctx, head, declared, files), files))
        except (ReportError, Refused) as e:  # `Refused`: the tree could not be made or prepared
            kept.update(state=FAILED, why=shown(str(e)))
    evidence.save(ctx, NAME, kept, "aw: ghi kết quả đột biến trên thay đổi")


def _report(ctx: Context, head: str, declared: Command, files: Sequence[str]) -> List[Mutant]:
    """The mutants of one run at `head`. Its exit code says how the tool judges the score, not whether it ran: a report
    that can be read counts."""
    assert ctx.declaration is not None
    argv = split_command(declared.argv_text) + list(files)
    with treesetup.checkout(ctx, head) as tree:
        ran = runner.execute(tree, declared, argv, ctx.declaration.declaration.masking(), timeout=TIMEOUT, git=Git(tree))
        if ran.problem is not None or ran.report is None:
            raise ReportError(ran.problem or "lệnh không ghi báo cáo")
        return read(ran.report, tree)


def _of_change(ctx: Context, head: str, found: Sequence[Mutant], files: Sequence[str]) -> Dict[str, Any]:
    changed: Set[Tuple[str, int]] = {(nfc(p), number) for p in files for number, _ in ctx.git.added_lines(ctx.base, head, p)}
    mine = [m for m in found if (m.file, m.line) in changed]
    counts = {status: sum(1 for m in mine if m.status == status) for status in sorted({*_ALIVE.values(), *_DEAD.values()})}
    alive = sorted({m for m in mine if m.status in _ALIVE.values()})
    return {"counts": counts, "alive": [{"file": m.file, "line": m.line, "mutator": m.mutator, "status": m.status} for m in alive]}


# --- how it is told ---------------------------------------------------------------------------------


def alive(ctx: Context) -> List[Mutant]:
    """The mutants no test noticed, of the run kept for the change as it is now."""
    out = []
    for m in (saved(ctx) or {}).get("alive", []):
        try:
            out.append(Mutant(str(m["file"]), int(m["line"]), _name(m["mutator"]), str(m["status"])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def lines(ctx: Context, most: int = LISTED) -> List[str]:
    """What the reviewer and the person are told; nothing when no command is declared."""
    if command(ctx) is None:
        return []
    kept = saved(ctx)
    if kept is None:
        return ["chưa có lượt nào cho thay đổi này"]
    if kept.get("state") != RUN:
        return ["không chạy được: %s" % shown(str(kept.get("why")))]
    if not kept.get("files"):
        return ["thay đổi không đụng mã production"]
    counts = kept.get("counts") or {}
    found = alive(ctx)
    total = sum(counts.get(k, 0) for k in ("killed", "survived", "no_coverage"))
    out = ["%d trên %d đột biến ở dòng thay đổi không test nào bắt" % (sum(counts.get(k, 0) for k in _ALIVE.values()), total)]
    out += ["- `%s`" % m.item() for m in found[:most]]
    if len(found) > most:
        out.append("- và %d chỗ khác: `%s`" % (len(found) - most, evidence.MUTATION_FILE))
    return out
