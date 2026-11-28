from __future__ import annotations

import re
from pathlib import Path

from aw_compiler.codes import CODES

HERE = Path(__file__).resolve().parent
# these two list every code, so they would make the test pass by themselves
EXCLUDED = {"test_diagnostics.py", "test_code_coverage.py"}
CODE = re.compile(r"[PSIJOXGW]\d{3}")


def test_every_code_tested() -> None:
    seen = set()
    for path in sorted(HERE.glob("test_*.py")):
        if path.name not in EXCLUDED:
            seen.update(CODE.findall(path.read_text(encoding="utf-8")))
    missing = sorted(set(CODES) - seen)
    assert not missing, "mã chưa có test: " + ", ".join(missing)
