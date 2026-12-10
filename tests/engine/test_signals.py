import json
from typing import Any, Dict

import pytest

from aw import signals

ONE: Dict[str, Any] = {"id": "s1", "kind": "metric", "name": "login_failures", "at": "2026-12-10T08:00:00Z", "text": "tăng gấp ba"}


def raw(*items: Dict[str, Any], fmt: str = "aw-signals/1") -> bytes:
    return json.dumps({"format": fmt, "signals": list(items)}).encode("utf-8")


def test_reads_a_valid_report() -> None:
    found = signals.read(raw(ONE, {**ONE, "id": "s2", "kind": "log", "value": 0.5}))
    assert [s.id for s in found] == ["s1", "s2"]
    assert found[0].value is None and found[1].value == 0.5
    assert found[0].kind == "metric" and found[0].at == "2026-12-10T08:00:00Z"


@pytest.mark.parametrize(
    "data",
    [
        raw(ONE, fmt="aw-signals/2"),
        b"not json",
        raw(ONE, {**ONE}),  # duplicate id
        raw({**ONE, "kind": "trace"}),
        raw({**ONE, "at": "2026-12-10 08:00:00"}),
        raw({**ONE, "at": "2026-12-10T08:00:00+07:00"}),
        raw({**ONE, "text": "x\x07y"}),
        raw({**ONE, "value": "high"}),
    ],
)
def test_rejects_bad_reports(data: bytes) -> None:
    with pytest.raises(signals.SignalsError):
        signals.read(data)


def test_rejects_a_secret_looking_text_without_echoing_it() -> None:
    secret = "AKIAIOSFODNN7EXAMPLE"
    with pytest.raises(signals.SignalsError) as e:
        signals.read(raw({**ONE, "text": "key " + secret}))
    assert secret not in str(e.value)


def test_rejects_more_than_max_signals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(signals, "MAX_SIGNALS", 2)
    with pytest.raises(signals.SignalsError):
        signals.read(raw(*[{**ONE, "id": "s%d" % n} for n in range(3)]))


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_rejects_a_value_that_is_not_finite(value: float) -> None:
    data = json.dumps({"format": "aw-signals/1", "signals": [{**ONE, "value": value}]}).encode("utf-8")  # json writes NaN/Infinity
    with pytest.raises(signals.SignalsError):
        signals.read(data)


@pytest.mark.parametrize("ident", ["số-một", "x" * 81, "a b", "a.b"])
def test_rejects_an_id_a_pointer_cannot_name(ident: str) -> None:
    with pytest.raises(signals.SignalsError):
        signals.read(raw({**ONE, "id": ident}))
