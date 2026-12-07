"""`aw init` (spec SP4a §5.7): the branch `aw/setup` and a first `aw/repo.md` for a person to approve.

What can be found out is filled in (a Python project only, in this slice); the rest is `TODO`, which
keeps the declaration from being approved. An existing file is never written over.
"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import zipimport
from pathlib import Path
from typing import List, Optional, Sequence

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


_MANIFESTS = ("package.json", "Cargo.toml", "go.mod", "pom.xml", "build.gradle*", "Gemfile", "composer.json", "*.csproj", "pyproject.toml", "requirements*.txt")
_IAC = ("*.tf", "*.bicep", "docker-compose*.y*ml")
_SKIP = (".git", "node_modules", ".venv", "venv", "target", "vendor", "__pycache__")
_SAMPLES = "docs/samples/security-scans.md"


def _names(root: Path) -> List[str]:
    """The file names under `root` (hidden and vendored folders left out; at most 5000)."""
    out: List[str] = []
    for _, folders, files in os.walk(root):
        folders[:] = [f for f in folders if f not in _SKIP and not f.startswith(".")]
        out += files
        if len(out) > 5000:
            break
    return out


def hints(root: Path) -> List[str]:
    """What the repo seems to have that needs a command in `## Security scans` of the declaration. Said to the person,
    not written into the file: the engine runs no tool of its own (SP4d1); the commands are theirs."""
    names = _names(root)

    def has(patterns: Sequence[str]) -> bool:
        return any(fnmatch.fnmatch(n, p) for n in names for p in patterns)

    out = ["quét bảo mật: khai lệnh cho `sast`, `sca` ở `## Security scans` (`### Group commands`); mẫu ở %s" % _SAMPLES]
    if has(("Dockerfile*",)):
        out.append("có Dockerfile: khai lệnh cho nhóm `container` ở `### Group commands`")
    if has(_IAC):
        out.append("có mã hạ tầng: khai lệnh cho nhóm `iac` ở `### Group commands`")
    if has(_MANIFESTS):
        out.append("có file khai phụ thuộc: khai lệnh `list` và `check` ở `### Dependency commands` (hay tắt `Dependency reputation` kèm lý do)")
    if has(("pyproject.toml", "requirements*.txt")):
        out.append("dự án Python: `aw deplist <file>` liệt kê phụ thuộc trực tiếp, dùng làm lệnh `list`")
    return out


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
        *hints(git.root),
        "kiểm: `aw declaration check` (thêm `--run` để chạy thử lệnh test, e2e)",
        "người duyệt: `aw approve declaration` trong terminal của mình",
        "đẩy nhánh `%s`, mở PR, merge" % BRANCH,
    ]
