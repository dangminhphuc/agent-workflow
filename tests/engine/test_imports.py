"""Each module of the engine can be the first one imported (a circular import shows only for some first modules)."""

from __future__ import annotations

import pkgutil
import subprocess
import sys

import pytest

import aw

MODULES = sorted(m.name for m in pkgutil.walk_packages(aw.__path__, "aw.") if not m.name.endswith("__main__"))


@pytest.mark.parametrize("module", MODULES)
def test_a_module_imports_first(module: str) -> None:
    done = subprocess.run([sys.executable, "-c", "import %s" % module], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-600:]
