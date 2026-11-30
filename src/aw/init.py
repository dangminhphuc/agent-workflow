"""`aw init` (spec SP4a §5.7): the branch `aw/setup` and a first `aw/repo.md` for a person to approve.

What can be found out is filled in (a Python project only, in this slice); the rest is `TODO`, which
keeps the declaration from being approved. An existing file is never written over.
"""

from __future__ import annotations

import hashlib
import zipimport
from pathlib import Path
from typing import List, Optional

import aw
from aw.console import Refused
from aw.declaration import PATH, inside
from aw.formats import declaration as fmt
from aw.formats.read import TODO
from aw.git import Git
from aw.secrets import scan_secrets
from aw.state import write_atomic
from aw.text import normalise_str

BRANCH = "aw/setup"
_TEST_COMMAND = "| implement | test | `python -m pytest --junitxml=.aw/junit.xml` | `.aw/junit.xml` |"
_FENCES = (".github/workflows/**", "pytest.ini", "tox.ini", "mypy.ini", "ruff.toml", ".pre-commit-config.yaml")


def _python_files(root: Path) -> List[Path]:
    found = [root / "pyproject.toml", root / "setup.py", *sorted(root.glob("requirements*.txt"))]
    return [p for p in found if p.is_file()]


def _mentions_pytest(path: Path) -> bool:
    try:
        return b"pytest" in path.read_bytes()
    except OSError:
        return False


def _exists(root: Path, pattern: str) -> bool:
    if pattern.endswith("/**"):
        return any(p.is_file() for p in (root / pattern[:-3]).rglob("*"))
    return (root / pattern).is_file()


def engine_line(archive: Optional[Path] = None) -> str:
    """`<version> sha256:<hex>` of the `.pyz` that runs; `TODO` when running from source."""
    if archive is None:
        loader = getattr(aw, "__loader__", None)
        if not isinstance(loader, zipimport.zipimporter):
            return TODO
        archive = Path(loader.archive)
    return "%s sha256:%s" % (aw.__version__, hashlib.sha256(archive.read_bytes()).hexdigest())


def draft(root: Path) -> str:
    """The text of a first declaration for the repo at `root`."""
    python = _python_files(root)
    production = "- `src/**`" if python and (root / "src").is_dir() else TODO
    test = _TEST_COMMAND if any(map(_mentions_pytest, python)) else "| implement | test | TODO | TODO |"
    fences = [p for p in _FENCES if _exists(root, p)]
    commands = "\n".join(
        [
            "| " + " | ".join(fmt.COMMAND_COLUMNS) + " |",
            "|---|---|---|---|",
            test,
            "| verify | e2e | TODO | none |",
        ]
    )
    sections = {
        "Production code": production,
        "Sensitive code": "none",
        "Fence files": "\n".join("- `%s`" % p for p in fences) or "none",
        "Commands": commands,
        "Agent commands": "\n".join("- %s: none" % name for name in fmt.AGENT_COMMANDS),
        "Limits": "\n".join("- %s: default (%s)" % pair for pair in fmt.LIMITS.items()),
        "Inline suppressions": "default",
        "PII masking": "default",
        "Security scans": "default",
        "Security catalogue": "default",
        "Signature": "- Required: no",
    }
    head = "# %s\n- Format: %s\n- Engine: %s" % (fmt.DECLARATION.title, fmt.FORMAT, engine_line())
    parts = ["## %s\n%s" % (name, sections.get(name, "none")) for name in fmt.SECTIONS]
    return normalise_str("\n\n".join([head, *parts]))


def _switch_branch(git: Git) -> None:
    # the name of the branch, born or not; empty on a detached HEAD
    current = git.run("branch", "--show-current").strip()
    if current.startswith("aw/") and current != BRANCH:
        raise Refused(
            "đang ở nhánh `%s` của một việc; `aw init` cài cho cả repo, hãy chạy ở nhánh khác (như nhánh đích)" % current
        )
    if git.head("HEAD") is None:  # no commit yet: only the name of the branch to be born changes
        git.run("symbolic-ref", "HEAD", "refs/heads/" + BRANCH)
    elif git.run("rev-parse", "--symbolic-full-name", "HEAD").strip() != "refs/heads/" + BRANCH:
        new = [] if git.head("refs/heads/" + BRANCH) is not None else ["-b"]
        git.run("checkout", "--quiet", *new, BRANCH, "--")


def run(git: Git) -> List[str]:
    """Set the repo up; what the person has left to do."""
    _switch_branch(git)
    git.exclude(".aw/")
    path = inside(git, PATH)
    if path.exists():
        done = "%s đã có, giữ nguyên" % PATH
    else:
        text = draft(git.root)
        hits = scan_secrets(text)
        if hits:
            raise Refused("không ghi %s: có secret (%s)" % (PATH, ", ".join(sorted({h.kind for h in hits}))))
        try:
            write_atomic(path, text)
        except OSError as e:
            raise Refused("không ghi được %s: %s" % (PATH, e)) from e
        done = "đã tạo %s" % PATH
    return [
        "%s (nhánh `%s`)" % (done, BRANCH),
        "điền mọi chỗ `TODO` trong %s và sửa chỗ dò chưa đúng" % PATH,
        "kiểm: `aw declaration check` (thêm `--run` để chạy thử lệnh test, e2e)",
        "người duyệt: `aw approve declaration` trong terminal của mình",
        "đẩy nhánh `%s`, mở PR, merge" % BRANCH,
    ]
