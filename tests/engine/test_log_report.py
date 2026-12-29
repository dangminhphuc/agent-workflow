"""`tools/log_report.py` (spec SP11 §6): what the repo of the engine reads out of an exported log, and that no log gets into git."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any, Dict, List, Optional

import pytest

from aw.git import Git

from .conftest import init_repo

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "log_report.py"


@pytest.fixture(scope="module")
def tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("log_report_under_test", str(TOOL))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HEAD: Dict[str, Any] = {
    "format": "aw-log/1", "kind": "export", "at": "2026-01-02T12:00:00Z", "engine": "2.0.0", "python": "3.12.3", "os": "linux",
    "full": False, "works": 1, "lines": 0, "dropped": 0,
}


def line(at: str, kind: str = "command", name: str = "next", **fields: Any) -> Dict[str, Any]:
    base = {"format": "aw-log/1", "at": "2026-01-02T%sZ" % at, "engine": "2.0.0", "run": at, "work": "w1", "kind": kind, "name": name, "ms": 1000, "exit": 0}
    return {**base, **fields}


def told(tool: ModuleType, *found: Dict[str, Any], source: Optional[Dict[str, str]] = None) -> str:
    said = tool.report([HEAD, *found], lambda engine, where: (source or {}).get(where))
    assert isinstance(said, str)
    return said


def fix(at: str, sig: str = "aaaaaaaa", codes: Optional[List[str]] = None, stage: str = "verify") -> Dict[str, Any]:
    return line(at, stage=stage, step="fix", codes=codes or ["INV-005"], sig=sig, items=1)


def test_costs_are_summed_by_command_and_step(tool: ModuleType) -> None:
    said = told(tool, fix("07:00:00"), fix("07:01:00"), line("07:02:00", name="status", ms=10), line("07:03:00", kind="run", name="test", ms=65000, exit=1))
    rows = [" ".join(x.split()) for x in said.splitlines()]
    assert rows.index("1m05s 1 1m05s 1m05s run test") < rows.index("2.0s 2 1.0s 1.0s next verify/fix") < rows.index("10ms 1 10ms 10ms status")


def test_repeats_need_three_in_a_row(tool: ModuleType) -> None:
    twice = told(tool, fix("07:00:00"), fix("07:01:00"), fix("07:02:00", codes=["INV-006"]), fix("07:03:00"))
    assert "Phát hiện lặp" not in twice.split("Không có:")[0]
    said = told(tool, fix("07:00:00"), line("07:00:30", name="save"), fix("07:01:00"), fix("07:02:00", sig="bbbbbbbb"), fix("07:03:00"))
    assert "Phát hiện lặp" in said and "w1 verify INV-005 4 lần, cùng một nội dung 3" in " ".join(said.split())


def test_waits_run_until_the_step_changes(tool: ModuleType) -> None:
    human: Dict[str, Any] = {"stage": "require", "step": "human", "codes": ["Q-1"], "sig": "cccccccc"}
    session: Dict[str, Any] = {"stage": "design", "step": "session", "codes": ["design-stage"], "sig": "dddddddd"}
    said = " ".join(told(tool, line("07:00:00", **human), line("08:00:00", **human), line("09:30:00", stage="require", step="work"), line("10:00:00", **session)).split())
    assert "w1 require/human Q-1 2h30m" in said and "w1 design/session design-stage chưa đi tiếp" in said


def test_denials_and_refusals_show_the_line_of_the_engine(tool: ModuleType) -> None:
    denied = line("07:00:00", kind="guard", name="guard", decision="deny", tool="Bash", where="aw/guard.py:12")
    refused = line("07:01:00", name="save", exit=1, error="Refused", where="aw/work.py:34")
    said = told(tool, denied, denied, refused, line("07:02:00", exit=2, error="usage"), source={"aw/guard.py:12": 'return Deny("không được")'})
    flat = " ".join(said.split())
    assert '2 Bash aw/guard.py:12 return Deny("không được")' in flat
    assert "1 save aw/work.py:34 Refused" in flat and "1 next gọi sai" in flat


def test_a_judge_that_failed_is_told_with_its_cause(tool: ModuleType) -> None:
    bad = line("07:00:00", kind="judge", name="plan-stage", outcome="session", cause="exit:1", where="aw/judge.py:9")
    odd = line("07:01:00", kind="judge", name="plan-stage", outcome="session", where="aw/judge.py:10")
    good = line("07:02:00", kind="judge", name="design-stage", outcome="judged")
    said = " ".join(told(tool, bad, {**bad, "said": "lần 1\nhết hạn mức\n"}, odd, good).split())
    assert "2 plan-stage exit:1 hết hạn mức" in said and "1 plan-stage aw/judge.py:10" in said
    assert "design-stage" not in said.split("Lệnh chấm, rà hỏng")[1].split("Bị cắt ngang")[0]


def test_what_the_judges_cost_is_summed_by_pass(tool: ModuleType) -> None:
    dear = line("07:00:00", kind="judge", name="verify-review", outcome="judged", asks=2, usd=0.5, tokens_in=10, tokens_out=20, tokens_cached=30)
    silent = line("07:01:00", kind="judge", name="verify-review", outcome="judged")
    cheap = line("07:02:00", kind="judge", name="plan-stage", outcome="session", cause="exit:1", asks=1, usd=0.01)
    idle = line("07:03:00", kind="judge", name="design-stage", outcome="session")  # no command ran
    said = told(tool, cheap, dear, silent, idle).split("Chi phí chấm, rà (ước tính)")[1]
    rows = [" ".join(x.split()) for x in said.splitlines()]
    assert rows.index("0.500 2 1 10 20 30 verify-review") < rows.index("0.010 1 1 0 0 0 plan-stage")
    assert "design-stage" not in said.split("Lệnh chấm, rà hỏng")[0]
    assert "Chi phí" not in told(tool, silent).split("Không có:")[0]


def test_crashes_show_the_way_there(tool: ModuleType) -> None:
    crash = line("07:00:00", kind="crash", name="CAP-plan-01", error="KeyError", frames=["aw/cli.py:1 main", "aw/loop.py:2 peek", "aw/x.py:3 f"])
    said = told(tool, crash, crash, line("07:00:00"))
    assert "Engine lỗi" in said and "2  KeyError" in said and "aw/x.py:3 f" in said and "aw/loop.py:2 peek" in said and "CAP-plan-01" in said


def test_a_run_cut_short_is_told(tool: ModuleType) -> None:
    cut = line("07:00:00", kind="run", name="test", run="r1")
    stopped = line("07:05:00", run="r2", exit=1, error="KeyboardInterrupt")
    crash = line("07:05:00", kind="crash", name="", run="r2", error="KeyboardInterrupt", frames=["aw/runner.py:5 wait"])
    whole = [line("07:09:00", kind="run", name="e2e", run="r3"), line("07:09:01", run="r3")]
    said = told(tool, cut, stopped, crash, *whole)
    part = " ".join(said.split("Bị cắt ngang")[1].split())
    assert "sau run test" in part and "aw/runner.py:5 wait" in part and "e2e" not in part
    assert "Engine lỗi" not in said.split("Không có:")[0]


def test_what_is_missing_is_named_and_odd_lines_do_no_harm(tool: ModuleType) -> None:
    said = told(tool, {"format": "aw-log/1", "kind": "command", "ms": "x", "codes": 3, "at": 5, "name": ["\x1b[31m"]}, line("07:00:00", name="\x1b[31mđỏ"))
    assert "\x1b" not in said and "Không có:" in said and "engine 2.0.0" in said.lower()


def test_the_source_comes_from_the_tag_of_the_version(tool: ModuleType, repo: Git) -> None:
    folder = repo.root / "src" / "aw"
    folder.mkdir(parents=True)
    (folder / "guard.py").write_text('x = 1\n    return Deny(\n        "không"\n', encoding="utf-8")
    repo.commit(["src/aw/guard.py"], "một")
    repo.run("tag", "v2.0.0")
    (folder / "guard.py").write_text("khác\nkhác\n", encoding="utf-8")
    repo.commit(["src/aw/guard.py"], "hai")
    source = tool.Source(repo.root)
    assert source("2.0.0", "aw/guard.py:2") == 'return Deny( "không"'
    assert source("2.0.0", "aw/guard.py:99") is None and source("9.9.9", "aw/guard.py:2") is None
    assert source("2.0.0", "../../etc/passwd:1") is None and source("2.0.0", "json.py:1") is None


def test_a_build_that_is_not_the_release_shows_no_line_of_it(tool: ModuleType, repo: Git) -> None:
    """Builds tried before a release carry its number: the lines of the tag are not theirs."""
    for rel, text in (("src/aw/guard.py", "return Deny('không')\n"), ("aw/repo.md", "- Engine: 2.0.0 sha256:%s\n" % ("a" * 64))):
        (repo.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo.root / rel).write_text(text, encoding="utf-8")
    repo.commit(["src/aw/guard.py", "aw/repo.md"], "một")
    repo.run("tag", "v2.0.0")
    where = ("2.0.0", "aw/guard.py:1")
    assert tool.Source(repo.root, {**HEAD, "sha256": "a" * 64})(*where) == "return Deny('không')"
    assert tool.Source(repo.root, {**HEAD, "sha256": "b" * 64})(*where) is None
    assert tool.Source(repo.root, {**HEAD, "engine": "2.0.1", "sha256": "b" * 64})(*where) == "return Deny('không')"  # says nothing of 2.0.0


# --- no log gets into git ---------------------------------------------------------------------------


def written(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(x) + "\n" for x in [HEAD, line("07:00:00", name="dấu-riêng")]), encoding="utf-8")
    return path


def test_a_log_git_would_take_is_refused(tool: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    engine = init_repo(tmp_path / "engine")
    (engine.root / "tools").mkdir()
    (engine.root / "tools" / "log_report.py").write_bytes(TOOL.read_bytes())
    (engine.root / ".gitignore").write_text("aw-log-*.jsonl\n", encoding="utf-8")
    engine.commit(["tools/log_report.py", ".gitignore"], "init")

    assert tool.main([str(written(engine.root / "docs" / "x.jsonl"))]) == 1
    out, err = capsys.readouterr()
    assert "dấu-riêng" not in out and "git không bỏ qua" in err
    good = written(engine.root / "docs" / "aw-log-20260102-030405.jsonl")
    assert tool.main([str(good)]) == 0
    assert "dấu-riêng" in capsys.readouterr().out
    engine.run("add", "-f", str(good))  # ignored, and yet taken
    assert tool.main([str(good)]) == 1
    assert tool.main([str(written(tmp_path / "elsewhere" / "x.jsonl"))]) == 0


def test_what_is_no_log_is_refused(tool: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "x.jsonl").write_bytes(b"\xff\n{}\n")
    assert tool.main([str(tmp_path / "x.jsonl")]) == 1 and "không có dòng" in capsys.readouterr().err
    assert tool.main([str(tmp_path / "không-có.jsonl")]) == 1


def git(*argv: str) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(["git", "-c", "safe.directory=*", *argv], cwd=str(REPO), capture_output=True, text=True, encoding="utf-8")


def test_the_tests_write_no_log_of_this_checkout() -> None:
    """Some tests run the engine from the folder of this repo: with the log on they would write into the real one."""
    assert os.environ.get("AW_LOG") == "0"


def test_no_log_is_tracked_here() -> None:
    """The person's rule (D-226): a log is only a file; it never goes up to the GitHub of the engine."""
    listed = git("ls-files", "-z")
    if listed.returncode != 0:
        pytest.skip("không chạy trong một checkout git")
    files = [f for f in listed.stdout.split("\0") if f]
    assert not [f for f in files if f.startswith(".aw/") or "/.aw/" in f or Path(f).name.startswith("aw-log-")]
    for name in files:
        if name.endswith((".jsonl", ".json", ".txt", ".log")) and (REPO / name).is_file():
            assert not (REPO / name).read_bytes()[:200].startswith(b'{"format": "aw-log/1"'), name
    for path in (".aw/log/x.jsonl", ".aw/log/export/aw-log-1.jsonl", "aw-log-20260102-030405.jsonl", "docs/trial/aw-log-20260102-030405-full.jsonl", "aw-log-20260102.txt"):
        assert git("check-ignore", "-q", path).returncode == 0, path
