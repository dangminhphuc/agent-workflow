"""Reading the SARIF report of a dynamic scan (spec SP4c1 §5.5). The report is untrusted: no secret of
it is kept."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from aw.secrets import scan_secrets

SEVERITIES = ("low", "medium", "high", "critical")
_LIMIT = 300
_HIDDEN = "(ẩn: giống secret)"


class SarifError(Exception):
    pass


@dataclass(frozen=True)
class Result:
    rule: str
    location: Optional[str]
    message: str
    level: str
    file: Optional[str] = None
    line: Optional[int] = None


def _kept(value: str) -> str:
    """One printable line, short, never a secret."""
    if scan_secrets(value):
        return _HIDDEN
    text = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    return text[:_LIMIT]


def _score(*holders: Any) -> Optional[float]:
    for holder in holders:
        properties = holder.get("properties") if isinstance(holder, dict) else None
        if not isinstance(properties, dict) or "security-severity" not in properties:
            continue
        try:
            found = float(properties["security-severity"])
        except (TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(found):
            return found
    return None


def _level(score: Optional[float], level: Any) -> str:
    if score is not None:
        return "critical" if score >= 9 else "high" if score >= 7 else "medium" if score >= 4 else "low"
    return "high" if level == "error" else "medium" if level == "warning" else "low"


def _location(result: Dict[str, Any]) -> Optional[str]:
    found = result.get("locations")
    if not isinstance(found, list) or not found or not isinstance(found[0], dict):
        return None
    physical = found[0].get("physicalLocation")
    artifact = physical.get("artifactLocation") if isinstance(physical, dict) else None
    uri = artifact.get("uri") if isinstance(artifact, dict) else None
    if not isinstance(physical, dict) or not isinstance(uri, str) or not uri:
        return None
    region = physical.get("region")
    line = region.get("startLine") if isinstance(region, dict) else None
    return _kept(uri) + ("#L%d" % line if type(line) is int else "")


def _where(result: Dict[str, Any]) -> Tuple[Optional[str], Optional[int]]:
    """The file (as the report writes it, `./` and `file://` left off) and the line of the first location."""
    found = result.get("locations")
    if not isinstance(found, list) or not found or not isinstance(found[0], dict):
        return None, None
    physical = found[0].get("physicalLocation")
    artifact = physical.get("artifactLocation") if isinstance(physical, dict) else None
    uri = artifact.get("uri") if isinstance(artifact, dict) else None
    if not isinstance(physical, dict) or not isinstance(uri, str) or not uri:
        return None, None
    region = physical.get("region")
    line = region.get("startLine") if isinstance(region, dict) else None
    name = uri[len("file://") :] if uri.startswith("file://") else uri
    while name.startswith("./"):
        name = name[2:]
    return _kept(name), (line if type(line) is int and line > 0 else None)


def read(raw: bytes) -> Tuple[List[Result], str]:
    """The results of every run and the version of the scanner; SarifError when it is not SARIF."""
    try:
        data = json.loads(raw.decode("utf-8"))
        runs = data["runs"]
        if not isinstance(runs, list) or not runs:
            raise SarifError("báo cáo SARIF không có lượt chạy nào")
        out: List[Result] = []
        versions = []
        for run in runs:
            driver = run["tool"]["driver"]
            versions.append(_kept("%s %s" % (driver.get("name"), driver.get("version") or driver.get("semanticVersion"))))
            rules = {r["id"]: r for r in driver.get("rules", []) if isinstance(r, dict) and isinstance(r.get("id"), str)}
            results = run["results"]
            if not isinstance(results, list):
                raise SarifError("`results` không phải danh sách")
            for found in results:
                rule = str(found.get("ruleId") or "none")
                message = found.get("message")
                text = message.get("text") if isinstance(message, dict) else None
                defined = rules.get(rule, {})
                default = defined.get("defaultConfiguration")
                level = found.get("level") or (default.get("level") if isinstance(default, dict) else None) or "warning"
                at, line = _where(found)
                out.append(Result(_kept(rule), _location(found), _kept(str(text or "")), _level(_score(found, defined), level), at, line))
    except (UnicodeDecodeError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as e:
        raise SarifError("báo cáo không đúng hình SARIF") from e
    return out, "; ".join(sorted(versions))


def _identity(result: Result) -> Tuple[str, str, str]:
    if result.location is not None:
        return result.rule, "at", result.location
    return result.rule, "says", result.message


def new(base: Optional[Tuple[List[Result], str]], change: Tuple[List[Result], str]) -> List[Result]:
    """The results of the change the base does not have; all of them when the two cannot be compared."""
    if base is None or base[1] != change[1]:
        return list(change[0])
    seen = {_identity(r) for r in base[0]}
    return [r for r in change[0] if _identity(r) not in seen]
