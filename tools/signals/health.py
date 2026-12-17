"""Sample `signals` command: one HTTP health check (spec SP6b §4.1) as `aw-signals/1`.

    health.py <out.json> --url U [--max-ms N] [--timeout S=10] [--token-env NAME]

Healthy: one `metric` a day (stable, so the engine keeps it once). Not 2xx, or slower than `--max-ms`: an `alert`.
No answer in time or connection refused: an `alert`. Any other failure to ask (DNS, no route): exit 1, no report.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
import socket
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import Opener, Unknown, clean, day_start, stable_id, token_header, utcnow, where, write_report  # noqa: E402


class Down(Exception):
    """The service did not answer in time, or refused: that is the finding of a health check, not a failure of it."""


def fetch(url: str, token_env: Optional[str], timeout: float, opener: Opener = urlopen) -> Tuple[int, float]:
    """(status, milliseconds); a status that is not 2xx is an answer; no answer in time or a refusal is `Down`; any other failure is `Unknown`."""
    request = Request(url, headers=token_header(token_env))
    started = time.monotonic()
    try:
        with opener(request, timeout=timeout) as answer:
            answer.read()
            status = int(answer.status)
    except HTTPError as e:
        status = e.code
    except (URLError, OSError, ValueError) as e:
        cause = getattr(e, "reason", e)
        if isinstance(cause, (socket.timeout, TimeoutError)):
            raise Down("quá hạn %g s, không trả lời" % timeout) from None
        if isinstance(cause, (ConnectionRefusedError, ConnectionResetError, ConnectionAbortedError)):
            raise Down("từ chối kết nối") from None
        # anything else (a name that does not resolve, no route) may be this machine's network, not the service
        raise Unknown("không gọi được %s: %s" % (where(url), type(cause).__name__)) from None
    return status, (time.monotonic() - started) * 1000


def signals_of(url: str, status: Optional[int], millis: float, max_ms: Optional[float], now: datetime, down: str = "") -> List[Dict[str, Any]]:
    day = day_start(now)
    name = clean(where(url), 80)

    def one(kind: str, what: str, text: str) -> Dict[str, Any]:
        return {"id": stable_id("health-" + what, name, day), "kind": kind, "name": "health " + name, "at": day, "text": clean(text)}

    if status is None:
        return [one("alert", "down", down)]
    if not 200 <= status < 300:
        return [one("alert", "down", "HTTP %d" % status)]
    if max_ms is not None and millis > max_ms:
        return [one("alert", "slow", "chậm hơn %g ms" % max_ms)]
    return [one("metric", "ok", "HTTP %d" % status)]


def main(argv: Optional[List[str]] = None, now: Callable[[], datetime] = utcnow, opener: Opener = urlopen) -> int:
    parser = argparse.ArgumentParser(prog="health.py")
    parser.add_argument("out")
    parser.add_argument("--url", required=True)
    parser.add_argument("--max-ms", type=float)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--token-env")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        try:
            status, millis, down = *fetch(args.url, args.token_env, args.timeout, opener), ""
        except Down as gone:
            status, millis, down = None, 0.0, str(gone)
    except Unknown as e:
        print("signals: không lấy được: %s" % e, file=sys.stderr)
        return 1
    write_report(Path(args.out), signals_of(args.url, status, millis, args.max_ms, now(), down))
    return 0


if __name__ == "__main__":
    sys.exit(main())
