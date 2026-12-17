"""The `signals` command samples of `tools/signals/` (spec SP6b), against a local fake server."""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Dict, List

import pytest

from aw import signals

from .signals_server import FakeServer

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "signals"
NOW = datetime(2026, 12, 17, 9, 30, 0, tzinfo=timezone.utc)
DAY = "2026-12-17T00:00:00Z"


def load(name: str) -> ModuleType:
    sys.path.insert(0, str(TOOLS))
    try:
        spec = importlib.util.spec_from_file_location(name + "_under_test", str(TOOLS / (name + ".py")))
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(TOOLS))


def report(out: Path) -> List[Dict[str, Any]]:
    """The signals of the report at `out`, read the way the engine reads them."""
    raw = out.read_bytes()
    signals.read(raw)
    found = json.loads(raw)["signals"]
    assert isinstance(found, list)
    return found


def run_health(out: Path, *args: str) -> int:
    health = load("health")
    return int(health.main([str(out), *args], now=lambda: NOW))


def test_health_ok_one_stable_metric(tmp_path: Path) -> None:
    with FakeServer() as server:
        server.routes["/health"] = (200, b"ok")
        first, second = tmp_path / "a.json", tmp_path / "b.json"
        assert run_health(first, "--url", server.url + "/health") == 0
        assert run_health(second, "--url", server.url + "/health") == 0
    found = report(first)
    assert len(found) == 1 and found[0]["kind"] == "metric" and found[0]["id"].startswith("health-") and found[0]["at"] == DAY
    assert first.read_bytes() == second.read_bytes()


def test_health_non_2xx_is_alert(tmp_path: Path) -> None:
    with FakeServer() as server:
        server.routes["/health"] = (503, b"down")
        assert run_health(tmp_path / "o.json", "--url", server.url + "/health") == 0
    found = report(tmp_path / "o.json")
    assert [s["kind"] for s in found] == ["alert"] and "503" in found[0]["text"]


def test_health_slow_is_alert(tmp_path: Path) -> None:
    with FakeServer() as server:
        server.routes["/health"] = (200, b"ok")
        server.delay = 0.3
        assert run_health(tmp_path / "o.json", "--url", server.url + "/health", "--max-ms", "50") == 0
    found = report(tmp_path / "o.json")
    assert [s["kind"] for s in found] == ["alert"] and "chậm" in found[0]["text"]


def test_health_unreachable_exit_1_no_report(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    with FakeServer() as server:
        url = server.url + "/health"
    monkeypatch.setenv("SIGNALS_TOKEN", "tok-verysecretvalue")
    assert run_health(tmp_path / "o.json", "--url", url, "--token-env", "SIGNALS_TOKEN") == 1
    assert not (tmp_path / "o.json").exists()
    assert "tok-verysecretvalue" not in capsys.readouterr().err


def test_health_timeout_exit_1(tmp_path: Path) -> None:
    with FakeServer() as server:
        server.routes["/health"] = (200, b"ok")
        server.delay = 0.5
        assert run_health(tmp_path / "o.json", "--url", server.url + "/health", "--timeout", "0.1") == 1
    assert not (tmp_path / "o.json").exists()


def test_clean_hides_secret_and_newlines() -> None:
    common = load("common")
    out = common.clean("a\nb ghp_" + "A" * 36)
    assert "\n" not in out and "ghp_" not in out and out.isprintable()
    assert common.clean("   ") == "(trống)"


# --- prometheus.py ---

RANGE = "/api/v1/query_range"
INSTANT = "/api/v1/query"
T_0800 = int(datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc).timestamp())
T_0810 = T_0800 + 600
T_0930 = int(NOW.timestamp())


def matrix(*series: Dict[str, Any]) -> bytes:
    return json.dumps({"status": "success", "data": {"resultType": "matrix", "result": list(series)}}).encode()


def firing(first: int, last: int, **labels: str) -> Dict[str, Any]:
    return {"metric": {"__name__": "ALERTS", "alertstate": "firing", **labels}, "values": [[t, "1"] for t in range(first, last + 1, 60)]}


def run_prom(out: Path, *args: str, now: datetime = NOW) -> int:
    prometheus = load("prometheus")
    return int(prometheus.main([str(out), *args], now=lambda: now))


