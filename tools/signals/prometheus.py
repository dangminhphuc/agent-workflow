"""Sample `signals` command: alerts and metrics of a Prometheus server (spec SP6b §4.1) as `aw-signals/1`.

    prometheus.py <out.json> --url U [--lookback 24h] [--query Q]... [--timeout S=10] [--token-env NAME]

Alerts come from `query_range` of `ALERTS{alertstate="firing"}` over the lookback, so an alert that fired and went
out between two runs is still reported (`đã tắt`). Each `--query` gives one `metric` a day per series. A server that
answers anything but a successful result: exit 1 and no report. Run against a real Prometheus v3.17.0 on
2026-12-19 (D-185): one `metric` signal, `aw-signals/1` as declared.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlencode
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import Opener, Unknown, clean, day_start, get_json, stable_id, utcnow, write_report  # noqa: E402

STEP = 60
MAX_POINTS = 10000  # Prometheus refuses a range query of more than 11,000 points per series
ALERTS = 'ALERTS{alertstate="firing"}'
_LOOKBACK = re.compile(r"([1-9][0-9]{0,3})([dh])")


def parse_lookback(text: str) -> timedelta:
    m = _LOOKBACK.fullmatch(text.strip())
    if m is None:
        raise ValueError("lookback phải dạng `24h` hay `7d`")
    return timedelta(days=int(m.group(1))) if m.group(2) == "d" else timedelta(hours=int(m.group(1)))


def _result(answer: Any, kind: str) -> List[Any]:
    if not isinstance(answer, dict) or answer.get("status") != "success":
        why = answer.get("errorType") if isinstance(answer, dict) else None
        raise Unknown("Prometheus không trả kết quả thành công%s" % (": " + clean(str(why), 60) if why else ""))
    data = answer.get("data")
    if not isinstance(data, dict) or data.get("resultType") != kind or not isinstance(data.get("result"), list):
        raise Unknown("Prometheus trả dữ liệu không đúng dạng `%s`" % kind)
    return list(data["result"])


def _labels(metric: Dict[str, Any]) -> str:
    return " ".join("%s=%s" % (k, metric[k]) for k in sorted(metric) if k != "__name__")


def _at(stamp: float) -> datetime:
    return datetime.fromtimestamp(stamp, tz=timezone.utc)


def alerts(url: str, token_env: Optional[str], timeout: float, lookback: timedelta, now: datetime, opener: Opener) -> List[Dict[str, Any]]:
    end = int(now.timestamp())
    step = max(STEP, math.ceil(lookback.total_seconds() / MAX_POINTS))
    query = urlencode({"query": ALERTS, "start": end - int(lookback.total_seconds()), "end": end, "step": step})
    found: List[Dict[str, Any]] = []
    try:
        for series in _result(get_json("%s/api/v1/query_range?%s" % (url.rstrip("/"), query), token_env, timeout, opener), "matrix"):
            metric, values = series["metric"], series["values"]
            name = str(metric.get("alertname", "alert"))
            first, last = float(values[0][0]), float(values[-1][0])
            day = day_start(_at(first))  # one day's granularity; an alert older than the lookback is clamped to the window start, so its id changes once a day
            labels = _labels({k: v for k, v in metric.items() if k != "alertstate"})
            out = " (đã tắt)" if end - last > 2 * step else ""
            found.append(
                {"id": stable_id("alert-" + name, labels, day), "kind": "alert", "name": clean(name, 80), "at": day, "text": clean(labels + out)}
            )
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise Unknown("Prometheus trả chuỗi `ALERTS` sai dạng") from None
    return found


def metrics(url: str, query: str, token_env: Optional[str], timeout: float, now: datetime, opener: Opener) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    day = day_start(now)
    try:
        for series in _result(get_json("%s/api/v1/query?%s" % (url.rstrip("/"), urlencode({"query": query})), token_env, timeout, opener), "vector"):
            value = float(series["value"][1])
            if not math.isfinite(value):
                continue
            labels = _labels(series["metric"])
            found.append(
                {"id": stable_id("q", query, labels, day), "kind": "metric", "name": clean(query, 80), "at": day, "text": clean(labels or query), "value": float("%.3g" % value)}
            )
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise Unknown("Prometheus trả vector sai dạng") from None
    return found


def main(argv: Optional[List[str]] = None, now: Callable[[], datetime] = utcnow, opener: Opener = urlopen) -> int:
    parser = argparse.ArgumentParser(prog="prometheus.py")
    parser.add_argument("out")
    parser.add_argument("--url", required=True)
    parser.add_argument("--lookback", default="24h")
    parser.add_argument("--query", action="append", default=[])
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--token-env")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        lookback = parse_lookback(args.lookback)
    except ValueError as e:
        print("signals: %s" % e, file=sys.stderr)
        return 2
    moment = now()
    try:
        found = alerts(args.url, args.token_env, args.timeout, lookback, moment, opener)
        for query in args.query:
            found += metrics(args.url, query, args.token_env, args.timeout, moment, opener)
    except Unknown as e:
        print("signals: không lấy được: %s" % e, file=sys.stderr)
        return 1
    write_report(Path(args.out), found)
    return 0


if __name__ == "__main__":
    sys.exit(main())
