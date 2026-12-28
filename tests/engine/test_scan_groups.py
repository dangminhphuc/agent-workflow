"""The groups of `implement` that run a command the repo declares (SP4d1 Task 3): sast, sca, iac, container,
the groups a repo adds. A fake scanner stands in for any real one."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw import evidence, scan
from aw.checks import Context, implement
from aw.cli import main
from aw.declaration import approve, parse_declaration
from aw.git import Git

from .conftest import FakeConsole, declaration_text, write_declaration
from .implement_data import commit_tests, declared, implement_context

TOOL = """\
import json, pathlib, sys
here, group = pathlib.Path(sys.argv[1]), sys.argv[2]
config = json.loads((here / "tool.json").read_text())
side = "change" if pathlib.Path("change.marker").exists() else "base"
with open(here / "calls.log", "a") as f:
    f.write("%s:%s\\n" % (side, group))
spec = config.get(group, {}).get(side)
if spec is None:
    sys.exit(2)
results = []
for rule, uri, line, message, level in spec:
    location = {"physicalLocation": {"artifactLocation": {"uri": uri}, "region": {"startLine": line}}}
    results.append({"ruleId": rule, "level": level, "message": {"text": message}, "locations": [location]})
driver = {"name": "fake-scan", "version": config.get("version", "1")}
pathlib.Path(group + ".sarif").write_text(json.dumps({"runs": [{"tool": {"driver": driver}, "results": results}]}))
sys.exit(1 if results else 0)
"""


def table(tmp_path: Path, groups: List[str]) -> str:
    rows = ["| Group | Command | Report |", "|---|---|---|"]
    for group in groups:
        run = "%s %s %s %s" % (shlex.quote(sys.executable), shlex.quote(str(tmp_path / "tools" / "tool.py")), shlex.quote(str(tmp_path / "tools")), group)
        rows.append("| %s | `%s` | `%s.sarif` |" % (group, run, group))
    return "\n".join(rows)


def scans(tmp_path: Path, groups: List[str], disabled: Optional[List[str]] = None, added: str = "none") -> str:
    off = "none" if not disabled else "| Group | Reason |\n|---|---|\n" + "\n".join("| %s | không dùng |" % g for g in disabled)
    commands = table(tmp_path, groups) if groups else "none"
    return "- Dependency reputation: off — repo không có phụ thuộc\n\n### Disabled groups\n%s\n\n### Added groups\n%s\n\n### Group commands\n%s" % (off, added, commands)


def configure(tmp_path: Path, **config: Any) -> None:
    folder = tmp_path / "tools"
    folder.mkdir(exist_ok=True)
    (folder / "tool.py").write_text(TOOL, encoding="utf-8")
    (folder / "tool.json").write_text(json.dumps(config), encoding="utf-8")


def calls(tmp_path: Path) -> List[str]:
    log = tmp_path / "tools" / "calls.log"
    return log.read_text().split() if log.exists() else []


def make(repo: Git, tmp_path: Path, base_files: Dict[str, str], change_files: Dict[str, str], groups: List[str], **kw: Any) -> Context:
    """A work whose starting commit has `base_files` and whose head also has `change_files` and `change.marker`."""
    base = commit_tests(repo, {"t::a": "passed"}, {**base_files, ".gitignore": ".aw/\n*.sarif\n"})
    commit_tests(repo, {"t::a": "passed"}, {**change_files, "change.marker": "x"}, message="thay đổi")
    return implement_context(repo, base, loaded=declared(Security_scans=scans(tmp_path, groups, **kw)))


def saved(ctx: Context) -> Dict[str, Any]:
    out: Dict[str, Any] = json.loads((ctx.work.path / "evidence" / "security.json").read_text(encoding="utf-8"))
    return out


def run(ctx: Context) -> Dict[str, Any]:
    evidence.run_final_security(ctx)
    return saved(ctx)


def texts(found: List[Any]) -> str:
    return " | ".join(f.message for f in found)


CODE = "def f():\n    danger()\n"
NEW = [["R1", "src/app/x.py", 2, "gọi nguy hiểm", "error"]]


def test_a_new_high_finding_blocks_and_names_its_item(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, sast={"base": [], "change": NEW})
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, ["sast"], disabled=["sca", "iac", "container"])
    found = run(ctx)
    (hit,) = [f for f in found["findings"] if f["group"] == "sast"]
    assert hit["new"] and hit["blocking"] and hit["level"] == "high" and hit["kind"] == "R1"
    assert found["groups"]["sast"] == "run"
    assert scan.item_of(hit) == "sast:src/app/x.py#L2:R1"
    assert "sast:src/app/x.py#L2:R1" in texts(implement.implement_05(ctx))


def test_a_finding_that_moved_is_not_new(repo: Git, tmp_path: Path) -> None:
    moved = "import os\nimport sys\n" + CODE
    configure(tmp_path, sast={"base": NEW, "change": [["R1", "src/app/x.py", 4, "gọi nguy hiểm", "error"]]})
    ctx = make(repo, tmp_path, {"src/app/x.py": CODE}, {"src/app/x.py": moved}, ["sast"], disabled=["sca", "iac", "container"])
    (hit,) = [f for f in run(ctx)["findings"] if f["group"] == "sast"]
    assert hit["new"] is False and hit["blocking"] is False
    assert implement.implement_05(ctx) == []


def test_below_the_blocking_severity_does_not_block(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, sast={"base": [], "change": [["R1", "src/app/x.py", 2, "m", "warning"]]})
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, ["sast"], disabled=["sca", "iac", "container"])
    (hit,) = [f for f in run(ctx)["findings"] if f["group"] == "sast"]
    assert hit["new"] and hit["level"] == "medium" and not hit["blocking"]
    assert implement.implement_05(ctx) == []


def test_a_group_without_a_command_blocks_as_not_declared(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, [], disabled=["sca", "iac", "container"])
    assert run(ctx)["groups"]["sast"] == "not-declared"
    assert "group:sast" in texts(implement.implement_05(ctx))


def test_a_scanner_that_breaks_blocks_as_failed(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)  # the fake exits 2 when it has nothing configured for the side
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, ["sast"], disabled=["sca", "iac", "container"])
    assert run(ctx)["groups"]["sast"] == "failed"
    assert "group:sast" in texts(implement.implement_05(ctx))


def test_iac_runs_only_when_there_is_such_code(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, iac={"base": [], "change": [["TF1", "main.tf", 1, "mở cho cả mạng", "error"]]})
    plain = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, ["iac"], disabled=["sast", "sca", "container"])
    assert run(plain)["groups"]["iac"] == "not-applicable" and "iac" not in "".join(calls(tmp_path))


def test_iac_found_by_name_runs_and_blocks(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, iac={"base": [], "change": [["TF1", "main.tf", 1, "mở cho cả mạng", "error"]]})
    ctx = make(repo, tmp_path, {}, {"main.tf": 'resource "x" "y" {}\n'}, ["iac"], disabled=["sast", "sca", "container"])
    found = run(ctx)
    assert found["groups"]["iac"] == "run"
    assert "iac:main.tf#L1:TF1" in texts(implement.implement_05(ctx))


def test_sca_never_reuses_the_base_run_but_the_others_do(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, sast={"base": [], "change": []}, sca={"base": [], "change": []})
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, ["sast", "sca"], disabled=["iac", "container"])
    run(ctx)
    run(ctx)
    log = calls(tmp_path)
    assert log.count("base:sast") == 1 and log.count("base:sca") == 2
    assert log.count("change:sast") == 2 and log.count("change:sca") == 2


def test_a_new_tool_version_scans_the_base_again(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, sast={"base": [], "change": []})
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, ["sast"], disabled=["sca", "iac", "container"])
    run(ctx)
    configure(tmp_path, sast={"base": [], "change": []}, version="2")
    run(ctx)
    assert calls(tmp_path).count("base:sast") == 2


def test_a_group_a_repo_adds_runs_the_same_way(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, licence={"base": [], "change": [["L1", "src/app/x.py", 2, "giấy phép lạ", "error"]]})
    run_it = "%s %s %s licence" % (shlex.quote(sys.executable), shlex.quote(str(tmp_path / "tools" / "tool.py")), shlex.quote(str(tmp_path / "tools")))
    added = "| Name | Command | Report |\n|---|---|---|\n| licence | `%s` | `licence.sarif` |" % run_it
    base = commit_tests(repo, {"t::a": "passed"}, {".gitignore": ".aw/\n*.sarif\n"})
    commit_tests(repo, {"t::a": "passed"}, {"src/app/x.py": CODE, "change.marker": "x"}, message="thay đổi")
    ctx = implement_context(repo, base, loaded=declared(Security_scans=scans(tmp_path, [], disabled=["sast", "sca", "iac", "container"], added=added)))
    found = run(ctx)
    assert found["groups"]["licence"] == "run"
    assert "licence:src/app/x.py#L2:L1" in texts(implement.implement_05(ctx))


def test_a_group_turned_off_is_recorded_and_not_run(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, [], disabled=["sast", "sca", "iac", "container"])
    found = run(ctx)
    assert found["groups"]["sast"] == "disabled" and found["disabled"]["sast"]
    assert calls(tmp_path) == [] and implement.implement_05(ctx) == []


# --- review fixes -----------------------------------------------------------------------------------------


def test_a_base_run_that_failed_is_made_again(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, sast={"change": NEW})  # the base side exits 2: the tool is not there yet
    ctx = make(repo, tmp_path, {"src/app/x.py": CODE}, {"src/app/y.py": "y = 1\n"}, ["sast"], disabled=["sca", "iac", "container"])
    run(ctx)
    configure(tmp_path, sast={"base": NEW, "change": NEW})
    (hit,) = [f for f in run(ctx)["findings"] if f["group"] == "sast"]
    assert calls(tmp_path).count("base:sast") == 2 and hit["new"] is False and not hit["blocking"]


def test_a_scan_with_a_failed_group_is_not_final_so_the_next_call_tries_again(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)  # exits 2 on both sides
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, ["sast"], disabled=["sca", "iac", "container"])
    assert run(ctx)["groups"]["sast"] == "failed" and evidence.security_retry(ctx)
    configure(tmp_path, sast={"base": [], "change": []})
    assert run(ctx)["groups"]["sast"] == "run" and not evidence.security_retry(ctx)


def test_a_failed_group_gets_a_key_that_follows_why_it_failed(repo: Git, tmp_path: Path) -> None:
    from aw import exceptions

    configure(tmp_path)
    ctx = make(repo, tmp_path, {}, {"src/app/x.py": CODE}, ["sast"], disabled=["sca", "iac", "container"])
    run(ctx)
    first = exceptions.blocking(ctx)["group:sast"]
    data = saved(ctx)
    data["tools"]["sast"]["why"] = "một lý do khác"
    (ctx.work.path / "evidence" / "security.json").write_text(json.dumps(data), encoding="utf-8")
    assert exceptions.blocking(ctx)["group:sast"] != first


# --- said when the declaration is made, not at `implement` (D-225) ------------------------------------


def gaps(repo: Git, text: str) -> List[str]:
    found, problems = parse_declaration(text)
    assert found is not None, problems
    return scan.undeclared(repo, found)


def test_what_would_stop_implement_is_said_of_the_declaration(repo: Git) -> None:
    said = gaps(repo, declaration_text())
    assert [line.split(":")[0] for line in said] == ["`sast`", "`sca`", "`reputation`"], said
    assert all("implement" in line for line in said)
    for name in ("Dockerfile", "main.tf"):
        (repo.root / name).write_text("x\n", encoding="utf-8")
    repo.commit(["Dockerfile", "main.tf"], "hạ tầng")
    assert [line.split(":")[0] for line in gaps(repo, declaration_text())] == ["`sast`", "`sca`", "`iac`", "`container`", "`reputation`"]


def test_what_is_declared_or_turned_off_is_not_said(repo: Git, tmp_path: Path) -> None:
    assert gaps(repo, declaration_text(Security_scans=scans(tmp_path, ["sast"], ["sca"]))) == []
    half = scans(tmp_path, ["sast", "sca"]).replace("reputation: off — repo không có phụ thuộc", "reputation: on")
    rows = "\n\n### Dependency commands\n| Role | Command | Report |\n|---|---|---|\n| list | `x` | `d.json` |"
    [said] = gaps(repo, declaration_text(Security_scans=half + rows))
    assert said.startswith("`reputation`: ") and "`check`" in said and "`list`" not in said


def test_check_and_approve_say_it(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(repo.root)
    write_declaration(repo, declaration_text())
    console = FakeConsole([])
    assert main(["declaration", "check"], console) == 0
    assert any("`sast`" in line and "implement" in line for line in console.output), console.output
    console = FakeConsole(["yes"])
    approve(console, repo)
    assert any("`sast`" in line for line in console.output), console.output