def test_prom_firing_alert(tmp_path: Path) -> None:
    with FakeServer() as server:
        server.routes[RANGE] = (200, matrix(firing(T_0800, T_0930, alertname="HighErrors", severity="page")))
        assert run_prom(tmp_path / "o.json", "--url", server.url) == 0
        assert "query=ALERTS" in server.hits[0][0] and "step=60" in server.hits[0][0]
    found = report(tmp_path / "o.json")
    assert len(found) == 1 and found[0]["kind"] == "alert" and found[0]["name"] == "HighErrors"
    assert "severity=page" in found[0]["text"] and "đã tắt" not in found[0]["text"]


def test_prom_resolved_alert_still_reported(tmp_path: Path) -> None:
    with FakeServer() as server:
        server.routes[RANGE] = (200, matrix(firing(T_0800, T_0810, alertname="HighErrors")))
        assert run_prom(tmp_path / "o.json", "--url", server.url) == 0
    found = report(tmp_path / "o.json")
    assert len(found) == 1 and "đã tắt" in found[0]["text"]


def test_prom_two_runs_same_ids(tmp_path: Path) -> None:
    later = datetime.fromtimestamp(T_0930 + 60, tz=timezone.utc)
    with FakeServer() as server:
        server.routes[RANGE] = (200, matrix(firing(T_0800, T_0930, alertname="HighErrors")))
        assert run_prom(tmp_path / "a.json", "--url", server.url) == 0
        server.routes[RANGE] = (200, matrix(firing(T_0800, T_0930 + 60, alertname="HighErrors")))
        assert run_prom(tmp_path / "b.json", "--url", server.url, now=later) == 0
    assert report(tmp_path / "a.json") == report(tmp_path / "b.json")


def test_prom_query_metric_rounded_daily(tmp_path: Path) -> None:
    body = json.dumps({"status": "success", "data": {"resultType": "vector", "result": [{"metric": {"job": "api"}, "value": [T_0930, "0.312345"]}]}}).encode()
    with FakeServer() as server:
        server.routes[RANGE] = (200, matrix())
        server.routes[INSTANT] = (200, body)
        assert run_prom(tmp_path / "o.json", "--url", server.url, "--query", "up") == 0
    found = report(tmp_path / "o.json")
    assert len(found) == 1 and found[0]["kind"] == "metric" and found[0]["at"] == DAY and found[0]["value"] == 0.312
    assert "job=api" in found[0]["text"]


@pytest.mark.parametrize(
    "answer",
    [(200, b'{"status": "error", "errorType": "bad_data", "error": "x"}'), (200, b"<html>proxy</html>"), (500, b"boom"), (200, b'{"status": "success"}')],
    ids=["error-status", "html", "http-500", "no-data"],
)
def test_prom_bad_answer_exit_1_no_report(tmp_path: Path, answer: Any) -> None:
    with FakeServer() as server:
        server.routes[RANGE] = answer
        assert run_prom(tmp_path / "o.json", "--url", server.url) == 1
    assert not (tmp_path / "o.json").exists()


def test_prom_label_with_secret_and_newline_is_cleaned(tmp_path: Path) -> None:
    with FakeServer() as server:
        server.routes[RANGE] = (200, matrix(firing(T_0800, T_0930, alertname="A", note="x\ny ghp_" + "A" * 36)))
        assert run_prom(tmp_path / "o.json", "--url", server.url) == 0
    found = report(tmp_path / "o.json")
    assert "ghp_" not in json.dumps(found) and "\n" not in found[0]["text"]


def test_prom_token_sent_from_env_not_argv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROM_TOKEN", "tok-abc123")
    with FakeServer() as server:
        server.routes[RANGE] = (200, matrix())
        assert run_prom(tmp_path / "o.json", "--url", server.url, "--token-env", "PROM_TOKEN") == 0
        assert server.hits[0][1] == "Bearer tok-abc123"
    assert "tok-abc123" not in (tmp_path / "o.json").read_text(encoding="utf-8")


def test_parse_lookback() -> None:
    from datetime import timedelta

    prometheus = load("prometheus")
    assert prometheus.parse_lookback("24h") == timedelta(hours=24) and prometheus.parse_lookback("7d") == timedelta(days=7)
    for bad in ("0h", "x", "-1d", "5m"):
        with pytest.raises(ValueError):
            prometheus.parse_lookback(bad)
