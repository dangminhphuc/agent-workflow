"""`tools/bump.py`: the version of the engine, in every file that says it (spec SP27 §6)."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import pytest

from .test_release_scripts import load

REPO = Path(__file__).resolve().parents[2]
OLD, NEW = "2.0.0.dev16", "2027.01.1"


def files(root: Path) -> Dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    for rel in load("bump").FILES:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"truoc %s, sau v%s\n" % (OLD.encode(), OLD.encode()))
    (tmp_path / "src/aw/__init__.py").write_bytes(b'"""aw."""\n\n__version__ = "%s"\n' % OLD.encode())
    (tmp_path / "aw").mkdir()
    (tmp_path / "aw/repo.md").write_bytes(b"- Engine: %s sha256:00\n" % OLD.encode())
    return tmp_path


def test_every_file_gets_the_new_version_and_the_pin_is_left(tree: Path) -> None:
    bump = load("bump")
    pin = (tree / "aw/repo.md").read_bytes()
    assert bump.bump(tree, NEW) == list(bump.FILES) and len(bump.FILES) == 5
    after = files(tree)
    assert after.pop("aw/repo.md") == pin
    assert all(OLD.encode() not in data and NEW.encode() in data for data in after.values())
    assert after["README.md"] == b"truoc 2027.01.1, sau v2027.01.1\n"


@pytest.mark.parametrize("rel", ["pyproject.toml", "README.md"])
def test_a_file_without_the_old_version_stops_before_any_is_written(tree: Path, rel: str) -> None:
    (tree / rel).write_bytes(b"khong co\n")
    before = files(tree)
    with pytest.raises(SystemExit, match=rel):
        load("bump").bump(tree, NEW)
    assert files(tree) == before


def test_a_longer_version_is_not_the_old_one(tree: Path) -> None:
    """`2027.01.1` is the start of `2027.01.10`: a file that says only the longer one does not say the old one."""
    bump = load("bump")
    bump.bump(tree, NEW)
    (tree / "README.md").write_bytes(b"ban 2027.01.10\n")
    with pytest.raises(SystemExit, match="README.md"):
        bump.bump(tree, "2027.01.2")


@pytest.mark.parametrize("wrong", ["", "v2027.01.1", "2027.1.1", "2027.13.1", "2027.00.1", "2027.01.0", "2027.01.01", "2027.01", "2.0.0", "2027.01.1\n"])
def test_a_version_of_another_shape_is_refused(tree: Path, wrong: str) -> None:
    before = files(tree)
    with pytest.raises(SystemExit, match="YYYY.MM.N"):
        load("bump").bump(tree, wrong)
    assert files(tree) == before


def test_the_files_of_this_repo_all_say_the_version(tmp_path: Path) -> None:
    """What the release workflow will do to this very commit."""
    bump = load("bump")
    for rel in bump.FILES:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((REPO / rel).read_bytes())
    assert bump.bump(tmp_path, "2099.12.7") == list(bump.FILES)
    left = [rel for rel, data in files(tmp_path).items() if bump.version_of(REPO).encode() in data]
    assert left == []


def test_the_command(tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bump = load("bump")
    assert bump.main([NEW], root=tree) == 0 and "pyproject.toml" in capsys.readouterr().out
    assert bump.main([], root=tree) == 2
