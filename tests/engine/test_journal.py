"""The diagnostic log of the engine (spec SP11): what is written where, and what never is."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from aw import __version__, cli, commands, journal, judge, reviewer, runner, scan
from aw.adapters import claude
from aw.checks import registry
from aw.console import Refused
from aw.declaration import Command
from aw.git import Git

from .checks_data import NAME, QUESTIONS, REQUIREMENTS
from .conftest import FakeConsole
from .flow_data import Flow

SECRET = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
SRC = Path(journal.__file__).parents[1]
WORK = "2026-01-02-x"
PY = sys.executable
EXECUTE = judge.execute  # `Flow` puts a scripted one in its place


@pytest.fixture(autouse=True)
def log_on(no_log: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(journal.OFF)


def lines(git: Git, name: str = "repo") -> List[Dict[str, Any]]:
    path = git.root / ".aw" / "log" / (name + ".jsonl")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []


def everything(git: Git) -> str:
    """Every byte the log keeps."""
    folder = git.root / ".aw" / "log"
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*")) if p.is_file())


# --- where a line goes ------------------------------------------------------------------------------


def test_a_run_leaves_one_line_in_the_main_checkout(repo: Git, tmp_path: Path) -> None:
    tree = tmp_path / "repo.aw" / WORK
    repo.add_worktree(tree, "aw/" + WORK, "HEAD")
    (tree / "sub").mkdir()
    with journal.timed("command", "next", here=tree / "sub") as told:
        told["exit"] = 0
    (line,) = lines(repo, WORK)
    assert (line["format"], line["kind"], line["name"], line["work"], line["exit"]) == ("aw-log/1", "command", "next", WORK, 0)
    assert line["ms"] >= 0 and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", line["at"]) and line["engine"] and line["run"]
    assert not (tree / ".aw").exists()

    with journal.timed("command", "status", here=repo.root):
        pass
    assert [x["name"] for x in lines(repo)] == ["status"]


def test_a_run_from_the_source_does_not_pass_for_the_release(repo: Git) -> None:
    with journal.timed("command", "next", here=repo.root):
        pass
    assert lines(repo)[0]["engine"] == __version__ + "+src"  # its lines are not those of the tag `v<version>`


def test_what_is_nested_shares_the_run_and_comes_first(repo: Git) -> None:
    with journal.timed("command", "next", here=repo.root):
        with journal.timed("judge", "plan-stage"):
            journal.attach(cause="timeout")
        journal.attach(stage="plan")
    inner, outer = lines(repo)
    assert inner["run"] == outer["run"] and inner["cause"] == "timeout" and outer["stage"] == "plan"
    assert "cause" not in outer and "stage" not in inner


def test_nothing_is_written_outside_a_command(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(repo.root)
    with journal.timed("judge", "plan-stage"):
        journal.attach(cause="x")
    journal.crash(ValueError("x"))
    assert not (repo.root / ".aw").exists()


def test_a_folder_that_is_no_repo_has_no_log(tmp_path: Path) -> None:
    with journal.timed("command", "deplist", here=tmp_path):
        pass
    assert list(tmp_path.iterdir()) == []


def test_git_sees_nothing_in_a_repo_never_set_up(repo: Git) -> None:
    exclude = repo.root / ".git" / "info" / "exclude"
    before = exclude.read_bytes() if exclude.is_file() else None
    with journal.timed("command", "status", here=repo.root):
        pass
    assert lines(repo) and repo.dirty() == []
    assert (exclude.read_bytes() if exclude.is_file() else None) == before


def test_a_hook_may_find_its_repo_later(repo: Git, tmp_path: Path) -> None:
    with journal.timed("guard", "guard", here=tmp_path):
        journal.move(repo.root)
    assert [x["kind"] for x in lines(repo)] == ["guard"]


# --- what is never kept -----------------------------------------------------------------------------


def test_what_looks_like_a_secret_is_left_out(repo: Git) -> None:
    with journal.timed("command", "next", here=repo.root):
        journal.attach(text="dòng lành\ntoken = " + SECRET, said="x" * 3000 + "\n" + SECRET + "\nhết hạn mức")
    kept = everything(repo)
    assert SECRET not in kept and "dòng lành" in kept and "hết hạn mức" in kept


def test_a_secret_on_the_edge_of_the_cut_is_left_out(repo: Git) -> None:
    half = "é" * (journal.TEXT_LIMIT - 20) + " token = " + SECRET
    with journal.timed("command", "next", here=repo.root):
        journal.attach(text=half, said=SECRET + " " + "é" * (journal.TEXT_LIMIT - 20))
    kept = everything(repo)
    assert SECRET[:12] not in kept and SECRET[-12:] not in kept


def test_no_part_of_a_private_key_is_kept(repo: Git) -> None:
    body = ["Qk" * 32, "Zm9v" * 16, "c2hvcnQ="]
    key = "\n".join(["trước", "-----BEGIN RSA " + "PRIVATE KEY-----", *body, "-----END RSA " + "PRIVATE KEY-----"])
    with journal.timed("command", "next", here=repo.root):
        journal.attach(text=key, said="\n".join(body[:2] + ["hết hạn mức"]))  # `said` begins inside a key
    kept = everything(repo)
    assert "trước" in kept and "hết hạn mức" in kept and not any(part in kept for part in body)


def test_personal_data_is_masked(repo: Git) -> None:
    with journal.timed("command", "next", here=repo.root):
        journal.attach(text="gửi cho nguyen.van.a@example.com nhé")
    assert "nguyen.van.a@example.com" not in everything(repo) and "gửi cho" in everything(repo)


def test_a_quiet_run_keeps_no_words(repo: Git) -> None:
    with journal.timed("command", "answer", here=repo.root, quiet=True):
        journal.attach(text="lời của người", said="lời của người")
        journal.refused(Refused("lời của người"))
        journal.crash(ValueError("lời của người"))
    assert "lời của người" not in everything(repo) and len(lines(repo)) == 2


def test_a_long_text_is_cut(repo: Git) -> None:
    with journal.timed("command", "next", here=repo.root):
        journal.attach(text="đầu" + "x" * 9000, said="y" * 9000 + "cuối")
    (line,) = lines(repo)
    assert len(line["text"]) <= journal.TEXT_LIMIT and len(line["said"]) <= journal.TEXT_LIMIT
    assert line["text"].startswith("đầu") and line["said"].endswith("cuối")


# --- never in the way -------------------------------------------------------------------------------


def test_a_full_file_is_put_aside(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(journal, "LIMIT", 2000)
    for n in range(60):
        with journal.timed("command", "next", here=repo.root):
            journal.attach(items=n)
    folder = repo.root / ".aw" / "log"
    names = {p.name for p in folder.glob("*.jsonl")}
    assert "repo.1.jsonl" in names and names <= {"repo.1.jsonl", "repo.jsonl"}  # the last line may be the one that filled it
    assert all(p.stat().st_size < 2500 for p in folder.glob("*.jsonl"))
    old = [json.loads(line) for line in (folder / "repo.1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert (old + lines(repo))[-1]["items"] == 59


def test_a_log_that_cannot_be_written_says_nothing(repo: Git, tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    folder = repo.root / ".aw" / "log"
    folder.parent.mkdir()
    folder.write_bytes(b"")
    with journal.timed("command", "next", here=repo.root):
        pass
    folder.unlink()
    outside = tmp_path / "outside"
    outside.mkdir()
    folder.symlink_to(outside, target_is_directory=True)
    with journal.timed("command", "next", here=repo.root):
        pass
    assert list(outside.iterdir()) == [] and capfd.readouterr() == ("", "")


def test_a_field_json_cannot_hold_says_nothing(repo: Git) -> None:
    with journal.timed("command", "next", here=repo.root):
        journal.attach(items=object())
    assert lines(repo) == []


def test_off(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(journal.OFF, "0")
    with journal.timed("command", "next", here=repo.root):
        pass
    assert not (repo.root / ".aw").exists()


_WRITER = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from aw import journal
for n in range(200):
    with journal.timed("command", "next", here=Path(sys.argv[2])):
        journal.attach(items=n, text="é" * 1500)
"""


