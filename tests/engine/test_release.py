"""The contract `aw-release/1` and what the engine does with a report (spec SP6a §4.3)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from aw import release

SHA = "a" * 40
AT = "2026-12-16T08:00:00Z"


def rep(**found: Any) -> bytes:
    return json.dumps({"format": "aw-release/1", **found}).encode()


def test_reads_each_status() -> None:
    assert release.read(rep(status="pending")).status == "pending"
    ok = release.read(rep(status="success", commit=SHA, version="v1", at=AT))
    assert (ok.commit, ok.version, ok.at) == (SHA, "v1", AT)
    assert release.read(rep(status="rolled-back", at=AT, note="lỗi")).note == "lỗi"
    assert release.read(rep(status="failed", commit=SHA, version="v1", at=AT)).status == "failed"


@pytest.mark.parametrize(
    "raw",
    [
        b"x",
        b"[]",
        rep(status="done"),
        rep(status="success", version="v1", at=AT),
        rep(status="success", commit="abc1234", version="v1", at=AT),
        rep(status="success", commit=SHA, at=AT),
        rep(status="success", commit=SHA, version="v1", at="hôm qua"),
        rep(status="failed", commit=SHA, version="v1"),
        rep(status="rolled-back", at=AT),
        rep(status="rolled-back", at=AT, note="a\nb"),
        rep(status="rolled-back", at=AT, note="x" * 301),
        rep(status="rolled-back", at=AT, note="ghp_" + "a1B2c3D4e5" * 4),
        rep(status="pending", note="x" * 70000),
    ],
)
def test_rejects(raw: bytes) -> None:
    with pytest.raises(release.ReleaseError):
        release.read(raw)
