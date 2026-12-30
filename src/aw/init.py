"""`aw init` (spec SP4a §5.7): the branch `aw/setup` and a first `aw/repo.md` for a person to approve.

What can be found out is filled in (a Python project only, in this slice); the rest is `TODO`, which
keeps the declaration from being approved. An existing file is never written over.
"""

from __future__ import annotations

import fnmatch
import json
import os
import pkgutil
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

import aw
from aw import enginepin
from aw.console import Refused
from aw.declaration import PATH, inside
from aw.formats import declaration as fmt
from aw.formats.read import TODO
from aw.git import Git, GitError
from aw.secrets import scan_secrets
from aw.state import write_atomic
from aw.text import normalise_str

BRANCH = "aw/setup"
WRAPPER_PATH = "aw/aw.py"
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


# lock file -> what installs exactly what it says (yarn 2 and later has a file of settings and another flag)
_NODE_SETUP = (
    ("package-lock.json", "npm ci"),
    ("npm-shrinkwrap.json", "npm ci"),
    ("pnpm-lock.yaml", "pnpm install --frozen-lockfile"),
    ("yarn.lock", "yarn install --frozen-lockfile"),
    ("bun.lock", "bun install --frozen-lockfile"),
    ("bun.lockb", "bun install --frozen-lockfile"),
)
_TEST_ROW = "| implement | test | %s | %s |"


def _setup(root: Path) -> str:
    """How a tree that holds only what git holds gets its dependencies; `none` where the repo does not say."""
    for lock, command in _NODE_SETUP:
        if (root / lock).is_file():
            if lock == "yarn.lock" and (root / ".yarnrc.yml").is_file():
                command = "yarn install --immutable"
            return "- `%s`" % command
    return "none"


