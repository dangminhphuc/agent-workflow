"""Targets, measurements, INV-011 and the measurements of `verify` (SP4c1 Task 6)."""

from __future__ import annotations

import json
import shlex
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

from aw import evidence, machine_runs, measure, review
from aw.checks import Context, implement, require
from aw.git import Git
from aw.store import save_files

from .checks_data import REQUIREMENTS, TASK_PLAN, WORK_ITEM, context, loaded_declaration

TOOL = """\
import json, pathlib, sys
side = "change" if pathlib.Path("a.py").exists() else "base"
config = json.loads(pathlib.Path(sys.argv[1]).read_text())
if config.get(side) is not None:
    pathlib.Path("perf.json").write_text(config[side])
"""

PERF = WORK_ITEM.replace("Job type: feature", "Job type: perf")
TARGET = REQUIREMENTS.replace("- Durable: no\n", "- Durable: no\n- Kind: performance\n- Target: login_ms <= 1000 ms\n", 1)


def numbers(**values: Any) -> str:
    return json.dumps([{"metric": k, "value": v, "unit": "ms"} for k, v in values.items()])


def test_target_parses() -> None:
    assert measure.target("login_ms <= 1000 ms") == measure.Target("login_ms", "<=", Decimal("1000"), "ms")
    assert measure.target("`rps >= 2.5 req/s`") == measure.Target("rps", ">=", Decimal("2.5"), "req/s")


@pytest.mark.parametrize("text", ["a < 1 ms", "a <= NaN ms", "a <= 1", "a b <= 1 ms", "a <= 1 m s", "a <= Infinity ms", ""])
def test_target_refuses_unknown_op(text: str) -> None:
    assert measure.target(text) is None


@pytest.mark.parametrize(
    "raw",
    [
        '[{"metric": "a", "value": NaN, "unit": "ms"}]',
        '[{"metric": "a", "value": Infinity, "unit": "ms"}]',
        '[{"metric": "a", "value": 1e999999999, "unit": "ms"}]',
        '[{"metric": "a", "value": true, "unit": "ms"}]',
        '[{"metric": "a", "value": "5", "unit": "ms"}]',
        '[{"metric": "a", "value": 1, "unit": "ms"}, {"metric": "a", "value": 2, "unit": "ms"}]',
        '[{"metric": "a b", "value": 1, "unit": "ms"}]',
        '[{"metric": "a", "value": 1}]',
        "[]",
        "{}",
        "[",
    ],
)
def test_read_refuses_bad_numbers(raw: str) -> None:
    with pytest.raises(measure.MeasureError):
        measure.read(raw.encode())


def test_unit_must_match() -> None:
    wanted = measure.target("a <= 10 ms")
    assert wanted is not None
    assert not measure.met(wanted, {"a": (Decimal(1), "s")}) and not measure.met(wanted, {"b": (Decimal(1), "ms")})


def test_equal_meets_target() -> None:
    low, high = measure.target("a <= 10 ms"), measure.target("a >= 10 ms")
    assert low is not None and high is not None
    ten = {"a": (Decimal("10.0"), "ms")}
    assert measure.met(low, ten) and measure.met(high, ten)
    assert not measure.met(low, {"a": (Decimal(11), "ms")}) and not measure.met(high, {"a": (Decimal(9), "ms")})


