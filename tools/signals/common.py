"""What the sample `signals` commands share (spec SP6b §4.1): the report writer, text cleaning, stable ids and
one JSON GET. Standard library only, so a command runs with nothing installed.

A command that cannot get its data raises `Unknown` and exits 1 without a report: that is never "no signals".
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from aw.secrets import scan_secrets  # noqa: E402

Opener = Callable[..., Any]
MAX_TEXT = 300
_DAY = "%Y-%m-%dT00:00:00Z"


class Unknown(Exception):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def clean(text: str, limit: int = MAX_TEXT) -> str:
    """One printable line the engine accepts; text that looks like a secret is hidden, not the whole report."""
    line = "".join(c if c.isprintable() else " " for c in text).strip()[:limit].strip()
    if scan_secrets(line):
        return "(giống secret, đã ẩn)"
    return line or "(trống)"


def day_start(now: datetime) -> str:
    return now.astimezone(timezone.utc).strftime(_DAY)


def stable_id(*parts: str) -> str:
    """`<first part, safe characters>-<8 hex of the whole>`: the same parts give the same id on every run."""
    head = re.sub(r"[^A-Za-z0-9_-]", "", parts[0])[:40] or "s"
    return "%s-%s" % (head, hashlib.sha256("\0".join(parts).encode("utf-8")).hexdigest()[:8])


def token_header(token_env: Optional[str]) -> Dict[str, str]:
    """`Authorization` from the environment variable named `token_env`; the token is never on the command line."""
    if token_env is None:
        return {}
    token = os.environ.get(token_env)
    if not token:
        raise Unknown("biến môi trường `%s` không có giá trị" % token_env)
    return {"Authorization": "Bearer " + token}


def where(url: str) -> str:
    """Host and path only: a query or credentials of the URL never go into a message."""
    parts = urlsplit(url)
    return "%s%s" % (parts.hostname or "?", parts.path)


def get_json(url: str, token_env: Optional[str], timeout: float, opener: Opener = urlopen) -> Any:
    request = Request(url, headers=token_header(token_env))
    try:
        with opener(request, timeout=timeout) as answer:
            raw = answer.read()
    except URLError as e:  # HTTPError is one: the code is enough
        raise Unknown("không gọi được %s: %s" % (where(url), getattr(e, "code", None) or type(e.reason).__name__)) from None
    except (OSError, ValueError) as e:
        raise Unknown("không gọi được %s: %s" % (where(url), type(e).__name__)) from None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise Unknown("%s không trả JSON" % where(url)) from None


def write_report(out: Path, found: List[Dict[str, Any]]) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"format": "aw-signals/1", "signals": found}, ensure_ascii=False) + "\n", encoding="utf-8")