def test_lines_of_many_processes_do_not_mix(repo: Git) -> None:
    argv = [sys.executable, "-c", _WRITER, str(SRC), str(repo.root)]
    running = [subprocess.Popen(argv) for _ in range(6)]
    assert [p.wait(60) for p in running] == [0] * 6
    found = lines(repo)
    folder = repo.root / ".aw" / "log"
    for old in folder.glob("*.1.jsonl"):
        found += [json.loads(line) for line in old.read_text(encoding="utf-8").splitlines()]
    assert len(found) == 1200 and len({x["run"] for x in found}) == 1200


# --- codes and places -------------------------------------------------------------------------------


def test_codes_hold_no_word_of_the_repo() -> None:
    said = ["INV-005: src/bi_mat.py:3: x", "REQ-12", "work-item", "Tên khách hàng", "aw task record TSK-3", "CAP-verify-09: y", "plan-stage", "INV-005"]
    assert journal.codes(said) == ["INV-005", "REQ-12", "work-item", "TSK-3", "CAP-verify-09", "plan-stage"]
    assert len(journal.codes(["REQ-%d" % n for n in range(1, 60)])) == 20


def test_a_step_is_told_by_codes_and_its_words_only_when_the_engine_wrote_them(repo: Git) -> None:
    with journal.timed("command", "next", here=repo.root):
        journal.step("verify", "fix", ["INV-005: a.py: sai", "INV-005: b.py: sai"], "sửa đi")
    with journal.timed("command", "next", here=repo.root):
        journal.step("plan", "work", ["người duyệt từ chối `work-item`: lời của người"], "viết lại")
    fix, work = lines(repo)
    assert (fix["stage"], fix["step"], fix["codes"], fix["items"]) == ("verify", "fix", ["INV-005"], 2)
    assert "a.py" in fix["text"] and re.fullmatch(r"[0-9a-f]{8}", fix["sig"])
    assert work["items"] == 1 and work["sig"] != fix["sig"] and "lời của người" not in everything(repo)


