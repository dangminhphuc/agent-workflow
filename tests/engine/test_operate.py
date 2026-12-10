"""The watch window and the rounds of signals (spec SP4d3 §5.2, §5.4)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest

from aw import operate
from aw.git import Git

from .checks_data import NAME
from .operate_data import OK_SIGNAL, RELEASED, clock, operate_context, put_result, report, result_text
from .test_git import with_origin


def feedback(window: str = "7d") -> str:
    return "# Operational feedback\n\n- Window: %s\n" % window


@pytest.mark.parametrize("text, wanted", [("7d", timedelta(days=7)), ("12h", timedelta(hours=12)), (" 1d ", timedelta(days=1))])
def test_parse_window(text: str, wanted: timedelta) -> None:
    assert operate.parse_window(text) == wanted


@pytest.mark.parametrize("text", ["0d", "-1d", "7", "7w", "", "none", "1.5d", "d", "99999d"])
def test_parse_window_refuses(text: str) -> None:
    assert operate.parse_window(text) is None


def test_ends_at_is_release_plus_window(repo: Git, tmp_path: Path) -> None:
    with_origin(repo, tmp_path)
    ctx = operate_context(repo, operational_feedback=feedback("2d"))
    put_result(repo, NAME, result_text())
    assert operate.released_at(ctx) is not None
    assert operate.ends_at(ctx) == operate.released_at(ctx) + timedelta(days=2)  # type: ignore[operator]
    assert operate.rolled_back(ctx) is False


def test_in_window_follows_the_clock(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with_origin(repo, tmp_path)
    ctx = operate_context(repo, operational_feedback=feedback("2d"))
    put_result(repo, NAME, result_text())
    clock(monkeypatch, "2026-12-11T08:00:00Z")
    assert operate.in_window(ctx)
    clock(monkeypatch, "2026-12-12T08:00:00Z")
    assert not operate.in_window(ctx)


def test_clock_before_release_counts_as_in_window(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with_origin(repo, tmp_path)
    ctx = operate_context(repo, operational_feedback=feedback())
    put_result(repo, NAME, result_text())
    clock(monkeypatch, "2026-12-01T00:00:00Z")
    assert operate.in_window(ctx)


def test_a_rolled_back_release_is_not_watched(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with_origin(repo, tmp_path)
    ctx = operate_context(repo, operational_feedback=feedback())
    put_result(repo, NAME, result_text(rolled_back="yes: lỗi đăng nhập"))
    clock(monkeypatch, RELEASED)
    assert operate.rolled_back(ctx) and not operate.in_window(ctx)


def test_observe_stores_a_round(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    clock(monkeypatch, "2026-12-10T09:00:00Z")
    ctx = operate_context(repo, report(OK_SIGNAL))
    assert operate.observe(ctx) == (1, None)
    stored = operate.rounds(ctx)
    assert stored[0]["n"] == 1 and stored[0]["at"] == "2026-12-10T09:00:00Z"
    assert stored[0]["signals"][0]["id"] == "s1"
    assert operate.signal_count(ctx) == 1


def test_observe_appends_and_never_rewrites_a_round(repo: Git) -> None:
    ctx = operate_context(repo, report(OK_SIGNAL))
    assert operate.observe(ctx)[0] == 1
    ctx = operate_context(repo, report({**OK_SIGNAL, "id": "s2"}))
    assert operate.observe(ctx)[0] == 2
    rounds = operate.rounds(ctx)
    assert [r["n"] for r in rounds] == [1, 2]
    assert [s["id"] for s in rounds[0]["signals"]] == ["s1"]


def test_observe_with_non_json_output_says_why_and_stores_nothing(repo: Git) -> None:
    ctx = operate_context(repo, "đây không phải JSON")
    n, why = operate.observe(ctx)
    assert n is None and why is not None and "signals" in why
    assert operate.rounds(ctx) == []


def test_observe_with_a_secret_in_a_signal_stores_nothing(repo: Git) -> None:
    ctx = operate_context(repo, report({**OK_SIGNAL, "text": "key AKIA" + "IOSFODNN7EXAMPLE"}))
    n, why = operate.observe(ctx)
    assert n is None and why is not None and "AKIA" not in why
    assert operate.rounds(ctx) == []


def test_an_empty_report_stores_no_round(repo: Git) -> None:
    ctx = operate_context(repo, report())
    assert operate.observe(ctx) == (0, None)
    assert operate.rounds(ctx) == [] and operate.signal_count(ctx) == 0


def test_a_report_with_nothing_new_stores_no_round(repo: Git) -> None:
    ctx = operate_context(repo, report(OK_SIGNAL))
    assert operate.observe(ctx) == (1, None)
    assert operate.observe(ctx) == (1, None)  # the same signal again
    assert len(operate.rounds(ctx)) == 1


def test_only_the_new_signals_are_kept(repo: Git) -> None:
    ctx = operate_context(repo, report(OK_SIGNAL))
    operate.observe(ctx)
    ctx = operate_context(repo, report(OK_SIGNAL, {**OK_SIGNAL, "id": "s2"}))
    assert operate.observe(ctx) == (2, None)
    assert [s["id"] for s in operate.rounds(ctx)[1]["signals"]] == ["s2"]
    assert operate.signal_count(ctx) == 2


def test_observe_without_a_signals_command_says_to_declare_one(repo: Git) -> None:
    ctx = operate_context(repo, report(OK_SIGNAL), command=False)
    n, why = operate.observe(ctx)
    assert n is None and why is not None and "Kind `signals`" in why
