"""Reading a SARIF report (SP4c1 Task 5)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import pytest

from aw import sarif


def doc(*results: Dict[str, Any], version: str = "1.0", rules: Optional[List[Dict[str, Any]]] = None) -> bytes:
    driver: Dict[str, Any] = {"name": "zap", "version": version, "rules": rules or []}
    return json.dumps({"version": "2.1.0", "runs": [{"tool": {"driver": driver}, "results": list(results)}]}).encode()


def result(rule: str = "R1", uri: Optional[str] = "/login", level: str = "error", score: Optional[str] = None, text: str = "m") -> Dict[str, Any]:
    found: Dict[str, Any] = {"ruleId": rule, "level": level, "message": {"text": text}}
    if uri is not None:
        found["locations"] = [{"physicalLocation": {"artifactLocation": {"uri": uri}}}]
    if score is not None:
        found["properties"] = {"security-severity": score}
    return found


@pytest.mark.parametrize(
    "score,level,wanted",
    [("9.0", "note", "critical"), ("7.0", "note", "high"), ("4.0", "note", "medium"), ("3.9", "error", "low"),
     (None, "error", "high"), (None, "warning", "medium"), (None, "note", "low"), ("NaN", "error", "high")],
)
def test_sarif_levels(score: Optional[str], level: str, wanted: str) -> None:
    found, version = sarif.read(doc(result(level=level, score=score)))
    assert found[0].level == wanted and version == "zap 1.0"


def test_score_of_the_rule_counts() -> None:
    rules = [{"id": "R1", "properties": {"security-severity": "9.8"}}]
    assert sarif.read(doc(result(level="note"), rules=rules))[0][0].level == "critical"


@pytest.mark.parametrize("raw", [b"{", b"[]", b'{"runs": 1}', b'{"runs": [{"results": [1]}]}', b'{"runs": []}', b"\xff"])
def test_bad_sarif(raw: bytes) -> None:
    with pytest.raises(sarif.SarifError):
        sarif.read(raw)


def test_secret_in_a_result_is_hidden() -> None:
    secret = "ghp_" + "a1B2c3D4e5" * 4
    found, _ = sarif.read(doc(result(uri="/x?t=" + secret, text="token " + secret)))
    assert secret not in found[0].message and secret not in (found[0].location or "")


def test_new_matches_rule_and_location_or_message() -> None:
    base = sarif.read(doc(result("R1"), result("R2", uri=None, text="a")))
    change = sarif.read(doc(result("R1", text="khác"), result("R2", uri=None, text="a"), result("R2", uri=None, text="b")))
    assert [r.message for r in sarif.new(base, change)] == ["b"]
    assert len(sarif.new(None, change)) == 3
    assert len(sarif.new(sarif.read(doc(result("R1"), version="2.0")), change)) == 3
