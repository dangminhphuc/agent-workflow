"""The result of a release, as a command of the repo tells it (spec SP6a §4.3): the contract `aw-release/1`.
The engine reads the JSON; which deployment system it comes from is the command's."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from aw.secrets import scan_secrets

FORMAT = "aw-release/1"
STATUSES = ("pending", "success", "failed", "rolled-back")
MAX_BYTES = 64 * 1024
MAX_VERSION = 80
MAX_NOTE = 300
_AT = "%Y-%m-%dT%H:%M:%SZ"
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


class ReleaseError(Exception):
    pass


@dataclass(frozen=True)
class Report:
    status: str
    commit: Optional[str] = None
    version: Optional[str] = None
    at: Optional[str] = None
    note: Optional[str] = None


def _text(value: Any, what: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ReleaseError("`%s` phải là chữ không rỗng" % what)
    if len(value) > limit or not value.isprintable():
        raise ReleaseError("`%s` quá dài hay có ký tự điều khiển" % what)
    if scan_secrets(value):
        raise ReleaseError("`%s` giống một secret; không ghi" % what)
    return value.strip()


def read(raw: bytes) -> Report:
    """An `aw-release/1` report; ReleaseError when it is anything else. Each status says which fields it needs."""
    if len(raw) > MAX_BYTES:
        raise ReleaseError("báo cáo phát hành quá %d byte" % MAX_BYTES)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        raise ReleaseError("báo cáo phát hành không phải JSON") from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ReleaseError("báo cáo phát hành phải có `format` là `%s`" % FORMAT)
    status = data.get("status")
    if status not in STATUSES:
        raise ReleaseError("`status` phải là một trong %s" % ", ".join(STATUSES))
    if status == "pending":
        return Report(status)
    needed = ("at", "note") if status == "rolled-back" else ("commit", "version", "at")
    found = {}
    for name, limit in (("commit", 64), ("version", MAX_VERSION), ("at", 20), ("note", MAX_NOTE)):
        if name in needed or data.get(name) is not None:
            found[name] = _text(data.get(name), name, limit)
    if "commit" in found and _COMMIT.fullmatch(found["commit"]) is None:
        raise ReleaseError("`commit` phải là sha đầy đủ, chữ thường")
    if "at" in found:
        try:
            datetime.strptime(found["at"], _AT)
        except ValueError:
            raise ReleaseError("`at` phải là giờ UTC dạng `2026-12-16T08:00:00Z`") from None
    return Report(status, **found)
