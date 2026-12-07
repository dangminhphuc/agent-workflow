"""`aw import` and `aw start --from` (SP4c2 Task 10)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aw import importing, loop, packages
from aw import commands, work
from aw.console import Refused
from aw.git import Git

from .conftest import FakeConsole
from .test_git import commit_files
from .test_people import Work, at_verify, yes  # noqa: F401
from .test_work import NAME, started

TOKEN = "ghp_" + "a1B2c3D4e5" * 4


def put(tmp_path: Path, data: bytes = "# Yêu cầu\n\nKhoá sau 5 lần.\r\n".encode("utf-8")) -> Path:
    path = tmp_path / "tài liệu.md"
    path.write_bytes(data)
    return path


def test_import_requirements_lands_in_imports(repo: Git, tmp_path: Path) -> None:
    item = started(repo)
    said = importing.add(FakeConsole([]), item, "requirements", put(tmp_path))
    assert "imports/requirements.md" in said
    assert item.read("imports/requirements.md") == "# Yêu cầu\n\nKhoá sau 5 lần.\n"
    assert item.git.dirty() == []


@pytest.mark.parametrize("artifact", ["review-report", "change", "work-item", "delivery", "evidence", "approvals", "state", "lạ"])
def test_import_refused_artifacts(repo: Git, tmp_path: Path, artifact: str) -> None:
    with pytest.raises(Refused, match="không nhập"):
        importing.add(FakeConsole([]), started(repo), artifact, put(tmp_path))


def test_import_review_report_refused(repo: Git, tmp_path: Path) -> None:
    with pytest.raises(Refused, match="máy dựng"):
        importing.add(FakeConsole([]), started(repo), "review-report", put(tmp_path))


def test_import_change_points_to_start_from(repo: Git, tmp_path: Path) -> None:
    with pytest.raises(Refused, match="--from"):
        importing.add(FakeConsole([]), started(repo), "change", put(tmp_path))


def test_import_existing_artifact_refused(at_verify: Work, tmp_path: Path) -> None:
    with pytest.raises(Refused, match="đã có bản lưu"):
        importing.add(FakeConsole([]), at_verify.work, "requirements", put(tmp_path))


def test_import_done_stage_refused(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loop, "current_stage", lambda factory: "verify")
    with pytest.raises(Refused, match="đã xong"):
        importing.add(FakeConsole([]), started(repo), "requirements", put(tmp_path))


def test_import_secret_refused(repo: Git, tmp_path: Path) -> None:
    item = started(repo)
    with pytest.raises(Refused, match="secret") as caught:
        importing.add(FakeConsole([]), item, "requirements", put(tmp_path, ("token %s\n" % TOKEN).encode("utf-8")))
    assert TOKEN not in str(caught.value) and item.read("imports/requirements.md") is None


def test_import_not_utf8_refused(repo: Git, tmp_path: Path) -> None:
    with pytest.raises(Refused, match="UTF-8"):
        importing.add(FakeConsole([]), started(repo), "design", put(tmp_path, b"\xff\xfe\x00bad"))


def test_import_too_big_refused(repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importing, "IMPORT_LIMIT", 10)
    with pytest.raises(Refused, match="quá"):
        importing.add(FakeConsole([]), started(repo), "design", put(tmp_path))


def test_agent_package_points_to_import(repo: Git, tmp_path: Path) -> None:
    item = started(repo)
    importing.add(FakeConsole([]), item, "requirements", put(tmp_path))
    ctx = commands.build(item)
    step = loop.Step("require", "work", [], "x")
    assert "imports/requirements.md" in packages.work(ctx, step)


def test_start_from_branch_base_is_fork_point(repo: Git) -> None:
    fork = repo.head("main")
    repo.run("checkout", "-q", "-b", "việc-dở")
    commit_files(repo, {"dở.py": b"x = 1\n"}, "làm dở")
    repo.run("checkout", "-q", "main")
    commit_files(repo, {"đích.txt": b"y\n"}, "đích đi tiếp")
    tree = Git(work.start(repo, NAME, "main", "việc-dở"))
    assert tree.run("ls-tree", "-r", "--name-only", "HEAD").count("dở.py") == 1
    assert work.current(tree).state().proposed_base == fork


def test_start_from_missing_branch_refused(repo: Git) -> None:
    with pytest.raises(Refused, match="--from"):
        work.start(repo, NAME, "main", "không-có")
    assert repo.branches("aw/*") == []


def test_import_is_not_tampering(repo: Git, tmp_path: Path) -> None:
    from aw.store import tampered

    item = started(repo)
    importing.add(FakeConsole([]), item, "requirements", put(tmp_path))
    assert tampered(item) == []
