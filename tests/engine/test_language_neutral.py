"""The engine knows no scanner, no registry and no language (SP4d1 §2 anti-goal): a canary over its code."""

from __future__ import annotations

import re
from pathlib import Path

import aw

FORBIDDEN = ("semgrep", "trivy", "checkov", "osv", "pip-audit", "npm", "cargo", "pypi", "maven", "nuget")
# the Python lister and the hints of `aw init` name what they are about; the set of switches that turn a finding
# off in place (`CAP-implement-07`) names the tools whose switches they are: lines `    r"…",` of the tuple
EXEMPT_FILES = ("pydeps.py", "init.py")
_SWITCH_LINE = re.compile(r'\s+r".*",\s*')


def test_no_tool_registry_or_language_is_named_in_the_engine() -> None:
    root = Path(aw.__file__).parent
    found = []
    for path in sorted(root.rglob("*.py")):
        if path.name in EXEMPT_FILES:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if _SWITCH_LINE.fullmatch(line):
                continue
            for word in FORBIDDEN:
                if word in line.lower():
                    found.append("%s:%d: %s" % (path.relative_to(root), number, word))
    assert found == []
