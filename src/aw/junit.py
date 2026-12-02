"""Read a JUnit XML report (spec SP3c §5.3): the status of each test, named `<classname>::<name>`."""

from __future__ import annotations

from pathlib import Path
from typing import Dict
from xml.etree import ElementTree

_RANK = {"passed": 0, "skipped": 1, "failure": 2, "error": 3}


class JunitError(Exception):
    """The report is missing, not XML, or not a JUnit report."""


def read(path: Path) -> Dict[str, str]:
    """`<classname>::<name>` -> `passed|failure|error|skipped`; the worst status of a repeated name wins."""
    try:
        root = ElementTree.parse(str(path)).getroot()
    except (OSError, ElementTree.ParseError) as e:
        raise JunitError("báo cáo không đọc được dạng XML") from e
    if root.tag not in ("testsuite", "testsuites"):
        raise JunitError("báo cáo không phải JUnit XML")
    found: Dict[str, str] = {}
    for case in root.iter("testcase"):
        name = "%s::%s" % (case.get("classname", ""), case.get("name", ""))
        status = "passed"
        for child in case:
            if child.tag in ("failure", "error", "skipped"):
                status = max(status, child.tag, key=_RANK.__getitem__)
        found[name] = max(found.get(name, "passed"), status, key=_RANK.__getitem__)
    return found
