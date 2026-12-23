"""The install guide (`docs/guide/cai-dat-va-loi.md`) against the real wrapper and the built `.pyz` (spec SP9 §5)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict

import pytest

from .conftest import init_repo
from .guide_helpers import REPO, error_messages, make_release, make_repo, runnable_blocks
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


GUIDE = REPO / "docs" / "guide" / "cai-dat-va-loi.md"
# printed by `aw next`, not by the wrapper: tested in test_engine_message_is_what_aw_next_prints below
ENGINE_ROW = "không có lời khai ở điểm xuất phát"
VERSION = "2.0.0.dev10"


def _sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def _wrapper_env(cache: Path, base: str) -> Dict[str, str]:
    env = dict(os.environ)
    env["AW_CACHE"] = str(cache)
    env["AW_RELEASE_BASE"] = base
    return env


def _release_base(root: Path) -> str:
    return "file://" + str(root).replace(os.sep, "/")


def test_every_error_in_the_table_is_what_the_wrapper_prints(pyz: Path, tmp_path: Path) -> None:
    real_sha = _sha(pyz)
    release = make_release(tmp_path / "rel", pyz, VERSION)
    scenarios = {
        # no `- Engine:` line at all
        "aw.py: aw/repo.md không có dòng": (None, release),
        # the line is there but says TODO
        "ở aw/repo.md chưa khai hay sai dạng": ("TODO", release),
        # the release's bytes are not the pinned ones
        "khác bản đã ghim": ("%s sha256:%s" % (VERSION, "0" * 64), release),
        # no network to the release and nothing cached
        "không tải được": ("%s sha256:%s" % (VERSION, real_sha), tmp_path / "missing"),
    }
    assert sorted(error_messages(GUIDE.read_text(encoding="utf-8"))) == sorted(list(scenarios) + [ENGINE_ROW])
    for index, (quoted, (pin, base)) in enumerate(scenarios.items()):
        repo = make_repo(tmp_path / ("repo%d" % index), pin)
        cache = tmp_path / ("cache%d" % index)
        proc = run_python(
            [str(repo / "aw" / "aw.py"), "--version"],
            cwd=repo,
            env=_wrapper_env(cache, _release_base(base)),
        )
        assert proc.returncode == 1, (quoted, proc.stdout, proc.stderr)
        assert quoted in proc.stderr, (quoted, proc.stderr)
        if quoted == "không tải được":
            assert "AW_CACHE" in proc.stderr, proc.stderr


def test_guide_commands_run_and_work_from_a_subfolder(pyz: Path, tmp_path: Path) -> None:
    from aw import __version__

    assert __version__ == VERSION
    release = make_release(tmp_path / "rel", pyz, VERSION)
    repo = make_repo(tmp_path / "repo", "%s sha256:%s" % (VERSION, _sha(pyz)))
    shutil.copyfile(str(pyz), str(repo / "aw.pyz"))
    (repo / "aw.pyz.sha256").write_text("%s  aw.pyz\n" % _sha(pyz), encoding="utf-8")
    env = _wrapper_env(tmp_path / "cache", _release_base(release))
    blocks = runnable_blocks(GUIDE.read_text(encoding="utf-8"))
    assert blocks, "trang không có khối lệnh bash nào để chạy"
    for block in blocks:
        proc = subprocess.run(["bash", "-e", "-c", block], cwd=str(repo), env=env, capture_output=True, text=True)
        assert proc.returncode == 0, (block, proc.stdout, proc.stderr)
    sub = subprocess.run(
        [sys.executable, "aw.py", "--version"], cwd=str(repo / "aw"), env=env, capture_output=True, text=True
    )
    assert sub.returncode == 0, sub.stderr
    assert VERSION in sub.stdout


def test_damaged_cache_file_is_replaced_not_run(pyz: Path, tmp_path: Path) -> None:
    release = make_release(tmp_path / "rel", pyz, VERSION)
    repo = make_repo(tmp_path / "repo", "%s sha256:%s" % (VERSION, _sha(pyz)))
    cache = tmp_path / "cache"
    cache.mkdir()
    damaged = cache / ("aw-%s-%s.pyz" % (VERSION, _sha(pyz)))
    damaged.write_bytes(b"khong phai aw")
    proc = run_python([str(repo / "aw" / "aw.py"), "--version"], cwd=repo, env=_wrapper_env(cache, _release_base(release)))
    assert proc.returncode == 0, proc.stderr
    assert VERSION in proc.stdout
    assert damaged.read_bytes() == pyz.read_bytes()


def _install_section(md: str) -> str:
    start = md.index("## Cài đặt")
    return md[start : md.index("## Dự phòng", start)]


def test_install_section_tells_to_fill_the_todo_rows() -> None:
    # `aw init` leaves TODO rows in aw/repo.md; the page must say so, or the person stops at the approval
    assert "TODO" in _install_section(GUIDE.read_text(encoding="utf-8"))


def test_engine_message_is_what_aw_next_prints(pyz: Path, tmp_path: Path) -> None:
    # the state after `aw init`: setup branch merged, work started, declaration not approved on the target
    repo = init_repo(tmp_path / "repo")
    (repo.root / "README.md").write_text("x\n", encoding="utf-8")
    repo.run("add", "README.md")
    repo.run("commit", "-q", "-m", "first")
    release = make_release(tmp_path / "rel", pyz, VERSION)
    env = _wrapper_env(tmp_path / "cache", _release_base(release))
    assert run_python([str(pyz), "init"], cwd=repo.root, isolated=True).returncode == 0
    repo.run("checkout", "-q", "main")
    repo.run("merge", "-q", "aw/setup")
    started = run_python([str(pyz), "start", "2026-12-20-demo", "--target", "main"], cwd=repo.root, isolated=True)
    assert started.returncode == 0, started.stderr
    worktree = tmp_path / "repo.aw" / "2026-12-20-demo"
    proc = run_python([str(repo.root / "aw" / "aw.py"), "next"], cwd=worktree, env=env)
    assert proc.returncode == 0, proc.stderr
    assert ENGINE_ROW in proc.stdout + proc.stderr, proc.stdout + proc.stderr


def test_aw_init_fills_the_engine_line_with_this_pyz(pyz: Path, tmp_path: Path) -> None:
    # the install page tells the person to fill TODO rows, not the Engine line, because init already set it
    repo = init_repo(tmp_path / "repo")
    assert run_python([str(pyz), "init"], cwd=repo.root, isolated=True).returncode == 0
    lines = (repo.root / "aw" / "repo.md").read_text(encoding="utf-8").splitlines()
    assert "- Engine: %s sha256:%s" % (VERSION, _sha(pyz)) in lines


def test_cache_dir_follows_xdg_when_aw_cache_is_unset(pyz: Path, tmp_path: Path) -> None:
    # the guide says the cache is $AW_CACHE, else $XDG_CACHE_HOME/aw, else ~/.cache/aw
    release = make_release(tmp_path / "rel", pyz, VERSION)
    repo = make_repo(tmp_path / "repo", "%s sha256:%s" % (VERSION, _sha(pyz)))
    xdg = tmp_path / "xdg"
    (xdg / "aw").mkdir(parents=True)
    cached = xdg / "aw" / ("aw-%s-%s.pyz" % (VERSION, _sha(pyz)))
    shutil.copyfile(str(pyz), str(cached))
    env = dict(os.environ, XDG_CACHE_HOME=str(xdg), AW_RELEASE_BASE="file:///nonexistent")
    env.pop("AW_CACHE", None)
    proc = run_python([str(repo / "aw" / "aw.py"), "--version"], cwd=repo, env=env)
    assert proc.returncode == 0, proc.stderr
    assert VERSION in proc.stdout


def test_guide_names_the_cache_order() -> None:
    assert "XDG_CACHE_HOME" in GUIDE.read_text(encoding="utf-8")


def test_user_guides_cite_no_decision_numbers() -> None:
    # D-187 mục 3: pages for people who use aw do not cite docs/decisions.md numbers
    pattern = re.compile(r"\bD-\d+")
    offenders = {
        page.name: pattern.findall(page.read_text(encoding="utf-8"))
        for page in sorted((REPO / "docs" / "guide").glob("*.md"))
    }
    assert {name: found for name, found in offenders.items() if found} == {}
