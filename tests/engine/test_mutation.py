"""Mutation testing (spec SP15): the report as it is read, the run on the change, and who is told. A fake tool stands
in for any real one."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw import evidence, mutation, review
from aw.checks import Context, verify
from aw.declaration import Command, parse_declaration
from aw.git import Git
from aw.mutation import Mutant, ReportError, read

from .conftest import declaration_text
from .implement_data import COMMANDS, SCANS_OFF, at_implement, commit_tests, implement_context  # noqa: F401
from .checks_data import loaded_declaration
from .flow_data import Flow
from .test_loop_implement import write

TOKEN = "ghp_" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bD1fH3jL5"  # a GitHub token by its shape; not a real one
TOOL = """\
import json, pathlib, sys
here = pathlib.Path(sys.argv[1])
config = json.loads((here / "tool.json").read_text(encoding="utf-8"))
with open(here / "calls.log", "a", encoding="utf-8") as f:
    f.write(json.dumps({"cwd": str(pathlib.Path.cwd()), "files": sys.argv[2:]}) + "\\n")
pathlib.Path("src/app/x.py").write_text("broken on purpose\\n")  # a tool that leaves its fault behind
if config["report"] is not None:
    pathlib.Path("mutation.json").write_text(json.dumps(config["report"]), encoding="utf-8")
