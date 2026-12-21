"""`docs/guide/sau-khi-merge.md` at the points of the run that the e2e run of the page does not reach (spec SP9 §5).

The loop is driven with the fixtures of `deploy` and `operate`; what it prints at each point must be what the page
quotes. The phrases are in `after_merge_data.py`; `test_e2e_deploy_10_…` runs the same page on the built `.pyz` from
the gate of `deploy` to the first signal.
"""

from __future__ import annotations

import pytest

import aw
from aw import declaration, loop
from .after_merge_data import (
    APPROVE_DECLARATION,
    CONFIRM,
    CONFIRM_NO,
    GATE_OPEN,
    NEW_SIGNALS,
    NO_RELEASE,
    NO_RELEASE_YET,
    NOT_SET,
    NOTHING_REPORTED,
    OPERATE_BEGINS,
    OTHER_ENGINE,
    PAST_GATE,
    RELEASE_FAILED,
    RELEASE_UNASKED,
    RUN_THE_DECLARED,
    SET_RELEASE,
    SIGNALS_UNASKED,
    TARGET_MOVED,
    UNDECIDED,
    said,
    written,
)
from .deploy_data import Deploy
from .operate_data import OK_SIGNAL, RELEASED, clock
from .test_loop_deploy import at_deploy  # noqa: F401
from .test_loop_operate import FAILED, ITEM, SUCCESS, Operate, at_gate, at_operate, fb, operate_template  # noqa: F401


def printed(step: loop.Step) -> str:
    """What `aw next` prints for a step: its text, its reasons and commands, its warnings."""
    return " ".join([step.text, *step.items, *step.warnings])


def test_the_gate_of_deploy_then_the_target_moving(at_deploy: Deploy) -> None:
    written(NOT_SET, SET_RELEASE, CONFIRM_NO, CONFIRM, GATE_OPEN, TARGET_MOVED)
    at_deploy.step()  # the frame of `delivery.md`
    at_deploy.write_delivery()
    said(printed(at_deploy.step()), NOT_SET, SET_RELEASE)
    at_deploy.release("no: không cần phát hành")
    said(printed(at_deploy.step()), CONFIRM_NO, CONFIRM)
    at_deploy.confirm()
    said(printed(at_deploy.step()), GATE_OPEN)
    at_deploy.advance_target()
    said(printed(at_deploy.step()), TARGET_MOVED)


def test_without_a_release_the_work_is_done_at_once(at_gate: Operate) -> None:
    written(NO_RELEASE)
    at_gate.merged()
    said(printed(at_gate.step()), NO_RELEASE)


def test_a_release_that_is_waited_for_fails_or_cannot_be_asked_about(at_gate: Operate) -> None:
    written(NO_RELEASE_YET, RELEASE_FAILED, RELEASE_UNASKED)
    d = at_gate.d
    d.step()  # the frame of `delivery.md`
    d.write_delivery(environment="chính thức")
    d.release("yes")
    d.confirm()
    d.step()  # the gate is open
    d.merge_ff()
    said(printed(d.step()), NO_RELEASE_YET)
    at_gate.control.write_text(FAILED, encoding="utf-8")
    said(printed(d.step()), RELEASE_FAILED)
    at_gate.control.write_text("không phải JSON", encoding="utf-8")
    said(printed(d.step()), RELEASE_UNASKED)


def test_a_new_signal_then_an_item_waiting_for_the_person(at_operate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    written(NEW_SIGNALS, UNDECIDED)
    at_operate.begin()
    at_operate.flow.ok("set", "head", "Window", "2d", answers=["yes"])
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    at_operate.say(OK_SIGNAL)
    said(printed(at_operate.step()), NEW_SIGNALS)
    at_operate.save_feedback(fb("2d", ITEM))
    said(printed(at_operate.step()), UNDECIDED)


def test_operate_when_the_monitor_cannot_be_asked_and_when_it_said_nothing(
    at_operate: Operate, monkeypatch: pytest.MonkeyPatch
) -> None:
    written(SIGNALS_UNASKED, NOTHING_REPORTED)
    at_operate.begin()
    at_operate.flow.ok("set", "head", "Window", "2d", answers=["yes"])
    at_operate.out.write_text("không phải JSON", encoding="utf-8")
    said(printed(at_operate.step()), SIGNALS_UNASKED)
    clock(monkeypatch, "2026-12-20T00:00:00Z")
    at_operate.say()
    said(printed(at_operate.step()), NOTHING_REPORTED)


def test_another_engine_stops_a_work_that_is_not_merged(at_gate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    written(OTHER_ENGINE, RUN_THE_DECLARED, APPROVE_DECLARATION)
    monkeypatch.setattr(aw, "__version__", "9.0.0")
    monkeypatch.setattr(declaration, "__version__", "9.0.0")
    said(printed(at_gate.step()), OTHER_ENGINE, RUN_THE_DECLARED, APPROVE_DECLARATION)


def test_another_engine_does_not_stop_a_work_that_is_merged(at_gate: Operate, monkeypatch: pytest.MonkeyPatch) -> None:
    written(*PAST_GATE, OPERATE_BEGINS)
    at_gate.control.write_text(SUCCESS % RELEASED, encoding="utf-8")
    d = at_gate.d
    d.step()  # the frame of `delivery.md`
    d.write_delivery(environment="chính thức")
    d.release("yes")
    d.confirm()
    d.step()  # the gate is open
    d.merge_ff()
    monkeypatch.setattr(aw, "__version__", "9.0.0")
    monkeypatch.setattr(declaration, "__version__", "9.0.0")
    said(printed(d.step()), *PAST_GATE, OPERATE_BEGINS)  # the merge is written, `release` is asked, the success is written