def _refuse() -> None:
    raise Refused("INV-003: không được")


def test_a_refusal_is_told_by_its_place(repo: Git) -> None:
    with journal.timed("command", "save", here=repo.root):
        try:
            _refuse()
        except Refused as e:
            journal.refused(e)
    (line,) = lines(repo)
    assert line["error"] == "Refused" and line["codes"] == ["INV-003"] and line["text"] == "INV-003: không được"
    assert re.fullmatch(r"test_journal\.py:\d+", line["where"])  # no frame of the engine: the bare name of the file


def test_a_crash_names_only_places_in_the_engine(repo: Git) -> None:
    from aw.formats.read import parse
    from aw.formats import spec_for

    with journal.timed("command", "next", here=repo.root):
        try:
            parse(spec_for("work-item.md"), None, "x")  # type: ignore[arg-type]
        except Exception as e:
            journal.crash(e, "CAP-plan-01")
            journal.unexpected(Refused("chờ đợi"))
            journal.unexpected(e)
    first, second, _ = lines(repo)
    assert first["kind"] == second["kind"] == "crash" and first["name"] == "CAP-plan-01" and first["error"]
    assert any(re.fullmatch(r"aw/formats/\w+\.py:\d+ \w+", f) for f in first["frames"]), first["frames"]
    assert not any(f.startswith("/") or str(SRC) in f or "home" in f for f in first["frames"])


def test_the_place_of_a_caller() -> None:
    def said() -> str:
        return journal.caller()

    assert re.fullmatch(r"test_journal\.py:\d+", said())


# --- the commands and the hooks ---------------------------------------------------------------------


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def hook(flow: Flow, name: str, monkeypatch: pytest.MonkeyPatch, text: str) -> str:
    import io

    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    console = FakeConsole([])
    assert cli.main([name, "--format", "claude"], console) == 0
    return "\n".join(console.output)


def tool(flow: Flow, name: str, **given: str) -> str:
    return json.dumps({"tool_name": name, "tool_input": given, "cwd": str(flow.tree)})


def test_next_leaves_its_step(flow: Flow) -> None:
    flow.ok("next")
    assert [x["name"] for x in lines(flow.repo)] == ["start"]
    line = lines(flow.repo, NAME)[-1]
    assert (line["kind"], line["name"], line["exit"], line["stage"], line["step"]) == ("command", "next", 0, "plan", "work")
    assert line["items"] >= 1 and "text" not in line


def test_a_failed_check_is_told_by_its_codes(flow: Flow) -> None:
    flow.to_plan_saved()
    flow.judge.fail = ["CAP-plan-02"]
    assert flow.next()["step"] == "fix"
    line = [x for x in lines(flow.repo, NAME) if x["kind"] == "command"][-1]
    assert line["step"] == "fix" and line["codes"] == ["CAP-plan-02"] and "CAP-plan-02" in line["text"]


