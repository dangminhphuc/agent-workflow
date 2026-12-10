"""The engine checks the sha256 of the `.pyz` it runs from against `Engine` (spec SP4d4 §5)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from aw import enginepin
from aw.console import Refused


def test_from_source_there_is_no_archive_sha() -> None:
    assert enginepin.running_sha256() is None


def test_sha_of_a_given_archive(tmp_path: Path) -> None:
    pyz = tmp_path / "x.pyz"
    pyz.write_bytes(b"abc")
    assert enginepin.running_sha256(pyz) == hashlib.sha256(b"abc").hexdigest()


def test_check_pin_passes_on_match(tmp_path: Path) -> None:
    pyz = tmp_path / "x.pyz"
    pyz.write_bytes(b"abc")
    enginepin.check_pin(hashlib.sha256(b"abc").hexdigest(), pyz)


def test_check_pin_refuses_on_mismatch(tmp_path: Path) -> None:
    pyz = tmp_path / "x.pyz"
    pyz.write_bytes(b"abc")
    with pytest.raises(Refused, match="chạy đúng bản đã khai"):
        enginepin.check_pin("0" * 64, pyz)


def test_check_pin_is_silent_from_source() -> None:
    enginepin.check_pin("0" * 64)
