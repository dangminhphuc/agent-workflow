"""`tools/release_check.py`: a release tag must be `v<aw.__version__>` (spec SP4d4 §3)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

import aw

TOOL = Path(__file__).resolve().parents[2] / "tools" / "release_check.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("release_check_under_test", str(TOOL))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_matching_tag_is_ok() -> None:
    assert load().check_tag("v2.0.0.dev0", "2.0.0.dev0") is None


def test_tag_without_v_is_refused() -> None:
    assert load().check_tag("2.0.0.dev0", "2.0.0.dev0") is not None


def test_other_version_is_refused_and_says_both() -> None:
    said = load().check_tag("v2.0.1", "2.0.0.dev0")
    assert said is not None and "v2.0.1" in said and "2.0.0.dev0" in said


def test_main_reads_the_package_version(capsys: pytest.CaptureFixture[str]) -> None:
    tool = load()
    assert tool.main(["v" + aw.__version__]) == 0
    assert tool.main(["v0"]) == 1
    assert "v0" in capsys.readouterr().err
