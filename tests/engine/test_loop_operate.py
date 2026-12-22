"""`operate` in the run loop (SP4d3 Task 6)."""

from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Sequence

import pytest

import aw
from aw import declaration, judge, operate, records, runner
from aw.checks import operate as operate_checks
from aw.declaration import Command, Declaration
from aw.formats import OPERATIONAL_FEEDBACK
from aw.formats.read import parse
from aw.git import Git

from .checks_data import NAME
from .conftest import Quiet, no_git_config
from .deploy_data import Deploy, declare_release
from .test_loop_deploy import _network
from .implement_data import CMD_PY
from .operate_data import OK_SIGNAL, RELEASED, SCRIPT, clock, report
from .verify_flow import VerifyFlow, adopt_verify

SUCCESS = '{"format": "aw-release/1", "status": "success", "commit": "@SHA@", "version": "1.2.0", "at": "%s"}'
EMPTY = "# Operational feedback\n\n- Window: none\n"


def fb(window: str, *items: str) -> str:
    """The file as the agent saves it again once the person has set `Window` (it must keep that value)."""
    return "# Operational feedback\n\n- Window: %s\n" % window + "".join(items)

ITEM = "\n## OPS-1\n- Source: sig:1.s1\n- Requirement: none\n- Rollback: none\n- Decision: none\n\ntỉ lệ đăng nhập thất bại tăng gấp ba\n"


class Operate:
    def __init__(self, d: Deploy, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, preloaded: bool = False) -> None:
        self.preloaded = preloaded  # a copy of `operate_template`: `released()` already happened (at RELEASED)
        self.d = d
        self.flow = d.flow
        self.out = tmp_path / "signals.out"
        script = tmp_path / "sig.py"
        script.write_text(SCRIPT.replace('pathlib.Path("signals.out")', "pathlib.Path(%r)" % str(self.out)), encoding="utf-8")
        command = Command("operate", "signals", "%s %s" % (CMD_PY, script), ".aw/signals.json")
        monkeypatch.setattr(Declaration, "signals_command", lambda self: command)
        self.signals_command = command
        self.control = declare_release(monkeypatch, tmp_path)
        monkeypatch.setattr(Declaration, "signals_command", lambda self: command)
        self.tmp_path = tmp_path
        self.monkeypatch = monkeypatch
        if preloaded:
            self.control.write_text(SUCCESS % RELEASED, encoding="utf-8")  # what the deployment system still says

    def merged(self) -> None:
        """The work is merged with `Release: no`: what `deploy` leaves."""
        self.d.to_gate()
        self.d.merge_ff()
        self.d.step()

    def released(self, at: str = RELEASED) -> None:
        """The work is merged with `Release: yes` and the deployment system reports a success at `at`."""
        if self.preloaded and at == RELEASED:
            return
        assert not self.preloaded, "a copy of `operate_template` is released at RELEASED"
        self.control.write_text(SUCCESS % at, encoding="utf-8")
        self.d.step()
        self.d.write_delivery(environment="chính thức")
        self.d.release("yes")
        self.d.confirm()
        self.d.step()
        self.d.merge_ff()
        self.d.step()  # the merge is written, `release` is asked, the success is written

    def with_release(self) -> Path:
        """The file the `release` command prints from (it says a success until a test writes another)."""
        return self.control

    def begin(self) -> None:
        """Released, and the agent has been handed `operational-feedback` and saved an empty one."""
        self.released()
        self.step()
        self.save_feedback(EMPTY)

    def say(self, *found: Dict[str, Any]) -> None:
        self.out.write_text(report(*found), encoding="utf-8")

    def step(self) -> Any:
        return self.d.step()

    def save_feedback(self, text: str) -> None:
        self.flow.draft("operational-feedback.md", text)
        self.flow.ok("save", "operational-feedback.md")

    def feedback(self) -> str:
        return self.flow.work.read("operational-feedback.md") or ""


