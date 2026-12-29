"""`aw stats` (spec SP12 §4): what a work cost, read from its files and from the log of this machine."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import journal, stats
from aw.git import Git

from .checks_data import NAME
from .flow_data import Flow

LOG = "aw-log/1"


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def write_log(flow: Flow, *found: Dict[str, Any], rotated: bool = False) -> None:
    folder = flow.repo.root / ".aw" / "log"
    folder.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps({"format": LOG, "work": NAME, "ms": 0, **line}) + "\n" for line in found)
    (folder / (NAME + (".1.jsonl" if rotated else ".jsonl"))).write_text(text, encoding="utf-8")


def step(at: str, kind: str, ms: int = 0) -> Dict[str, Any]:
    return {"at": "2026-01-02T%sZ" % at, "kind": "command", "name": "next", "step": kind, "ms": ms}


def data(flow: Flow, *argv: str) -> Dict[str, Any]:
    found: Dict[str, Any] = json.loads(flow.ok("stats", *argv, "--json").splitlines()[0])
    return found


def test_the_files_of_the_work_are_counted(flow: Flow) -> None:
    flow.judge.fail = ["*"]
    flow.to_plan_saved()
    assert flow.next()["step"] == "fix"
    found = data(flow)
    assert (found["work"], found["format"], found["log"]) == (NAME, "aw-stats/1", None)
    assert found["judgements"]["command"] == 1 and found["failed"] == 1 and found["marks"] == {} and found["rounds"] == 0
    assert found["start"] <= found["end"]


def test_marks_and_choices_of_the_person(flow: Flow) -> None:
    flow.to_plan_approved()
    path = flow.work.path / "approvals.json"
    kept = json.loads(path.read_text(encoding="utf-8"))
    mark = kept["records"][0]
    for n, choice in enumerate(("fix", "skip", "skip")):
        kept["records"].append({**mark, "kind": "set", "target": "review-report:FIND-%d" % n, "values": {"FIND-%d.Choice" % n: choice}})
    path.write_text(json.dumps(kept), encoding="utf-8")
    flow.git.commit(["docs/aw/%s/approvals.json" % NAME], "thử")
    found = data(flow)
    assert found["marks"] == {"approve": 1, "set": 3} and found["findings"] == {"fix": 1, "skip": 2}
    assert "trong đó quyết phát hiện: skip 2, fix 1" in flow.ok("stats")


def test_waits_run_to_the_start_of_the_next_answer(flow: Flow) -> None:
    write_log(
        flow, step("07:00:00", "human"), step("08:00:10", "work", ms=10_000), step("08:30:00", "session"), step("08:40:00", "human"),
        step("08:50:00", "stuck"), step("08:51:00", "human"),  # nothing after it: not counted
    )
    found = data(flow)["log"]
    assert found["waited_seconds"] == {"human": 3600 + 600, "session": 600, "stuck": 60}
    said = flow.ok("stats")
    assert "chờ người: 1 giờ 10 phút" in said and "chờ phiên agent khác: 10 phút" in said and "chờ người gỡ kẹt: 1 phút" in said


def judged(**fields: Any) -> Dict[str, Any]:
    return {"at": "2026-01-02T07:00:00Z", "kind": "judge", "name": "plan-stage", "outcome": "judged", "ms": 1500, **fields}


def test_the_cost_is_told_with_how_many_runs_told_it(flow: Flow) -> None:
    write_log(flow, judged(asks=1, usd=0.25, tokens_in=1000, tokens_out=20, tokens_cached=1234567), rotated=True)
    write_log(
        flow, judged(asks=2, usd=0.5), judged(), judged(outcome="session"), judged(asks=1, outcome="session", cause="exit:1"),
        {"at": "2026-01-02T07:00:00Z", "kind": "run", "name": "test", "ms": 61_000},
    )
    found = data(flow)["log"]
    assert (found["usd"], found["asked"], found["priced"], found["tokens_cached"]) == (0.75, 4, 2, 1234567)
    said = flow.ok("stats")
    assert "0.75 USD (mới tính 2/4 lượt" in said and "1.234.567 đọc từ đệm" in said and "test, quét, e2e chạy: 1 phút" in said


def test_every_work_from_the_main_checkout_with_the_median(flow: Flow) -> None:
    flow.to_plan_approved()
    flow.monkeypatch.chdir(flow.repo.root)
    assert flow.ok("stats").splitlines()[1].split()[:4] == [NAME, "1", "1", "0"]
    two = stats.of(flow.repo, NAME)
    other = stats.Stats("2026-02-03-khac", rounds=4)
    rows = [" ".join(x.split()) for x in stats.table([two, other]).splitlines()]
    assert rows[-1] == "trung vị 0.5 0.5 2"


def test_a_work_nobody_has_is_refused_and_nothing_is_written(flow: Flow) -> None:
    code, out = flow.run("stats", "2026-05-06-la")
    assert code == 1 and "không có việc" in out
    assert flow.run("stats", "../x")[0] == 1
    before = flow.git.head("HEAD")
    flow.ok("stats")
    assert flow.git.head("HEAD") == before and not flow.git.dirty() and not (flow.repo.root / ".aw" / "log").exists()


@pytest.mark.parametrize("raw", ["", "{", "[]", '{"format": 1, "records": 3}', '{"format": 1, "records": [1, {"kind": []}]}'])
def test_broken_files_count_for_nothing(flow: Flow, raw: str) -> None:
    folder = flow.work.path
    (folder / "judgements").mkdir(exist_ok=True)
    (folder / "approvals.json").write_text(raw, encoding="utf-8")
    (folder / "judgements" / "plan-1.json").write_text(raw, encoding="utf-8")
    flow.git.run("add", "-A")
    flow.git.run("commit", "-qm", "hỏng")
    found = data(flow)
    assert found["marks"] == {} and found["judgements"] == {"khác": 1}


def test_odd_lines_of_the_log_do_no_harm(flow: Flow) -> None:
    odd: List[Dict[str, Any]] = [
        {"kind": "judge", "usd": True, "ms": "x", "asks": "1"}, {"kind": "command", "step": 5}, {"kind": "command", "step": "human", "at": "hôm qua"},
        {"kind": "judge", "usd": -1, "outcome": "judged"}, {"format": "khác", "kind": "run", "ms": 5000},
    ]
    write_log(flow, *odd)
    found = data(flow)["log"]
    assert "usd" not in found and found["running_seconds"] == 0 and found["waited_seconds"] == {}


def test_the_hooks_do_not_load_it() -> None:
    source = Path(journal.__file__).with_name("cli.py").read_text(encoding="utf-8")
    assert "    from . import stats" in source and "\nfrom . import stats" not in source


@pytest.mark.parametrize("seconds, said", [(0, "0 giây"), (59.4, "59 giây"), (90, "2 phút"), (3600, "1 giờ 00 phút"), (timedelta(days=3).total_seconds(), "3.0 ngày")])
def test_a_length_of_time(seconds: float, said: str) -> None:
    assert stats.long(seconds) == said
