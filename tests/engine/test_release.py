"""The contract `aw-release/1` and what the engine does with a report (spec SP6a §4.3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import records, release
from aw.checks import Context
from aw.declaration import Command, Declaration
from aw.git import Git

from .checks_data import NAME
from .implement_data import CMD_PY, commit_tests, implement_context
from .operate_data import put_result, result_text
from .test_git import with_origin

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


# --- looking and writing (spec SP6a §4.3, §4.5) ------------------------------------------------------

SCRIPT = """import pathlib, sys
out = pathlib.Path(".aw/release.json")
out.parent.mkdir(exist_ok=True)
out.write_text(pathlib.Path(%r).read_text(encoding="utf-8").replace("@SHA@", sys.argv[-1]), encoding="utf-8")
"""


class World:
    """A repo whose work is merged (a `delivery-result.md` on the records branch) and whose `release` command
    prints what a file says, `@SHA@` standing for the commit the engine hands it."""

    def __init__(self, repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.control = tmp_path / "release.out"
        script = tmp_path / "release.py"
        script.write_text(SCRIPT % str(self.control), encoding="utf-8")
        command = Command("deploy", "release", "%s %s" % (CMD_PY, script), ".aw/release.json")
        monkeypatch.setattr(Declaration, "release_command", lambda self: command)
        commit_tests(repo, {}, message="mã")
        (repo.root / ".git" / "info" / "exclude").write_text(".aw/\n", encoding="utf-8")
        head = repo.head("HEAD")
        assert head is not None
        with_origin(repo, tmp_path)
        self.repo, self.merge = repo, head
        put_result(repo, NAME, result_text(released_at="none").replace("a" * 40, head).replace("- Released version: 1.2.0", "- Released version: none"))

    def say(self, **found: Any) -> None:
        self.control.write_bytes(rep(**found))

    def ctx(self) -> Context:
        return implement_context(self.repo, None)

    def result(self) -> str:
        return records.read(self.repo, NAME, "delivery-result.md") or ""


@pytest.fixture
def world(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> World:
    return World(repo, tmp_path, monkeypatch)


def _success(**more: Any) -> Dict[str, Any]:
    return {"status": "success", "commit": "@SHA@", "version": "v1", "at": AT, **more}


def test_look_passes_the_merge_commit(world: World) -> None:
    world.say(**_success())
    found, why = release.look(world.ctx())
    assert why is None and found is not None and found.commit == world.merge, why


def test_look_rejects_a_commit_that_does_not_hold_the_merge(world: World) -> None:
    other = world.repo.run("commit-tree", world.repo.run("rev-parse", "HEAD^{tree}").strip(), "-m", "rời").strip()
    world.say(**_success(commit=other))
    found, why = release.look(world.ctx())
    assert found is None and why is not None and "không chứa" in why, why
    assert release.reports(world.ctx()) == []


def test_look_rejects_an_unknown_commit(world: World) -> None:
    world.say(**_success(commit="b" * 40))
    found, why = release.look(world.ctx())
    assert found is None and why is not None and "không có" in why, why


def test_a_repeated_report_is_kept_once(world: World) -> None:
    world.say(status="pending")
    release.look(world.ctx())
    release.look(world.ctx())
    assert [r["status"] for r in release.reports(world.ctx())] == ["pending"]


def _statuses(world: World) -> List[str]:
    return [r["status"] for r in release.reports(world.ctx())]


def test_failed_report_that_only_changes_at_is_kept_once(world: World) -> None:
    world.say(**_success(status="failed", at="2026-12-16T08:00:00Z"))
    release.look(world.ctx())
    world.say(**_success(status="failed", at="2026-12-16T08:05:00Z"))
    release.look(world.ctx())
    assert _statuses(world) == ["failed"]


def test_success_that_changes_at_is_kept_again(world: World) -> None:
    world.say(**_success(at="2026-12-16T08:00:00Z"))
    release.look(world.ctx())
    world.say(**_success(at="2026-12-16T09:00:00Z"))
    release.look(world.ctx())
    assert _statuses(world) == ["success", "success"]


def test_failed_then_success_is_two_reports(world: World) -> None:
    world.say(**_success(status="failed"))
    release.look(world.ctx())
    world.say(**_success())
    release.look(world.ctx())
    assert _statuses(world) == ["failed", "success"]


def test_rolled_back_that_only_changes_at_is_kept_once_and_written_once(world: World) -> None:
    world.say(status="rolled-back", at="2026-12-16T08:00:00Z", note="login fails")
    found, _ = release.look(world.ctx())
    assert found is not None and release.record(world.ctx(), found) is None
    written = world.result()
    world.say(status="rolled-back", at="2026-12-16T08:07:00Z", note="login fails")
    release.look(world.ctx())
    assert _statuses(world) == ["rolled-back"] and world.result() == written


def test_record_success_writes_three_fields_and_keeps_the_rest(world: World) -> None:
    world.say(**_success())
    found, _ = release.look(world.ctx())
    assert found is not None
    assert release.record(world.ctx(), found) is None
    assert release.record(world.ctx(), found) is None
    text = world.result()
    assert "- Released version: v1\n" in text and "- Released commit: %s" % world.merge in text, text
    assert text.count("- Released at: %s" % AT) == 1 and text.count("- Released at:") == 1, text
    assert "- Merged by: " in text and "- Rolled back: none" in text


def test_record_rolled_back(world: World) -> None:
    assert release.record(world.ctx(), release.Report("rolled-back", at=AT, note="lỗi đăng nhập")) is None
    assert "- Rolled back: lỗi đăng nhập" in world.result()


@pytest.mark.parametrize("status", ["pending", "failed"])
def test_record_of_no_result_changes_nothing(world: World, status: str) -> None:
    before = world.result()
    assert release.record(world.ctx(), release.Report(status)) is None
    assert world.result() == before
