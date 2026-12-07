"""The minor findings of the whole-branch review of SP4c2 (M1–M9), one test each."""

from __future__ import annotations

import subprocess
import unicodedata
from pathlib import Path
from typing import Any, Dict

import pytest

from aw import commands, importing, records, sync, target, work
from aw.console import Refused
from aw.git import Git

from .conftest import FakeConsole
from .test_git import commit_files, with_origin
from .test_work import NAME, started


def test_m1_a_target_only_here_is_not_the_target_when_origin_exists(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    item = started(repo)
    repo.run("branch", "chỉ-ở-đây")
    monkeypatch.setattr(target, "name", lambda ctx: "chỉ-ở-đây")
    assert target.ref(commands.build(item)) == "refs/heads/chỉ-ở-đây"  # no origin yet: the local one
    with_origin(repo, tmp_path)
    assert target.ref(commands.build(item)) is None


def test_m3_marker_check(tmp_path: Path) -> None:
    assert sync._MARKER.match("<<<<<<< HEAD") and sync._MARKER.match(">>>>>>> aw/x")
    assert not sync._MARKER.match("=======") and not sync._MARKER.match("Tiêu đề")


def test_m4_import_refuses_a_directory(repo: Git, tmp_path: Path) -> None:
    with pytest.raises(Refused, match="không phải file thường"):
        importing.add(FakeConsole([]), started(repo), "design", tmp_path)


def test_m4_read_all_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    import io

    from aw import console

    monkeypatch.setattr(console, "READ_LIMIT", 10)
    monkeypatch.setattr("sys.stdin", io.StringIO("x" * 50))
    with pytest.raises(Refused, match="dài quá"):
        console.TtyConsole().read_all("")


def test_m7_network_calls_never_ask_ssh(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: Dict[str, Any] = {}
    real = subprocess.run

    def spy(cmd: Any, **kw: Any) -> Any:
        seen.update(kw.get("env") or {})
        return real(cmd, **kw)

    monkeypatch.delenv("GIT_SSH_COMMAND", raising=False)
    monkeypatch.setattr(subprocess, "run", spy)
    repo._spawn((), ("status",), prompt=False)
    assert seen["GIT_SSH_COMMAND"] == "ssh -o BatchMode=yes" and seen["GIT_TERMINAL_PROMPT"] == "0"


def test_m8_odd_branch_names_are_not_fetched(repo: Git, tmp_path: Path) -> None:
    with_origin(repo, tmp_path)
    for bad in ("a:b", "x*", "a..b", "-v", ""):
        assert "không dùng được" in (repo.fetch(bad) or ""), bad


def test_m9_branch_name_in_the_other_unicode_form(repo: Git) -> None:
    name = "phát-hành"
    repo.run("branch", unicodedata.normalize("NFD", name))
    found = work.target_refs(repo, unicodedata.normalize("NFC", name))
    assert [unicodedata.normalize("NFC", r) for r in found] == ["refs/heads/" + name]


def test_m6_a_check_does_not_use_the_network(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with_origin(repo, tmp_path)

    def boom(*a: Any, **k: Any) -> Any:
        raise AssertionError("fetched")

    monkeypatch.setattr(Git, "fetch", boom)
    assert records.pushed(repo, NAME, "delivery-result.md", fetch=False) is False
