"""e2e and dynamic scanning on the change (SP4c1 Task 5)."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from aw import machine_runs, review
from aw.checks import Context
from aw.git import Git
from aw.store import save_files

from .checks_data import REQUIREMENTS, TASK_PLAN, WORK_ITEM, context, loaded_declaration

TOOL = """\
import json, pathlib, sys
here = pathlib.Path(sys.argv[1])
config = json.loads((here / "tool.json").read_text())
kind = sys.argv[2]
with open(here / "calls.log", "a") as f:
    f.write(kind + "\\n")
side = "change" if pathlib.Path("a.py").exists() else "base"
if kind == "e2e":
    if config.get("edit"):
        with open("README.md", "a") as f:
            f.write("x")
    if config.get("junit") is not None:
        cases = "".join('<testcase classname="t" name="%d"/>' % i for i in range(config["junit"]))
        pathlib.Path("e2e.xml").write_text("<testsuite>%s</testsuite>" % cases)
    sys.exit(config.get("exit", 0))
spec = config.get(side)
if spec is None:
    sys.exit(2)
if spec == "bad":
    pathlib.Path("dast.sarif").write_text("{")
    sys.exit(0)
results = [{"ruleId": r, "level": "error", "message": {"text": "m"},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": u}}}]} for r, u in spec["results"]]
driver = {"name": "zap", "version": spec.get("version", "1")}
pathlib.Path("dast.sarif").write_text(json.dumps({"runs": [{"tool": {"driver": driver}, "results": results}]}))
"""

HIGH = REQUIREMENTS.replace("Proposed risk: normal", "Proposed risk: high")


def configure(folder: Path, **config: Any) -> None:
    (folder / "tool.json").write_text(json.dumps(config), encoding="utf-8")


def calls(folder: Path) -> List[str]:
    log = folder / "calls.log"
    return log.read_text().split() if log.exists() else []


def started(
    repo: Git, tmp_path: Path, rows: Optional[List[str]] = None, requirements: str = REQUIREMENTS, **config: Any
) -> Context:
    folder = tmp_path / "tools"
    folder.mkdir()
    (folder / "tool.py").write_text(TOOL, encoding="utf-8")
    configure(folder, **config)
    (repo.root / ".gitignore").write_text(".aw/\n", encoding="utf-8")
    repo.commit([".gitignore"], "base")
    base = repo.head("HEAD")
    assert base is not None
    (repo.root / "a.py").write_text("x = 1\n", encoding="utf-8")
    repo.commit(["a.py"], "change")
    run = "%s %s %s" % (shlex.quote(sys.executable), shlex.quote(str(folder / "tool.py")), shlex.quote(str(folder)))
    if rows is None:
        rows = ["| verify | e2e | `%s e2e` | `e2e.xml` |", "| verify | dast | `%s dast` | `dast.sarif` |"]
    table = ["| Stage | Kind | Command | Report |", "|---|---|---|---|", "| implement | test | `make test` | `r.xml` |"]
    table += [row.replace("%s", run) for row in rows]
    declaration = loaded_declaration(Commands="\n".join(table))
    files: Dict[str, Optional[str]] = {"work-item.md": WORK_ITEM, "requirements.md": requirements, "task-plan.md": TASK_PLAN}
    ctx = context(repo.root, files, git=repo, base=base, declaration=declaration)
    assert save_files(ctx.work, {"requirements.md": requirements}, "aw: yêu cầu", keep_drafts=True).ok
    ctx.state = ctx.work.state()
    review.open_round(ctx)
    return ctx


def rows_of(ctx: Context) -> List[Dict[str, str]]:
    doc = review.doc(ctx, review.current(ctx) or 0)
    assert doc is not None
    return doc.tables.get("Machine results", [])


def test_e2e_zero_tests_blocks(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, junit=0)
    assert not machine_runs.ready(ctx, 1)
    machine_runs.ensure(ctx, 1)
    assert machine_runs.ready(ctx, 1)
    assert "không có test nào" in machine_runs.blocking(ctx, 1)["e2e:1"]
    assert rows_of(ctx)[0]["Kind"] == "e2e" and rows_of(ctx)[0]["Result"] == "fail"


def test_e2e_without_report_uses_exit_code(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, rows=["| verify | e2e | `%s e2e` | none |"], exit=1)
    machine_runs.ensure(ctx, 1)
    assert "e2e:1" in machine_runs.blocking(ctx, 1)


def test_e2e_passes(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, junit=2)
    machine_runs.ensure(ctx, 1)
    assert machine_runs.blocking(ctx, 1) == {} and rows_of(ctx)[0]["Result"] == "pass"


def test_no_e2e_command_blocks(repo: Git, tmp_path: Path) -> None:
    """A declaration cannot be without an `e2e` line; a line whose program is missing blocks."""
    ctx = started(repo, tmp_path, rows=["| verify | e2e | `no-such-program-aw` | none |"])
    machine_runs.ensure(ctx, 1)
    assert "không tìm thấy chương trình" in machine_runs.blocking(ctx, 1)["e2e:1"]


def test_same_key_runs_once(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, junit=1)
    machine_runs.ensure(ctx, 1)
    machine_runs.ensure(ctx, 1)
    assert calls(tmp_path / "tools") == ["e2e"]


def test_new_round_runs_again(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, junit=1)
    machine_runs.ensure(ctx, 1)
    review.open_round(ctx)
    assert not machine_runs.ready(ctx, 2)
    machine_runs.ensure(ctx, 2)
    assert calls(tmp_path / "tools") == ["e2e", "e2e"]


def dast(repo: Git, tmp_path: Path, base: Any, change: Any) -> Context:
    ctx = started(repo, tmp_path, requirements=HIGH, junit=1, base=base, change=change)
    machine_runs.ensure(ctx, 1)
    return ctx


OLD = {"results": [["R1", "/a"]]}


def test_dast_only_for_high(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, junit=1)
    machine_runs.ensure(ctx, 1)
    assert calls(tmp_path / "tools") == ["e2e"]


def test_dast_old_result_not_blocking(repo: Git, tmp_path: Path) -> None:
    ctx = dast(repo, tmp_path, OLD, OLD)
    assert machine_runs.blocking(ctx, 1) == {}


def test_dast_new_high_blocks(repo: Git, tmp_path: Path) -> None:
    ctx = dast(repo, tmp_path, OLD, {"results": [["R1", "/a"], ["R2", "/b"]]})
    assert list(machine_runs.blocking(ctx, 1)) == ["dast:R2:/b"]


def test_dast_version_differs_all_new(repo: Git, tmp_path: Path) -> None:
    ctx = dast(repo, tmp_path, OLD, {**OLD, "version": "2"})
    assert list(machine_runs.blocking(ctx, 1)) == ["dast:R1:/a"]


def test_dast_base_fails_all_new(repo: Git, tmp_path: Path) -> None:
    ctx = dast(repo, tmp_path, None, OLD)
    assert list(machine_runs.blocking(ctx, 1)) == ["dast:R1:/a"]


def test_dast_change_fails_is_not_run(repo: Git, tmp_path: Path) -> None:
    ctx = dast(repo, tmp_path, OLD, None)
    assert list(machine_runs.blocking(ctx, 1)) == ["dast:not-run"]


def test_bad_sarif_is_not_run(repo: Git, tmp_path: Path) -> None:
    ctx = dast(repo, tmp_path, OLD, "bad")
    assert list(machine_runs.blocking(ctx, 1)) == ["dast:not-run"]


def test_command_editing_code_blocks(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, junit=1, edit=True)
    machine_runs.ensure(ctx, 1)
    assert "README.md" in machine_runs.blocking(ctx, 1)["e2e:1"]
    assert (repo.root / "README.md").read_text().endswith("x")


# D-154: a run that gave no result is not kept, so the next `aw next` runs it again


def test_e2e_without_its_report_is_not_kept(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, exit=1)
    machine_runs.ensure(ctx, 1)
    assert not machine_runs.ready(ctx, 1)
    assert "mã thoát 1" in machine_runs.blocking(ctx, 1)["e2e:1"]
    assert rows_of(ctx)[0]["Result"] == "fail" and "mã thoát 1" in rows_of(ctx)[0]["Detail"]
    configure(tmp_path / "tools", junit=1)
    machine_runs.ensure(ctx, 1)
    assert machine_runs.ready(ctx, 1) and machine_runs.blocking(ctx, 1) == {}
    assert calls(tmp_path / "tools") == ["e2e", "e2e"]


def test_missing_program_is_not_kept(repo: Git, tmp_path: Path) -> None:
    ctx = started(repo, tmp_path, rows=["| verify | e2e | `no-such-program-aw` | none |"])
    machine_runs.ensure(ctx, 1)
    assert not machine_runs.ready(ctx, 1)
    assert machine_runs.not_run(ctx, 1) == ["e2e:1"]


def test_dast_change_without_report_is_not_kept(repo: Git, tmp_path: Path) -> None:
    ctx = dast(repo, tmp_path, OLD, None)
    assert not machine_runs.ready(ctx, 1)
