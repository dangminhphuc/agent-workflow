"""The diagnostic log of the engine (spec SP11): what is written where, and what never is."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import journal
from aw.console import Refused
from aw.git import Git

SECRET = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
SRC = Path(journal.__file__).parents[1]
WORK = "2026-01-02-x"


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
