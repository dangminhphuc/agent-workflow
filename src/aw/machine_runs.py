"""What the machine runs for a round of review whose report says `merge` (spec SP4c1 §5.5): the e2e
commands and, for a `high` job, the dynamic scan. Kept in `evidence/review.json` under the round, and
shown in the report's `Machine results`, which only the engine writes."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import aw
from aw import basetree, evidence, measure, review, reviewer, runner, sarif
from aw.checks import Context
from aw.checks.design import is_high
from aw.console import Refused
from aw.declaration import Command, split_command
from aw.formats.read import parse, render
from aw.formats import spec_for
from aw.git import Git
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.store import save_files
from aw.text import digest, normalise_str

_TABLE = "Machine results"
_LIMIT = 300
PASS, FAIL = "pass", "fail"
Row = Tuple[str, str, str]


def key(ctx: Context) -> str:
    """What the results of the current round depend on: change, declaration, engine, round."""
    number = review.current(ctx)
    entry = review.rounds(ctx).get(str(number))
    change = entry.get("change_version") if isinstance(entry, dict) else None
    return digest("%s\n%s\n%s\n%s\n" % (change, evidence.base_key(ctx), aw.__version__, number))


def _stored(ctx: Context, n: int) -> Dict[str, Any]:
    entry = review.rounds(ctx).get(str(n))
    found = entry.get("machine") if isinstance(entry, dict) else None
    return found if isinstance(found, dict) else {}


def ready(ctx: Context, n: int) -> bool:
    return _stored(ctx, n).get("key") == key(ctx)


def not_run(ctx: Context, n: int) -> List[str]:
    """The codes of round `n` whose command gave no result (D-154): while there is one, the round is not
    kept and the next `aw next` runs it again."""
    found = _stored(ctx, n).get("nothing")
    return [str(c) for c in found] if isinstance(found, list) else []


def blocking(ctx: Context, n: int) -> Dict[str, str]:
    """Code -> why, of what did not pass in round `n`."""
    found = _stored(ctx, n).get("blocking")
    return dict(found) if isinstance(found, dict) else {}


def _cell(value: str) -> str:
    if scan_secrets(value):
        return "(ẩn: giống secret)"
    text = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    return (text.replace("|", "/").replace("`", "'") or "none")[:_LIMIT]


def _commands(ctx: Context, kind: str) -> List[Command]:
    assert ctx.declaration is not None
    return [c for c in ctx.declaration.declaration.commands("verify") if c.kind == kind]


def run_command(
    ctx: Context, git: Git, command: Command, ok_codes: Tuple[int, ...] = (0,), extra: Sequence[str] = ()
) -> Tuple[runner.Ran, Optional[str]]:
    """One declared command at the tree of `git`, and why it does not pass (None: it does). `ok_codes` are the
    exit codes that count as a run (a scanner exits 1 when it found something)."""
    assert ctx.declaration is not None
    head = git.head("HEAD")
    already = measure.changed_files(git)
    ran = runner.execute(
        git.root, command, split_command(command.argv_text) + list(extra), ctx.declaration.declaration.masking(),
        timeout=reviewer.VERIFY_TIMEOUT, git=git,
    )
    changed = [p for p in measure.changed_files(git) if p not in already]
    if already:
        return ran, "cây mã đã bị sửa trước lệnh này (%s)" % shown(already[0])
    if changed or git.head("HEAD") != head:
        return ran, "lệnh đã sửa cây mã: %s" % shown(changed[0] if changed else "HEAD")
    if ran.problem is not None:
        return ran, ran.problem
    if ran.tests is not None and any(s in ("failure", "error") for s in ran.tests.values()):
        return ran, "có test hỏng: %s" % ", ".join(sorted(t for t, s in ran.tests.items() if s in ("failure", "error"))[:5])
    if ran.exit_code not in ok_codes:
        return ran, "thoát với mã %s" % ran.exit_code
    if ran.tests is not None and not any(s == "passed" for s in ran.tests.values()):
        return ran, "không có test nào đạt trong báo cáo"
    return ran, None


def _e2e(ctx: Context, rows: List[Row], blocked: Dict[str, str], nothing: List[str]) -> None:
    commands = _commands(ctx, "e2e")
    if not commands:
        blocked["e2e:0"] = "lời khai không có lệnh `e2e` nào cho `verify`"
        rows.append(("e2e", FAIL, blocked["e2e:0"]))
    for number, command in enumerate(commands, 1):
        ran, why = run_command(ctx, ctx.git, command)
        if ran.nothing:
            nothing.append("e2e:%d" % number)
        if why is not None:
            blocked["e2e:%d" % number] = _cell(why)
        count = "" if ran.tests is None else ", %d test" % len(ran.tests)
        rows.append(("e2e", PASS if why is None else FAIL, "%s: %s" % (command.argv_text, why or "đạt" + count)))


def _targets(ctx: Context) -> List[Tuple[str, str]]:
    """(REQ, `Target` as written) of every requirement that has one."""
    doc = ctx.parsed("requirements.md").doc
    return [(i.id, i.fields["Target"]) for i in doc.items if i.id.startswith("REQ-") and "Target" in i.fields] if doc else []


def _measure(ctx: Context, rows: List[Row], blocked: Dict[str, str], nothing: List[str]) -> None:
    assert ctx.declaration is not None
    targets = _targets(ctx)
    if not targets:
        return
    empty: List[str] = []
    values, problem = measure.run(ctx.git, _commands(ctx, "performance"), ctx.declaration.declaration.masking(), empty)
    if empty:
        nothing.extend("measure:%s" % req for req, _text in targets)
    for req, text in targets:
        wanted = measure.target(text)
        why = problem
        detail = "%s: %s" % (req, why)
        if wanted is None:
            why = "`Target` sai khuôn"
            detail = "%s: %s" % (req, why)
        elif why is None:
            got = values.get(wanted.metric)
            measured = "không có số đo của `%s`" % wanted.metric if got is None else "%s %s %s" % (wanted.metric, got[0], got[1])
            detail = "%s: %s (mục tiêu %s %s %s)" % (req, measured, wanted.op, wanted.value, wanted.unit)
            why = None if measure.met(wanted, values) else detail
        if why is not None:
            blocked["measure:%s" % req] = _cell(why)
        rows.append(("measure", PASS if why is None else FAIL, detail))


def _scan(
    ctx: Context, git: Git, command: Command, nothing: Optional[List[str]] = None
) -> Tuple[Optional[Tuple[List[sarif.Result], str]], str]:
    ran, why = run_command(ctx, git, command)
    if ran.nothing and nothing is not None:
        nothing.append("dast:not-run")
    if why is not None:
        return None, why
    if ran.report is None:
        return None, "lệnh không ghi báo cáo"
    try:
        return sarif.read(ran.report), ""
    except sarif.SarifError as e:
        return None, str(e)


def _code(result: sarif.Result) -> str:
    where = result.location if result.location is not None else digest(result.message)[-8:]
    return "dast:%s:%s" % (result.rule, where)


def _dast(ctx: Context, rows: List[Row], blocked: Dict[str, str], findings: Dict[str, Any], nothing: List[str]) -> None:
    assert ctx.declaration is not None
    commands = _commands(ctx, "dast")
    wanted = sarif.SEVERITIES.index(ctx.declaration.declaration.limit("Blocking severity"))

    def not_run(why: str) -> None:
        blocked["dast:not-run"] = _cell(why)
        rows.append(("dast", FAIL, why))

    if not commands:
        return not_run("lời khai không có lệnh `dast` nào cho `verify`")
    for command in commands:
        change, why = _scan(ctx, ctx.git, command, nothing)
        if change is None:
            not_run("%s: %s" % (command.argv_text, why))
            continue
        base = None
        if ctx.base is not None:
            with basetree.checkout(ctx.git, ctx.base) as tree:
                base = _scan(ctx, Git(tree), command)[0]
        found = [r for r in sarif.new(base, change) if sarif.SEVERITIES.index(r.level) >= wanted]
        for result in found:
            code = _code(result)
            blocked[code] = _cell("%s %s: %s" % (result.level, result.rule, result.message))
            findings[code] = {"rule": result.rule, "location": result.location, "message": result.message, "level": result.level}
            rows.append(("dast", FAIL, "%s — %s" % (code, blocked[code])))
        if not found:
            rows.append(("dast", PASS, "%s: không phát hiện mới tới mức chặn" % command.argv_text))


def _rows(values: Sequence[Sequence[str]]) -> List[Dict[str, str]]:
    return [{"Kind": _cell(k), "Result": _cell(r), "Detail": _cell(d)} for k, r, d in values]


def _write(ctx: Context, n: int) -> None:
    """The stored rows into the report, unless it holds them already."""
    rel = review.path(n)
    text = ctx.work.read(rel)
    spec = spec_for(rel)
    assert spec is not None
    if text is None:
        raise Refused("chưa có `%s`" % rel)
    doc, problems = parse(spec, text, rel)
    if problems:
        raise Refused("`%s` sai khuôn; lưu lại trước" % rel)
    wanted = _rows(_stored(ctx, n).get("rows", []))
    if doc.tables.get(_TABLE, []) == wanted:
        return
    doc.tables[_TABLE] = wanted
    new = normalise_str(render(doc))
    saved = save_files(
        ctx.work, {rel: new}, "aw: kết quả máy chạy của lượt rà %d" % n,
        human_values=reviewer.human_values(ctx, n, new), keep_drafts=True, engine=True,
    )
    if not saved.ok:
        raise Refused("không ghi được kết quả máy vào báo cáo:\n%s" % "\n".join(saved.messages()))
    ctx._parsed.clear()
    ctx.state = ctx.work.state()


def ensure(ctx: Context, n: int) -> None:
    """Run what round `n` needs unless it was run for the same key; show it in the report."""
    if ctx.declaration is None:
        raise Refused("chưa đọc được lời khai")
    if not ready(ctx, n):
        wanted = key(ctx)
        rows: List[Row] = []
        blocked: Dict[str, str] = {}
        findings: Dict[str, Any] = {}
        nothing: List[str] = []
        _e2e(ctx, rows, blocked, nothing)
        _measure(ctx, rows, blocked, nothing)
        if is_high(ctx):
            _dast(ctx, rows, blocked, findings, nothing)
        stored = {
            "key": None if nothing else wanted,  # a run that gave no result is made again (D-154)
            "rows": [[_cell(c) for c in row] for row in rows],
            "blocking": blocked,
            "findings": findings,
            "nothing": sorted(set(nothing)),
        }
        found = evidence.load(ctx, "review") or {}
        entry = {**review.rounds(ctx)[str(n)], "machine": stored}
        evidence.save(ctx, "review", {**found, "rounds": {**review.rounds(ctx), str(n): entry}}, "aw: kết quả máy chạy lượt rà %d" % n)
    _write(ctx, n)