def started(
    repo: Git, tmp_path: Path, base: Optional[str], change: Optional[str], requirements: str = TARGET,
    work_item: str = PERF, no_base: bool = False,
) -> Context:
    (tmp_path / "tool.py").write_text(TOOL, encoding="utf-8")
    (tmp_path / "perf.cfg").write_text(json.dumps({"base": base, "change": change}), encoding="utf-8")
    (repo.root / ".gitignore").write_text(".aw/\n", encoding="utf-8")
    repo.commit([".gitignore"], "base")
    first = repo.head("HEAD")
    (repo.root / "a.py").write_text("x = 1\n", encoding="utf-8")
    repo.commit(["a.py"], "change")
    run = "%s %s %s" % (shlex.quote(sys.executable), shlex.quote(str(tmp_path / "tool.py")), shlex.quote(str(tmp_path / "perf.cfg")))
    table = [
        "| Stage | Kind | Command | Report |",
        "|---|---|---|---|",
        "| implement | test | `make test` | `r.xml` |",
        "| implement | performance | `%s` | `perf.json` |" % run,
        "| verify | e2e | `%s -c pass` | none |" % shlex.quote(sys.executable),
        "| verify | performance | `%s` | `perf.json` |" % run,
    ]
    declaration = loaded_declaration(Commands="\n".join(table))
    files: Dict[str, Optional[str]] = {"work-item.md": work_item, "requirements.md": requirements, "task-plan.md": TASK_PLAN}
    ctx = context(repo.root, files, git=repo, base=None if no_base else first, declaration=declaration)
    assert save_files(ctx.work, {"requirements.md": requirements}, "aw: yêu cầu", keep_drafts=True).ok
    ctx.state = ctx.work.state()
    return ctx


def inv(ctx: Context) -> str:
    return " | ".join(f.message for f in implement.inv_011(ctx))


def test_inv_011_needs_both_sides(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, None, numbers(login_ms=500))
    assert "chưa có số đo" in inv(ctx)
    evidence.run_performance(ctx)
    assert "điểm xuất phát" in inv(ctx)


def test_inv_011_same_metrics(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, numbers(login_ms=900), numbers(other=500))
    evidence.run_performance(ctx)
    assert "khác tập metric" in inv(ctx)


def test_inv_011_passes_without_meeting_a_target(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, numbers(login_ms=900), numbers(login_ms=5000))
    evidence.run_performance(ctx)
    assert implement.inv_011(ctx) == [] and evidence.performance_final(ctx)
    (repo.root / "a.py").write_text("x = 2\n", encoding="utf-8")
    repo.commit(["a.py"], "đổi")
    assert not evidence.performance_final(ctx) and "cũ" in inv(ctx)


def test_perf_base_none_blocks(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, numbers(login_ms=900), numbers(login_ms=500), no_base=True)
    evidence.run_performance(ctx)
    assert "`Base: none`" in inv(ctx)


def measured(repo: Git, tmp_path: Path, change: str, requirements: str = TARGET) -> Context:
    ctx = started(repo, tmp_path, None, change, requirements=requirements, work_item=WORK_ITEM)
    review.open_round(ctx)
    machine_runs.ensure(ctx, 1)
    return ctx


def test_verify_measures_when_target(repo: Git, tmp_path: Path) -> None:
    ctx = measured(repo, tmp_path, numbers(login_ms=800))
    assert machine_runs.blocking(ctx, 1) == {}
    doc = review.doc(ctx, 1)
    assert doc is not None
    row = [r for r in doc.tables["Machine results"] if r["Kind"] == "measure"]
    assert row[0]["Result"] == "pass" and "800" in row[0]["Detail"]


@pytest.mark.parametrize("change", [numbers(login_ms=1500), numbers(other=1), "[", None])
def test_verify_missing_metric_blocks(repo: Git, tmp_path: Path, change: Optional[str]) -> None:
    ctx = measured(repo, tmp_path, change)  # type: ignore[arg-type]
    assert "measure:REQ-1" in machine_runs.blocking(ctx, 1)


def test_no_target_no_measure(repo: Git, tmp_path: Path) -> None:
    ctx = measured(repo, tmp_path, numbers(login_ms=800), requirements=REQUIREMENTS)
    doc = review.doc(ctx, 1)
    assert doc is not None and [r["Kind"] for r in doc.tables["Machine results"]] == ["e2e"]


def test_performance_requirement_needs_target(tmp_path: Path) -> None:
    from .checks_data import context as plain

    bare = TARGET.replace("- Target: login_ms <= 1000 ms\n", "")
    found = require.inv_009(plain(tmp_path, {"work-item.md": PERF, "requirements.md": bare}))
    assert any("Target" in f.message for f in found)
    assert require.inv_009(plain(tmp_path, {"work-item.md": PERF, "requirements.md": TARGET})) == []
    wrong = TARGET.replace("<=", "<")
    assert any("Target" in f.message for f in require.require_01(plain(tmp_path, {"requirements.md": wrong})))
