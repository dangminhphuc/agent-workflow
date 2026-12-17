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
