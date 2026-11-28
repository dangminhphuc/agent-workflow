from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List

from .codes import CODES, Severity


class _Defaulting(Dict[str, Any]):
    def __missing__(self, key: str) -> str:
        return ""


@dataclass(frozen=True)
class Diagnostic:
    code: str
    path: str
    line: int
    message: str

    @property
    def severity(self) -> Severity:
        return CODES[self.code][0]


def diag(code: str, path: str, line: int, **kw: object) -> Diagnostic:
    message = CODES[code][1].format_map(_Defaulting(kw))
    if message.endswith(": "):
        message = message[:-2]
    return Diagnostic(code, path, line, message)


def format_diag(d: Diagnostic) -> str:
    return "%s:%d: %s %s: %s" % (d.path, d.line, d.severity, d.code, d.message)


def sort_diags(ds: Iterable[Diagnostic]) -> List[Diagnostic]:
    return sorted(ds, key=lambda d: (d.path, d.line, d.code))


def has_errors(ds: Iterable[Diagnostic]) -> bool:
    return any(d.severity == "error" for d in ds)
