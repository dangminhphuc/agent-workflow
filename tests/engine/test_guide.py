"""The install guide (`docs/guide/cai-dat-va-loi.md`) against the real wrapper and the built `.pyz` (spec SP9 §5)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from .conftest import init_repo
from .guide_helpers import REPO, error_messages, runnable_blocks
from .test_build import build, run_python


def test_runnable_blocks_only_bash() -> None:
    md = "```text\nx\n```\n```bash\npython3 aw/aw.py --version\n```\n"
    assert runnable_blocks(md) == ["python3 aw/aw.py --version\n"]


def test_error_messages_come_from_the_table() -> None:
    md = "## Lỗi thường gặp\n\n| Thông báo | Việc cần làm |\n|---|---|\n| `aw.py: không đọc được x` | … |\n"
    assert error_messages(md) == ["aw.py: không đọc được x"]


WRAPPER = REPO / "src" / "aw" / "assets" / "aw_wrapper.py"


@pytest.fixture(scope="module")
def pyz(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The `.pyz` the guide runs: `AW_PYZ`, else one built here by `tools/build.py`."""
    given = os.environ.get("AW_PYZ")
    if given:
        assert Path(given).is_file(), "AW_PYZ không trỏ tới file: %s" % given
        return Path(given).resolve()
    return build(tmp_path_factory.mktemp("guide pyz") / "aw.pyz")


def test_aw_init_writes_the_wrapper_byte_for_byte(pyz: Path, tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "repo")
    proc = run_python([str(pyz), "init"], cwd=repo.root, isolated=True)
    assert proc.returncode == 0, proc.stderr
    written = (repo.root / "aw" / "aw.py").read_bytes()
    assert written == WRAPPER.read_bytes()

    again = run_python([str(pyz), "init"], cwd=repo.root, isolated=True)
    assert again.returncode == 0, again.stderr
    assert (repo.root / "aw" / "aw.py").read_bytes() == written


def test_aw_init_never_overwrites_a_different_wrapper(pyz: Path, tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "repo")
    (repo.root / "aw").mkdir()
    (repo.root / "aw" / "aw.py").write_text("print('của người khác')\n", encoding="utf-8")
    proc = run_python([str(pyz), "init"], cwd=repo.root, isolated=True)
    assert "giữ nguyên" in proc.stdout
    assert (repo.root / "aw" / "aw.py").read_text(encoding="utf-8") == "print('của người khác')\n"
