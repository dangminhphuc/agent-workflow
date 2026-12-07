"""Each module of the engine can be the first one imported (a circular import shows only for some first modules)."""

from __future__ import annotations

import pkgutil
import subprocess
import sys

import pytest

import aw

MODULES = sorted(m.name for m in pkgutil.walk_packages(aw.__path__, "aw.") if not m.name.endswith("__main__"))


# these four already failed before SP4d1 (`breakdown` → `review` → `evidence` → `scan` → `judge` → `invariants` →
# `breakdown`); the engine always starts from `aw.cli`, which orders the imports so it never shows
KNOWN = ("aw.checks.breakdown", "aw.checks.design", "aw.checks.require", "aw.tasks")


@pytest.mark.parametrize("module", [pytest.param(m, marks=pytest.mark.xfail(strict=True, reason="circular import that was there before")) if m in KNOWN else m for m in MODULES])
def test_a_module_imports_first(module: str) -> None:
    done = subprocess.run([sys.executable, "-c", "import %s" % module], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-600:]
