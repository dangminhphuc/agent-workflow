"""The signals of a release, as a command of the repo lists them (spec SP4d3 §5.2): the contract `aw-signals/1`.
The engine reads the JSON; which monitoring system the signals come from is the command's."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, List, Optional, Set

from aw.secrets import scan_secrets

FORMAT = "aw-signals/1"
KINDS = ("metric", "log", "alert")
MAX_SIGNALS = 5000
MAX_TEXT = 300
_AT = "%Y-%m-%dT%H:%M:%SZ"
_ID = re.compile(r"[A-Za-z0-9_-]{1,80}")  # what `sig:<round>.<id>` can name (aw.pointers.SIGNAL)


class SignalsError(Exception):
    pass


@dataclass(frozen=True)
class Signal:
    id: str
    kind: str
    name: str
    at: str
    text: str
    value: Optional[float]


def _text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SignalsError("`%s` phải là chữ không rỗng" % what)
    if len(value) > MAX_TEXT or not value.isprintable():
        raise SignalsError("`%s` quá dài hay có ký tự điều khiển" % what)
    if scan_secrets(value):
        raise SignalsError("`%s` giống một secret; không ghi" % what)
    return value.strip()


def read(raw: bytes) -> List[Signal]:
    """The signals of an `aw-signals/1` report; SignalsError when it is anything else."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        raise SignalsError("báo cáo tín hiệu không phải JSON") from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise SignalsError("báo cáo tín hiệu phải có `format` là `%s`" % FORMAT)
    listed = data.get("signals")
    if not isinstance(listed, list) or len(listed) > MAX_SIGNALS:
        raise SignalsError("`signals` phải là danh sách không quá %d phần tử" % MAX_SIGNALS)
    out: List[Signal] = []
    seen: Set[str] = set()
    for found in listed:
        if not isinstance(found, dict):
            raise SignalsError("mỗi tín hiệu phải là một đối tượng")
        ident = _text(found.get("id"), "id")
        if ident in seen or _ID.fullmatch(ident) is None:
            raise SignalsError("`id` phải duy nhất, chỉ gồm chữ ASCII, số, `-`, `_`, tối đa 80 ký tự")
        seen.add(ident)
        kind = found.get("kind")
        if kind not in KINDS:
            raise SignalsError("`kind` phải là một trong %s" % ", ".join(KINDS))
        at = _text(found.get("at"), "at")
        try:
            datetime.strptime(at, _AT)
        except ValueError:
            raise SignalsError("`at` phải là giờ UTC dạng `2026-12-10T08:00:00Z`") from None
        value = found.get("value")
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)):
            raise SignalsError("`value` phải là số hữu hạn")
        out.append(Signal(ident, str(kind), _text(found.get("name"), "name"), at, _text(found.get("text"), "text"), None if value is None else float(value)))
    return out