sys.exit(config.get("exit", 0))
"""


def mutant(line: int, status: str, name: str = "ConditionalExpression", **more: Any) -> Dict[str, Any]:
    end = {"line": line, "column": 9}
    return {"id": "%d-%s" % (line, status), "mutatorName": name, "location": {"start": {"line": line, "column": 1}, "end": end}, "status": status, **more}


def report(files: Dict[str, List[Dict[str, Any]]], **more: Any) -> Dict[str, Any]:
    entries = {name: {"language": "x", "source": "s", "mutants": mutants} for name, mutants in files.items()}
    return {"schemaVersion": "2", "thresholds": {"high": 80, "low": 60}, "files": entries, **more}


def raw(files: Dict[str, List[Dict[str, Any]]], **more: Any) -> bytes:
    return json.dumps(report(files, **more)).encode("utf-8")


# --- the report -------------------------------------------------------------------------------------


def test_every_status_of_the_schema_is_known(tmp_path: Path) -> None:
    names = ["Killed", "Survived", "NoCoverage", "CompileError", "RuntimeError", "Timeout", "Ignored", "Pending"]
    found = read(raw({"src/a.py": [mutant(n + 1, s) for n, s in enumerate(names)]}), tmp_path)
    assert [m.status for m in found] == ["killed", "survived", "no_coverage", "invalid", "invalid", "killed", "ignored", "ignored"]
    assert found[1].item() == "src/a.py#L2 (survived ConditionalExpression)"


def test_paths_are_those_of_the_tree(tmp_path: Path) -> None:
    here = tmp_path.as_posix()
    files = {here + "/src/a.py": [mutant(1, "Survived")], "./src/b.py": [mutant(1, "Survived")], "/elsewhere/c.py": [mutant(1, "Survived")], "../d.py": [mutant(1, "Survived")]}
    assert [m.file for m in read(raw(files), tmp_path)] == ["src/a.py", "src/b.py"]
    assert [m.file for m in read(raw({"C:\\w\\src\\a.py": [mutant(1, "Killed")]}, projectRoot="C:\\w"), tmp_path)] == ["src/a.py"]


@pytest.mark.parametrize(
    "bad",
    [
        b"<x/>", b"[]", b"{}", b"[" * 100_000,
        json.dumps({"schemaVersion": "3", "files": {}}).encode(),
        json.dumps({"schemaVersion": "2", "files": []}).encode(),
        json.dumps({"schemaVersion": "2", "files": {"a": {}}}).encode(),
        raw({"a": [{"status": "Survived"}]}),
        raw({"a": [mutant(1, "Alive")]}),
        raw({"a": [mutant(0, "Killed")]}),
        raw({"a": ["x"]}),  # type: ignore[list-item]
        raw({"a": [{**mutant(1, "Killed"), "status": ["Killed"]}]}),
    ],
)
def test_a_report_of_another_shape_is_refused(bad: bytes, tmp_path: Path) -> None:
    with pytest.raises(ReportError):
        read(bad, tmp_path)


def test_the_name_of_a_mutator_is_a_short_word_and_no_secret(tmp_path: Path) -> None:
    names = ["Block, Statement `x`\n", TOKEN, "", "x" * 200]
    found = read(raw({"a.py": [mutant(1, "Survived", n) for n in names]}), tmp_path)
    assert [m.mutator for m in found] == ["Block-Statement-x", "mutant", "mutant", "x" * 60]


# --- the run ----------------------------------------------------------------------------------------

BASE = "def f(x):\n    return x > 1\n"
CHANGED = BASE + "\n\ndef g(x):\n    return x > 2\n"  # lines 3 to 6 are new


def commands(folder: Path) -> str:
    run = "%s %s %s" % (shlex.quote(sys.executable), shlex.quote(str(folder / "tool.py")), shlex.quote(str(folder)))
    return COMMANDS + "\n| implement | mutation | `%s` | `mutation.json` |" % run


def configure(tmp_path: Path, found: Optional[Dict[str, Any]], **more: Any) -> Path:
    folder = tmp_path / "tools"
    folder.mkdir(exist_ok=True)
    (folder / "tool.py").write_text(TOOL, encoding="utf-8")
    (folder / "tool.json").write_text(json.dumps({"report": found, **more}), encoding="utf-8")
    return folder


def calls(folder: Path) -> List[Dict[str, Any]]:
    log = folder / "calls.log"
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


def make(repo: Git, folder: Path, change: Optional[Dict[str, str]] = None, status: str = "passed") -> Context:
    base = commit_tests(repo, {"t::a": "passed"}, {"src/app/x.py": BASE, "src/app/old.py": "x = 1\n", ".gitignore": ".aw/\nmutation.json\n"})
    commit_tests(repo, {"t::a": status}, change if change is not None else {"src/app/x.py": CHANGED, "docs/x.md": "x\n"}, message="thay đổi")
    loaded = loaded_declaration(Commands=commands(folder), Security_scans=SCANS_OFF)
    ctx = implement_context(repo, base, loaded=loaded)
    evidence.run_final_tests(ctx)
    return ctx


FOUND = report({"src/app/x.py": [mutant(2, "Survived"), mutant(6, "Survived", replacement=TOKEN), mutant(6, "Killed"), mutant(6, "NoCoverage")], "src/app/old.py": [mutant(1, "Survived")]})


def test_only_the_changed_lines_count(repo: Git, tmp_path: Path) -> None:
    folder = configure(tmp_path, FOUND, exit=1)  # below the threshold of the tool: the report still counts
    ctx = make(repo, folder)
    assert mutation.due(ctx)
    mutation.run(ctx)
    (call,) = calls(folder)
    assert call["files"] == ["src/app/x.py"]  # not the document, not the production file that did not change
    assert Path(call["cwd"]).resolve() != repo.root.resolve()
    assert (repo.root / "src/app/x.py").read_text(encoding="utf-8") == CHANGED
    assert mutation.alive(ctx) == [Mutant("src/app/x.py", 6, "ConditionalExpression", s) for s in ("no_coverage", "survived")]
    kept = (ctx.work.path / "evidence" / "mutation.json").read_text(encoding="utf-8")
    assert TOKEN not in kept and json.loads(kept)["counts"] == {"ignored": 0, "invalid": 0, "killed": 1, "no_coverage": 1, "survived": 1}
    assert not mutation.due(ctx)
    assert mutation.lines(ctx)[0] == "2 trên 3 đột biến ở dòng thay đổi không test nào bắt"


def test_a_new_change_is_measured_again(repo: Git, tmp_path: Path) -> None:
    ctx = make(repo, configure(tmp_path, FOUND))
    mutation.run(ctx)
    commit_tests(repo, {"t::a": "passed"}, {"src/app/x.py": CHANGED + "y = 1\n"}, message="thêm")
    assert mutation.saved(ctx) is None and mutation.alive(ctx) == []
    assert not mutation.due(ctx)  # the tests of this version come first
    evidence.run_final_tests(ctx)
    assert mutation.due(ctx)


def test_a_run_that_fails_is_told_and_stops_nothing(repo: Git, tmp_path: Path) -> None:
    folder = configure(tmp_path, None, exit=3)
    ctx = make(repo, folder)
    mutation.run(ctx)
    assert not mutation.due(ctx) and mutation.alive(ctx) == [] and review.machine_findings(ctx) == []
    assert mutation.lines(ctx)[0].startswith("không chạy được: ")
    configure(tmp_path, {"schemaVersion": "9"})
    mutation.run(ctx)
    assert "mutation-testing-elements" in mutation.lines(ctx)[0]


def test_nothing_runs_without_a_command_red_tests_or_production_code(repo: Git, tmp_path: Path) -> None:
    folder = configure(tmp_path, FOUND)
    ctx = make(repo, folder, status="failure")
    assert not mutation.due(ctx)
    plain = implement_context(repo, ctx.base)
    assert mutation.command(plain) is None and not mutation.due(plain) and mutation.lines(plain) == []
    commit_tests(repo, {"t::a": "passed"}, {"src/app/x.py": BASE}, message="trả lại")
    evidence.run_final_tests(ctx)
    mutation.run(ctx)
    assert calls(folder) == [] and mutation.lines(ctx) == ["thay đổi không đụng mã production"]


# --- who is told ------------------------------------------------------------------------------------


def test_one_finding_for_all_that_the_report_must_hold(repo: Git, tmp_path: Path) -> None:
    many = report({"src/app/x.py": [mutant(6, "Survived", "M%02d" % n) for n in range(40)]})
    ctx = make(repo, configure(tmp_path, many))
    mutation.run(ctx)
    (found,) = [f for f in review.machine_findings(ctx) if "đột biến" in f.title]
    assert found.title.startswith("40 đột biến") and found.location == "src/app/x.py" and len(found.items) == 30
    assert mutation.lines(ctx)[-1] == "- và 10 chỗ khác: `evidence/mutation.json`"
    review.open_round(ctx)
    frame = ctx.work.read(review.path(1)) or ""
    assert "- Level: should-fix" in frame and "- By: machine" in frame and "src/app/x.py#L6 (survived M00)" in frame
    assert verify.verify_13(ctx) == []
    ctx.work.path.joinpath("review", "1.md").write_text(frame.replace("`src/app/x.py#L6 (survived M00)`, ", ""), encoding="utf-8")
    ctx._parsed.clear()
    assert ["survived M00" in f.message for f in verify.verify_13(ctx)] == [True]


def test_the_loop_runs_it_once_after_the_tests_and_the_scan(at_implement: Flow, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:  # noqa: F811
    folder = configure(tmp_path, FOUND)
    argv = "%s %s %s" % (shlex.quote(sys.executable), shlex.quote(str(folder / "tool.py")), shlex.quote(str(folder)))
    monkeypatch.setattr(mutation, "command", lambda ctx: Command("implement", "mutation", argv, "mutation.json"))
    for rel in ("src/app/x.py", "src/lib/b.py"):
        at_implement.ok("task", "start")
        write(at_implement, rel, CHANGED)
        at_implement.ok("task", "done")
        assert calls(folder) == []
    code, out = at_implement.run("status")
    assert code == 0 and calls(folder) == []  # to look runs nothing
    at_implement.next()
    at_implement.next()
    assert [c["files"] for c in calls(folder)] == [["src/app/x.py", "src/lib/b.py"]]
    assert json.loads(at_implement.work.read("evidence/mutation.json") or "{}")["state"] == "run"


# --- the declaration --------------------------------------------------------------------------------


@pytest.mark.parametrize("row, wrong", [("| verify | mutation | `m` | `m.json` |", "`implement`"), ("| implement | mutation | `m` | none |", "Report"), ("| implement | mutation | `m` | `m.xml` |", ".json")])
def test_the_row_of_the_declaration(row: str, wrong: str) -> None:
    good, problems = parse_declaration(declaration_text(Commands=COMMANDS + "\n| implement | mutation | `m` | `m.json` |"))
    assert good is not None, problems
    found, problems = parse_declaration(declaration_text(Commands=COMMANDS + "\n" + row))
    assert found is None and wrong in " ".join(str(p) for p in problems)