def test_a_refusal_names_where_it_was_said(flow: Flow) -> None:
    code, _ = flow.run("save", "không-có.md")
    line = lines(flow.repo, NAME)[-1]
    assert code == 1 and (line["name"], line["exit"], line["error"]) == ("save", 1, "Refused")
    file, number = line["where"].split(":")
    assert "raise" in (SRC / file).read_text(encoding="utf-8").splitlines()[int(number) - 1]


def test_a_wrong_call_is_kept_without_its_words(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(repo.root)
    assert cli.main(["next", "--lời-lạ"], FakeConsole([])) == 2
    assert cli.main(["lời-lạ"], FakeConsole([])) == 2
    assert [(x["name"], x["exit"], x["error"]) for x in lines(repo)] == [("next", 2, "usage"), ("?", 2, "usage")]
    assert "lời-lạ" not in everything(repo)


@pytest.mark.parametrize(
    "argv, name",
    [
        (["task", "start", "TSK-1"], "task start"),
        (["approve", "design"], "approve design"),
        (["agent", "claude", "judge"], "agent claude judge"),
        (["sync", "--continue"], "sync --continue"),
        (["confirm", "lời lạ"], "confirm"),
        (["redo", "add", "TSK-1", "lời lạ"], "redo add"),
        (["exception", "add", "INV-005", "lời lạ"], "exception add"),
        (["source", "add", "lời-lạ"], "source add"),
    ],
)
def test_a_command_is_named_without_its_words(argv: List[str], name: str) -> None:
    assert cli._called(cli._parser().parse_args(argv)) == name


def test_what_the_person_types_is_never_kept(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    strange = "quả dưa hấu"
    flow.to_plan_saved()
    flow.next()
    assert flow.run("reject", "work-item", strange, answers=["yes"])[0] == 0
    assert strange in flow.run("next")[1]  # the agent is told; the log is not
    assert flow.run("reject", "không-có", strange, answers=["yes"])[0] == 1
    assert flow.run("answer", "Q-1", answers=[strange])[0] == 1
    event = {"hook_event_name": "UserPromptExpansion", "command_name": "aw", "command_args": strange, "prompt": "/aw " + strange}
    hook(flow, "person", monkeypatch, json.dumps({**event, "session_id": "s", "cwd": str(flow.tree)}))
    names = [x["name"] for x in lines(flow.repo, NAME)]
    assert names.count("reject") == 2 and "answer" in names and "person" in names
    assert strange not in everything(flow.repo)
    line = lines(flow.repo, NAME)[-1]
    assert (line["kind"], line["event"], line["asked"]) == ("person", "UserPromptExpansion", "aw") and line["decision"] in ("say", "block", "none")


def test_a_crash_is_kept_and_still_raised(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: Any) -> int:
        raise KeyError("x")

    monkeypatch.chdir(repo.root)
    monkeypatch.setattr(cli, "_run", boom)
    with pytest.raises(KeyError):
        cli.main(["status"], FakeConsole([]))
    crash, command = lines(repo)
    assert (crash["kind"], crash["error"]) == ("crash", "KeyError") and crash["frames"][0].startswith("aw/cli.py:")
    assert (command["name"], command["exit"], command["error"]) == ("status", 1, "KeyError")


def test_the_guard_says_which_rule(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    denied = hook(flow, "guard", monkeypatch, tool(flow, "Bash", command="rm -rf mật"))
    assert "deny" in denied
    hook(flow, "guard", monkeypatch, tool(flow, "Read", file_path="mật.py"))
    hook(flow, "guard", monkeypatch, tool(flow, "Bash", command="git diff"))  # flags are added to it
    hook(flow, "guard", monkeypatch, tool(flow, "mcp__mật__đọc", x="y"))
    found = [x for x in lines(flow.repo, NAME) if x["kind"] == "guard"]
    assert [(x["tool"], x["decision"]) for x in found] == [("Bash", "deny"), ("Read", "allow"), ("Bash", "rewrite"), ("other", "deny")]
    file, number = found[0]["where"].split(":")
    assert file == "aw/guard.py" and "Deny(" in (SRC / file).read_text(encoding="utf-8").splitlines()[int(number) - 1]
    assert "where" not in found[1] and "text" not in found[1] and found[0]["text"]


def test_a_broken_hook_is_a_crash(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    hook(flow, "guard", monkeypatch, "không phải json")
    crash, guard = lines(flow.repo, NAME)[-2:]
    assert crash["kind"] == "crash" and guard["decision"] == "broken"


def test_a_crash_the_guard_turns_into_a_denial_is_kept(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: Any) -> Any:
        raise KeyError("x")

    monkeypatch.setattr(commands, "build", boom)
    assert "deny" in hook(flow, "guard", monkeypatch, tool(flow, "Bash", command="git status"))
    crash, guard = lines(flow.repo, NAME)[-2:]
    assert (crash["kind"], crash["error"], guard["decision"]) == ("crash", "KeyError", "deny")


def test_an_error_after_a_part_was_written_is_kept_once(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    """While nothing was written the error goes on, and is kept where it ends; else its words become an answer here."""
    from types import SimpleNamespace

    from aw import person

    monkeypatch.setattr(person, "_records", lambda _: [SimpleNamespace(target="work-item")])
    with journal.timed("person", "person", here=repo.root, quiet=True):
        error = KeyError("x")
        assert person._partly(None, 1, [], error) is error  # type: ignore[arg-type]
        assert isinstance(person._partly(None, 0, [], error), person.Partly)  # type: ignore[arg-type]
    assert [x["kind"] for x in lines(repo)] == ["crash", "person"]


def test_a_checker_that_fails_leaves_its_place(repo: Git) -> None:
    def boom(_: Any) -> Any:
        raise KeyError("x")

    with journal.timed("command", "next", here=repo.root):
        assert len(registry._call("CAP-plan-01", boom, None)) == 1  # type: ignore[arg-type]
    assert [(x["kind"], x["name"]) for x in lines(repo)] == [("crash", "CAP-plan-01"), ("command", "next")]


@pytest.mark.parametrize("argv", [["status"], ["next"], ["save", "không-có.md"], ["next", "--sai"]])
def test_the_log_changes_nothing_a_command_says(flow: Flow, monkeypatch: pytest.MonkeyPatch, argv: List[str]) -> None:
    flow.to_plan_saved()
    flow.next()
    said = [flow.run(*argv)]
    monkeypatch.setenv(journal.OFF, "0")
    said.append(flow.run(*argv))
    monkeypatch.delenv(journal.OFF)
    folder = flow.repo.root / ".aw" / "log"
    folder.rename(folder.with_name("log.old"))
    folder.write_bytes(b"")
    said.append(flow.run(*argv))
    assert said[0] == said[1] == said[2]
    assert flow.git.dirty() == []


# --- what the engine starts -------------------------------------------------------------------------


def failing(flow: Flow, monkeypatch: pytest.MonkeyPatch, body: str) -> Dict[str, Any]:
    """The line of a judge whose command is the script `body`."""
    monkeypatch.setattr(judge, "execute", EXECUTE)
    monkeypatch.setattr(judge, "_program", lambda ctx, command: ([PY, "-c", body], ""))
    flow.to_plan_saved()
    assert flow.next()["step"] == "session"
    return [x for x in lines(flow.repo, NAME) if x["kind"] == "judge"][-1]


def test_a_judge_that_fails_leaves_its_reason(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    body = "import sys; sys.stderr.write('token = %s\\nclaude báo lỗi: hết hạn mức\\n'); sys.exit(3)" % SECRET
    line = failing(flow, monkeypatch, body)
    assert (line["name"], line["outcome"], line["cause"]) == ("plan-stage", "session", "exit:3")
    assert line["said"].endswith("hết hạn mức\n") and "mã 3" in line["text"] and SECRET not in everything(flow.repo)
    assert line["run"] == lines(flow.repo, NAME)[-1]["run"] and line["where"].startswith("aw/judge.py:")


def test_a_judge_that_answers_out_of_shape_is_told_by_the_place(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    line = failing(flow, monkeypatch, "print('xin chào')")
    assert line["outcome"] == "session" and "cause" not in line
    file, number = line["where"].split(":")
    assert "_session(" in (SRC / file).read_text(encoding="utf-8").splitlines()[int(number) - 1]


def test_a_judge_that_answers_is_a_line_too(flow: Flow) -> None:
    flow.to_plan_saved()
    flow.next()
    line = [x for x in lines(flow.repo, NAME) if x["kind"] == "judge"][-1]
    assert (line["name"], line["outcome"]) == ("plan-stage", "judged") and "text" not in line


@pytest.mark.parametrize(
    "argv, timeout, limit, cause",
    [
        ([PY, "-c", "import time; time.sleep(60)"], 0.5, 100, "timeout"),
        ([PY, "-c", "print('x' * 5000)"], 30, 100, "too-big"),
        (["/không/có/lệnh/này"], 30, 100, "cannot-start"),
        ([PY, "-c", "raise SystemExit(7)"], 30, 100, "exit:7"),
    ],
)
def test_the_cause_of_each_way_a_judge_fails(repo: Git, argv: List[str], timeout: float, limit: int, cause: str) -> None:
    with journal.timed("judge", "plan-stage", here=repo.root):
        assert judge.execute(argv, repo.root, b"", timeout, limit=limit)[0] is None
    assert lines(repo)[0]["cause"] == cause


def test_a_child_holding_stderr_is_not_waited_for(repo: Git) -> None:
    child = "import time; time.sleep(30)"
    body = "import subprocess, sys; subprocess.Popen([sys.executable, '-c', %r], stdout=subprocess.DEVNULL); print('xong'); sys.stderr.write('nói')" % child
    started = time.monotonic()
    with journal.timed("judge", "plan-stage", here=repo.root):
        out, why = judge.execute([PY, "-c", body], repo.root, b"", 60)
    assert out is not None and out.strip() == b"xong" and why == ""
    assert time.monotonic() - started < 10 and lines(repo)[0]["said"] == "nói"


def test_a_secret_cut_by_the_end_of_the_buffer_is_left_out(repo: Git) -> None:
    body = "import sys; sys.stderr.write('token = %s' + 'z' * %d + '\\n' + 'cuối'); sys.exit(1)" % (SECRET, 1 << 17)
    with journal.timed("judge", "plan-stage", here=repo.root):
        judge.execute([PY, "-c", body], repo.root, b"", 60)
    assert lines(repo)[0]["said"].endswith("cuối") and "zzzz" not in everything(repo)


def test_what_a_judge_cost_is_kept_as_numbers(repo: Git) -> None:
    body = "import sys; print('x'); sys.stderr.write('nói\\naw-usage: {\"asks\": 2, \"usd\": 0.03, \"input\": 30, \"output\": 40, \"cached\": 600, \"model\": \"lạ\"}\\n')"
    with journal.timed("judge", "plan-stage", here=repo.root):
        judge.execute([PY, "-c", body], repo.root, b"", 60)
    line = lines(repo)[0]
    assert {k: line[k] for k in ("asks", "usd", "tokens_in", "tokens_out", "tokens_cached")} == {
        "asks": 2, "usd": 0.03, "tokens_in": 30, "tokens_out": 40, "tokens_cached": 600,
    }
    assert line["said"] == "nói\n" and "lạ" not in everything(repo)


def test_the_tries_of_a_judge_are_one_line_with_the_whole_cost(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(judge, "PAUSES", (0.0, 0.0))
    body = "import sys; sys.stderr.write('aw-usage: {\"asks\": 2, \"usd\": 0.1}\\n'); sys.exit(75)"
    with journal.timed("judge", "plan-stage", here=repo.root):
        judge.ask([PY, "-c", body], repo.root, b"", 60)
    (line,) = lines(repo)
    assert (line["tries"], line["asks"], line["usd"], line["cause"]) == (3, 6, 0.3, "exit:75")


@pytest.mark.parametrize("said", ["{", "[]", '{"usd": "1", "input": -1, "asks": true}', '{"usd": 1e99}', '{"usd": NaN}'])
def test_a_cost_that_is_no_number_is_left_out(repo: Git, said: str) -> None:
    body = "import sys; print('x'); sys.stderr.write('aw-usage: ' + %r)" % said
    with journal.timed("judge", "plan-stage", here=repo.root):
        judge.execute([PY, "-c", body], repo.root, b"", 60)
    assert not {"usd", "asks", "tokens_in"} & set(lines(repo)[0])


def test_a_review_leaves_a_line(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: Any, **__: Any) -> Any:
        raise Refused("không rà được")

    monkeypatch.setattr(reviewer, "package", refuse)
    with journal.timed("command", "next", here=repo.root):
        with pytest.raises(Refused):
            reviewer.run(None, 2, [])  # type: ignore[arg-type]
    review = lines(repo)[0]
    assert (review["kind"], review["name"], review["error"]) == ("judge", "verify-review", "Refused")


JUNIT = '<testsuite><testcase classname="Mật" name="a"/><testcase classname="Mật" name="b"><failure/></testcase></testsuite>'


def test_a_command_of_the_project_leaves_numbers_only(repo: Git) -> None:
    body = "print('đầu ra mật'); open('r.xml', 'w', encoding='utf-8').write(%r); raise SystemExit(1)" % JUNIT
    with journal.timed("command", "task done", here=repo.root):
        ran = runner.execute(repo.root, Command("implement", "test", "x", "r.xml"), [PY, "-c", body], (False, []))
        assert ran.tests == {"Mật::a": "passed", "Mật::b": "failure"}
        runner.execute(repo.root, Command("implement", "other", "x", None), ["không-có-lệnh-này"], (False, []))
        scan.rule_hits(repo.root, "luật-mật", "không-có-lệnh-này", 5)
    test, other, rule, _ = lines(repo)
    assert {k: test[k] for k in ("kind", "name", "exit", "tests", "failed", "problem")} == {
        "kind": "run", "name": "test", "exit": 1, "tests": 2, "failed": 1, "problem": False,
    }
    assert (other["name"], other["exit"], other["problem"]) == ("other", None, True)
    assert (rule["name"], rule["problem"]) == ("rule", True)
    kept = everything(repo)
    assert not any(word in kept.lower() for word in ("mật", "không-có-lệnh", "r.xml"))


# --- taking it home ---------------------------------------------------------------------------------


def exported(flow: Flow, *argv: str) -> Tuple[str, List[Dict[str, Any]]]:
    said = flow.ok("log", "export", *argv)
    path = next(Path(word) for word in said.split() if word.endswith(".jsonl"))
    assert path.parent == flow.repo.root / ".aw" / "log" / "export"
    return said, [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def used(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    """A work with a failed judge, a refusal and a denial."""
    failing(flow, monkeypatch, "import sys; sys.stderr.write('stderr mật'); sys.exit(3)")
    flow.run("save", "mật.md")
    hook(flow, "guard", monkeypatch, tool(flow, "Bash", command="rm mật"))


def test_the_export_holds_only_codes_and_numbers(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    used(flow, monkeypatch)
    log = flow.repo.root / ".aw" / "log" / (NAME + ".jsonl")
    odd = {**json.loads(log.read_text(encoding="utf-8").splitlines()[-1]), "lạ": "mật"}
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(odd) + "\n")
    said, (head, *rest) = exported(flow)
    assert (head["format"], head["kind"], head["full"], head["works"], head["dropped"]) == ("aw-log/1", "export", False, 1, 0)
    assert head["lines"] == len(rest) and head["python"] and head["os"] == sys.platform and "`--full`" in said
    assert {x["work"] for x in rest} == {"repo", "w1"}
    whole = json.dumps(rest, ensure_ascii=False)
    assert "mật" not in whole and NAME not in whole and str(flow.tree) not in whole and "lạ" not in whole
    judged = next(x for x in rest if x["kind"] == "judge")
    assert judged["cause"] == "exit:3" and judged["where"].startswith("aw/judge.py:")
    assert flow.repo.dirty() == [] and flow.git.dirty() == []


def test_the_full_export_keeps_the_words_and_says_so(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    used(flow, monkeypatch)
    said, (head, *rest) = exported(flow, "--full")
    assert head["full"] is True and "có thể có đường dẫn file" in said and "-full.jsonl" in said
    assert any(x.get("said") == "stderr mật" for x in rest) and NAME in {x["work"] for x in rest}


def test_a_broken_line_is_counted(flow: Flow) -> None:
    flow.next()
    log = flow.repo.root / ".aw" / "log" / (NAME + ".jsonl")
    log.with_name(NAME + ".1.jsonl").write_bytes(b'{"format": "aw-log/1", "kind": "comm\n\xff\xfe\n[]\n{"format": "khac/1"}\n')
    said, (head, *rest) = exported(flow)
    assert head["dropped"] == 4 and "bỏ 4 dòng" in said and len(rest) == 2


def test_nothing_to_export_is_refused(repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.chdir(repo.root)
    assert cli.main(["log", "export"], FakeConsole([])) == 1
    assert "chưa có log" in capsys.readouterr().err
    assert cli.main(["log"], FakeConsole([])) == 2