@pytest.fixture(scope="session")
def operate_template(deploy_template: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """What `at_operate` copies: a work merged with `Release: yes` whose release was reported a success at
    RELEASED (`Operate.released()` done once per test session; D-160 for the way). No test works in it."""
    home = tmp_path_factory.mktemp("operate-home")
    root = tmp_path_factory.mktemp("operate-template")
    with no_git_config(home), pytest.MonkeyPatch.context() as monkeypatch, redirect_stdout(io.StringIO()):
        deploy = Deploy.adopt(adopt_verify(deploy_template, root, monkeypatch, Quiet()), Git(root / "origin.git"))
        Operate(deploy, root, monkeypatch).released()
    return root


@pytest.fixture
def at_operate(
    operate_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> Operate:
    return Operate(
        Deploy.adopt(adopt_verify(operate_template, tmp_path, monkeypatch, capsys), Git(tmp_path / "origin.git")),
        tmp_path,
        monkeypatch,
        preloaded=True,
    )


@pytest.fixture
def at_gate(
    deploy_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> Operate:
    """The gate of `deploy`, for the tests that merge with `Release: no`."""
    return Operate(
        Deploy.adopt(adopt_verify(deploy_template, tmp_path, monkeypatch, capsys), Git(tmp_path / "origin.git")),
        tmp_path,
        monkeypatch,
    )


def test_release_no_is_done_at_once(at_gate: Operate) -> None:
    at_gate.merged()
    step = at_gate.step()
    assert (step.stage, step.kind) == ("operate", "done"), step
    assert at_gate.feedback() == ""


def test_a_released_work_is_watched_though_the_target_moved_the_engine_on(
    at_gate: Operate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D-185: after the merge the target bumped the engine; `release` is still asked and `operate` still watches."""
    at_gate.control.write_text(SUCCESS % RELEASED, encoding="utf-8")
    at_gate.d.step()
    at_gate.d.write_delivery(environment="chính thức")
    at_gate.d.release("yes")
    at_gate.d.confirm()
    at_gate.d.step()
    at_gate.d.merge_ff()
    declared = aw.__version__
    monkeypatch.setattr(aw, "__version__", "9.0.0")
    monkeypatch.setattr(declaration, "__version__", "9.0.0")
    ran: Dict[str, int] = {}
    real = runner.execute

    def spy(root: Path, command: Command, *args: Any, **kwargs: Any) -> Any:
        ran[command.kind] = ran.get(command.kind, 0) + 1
        return real(root, command, *args, **kwargs)

    monkeypatch.setattr(runner, "execute", spy)
    # the pass of `operate` is judged through `judge.execute`, not `runner.execute` (finding 21 of the second review):
    # it is counted too, so that "only these commands" says what runs past the gate
    judged: List[bytes] = []
    real_judge = judge.execute

    def judge_spy(argv: Sequence[str], *args: Any, **kwargs: Any) -> Any:
        judged.append(args[1])
        return real_judge(argv, *args, **kwargs)

    monkeypatch.setattr(judge, "execute", judge_spy)
    step = at_gate.step()  # the merge is written, `release` is asked, the success is written
    assert (step.stage, step.kind) == ("operate", "work"), step
    assert any("operational-feedback" in i for i in step.items), step
    assert any("khai engine %s, khác bản đang chạy 9.0.0" % declared in w for w in step.warnings), step
    code, out = at_gate.flow.run("next", "--json")  # a reader of JSON gets the reason too (FIND-18, DEC-2)
    found = json.loads(out)
    assert code == 0 and any("khác bản đang chạy" in w for w in found["warnings"]), found
    text = records.read(at_gate.d.repo, NAME, "delivery-result.md") or ""
    assert "- Released version: 1.2.0" in text
    at_gate.save_feedback(EMPTY)
    at_gate.flow.ok("set", "head", "Window", "2d", answers=["yes"])
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    at_gate.say(OK_SIGNAL)
    at_gate.step()
    at_gate.save_feedback(fb("2d", ITEM))
    at_gate.step()
    at_gate.flow.ok("set", "OPS-1", "Decision", "new-work", answers=["yes"])
    step = at_gate.step()  # decided, but the window is still open
    assert step.kind == "human" and step.items == ["theo dõi"], step
    clock(monkeypatch, "2026-12-12T08:00:01Z")
    step = at_gate.step()  # the last look, then done
    assert (step.stage, step.kind) == ("operate", "done"), step
    assert ran and set(ran) <= {"release", "signals"}, ran  # no `test`, `e2e` or scan was run
    assert judged and all(b"- Stage: operate" in data and b"- Pass: stage" in data for data in judged), judged  # the judge of `operate` only


def test_the_agent_writes_the_file_then_the_person_sets_the_window(at_operate: Operate) -> None:
    at_operate.released()
    step = at_operate.step()
    assert (step.stage, step.kind) == ("operate", "work") and any("operational-feedback" in i for i in step.items), step
    at_operate.save_feedback(EMPTY)
    step = at_operate.step()
    assert step.kind == "human" and any("Window" in i for i in step.items), step
    assert operate.rounds(at_operate.d.ctx()) == []  # no look before the window is set


def test_inside_the_window_it_looks_then_waits_with_the_end_time(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    at_operate.begin()
    at_operate.flow.ok("set", "head", "Window", "2d", answers=["yes"])
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    at_operate.say(OK_SIGNAL)
    step = at_operate.step()  # a new signal: the agent reads it
    assert (step.kind, step.stage) == ("work", "operate"), step
    assert operate.signal_count(at_operate.d.ctx()) == 1
    at_operate.save_feedback(fb("2d", ITEM))
    step = at_operate.step()
    assert step.kind == "human" and any("Decision" in i for i in step.items), step
    assert at_operate.flow.judge.calls[-1] == "operate-stage"


def test_peek_does_not_look(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    from aw import loop, commands

    at_operate.begin()
    at_operate.flow.ok("set", "head", "Window", "2d", answers=["yes"])
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    at_operate.say(OK_SIGNAL)
    loop.peek(commands.factory(at_operate.flow.work))
    assert operate.rounds(at_operate.d.ctx()) == []


def test_a_failing_signals_command_stops_with_its_cause(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    at_operate.begin()
    at_operate.flow.ok("set", "head", "Window", "2d", answers=["yes"])
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    at_operate.out.write_text("không phải JSON", encoding="utf-8")
    step = at_operate.step()
    assert step.kind == "human" and any("signals" in i for i in step.items), step
    assert operate.rounds(at_operate.d.ctx()) == []


def test_the_whole_run_to_the_end_of_the_window(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    at_operate.begin()
    at_operate.flow.ok("set", "head", "Window", "2d", answers=["yes"])
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    at_operate.say(OK_SIGNAL)
    at_operate.step()
    at_operate.save_feedback(fb("2d", ITEM))
    at_operate.step()
    at_operate.flow.ok("set", "OPS-1", "Decision", "new-work", answers=["yes"])
    step = at_operate.step()  # decided, but the window is still open
    assert step.kind == "human" and step.items == ["theo dõi"] and "2026-12-12T08:00:00Z" in step.text, step
    clock(monkeypatch, "2026-12-12T08:00:01Z")
    step = at_operate.step()  # the last look, then done
    assert (step.stage, step.kind) == ("operate", "done"), step
    at_operate.out.write_text("the monitor is down", encoding="utf-8")  # the one look after the end is taken: no second one
    assert at_operate.step().kind == "done"


def test_an_undecided_item_blocks_the_end(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    at_operate.begin()
    at_operate.flow.ok("set", "head", "Window", "1d", answers=["yes"])
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    at_operate.say(OK_SIGNAL)
    at_operate.step()
    at_operate.save_feedback(fb("1d", ITEM))
    clock(monkeypatch, "2026-12-20T00:00:00Z")
    step = at_operate.step()
    assert step.kind == "human" and any("OPS-1" in i for i in step.items), step


def test_the_window_over_with_no_signal_at_all_is_not_done(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    at_operate.begin()
    at_operate.flow.ok("set", "head", "Window", "1d", answers=["yes"])
    at_operate.say()
    clock(monkeypatch, "2026-12-20T00:00:00Z")
    step = at_operate.step()
    assert step.kind == "human" and step.items == ["signals"], step


def test_a_rolled_back_release_needs_an_item_from_the_result(at_operate: Operate) -> None:
    at_operate.released()
    text = records.read(at_operate.d.repo, NAME, "delivery-result.md") or ""
    text = text.replace("- Rolled back: none\n", "") + "- Rolled back: yes: lỗi đăng nhập\n"
    assert records.write(at_operate.d.repo, NAME, {"delivery-result.md": text}, "aw: hoàn tác") is None
    at_operate.step()
    at_operate.save_feedback(EMPTY)
    step = at_operate.step()  # a rolled back release has no window to set
    assert step.kind == "fix" and any("delivery-result" in i for i in step.items), step
    item = ITEM.replace("sig:1.s1", "delivery-result")
    at_operate.save_feedback(fb("none", item))
    step = at_operate.step()
    assert step.kind == "human" and any("OPS-1" in i for i in step.items), step
    at_operate.flow.ok("set", "OPS-1", "Decision", "new-work", answers=["yes"])
    assert at_operate.step().kind == "done"


ROLLED = '{"format": "aw-release/1", "status": "rolled-back", "at": "2026-12-10T10:00:00Z", "note": "lỗi đăng nhập"}'
FAILED = '{"format": "aw-release/1", "status": "failed", "commit": "@SHA@", "version": "v1", "at": "2026-12-10T10:00:00Z"}'


def _watching(o: Operate, monkeypatch: pytest.MonkeyPatch, window: str = "7d") -> Path:
    """Released and watching, one signal written up as `OPS-1`, and a `release` command that says `pending`."""
    control = o.with_release()
    o.begin()
    o.flow.ok("set", "head", "Window", window, answers=["yes"])
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    o.say(OK_SIGNAL)
    o.step()
    o.save_feedback(fb(window, ITEM))
    return control


def test_a_person_decided_rollback_waits_until_it_is_reported(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _watching(at_operate, monkeypatch)
    at_operate.flow.ok("set", "OPS-1", "Decision", "new-work", answers=["yes"])
    at_operate.flow.ok("set", "OPS-1", "Rollback", "yes", answers=["yes"])
    step = at_operate.step()
    assert (step.kind, step.items) == ("human", ["hoàn tác"]), step
    control.write_text(ROLLED, encoding="utf-8")
    step = at_operate.step()
    assert (step.stage, step.kind) == ("operate", "done"), step
    assert "- Rolled back at: 2026-12-10T10:00:00Z" in at_operate.feedback()
    assert operate_checks.undecided(at_operate.d.ctx()) == []  # the person's words still hold
    assert "- Rolled back: lỗi đăng nhập" in (records.read(at_operate.d.repo, NAME, "delivery-result.md") or "")


def test_a_rollback_reported_in_the_window_needs_an_item_from_the_result(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _watching(at_operate, monkeypatch)
    control.write_text(ROLLED, encoding="utf-8")
    step = at_operate.step()
    assert step.kind == "fix" and any("delivery-result" in i for i in step.items), step


def test_a_rollback_is_seen_on_the_last_look(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _watching(at_operate, monkeypatch, "2d")
    at_operate.flow.ok("set", "OPS-1", "Decision", "new-work", answers=["yes"])
    clock(monkeypatch, "2026-12-20T00:00:00Z")
    control.write_text(ROLLED, encoding="utf-8")
    at_operate.step()
    assert operate.rolled_back(at_operate.d.ctx())


def test_a_rollback_record_that_did_not_get_pushed_is_pushed_next_time(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _watching(at_operate, monkeypatch)
    at_operate.flow.ok("set", "OPS-1", "Decision", "new-work", answers=["yes"])
    at_operate.flow.ok("set", "OPS-1", "Rollback", "yes", answers=["yes"])
    control.write_text(ROLLED, encoding="utf-8")
    net = _network(monkeypatch)
    step = at_operate.step()
    assert step.kind == "human" and "mạng đứt" in step.items[0], step
    net["down"] = False
    assert at_operate.step().kind == "done"
    remote = Git(at_operate.tmp_path / "origin.git").show("refs/heads/aw-records", "docs/aw/%s/delivery-result.md" % NAME) or b""
    assert "- Rolled back: lỗi đăng nhập".encode() in remote


def test_failed_after_success_keeps_the_result_and_stops(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    control = _watching(at_operate, monkeypatch)
    control.write_text(FAILED, encoding="utf-8")
    step = at_operate.step()
    assert step.kind == "human" and any("v1" in i for i in step.items), step
    assert operate.released_at(at_operate.d.ctx()) is not None and not operate.rolled_back(at_operate.d.ctx())




def test_a_release_problem_is_said_once_in_the_step(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    """The step names the problem in `items`; its text does not say it again (SP6b §4.4)."""
    control = _watching(at_operate, monkeypatch)
    control.write_text(FAILED, encoding="utf-8")
    step = at_operate.step()
    assert step.kind == "human" and step.items, step
    assert all(item not in step.text for item in step.items), step
