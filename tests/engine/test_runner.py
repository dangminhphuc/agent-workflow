"""Running the commands of the project (spec SP4b2 §5.2–5.4): matching a declared line, running it
without a shell, reading its report, never keeping a secret from its output."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List, Tuple

import pytest

from aw import runner
from aw.declaration import Command
from aw.git import Git

from .conftest import copy_repo_from
from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401

PY = sys.executable
JUNIT_OK = '<testsuite><testcase classname="t" name="a"/></testsuite>'
JUNIT_BAD = '<testsuite><testcase classname="t" name="a"><failure/></testcase></testsuite>'
OFF: Tuple[bool, List[str]] = (False, [])


def script(root: Path, body: str) -> List[str]:
    (root / "s.py").write_text(body, encoding="utf-8")
    return [PY, "s.py"]


def test_match_exact_and_star() -> None:
    plain = Command("implement", "test", "make test", None)
    star = Command("implement", "test", "make test *", None)
    assert runner.match([plain], ["make", "test"]) is plain
    assert runner.match([plain], ["make", "test", "-k", "a"]) is None
    assert runner.match([star], ["make", "test", "-k", "a"]) is star
    assert runner.match([star], ["make", "test"]) is star
    assert runner.match([star], ["make", "tests"]) is None
    assert runner.match([star], ["make"]) is None
    assert runner.match([], ["make", "test"]) is None


def test_match_quoted_arguments() -> None:
    command = Command("implement", "test", "run 'a b' *", None)
    assert runner.match([command], ["run", "a b", "c"]) is command
    assert runner.match([command], ["run", "a", "b"]) is None


def test_execute_reads_the_report_of_a_test_command(tmp_path: Path) -> None:
    argv = script(tmp_path, "import pathlib;pathlib.Path('r.xml').write_text('%s')" % JUNIT_BAD)
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), argv, OFF)
    assert ran.exit_code == 0 and ran.tests == {"t::a": "failure"} and ran.problem is None
    assert not ran.ok
    argv = script(tmp_path, "import pathlib;pathlib.Path('r.xml').write_text('%s')" % JUNIT_OK)
    assert runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), argv, OFF).ok


def test_execute_creates_the_report_directory_when_it_is_missing(tmp_path: Path) -> None:
    argv = script(
        tmp_path,
        "import pathlib; pathlib.Path('.aw/junit.xml').write_text('%s')" % JUNIT_OK,
    )
    ran = runner.execute(tmp_path, Command("implement", "test", "x", ".aw/junit.xml"), argv, OFF)
    assert ran.ok and ran.tests == {"t::a": "passed"}
    assert not (tmp_path / ".aw" / "junit.xml").exists()  # the report is dropped after the run


def test_execute_no_report_is_a_problem(tmp_path: Path) -> None:
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), script(tmp_path, "pass"), OFF)
    assert ran.problem is not None and "báo cáo" in ran.problem and not ran.ok


def test_execute_removes_an_old_report_first(tmp_path: Path) -> None:
    (tmp_path / "r.xml").write_text(JUNIT_OK)
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), script(tmp_path, "pass"), OFF)
    assert ran.problem is not None and not (tmp_path / "r.xml").exists()


def test_execute_does_not_delete_a_tracked_report(repo: Git) -> None:
    (repo.root / "r.xml").write_text(JUNIT_OK)
    repo.commit(["r.xml"], "báo cáo")
    ran = runner.execute(repo.root, Command("implement", "test", "x", "r.xml"), script(repo.root, "pass"), OFF, git=repo)
    assert ran.problem is not None and "theo dõi" in ran.problem
    assert (repo.root / "r.xml").exists()


def test_execute_nonzero_exit(tmp_path: Path) -> None:
    ran = runner.execute(tmp_path, Command("implement", "other", "x", None), script(tmp_path, "raise SystemExit(3)"), OFF)
    assert ran.exit_code == 3 and not ran.ok and ran.problem is None


def test_execute_output_drops_secret_lines(tmp_path: Path) -> None:
    body = "print('ok');print('password = \"hunter2hunter2xyz\"');print('done')"
    ran = runner.execute(tmp_path, Command("implement", "other", "x", None), script(tmp_path, body), OFF)
    assert "hunter2hunter2xyz" not in ran.output and "ok" in ran.output and "done" in ran.output


def test_execute_output_masks_personal_data(tmp_path: Path) -> None:
    body = "print('gui cho nguoi@example.com')"
    ran = runner.execute(tmp_path, Command("implement", "other", "x", None), script(tmp_path, body), (True, ["default"]))
    assert "nguoi@example.com" not in ran.output


def test_execute_keeps_the_end_of_a_long_output(tmp_path: Path) -> None:
    body = "print('x' * 100000);print('LAST')"
    ran = runner.execute(tmp_path, Command("implement", "other", "x", None), script(tmp_path, body), OFF)
    assert ran.exit_code == 0 and ran.output.rstrip().endswith("LAST") and len(ran.output) <= runner.TAIL + 10


def test_execute_timeout(tmp_path: Path) -> None:
    body = "import time;time.sleep(30)"
    ran = runner.execute(tmp_path, Command("implement", "other", "x", None), script(tmp_path, body), OFF, timeout=1)
    assert ran.problem is not None and "quá" in ran.problem and ran.exit_code is None and not ran.ok


def test_execute_program_not_found(tmp_path: Path) -> None:
    ran = runner.execute(tmp_path, Command("implement", "other", "x", None), ["không-có-chương-trình-này"], OFF)
    assert ran.problem is not None and not ran.ok


def test_log_appends_runs(repo: Git) -> None:
    from aw.store import WorkDir

    from .checks_data import NAME

    item = WorkDir(repo, NAME)
    ran = runner.Ran(["make", "test"], "test", 0, None, None, "ok", "2026-12-02T00:00:00Z")
    runner.log(item, "implement", ran)
    runner.log(item, "implement", ran)
    saved = json.loads(item.read("evidence/commands.json") or "")
    assert saved["format"] == 1 and saved["work"] == NAME
    assert [r["argv"] for r in saved["commands"]] == [["make", "test"], ["make", "test"]]
    assert saved["commands"][0]["stage"] == "implement" and saved["commands"][0]["exit_code"] == 0
    assert "output" not in saved["commands"][0]


# --- `aw run` ----------------------------------------------------------------------------------------

def test_run_refuses_a_command_outside_the_list(at_implement: Flow) -> None:
    code, out = at_implement.run("run", "--", "echo", "hi")
    assert code == 1 and "ngoài danh sách" in out
    assert at_implement.work.read("evidence/commands.json") is None


def test_run_runs_a_declared_command_and_logs_it(at_implement: Flow) -> None:
    code, out = at_implement.run("run", "--", PY, "-c", "print(7)")
    assert code == 0 and "7" in out, out
    saved = json.loads(at_implement.work.read("evidence/commands.json") or "")
    assert saved["commands"][0]["stage"] == "implement" and saved["commands"][0]["argv"] == [PY, "-c", "print(7)"]


def test_run_is_for_the_stage_that_runs_commands(
    judged_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    flow = Flow(copy_repo_from(judged_template, tmp_path / "repo"), monkeypatch, capsys)
    code, out = flow.run("run", "--", "python", "-m", "pytest", "--junitxml=.aw/junit.xml")
    assert code == 1 and "implement" in out


# D-154: a run that gave no result says why, and is marked as such


def test_no_report_after_failed_exit_shows_the_cause(tmp_path: Path) -> None:
    body = "import sys\nprint('collecting', flush=True)\nsys.stderr.write('No module named pytest\\n')\nraise SystemExit(1)"
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), script(tmp_path, body), OFF)
    assert ran.problem is not None and "mã thoát 1" in ran.problem and "No module named pytest" in ran.problem
    assert ran.nothing and not ran.ok


def test_no_report_after_clean_exit_keeps_the_old_words(tmp_path: Path) -> None:
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), script(tmp_path, "print('ok')"), OFF)
    assert ran.problem == "lệnh chạy xong mà không ghi báo cáo nào ở `Report`" and ran.nothing


def test_no_report_cause_never_shows_a_secret(tmp_path: Path) -> None:
    token = "ghp_" + "a1B2" * 9
    body = "import sys\nsys.stderr.write('token=%s\\n')\nraise SystemExit(2)" % token
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), script(tmp_path, body), OFF)
    assert ran.problem is not None and "mã thoát 2" in ran.problem and token not in ran.problem


def test_no_report_long_cause_is_cut(tmp_path: Path) -> None:
    body = "import sys\nsys.stderr.write('E' * 500 + '\\n')\nraise SystemExit(1)"
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), script(tmp_path, body), OFF)
    assert ran.problem is not None and "E" * 199 + "…" in ran.problem and "E" * 201 not in ran.problem


def test_missing_program_names_it_and_path(tmp_path: Path) -> None:
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), ["no-such-program-aw", "-q"], OFF)
    assert ran.problem is not None and "`no-such-program-aw`" in ran.problem and "PATH" in ran.problem
    assert ran.nothing


def test_a_result_is_not_nothing(tmp_path: Path) -> None:
    argv = script(tmp_path, "import pathlib;pathlib.Path('r.xml').write_text('%s')" % JUNIT_BAD)
    assert not runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), argv, OFF).nothing
    assert not runner.execute(tmp_path, Command("implement", "other", "x", None), script(tmp_path, "raise SystemExit(3)"), OFF).nothing


def test_too_slow_is_a_result(tmp_path: Path) -> None:
    ran = runner.execute(tmp_path, Command("implement", "test", "x", "r.xml"), script(tmp_path, "import time; time.sleep(5)"), OFF, timeout=0.5)
    assert ran.problem is not None and "quá" in ran.problem and not ran.nothing