def _node_test(root: Path) -> Optional[str]:
    """The row of the test command of a Node project whose runner can write JUnit as it is installed."""
    try:
        package = json.loads((root / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(package, dict):
        return None
    names: Set[str] = set()
    for field in ("dependencies", "devDependencies"):
        found = package.get(field)
        names.update(found if isinstance(found, dict) else ())
    if "vitest" in names:
        return _TEST_ROW % ("`npx vitest run --reporter=junit --outputFile=.aw/junit.xml`", "`.aw/junit.xml`")
    if {"jest", "jest-junit"} <= names:
        return _TEST_ROW % ("`npx jest --reporters=default --reporters=jest-junit`", "`junit.xml`")
    scripts = package.get("scripts")
    if isinstance(scripts, dict) and "node --test" in str(scripts.get("test", "")):
        return _TEST_ROW % ("`node --test --test-reporter=junit --test-reporter-destination=.aw/junit.xml`", "`.aw/junit.xml`")
    return None


def _exists(root: Path, pattern: str) -> bool:
    if pattern.endswith("/**"):
        return any(p.is_file() for p in (root / pattern[:-3]).rglob("*"))
    return (root / pattern).is_file()


def engine_line(archive: Optional[Path] = None) -> str:
    """`<version> sha256:<hex>` of the `.pyz` that runs; `TODO` when running from source."""
    sha = enginepin.running_sha256(archive)
    return TODO if sha is None else "%s sha256:%s" % (aw.__version__, sha)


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
    if has(("pyproject.toml", "setup.py")):
        out.append(
            "dự án Python cài bằng `pip install -e .`: test ở worktree sẽ import mã của checkout đã cài, không phải mã của việc. "
            "Khai `## Worktree setup` để mỗi cây có môi trường riêng (như `python3 -m venv .venv`, `.venv/bin/pip install -e .`) và "
            "gọi test bằng `.venv/bin/python -m pytest`"
        )
    return out


def _agent_commands() -> Dict[str, str]:
    from aw.adapters import claude_agent

    return claude_agent.declared()


def _pull_request(git: Git) -> str:
    from aw.adapters import github

    command = github.declared(git)
    return "none" if command is None else "- Open: `%s`\n- Merge: `%s`" % (command, github.MERGE_COMMAND)


_NO_JUDGE = (
    "không thấy `claude` trong PATH nên `Judge`, `Judge isolated`, `Review` để `none`: mỗi lượt chấm sẽ cần bạn mở một phiên "
    "mới và gõ `/aw-judge`; cài Claude Code CLI rồi khai `python3 aw/aw.py agent claude judge` (`judge-isolated`, `review`) để engine tự gọi"
)


def draft(root: Path) -> str:
    """The text of a first declaration for the repo at `root`."""
    agents = _agent_commands()
    python = _python_files(root)
    known = bool(python) or (root / "package.json").is_file()
    production = "- `src/**`" if known and (root / "src").is_dir() else TODO
    test = _TEST_COMMAND if any(map(_mentions_pytest, python)) else _node_test(root) or _TEST_ROW % (TODO, TODO)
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
        "Worktree setup": _setup(root),
        "Agent commands": "\n".join("- %s: %s" % (name, "`%s`" % agents[name] if name in agents else "none") for name in fmt.AGENT_COMMANDS),
        "Pull request": _pull_request(Git(root)),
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


def wrapper_text() -> str:
    """The wrapper `aw/aw.py` as packed with this engine (the same bytes from source and from the `.pyz`)."""
    data = pkgutil.get_data("aw", "assets/aw_wrapper.py")
    if data is None:
        raise Refused("không tìm thấy bản wrapper nhúng trong engine")
    return data.decode("utf-8")


def _install_wrapper(git: Git) -> str:
    """Write `aw/aw.py` unless there; say what was done."""
    path = inside(git, WRAPPER_PATH)
    text = wrapper_text()
    if path.exists():
        try:
            same = path.read_bytes() == text.encode("utf-8")
        except OSError as e:
            raise Refused("không đọc được %s: %s" % (WRAPPER_PATH, e)) from e
        if same:
            return "%s đã có, giữ nguyên" % WRAPPER_PATH
        return "%s khác bản nhúng trong engine này; giữ nguyên (xoá file rồi chạy lại `aw init` nếu muốn bản nhúng)" % WRAPPER_PATH
    try:
        write_atomic(path, text)
    except OSError as e:
        raise Refused("không ghi được %s: %s" % (WRAPPER_PATH, e)) from e
    return "đã tạo %s" % WRAPPER_PATH


def _wrapper_uncommitted_and_ours(git: Git) -> bool:
    """True when `aw/aw.py` is untracked or changed here and holds exactly the bytes this engine writes."""
    if WRAPPER_PATH not in git.dirty():
        return False
    try:
        return inside(git, WRAPPER_PATH).read_bytes() == wrapper_text().encode("utf-8")
    except OSError:
        return False


def _commit_wrapper(git: Git) -> str:
    """Commit `aw/aw.py` on the setup branch, so the branch carries the wrapper (spec SP4d4 §4).

    Only when the file is the one this engine writes and is not yet committed; a file of the person's
    own is left alone. A failure is said, not raised: the declaration is already written.
    """
    if git.head("HEAD") is None:  # no commit yet: init does not make the first one, it is the person's
        return "chưa commit %s (repo chưa có commit nào): commit tay cùng `%s` trước khi đẩy nhánh" % (WRAPPER_PATH, PATH)
    try:
        git.commit([WRAPPER_PATH], "feat: aw/aw.py, wrapper của aw init")
    except GitError as e:
        return "chưa commit %s (%s): commit tay cùng `%s` trước khi đẩy nhánh" % (WRAPPER_PATH, e, PATH)
    return "đã commit %s (nhánh `%s`)" % (WRAPPER_PATH, BRANCH)


def _install_start_command(git: Git) -> str:
    """Write `.claude/commands/aw-start.md` on the setup branch unless there, and commit it (spec SP5a §5.2)."""
    from aw.adapters import claude

    path = inside(git, claude.START_PATH)
    if path.exists():
        return "%s đã có, giữ nguyên" % claude.START_PATH
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, claude.START_COMMAND)
    except OSError as e:
        raise Refused("không ghi được %s: %s" % (claude.START_PATH, e)) from e
    if git.head("HEAD") is None:
        return "đã tạo %s; chưa commit (repo chưa có commit nào): commit tay cùng `%s`" % (claude.START_PATH, PATH)
    try:
        git.commit([claude.START_PATH], "feat: /aw-start cho Claude Code")
    except GitError as e:
        return "đã tạo %s nhưng chưa commit (%s): commit tay trước khi đẩy nhánh" % (claude.START_PATH, e)
    return "đã commit %s (nhánh `%s`): `/aw-start` cho Claude Code" % (claude.START_PATH, BRANCH)


_FOLDED = "docs/aw/** linguist-generated=true"
_ATTRIBUTES = ".gitattributes"


def _fold_generated(git: Git) -> str:
    """Tell the review page of a pull request to fold the files of the engine, on the setup branch (D-225): one work
    writes a dozen of them, and the change to read is the code."""
    path = inside(git, _ATTRIBUTES)
    by_hand = "thêm dòng `%s` vào %s để PR gập các file của engine" % (_FOLDED, _ATTRIBUTES)
    try:
        old = path.read_bytes().decode("utf-8") if path.exists() else ""
    except (OSError, UnicodeDecodeError):
        return by_hand
    if _FOLDED in old.splitlines():
        return "%s đã gập `docs/aw/**` trong PR, giữ nguyên" % _ATTRIBUTES
    if git.head("HEAD") is None or _ATTRIBUTES in git.dirty():  # nothing of the person's goes into a commit of ours
        return by_hand
    try:
        write_atomic(path, old + ("\n" if old and not old.endswith("\n") else "") + _FOLDED + "\n")
        git.commit([_ATTRIBUTES], "chore: gập docs/aw trong PR")
    except (OSError, GitError) as e:
        return "%s (%s)" % (by_hand, e)
    return "đã commit %s: PR gập các file `docs/aw/**` engine sinh ra" % _ATTRIBUTES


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
    wrapper = _install_wrapper(git)
    if _wrapper_uncommitted_and_ours(git):
        wrapper = _commit_wrapper(git)
    start_command = _install_start_command(git)
    folded = _fold_generated(git)
    from aw.adapters import claude

    return [
        "%s (nhánh `%s`)" % (done, BRANCH),
        wrapper,
        start_command,
        folded,
        *claude.install_home(git),
        "chạy engine ở repo này bằng `python3 aw/aw.py <lệnh>` (lấy đúng bản đã ghim ở `Engine`)",
        "hay làm tay các bước sau. Điền mọi chỗ `TODO` trong %s và sửa chỗ dò chưa đúng" % PATH,
        *hints(git.root),
        *([] if _agent_commands() else [_NO_JUDGE]),
        "muốn `Release: yes`: khai thêm lệnh `release` (stage `deploy`) và `signals` (stage `operate`) trong `## Commands`, `Report` đuôi `.json`",
        "mẫu lệnh `signals` (health check, Prometheus) ở `tools/signals/` của repo engine; cách khai và quy ước ở `docs/guide/signals.md`",
        "kiểm: `aw declaration check` (thêm `--run` để chạy thử lệnh test, e2e)",
        "người duyệt: `aw approve declaration` trong terminal của mình",
        "đẩy nhánh `%s`, mở PR, merge" % BRANCH,
    ]
