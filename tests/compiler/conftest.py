from __future__ import annotations

import shutil
from pathlib import Path
from typing import Iterable, Set, Tuple

import pytest

from aw_compiler.diagnostics import Diagnostic

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def minimal_root(tmp_path: Path) -> Path:
    root = tmp_path / "interface"
    shutil.copytree(FIXTURES / "minimal", root)
    return root


def mutate(root: Path, rel: str, old: str, new: str) -> None:
    path = root / rel
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, (rel, old, text.count(old))
    path.write_text(text.replace(old, new), encoding="utf-8")


def mutate_all(root: Path, old: str, new: str) -> None:
    found = 0
    for path in sorted(root.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        found += text.count(old)
        path.write_text(text.replace(old, new), encoding="utf-8")
    assert found >= 1, old


def codes_at(diags: Iterable[Diagnostic]) -> Set[Tuple[str, str, int]]:
    prefix = "interface/"
    return {
        (d.code, d.path[len(prefix) :] if d.path.startswith(prefix) else d.path, d.line)
        for d in diags
    }
