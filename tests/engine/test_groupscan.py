"""One scan group on one tree: the command a repo declares, its SARIF, the hits (SP4d1 Task 2)."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from aw import groupscan
from aw.checks import Context
from aw.declaration import Command
from aw.git import Git
from aw.text import digest

from .checks_data import context, loaded_declaration

TOOL = """\
import json, pathlib, sys
here = pathlib.Path(sys.argv[1])
config = json.loads((here / "tool.json").read_text())
if config.get("touch"):
    pathlib.Path(config["touch"]).write_text("x")
mode = config.get("mode", "ok")
if mode != "none":
    if mode == "garbage":
        text = "{"
    elif mode == "empty":
        text = json.dumps({"runs": []})
    elif mode == "huge":
        text = " " * (config["size"])
    else:
        results = []
        for rule, uri, line, message, level in config.get("results", []):
            location = {"physicalLocation": {"artifactLocation": {"uri": uri}}} if uri else None
            if location and line:
                location["physicalLocation"]["region"] = {"startLine": line}
            found = {"ruleId": rule, "level": level, "message": {"text": message}}
            if location:
                found["locations"] = [location]
            results.append(found)
        text = json.dumps({"runs": [{"tool": {"driver": {"name": "fake-scan", "version": "3"}}, "results": results}]})
    pathlib.Path("out.sarif").write_text(text)
sys.exit(config.get("exit", 0))
"""


def setup(repo: Git, tmp_path: Path, **config: Any) -> Context:
    folder = tmp_path / "tools"
    folder.mkdir()
    (folder / "tool.py").write_text(TOOL, encoding="utf-8")
    (folder / "tool.json").write_text(json.dumps(config), encoding="utf-8")
    (repo.root / ".gitignore").write_text(".aw/\n", encoding="utf-8")
    (repo.root / "a.py").write_text("x = 1\ny = eval(z)  # nosemgrep\nw = 3\n", encoding="utf-8")
    repo.commit([".gitignore", "a.py"], "code")
    return context(repo.root, None, git=repo, base=None, declaration=loaded_declaration())


def command(tmp_path: Path) -> Command:
    run = "%s %s %s" % (shlex.quote(sys.executable), shlex.quote(str(tmp_path / "tools" / "tool.py")), shlex.quote(str(tmp_path / "tools")))
    return Command("implement", "scan", run, "out.sarif")


def run(ctx: Context, tmp_path: Path, patterns: Optional[List[str]] = None) -> groupscan.GroupRun:
    return groupscan.run_group(ctx, ctx.git, "sast", command(tmp_path), patterns if patterns is not None else [])


RESULTS = [["R1", "a.py", 1, "m1", "error"], ["R2", "a.py", 2, "m2", "warning"], ["R3", "a.py", 3, "m3", "note"]]


def test_three_results_make_three_hits(repo: Git, tmp_path: Path) -> None:
    ctx = setup(repo, tmp_path, results=RESULTS)
    found = run(ctx, tmp_path)
    assert found.state == "run", found
    assert [(h.group, h.file, h.line, h.kind, h.level) for h in found.hits] == [
        ("sast", "a.py", 1, "R1", "high"),
        ("sast", "a.py", 2, "R2", "medium"),
        ("sast", "a.py", 3, "R3", "low"),
    ]
    assert found.hits[0].line_hash == digest("x = 1")
    assert found.tool == "fake-scan 3"
    assert found.command_digest == digest(command(tmp_path).argv_text)


def test_exit_one_with_a_report_is_a_run(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, results=RESULTS, exit=1), tmp_path)
    assert found.state == "run" and len(found.hits) == 3


def test_other_exit_codes_fail(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, results=RESULTS, exit=2), tmp_path)
    assert found.state == "failed" and "2" in found.why and found.hits == []


def test_no_report_fails(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, mode="none"), tmp_path)
    assert found.state == "failed" and "báo cáo" in found.why


def test_a_report_of_the_wrong_shape_fails(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, mode="garbage"), tmp_path)
    assert found.state == "failed" and "SARIF" in found.why


def test_a_report_with_no_run_fails(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, mode="empty"), tmp_path)
    assert found.state == "failed"


def test_a_huge_report_fails(repo: Git, tmp_path: Path) -> None:
    from aw import runner

    found = run(setup(repo, tmp_path, mode="huge", size=runner.REPORT_LIMIT + 1), tmp_path)
    assert found.state == "failed" and "byte" in found.why


def test_a_secret_in_a_message_is_never_kept(repo: Git, tmp_path: Path) -> None:
    key = "AKIA" + "IOSFODNN7EXAMPLE"
    found = run(setup(repo, tmp_path, results=[["R1", "a.py", 1, "key " + key, "error"]]), tmp_path)
    assert found.state == "run" and key not in repr(found)


def test_a_tool_that_edits_the_tree_fails(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, results=RESULTS, touch="a.py"), tmp_path)
    assert found.state == "failed" and "a.py" in found.why


def test_a_result_without_a_place_is_known_by_its_message(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, results=[["CVE-1", None, None, "pkg 1.0 is vulnerable", "error"]]), tmp_path)
    (hit,) = found.hits
    assert (hit.file, hit.line, hit.line_hash) == ("", 0, digest("pkg 1.0 is vulnerable"))


def test_an_inline_switch_is_found_on_the_line(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, results=RESULTS), tmp_path, patterns=["nosemgrep"])
    # a switch covers its own line and the one under it (as for the rules of the repo)
    assert [h.suppressed_by for h in found.hits] == [None, "nosemgrep", "nosemgrep"]


def test_a_missing_program_fails(repo: Git, tmp_path: Path) -> None:
    ctx = setup(repo, tmp_path, results=RESULTS)
    gone = Command("implement", "scan", "no-such-tool-here", "out.sarif")
    found = groupscan.run_group(ctx, ctx.git, "sast", gone, [])
    assert found.state == "failed" and found.why


# --- review fixes -----------------------------------------------------------------------------------------


def test_results_with_a_file_but_no_line_are_told_apart_by_their_message(repo: Git, tmp_path: Path) -> None:
    results = [["V", "a.py", None, "pkg A is vulnerable", "error"], ["V", "a.py", None, "pkg B is vulnerable", "error"]]
    found = run(setup(repo, tmp_path, results=results), tmp_path)
    one, two = found.hits
    assert one.line_hash == digest("pkg A is vulnerable") and one.key() != two.key()


def test_a_line_of_a_file_that_cannot_be_read_falls_back_to_the_message(repo: Git, tmp_path: Path) -> None:
    found = run(setup(repo, tmp_path, results=[["V", "no/such/file.txt", 3, "pkg A", "error"]]), tmp_path)
    assert found.hits[0].line_hash == digest("pkg A")


def test_a_uri_is_made_relative_to_the_tree_that_was_scanned(repo: Git, tmp_path: Path) -> None:
    ctx = setup(repo, tmp_path)
    root = ctx.git.root
    (root / "my file.py").write_text("one\n", encoding="utf-8")
    for uri in (str(root / "a.py"), "file://" + (root / "a.py").as_posix(), "./a.py", "a.py"):
        assert groupscan.relative_file(uri, root) == "a.py", uri
    assert groupscan.relative_file("my%20file.py", root) == "my file.py"
    assert groupscan.relative_file("/C:/other/x.py", root) == "C:/other/x.py"  # a drive written as in a `file:///C:/` uri
    assert groupscan.relative_file("../outside.py", root) == ""  # never a place outside the tree
