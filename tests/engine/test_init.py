"""`aw init` (spec SP4a §5.7)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Dict

import pytest

import aw
from aw import declaration, init
from aw.adapters import claude_agent, github
from aw.cli import main
from aw.console import Refused
from aw.declaration import approve, parse_declaration
from aw.formats.declaration import SECTIONS
from aw.git import Git
from aw.secrets import scan_secrets

from .conftest import FakeConsole, init_repo
from .test_build import pyz, run_python  # noqa: F401  (the built archive)


@pytest.fixture(autouse=True)
def no_claude(monkeypatch: pytest.MonkeyPatch) -> None:
    """The machine that runs the tests may have Claude Code; a test that wants it says so."""
    monkeypatch.setattr(claude_agent, "declared", lambda: {})


def read(git: Git) -> str:
    return (git.root / "aw" / "repo.md").read_text(encoding="utf-8")


def put(git: Git, rel: str, content: str = "x\n") -> None:
    path = git.root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def branch(git: Git) -> str:
    return git.run("symbolic-ref", "HEAD").strip()


def test_init_detects_pytest_and_never_overwrites(repo: Git) -> None:
    put(repo, "pyproject.toml", "[tool.pytest.ini_options]\n")
    put(repo, "src/a.py")
    put(repo, ".github/workflows/ci.yml")
    put(repo, "mypy.ini")
    todo = init.run(repo)
    text = read(repo)
    assert branch(repo) == "refs/heads/aw/setup"
    assert "## Production code\n- `src/**`\n" in text
    assert "| implement | test | `python -m pytest --junitxml=.aw/junit.xml` | `.aw/junit.xml` |" in text
    assert "## Fence files\n- `.github/workflows/**`\n- `mypy.ini`\n" in text
    assert "- Engine: TODO" in text
    assert all("## %s\n" % name in text for name in SECTIONS)
    assert ".aw/" in (repo.root / ".git" / "info" / "exclude").read_text(encoding="utf-8").splitlines()
    assert any("aw approve declaration" in line for line in todo)
    assert any("docs/guide/signals.md" in line and "tools/signals/" in line for line in todo)  # SP6b: sample `signals` commands
    put(repo, "aw/repo.md", "của người\n")
    assert any("giữ nguyên" in line for line in init.run(repo))
    assert read(repo) == "của người\n" and branch(repo) == "refs/heads/aw/setup"


def test_init_output_only_misses_the_todos(repo: Git) -> None:
    put(repo, "requirements-dev.txt", "pytest\n")
    init.run(repo)
    found, problems = parse_declaration(read(repo))
    assert found is None
    lines = read(repo).split("\n")
    assert problems and all("TODO" in lines[p.line - 1] and "TODO" in p.message for p in problems), problems
    filled = read(repo).replace("Engine: TODO", "Engine: %s sha256:%s" % (aw.__version__, "1" * 64))
    filled = filled.replace("## Production code\nTODO", "## Production code\nnone")
    filled = filled.replace("| verify | e2e | TODO | none |", "| verify | e2e | `make e2e` | none |")
    assert parse_declaration(filled)[0] is not None, parse_declaration(filled)[1]
    assert scan_secrets(filled) == []


def test_init_output_with_todo_cannot_be_approved(repo: Git) -> None:
    init.run(repo)
    console = FakeConsole(["yes"])
    with pytest.raises(Refused, match="TODO"):
        approve(console, repo)
    assert console.output == [] and not (repo.root / "docs").exists()


@pytest.mark.parametrize(
    "files, setup",
    [
        ({"package-lock.json": "{}"}, "- `npm ci`"),
        ({"pnpm-lock.yaml": "x"}, "- `pnpm install --frozen-lockfile`"),
        ({"yarn.lock": "x"}, "- `yarn install --frozen-lockfile`"),
        ({"yarn.lock": "x", ".yarnrc.yml": "x"}, "- `yarn install --immutable`"),
        ({"bun.lock": "x"}, "- `bun install --frozen-lockfile`"),
        ({}, "none"),
    ],
)
def test_init_says_how_a_node_tree_is_prepared(repo: Git, files: Dict[str, str], setup: str) -> None:
    put(repo, "package.json", "{}")
    for rel, text in files.items():
        put(repo, rel, text)
    init.run(repo)
    assert "## Worktree setup\n%s\n\n" % setup in read(repo)


@pytest.mark.parametrize(
    "package, row",
    [
        ({"devDependencies": {"vitest": "3"}}, "`npx vitest run --reporter=junit --outputFile=.aw/junit.xml` | `.aw/junit.xml`"),
        ({"devDependencies": {"jest": "30", "jest-junit": "16"}}, "`npx jest --reporters=default --reporters=jest-junit` | `junit.xml`"),
        ({"scripts": {"test": "node --test"}}, "`node --test --test-reporter=junit --test-reporter-destination=.aw/junit.xml` | `.aw/junit.xml`"),
        ({"devDependencies": {"jest": "30"}}, "TODO | TODO"),
        ({"devDependencies": ["lạ"], "scripts": 3}, "TODO | TODO"),
    ],
)
def test_init_detects_the_tests_of_a_node_project(repo: Git, package: object, row: str) -> None:
    put(repo, "package.json", json.dumps(package))
    put(repo, "src/a.ts")
    init.run(repo)
    assert "| implement | test | %s |\n" % row in read(repo) and "## Production code\n- `src/**`\n" in read(repo)


def test_init_warns_a_python_repo_installed_in_place(repo: Git) -> None:
    put(repo, "pyproject.toml", "[project]\nname = 'x'\n")
    assert any("pip install -e" in line and "Worktree setup" in line for line in init.run(repo))


def test_init_folds_what_the_engine_writes_out_of_a_pull_request(repo: Git) -> None:  # D-225: `docs/aw` is many files
    put(repo, ".gitattributes", "*.png binary")
    repo.commit([".gitattributes"], "của người")
    assert any(".gitattributes" in line for line in init.run(repo))
    text = (repo.root / ".gitattributes").read_text(encoding="utf-8")
    assert text == "*.png binary\ndocs/aw/** linguist-generated=true\n"
    assert (repo.show("HEAD", ".gitattributes") or b"").decode("utf-8") == text and ".gitattributes" not in repo.dirty()
    head = repo.head("HEAD")
    init.run(repo)
    assert repo.head("HEAD") == head and (repo.root / ".gitattributes").read_text(encoding="utf-8") == text


def test_init_does_not_commit_the_changes_of_the_person_to_gitattributes(repo: Git) -> None:
    put(repo, ".gitattributes", "*.png binary\n")
    repo.commit([".gitattributes"], "của người")
    put(repo, ".gitattributes", "*.png binary\n*.jpg binary\n")
    lines = init.run(repo)
    assert (repo.root / ".gitattributes").read_text(encoding="utf-8") == "*.png binary\n*.jpg binary\n"
    assert any(".gitattributes" in line and "linguist-generated" in line for line in lines), lines


def test_init_declares_claude_as_the_judge_where_there_is_one(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    said = init.run(repo)
    assert "- Judge: none\n- Judge isolated: none\n- Review: none\n" in read(repo)
    assert any("Judge" in line and "/aw-judge" in line for line in said), said
    (repo.root / "aw" / "repo.md").unlink()
    monkeypatch.setattr(claude_agent, "declared", lambda: {"Judge": "python3 aw/aw.py agent claude judge", "Review": "python3 aw/aw.py agent claude review"})
    said = init.run(repo)
    text = read(repo)
    assert "- Judge: `python3 aw/aw.py agent claude judge`\n- Judge isolated: none\n- Review: `python3 aw/aw.py agent claude review`\n" in text
    assert not any("/aw-judge" in line for line in said), said
    assert all("TODO" in p.message for p in parse_declaration(text)[1])


def test_init_without_python(repo: Git) -> None:
    put(repo, "src/main.go")
    init.run(repo)
    text = read(repo)
    assert "## Production code\nTODO\n" in text and "| implement | test | TODO | TODO |" in text
    assert "## Fence files\nnone\n" in text


def test_init_on_a_repo_without_commits_then_approve(tmp_path: Path) -> None:
    git = init_repo(tmp_path / "dự án mới")
    init.run(git)
    assert branch(git) == "refs/heads/aw/setup" and git.head("HEAD") is None
    filled = read(git).replace("Engine: TODO", "Engine: %s sha256:%s" % (aw.__version__, "1" * 64))
    filled = filled.replace("## Production code\nTODO", "## Production code\nnone").replace("| TODO | TODO |", "| `t` | `r.xml` |")
    put(git, "aw/repo.md", filled.replace("| TODO | none |", "| `e` | none |"))
    approve(FakeConsole(["yes"]), git)
    assert declaration.load_at(git, "aw/setup", []).unapproved_parts == []


def test_init_switches_to_an_existing_setup_branch(repo: Git) -> None:
    init.run(repo)
    repo.run("checkout", "-q", "main")
    init.run(repo)
    assert branch(repo) == "refs/heads/aw/setup"


@pytest.mark.parametrize("unborn", [False, True])
def test_init_refuses_on_a_work_branch(tmp_path: Path, unborn: bool) -> None:
    git = init_repo(tmp_path / "r")
    if not unborn:
        put(git, "README.md")
        git.commit(["README.md"], "i")
        git.run("checkout", "-q", "-b", "aw/2026-11-30-viec")
    else:
        git.run("symbolic-ref", "HEAD", "refs/heads/aw/2026-11-30-viec")
    with pytest.raises(Refused, match="aw/2026-11-30-viec"):
        init.run(git)
    assert branch(git) == "refs/heads/aw/2026-11-30-viec" and not (git.root / "aw").exists()


def test_init_refuses_a_symlinked_directory(repo: Git, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (repo.root / "aw").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("không tạo được symlink")
    with pytest.raises(Refused, match="symlink"):
        init.run(repo)
    assert list(outside.iterdir()) == []


def test_cli_init(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    put(repo, "lib/x.py")
    monkeypatch.chdir(repo.root / "lib")
    console = FakeConsole([], interactive=False)
    assert main(["init"], console) == 0
    assert read(repo).startswith("# Repository declaration\n") and console.output


def test_engine_line_from_pyz(pyz: Path, repo: Git) -> None:  # noqa: F811
    code = "import sys; sys.path.insert(0, sys.argv[1]); from aw.cli import main; sys.exit(main(['init']))"
    out = run_python(["-c", code, str(pyz)], cwd=repo.root, isolated=True)
    assert out.returncode == 0, out.stderr
    expected = "- Engine: %s sha256:%s" % (aw.__version__, hashlib.sha256(pyz.read_bytes()).hexdigest())
    assert expected in read(repo)


def test_init_hints_at_the_commands_a_repo_still_has_to_declare(repo: Git) -> None:
    put(repo, "Dockerfile", "FROM scratch\n")
    put(repo, "infra/main.tf", "x\n")
    put(repo, "package.json", "{}\n")
    out = "\n".join(init.run(repo))
    assert "container" in out and "iac" in out and "`list`" in out and "docs/samples/security-scans.md" in out
    assert "aw deplist" not in out  # that lister reads Python projects only


def test_init_names_the_python_lister_for_a_python_repo(repo: Git) -> None:
    put(repo, "pyproject.toml", "[project]\n")
    assert "aw deplist" in "\n".join(init.run(repo))


def test_init_has_no_hint_for_what_the_repo_does_not_have(repo: Git) -> None:
    out = "\n".join(init.run(repo))
    assert "container" not in out and "iac" not in out and "`list`" not in out
    assert "Security scans" in out  # the one line that says where sast, sca and the reputation are declared


def test_init_writes_the_wrapper_byte_identical(repo: Git) -> None:
    init.run(repo)
    assert (repo.root / "aw" / "aw.py").read_bytes() == init.wrapper_text().encode("utf-8")


def test_init_twice_leaves_the_wrapper_unchanged(repo: Git) -> None:
    init.run(repo)
    before = (repo.root / "aw" / "aw.py").read_bytes()
    lines = init.run(repo)
    assert (repo.root / "aw" / "aw.py").read_bytes() == before
    assert any("aw/aw.py" in line and "giữ nguyên" in line for line in lines)


def test_init_reports_but_keeps_a_different_wrapper(repo: Git) -> None:
    put(repo, "aw/aw.py", "# của người\n")
    lines = init.run(repo)
    assert (repo.root / "aw" / "aw.py").read_text(encoding="utf-8") == "# của người\n"
    assert any("aw/aw.py" in line and "khác bản nhúng" in line for line in lines)


def test_init_tells_how_to_run_the_wrapper(repo: Git) -> None:
    assert any("python3 aw/aw.py" in line for line in init.run(repo))


def test_init_wrapper_from_pyz_matches_source(pyz: Path, repo: Git) -> None:  # noqa: F811
    code = "import sys; sys.path.insert(0, sys.argv[1]); from aw.cli import main; sys.exit(main(['init']))"
    out = run_python(["-c", code, str(pyz)], cwd=repo.root, isolated=True)
    assert out.returncode == 0, out.stderr
    source = Path(init.__file__).parent / "assets" / "aw_wrapper.py"
    assert (repo.root / "aw" / "aw.py").read_bytes() == source.read_bytes()


def test_init_commits_the_wrapper_on_the_setup_branch(repo: Git) -> None:
    lines = init.run(repo)
    assert any("đã commit aw/aw.py" in line for line in lines)
    assert repo.run("ls-files", "aw/aw.py").strip() == "aw/aw.py"
    assert "aw/aw.py" not in repo.dirty()
    assert "aw/repo.md" in repo.dirty()  # the declaration is for the person to approve, not committed by init


def test_init_twice_does_not_commit_the_wrapper_again(repo: Git) -> None:
    init.run(repo)
    head = repo.head("HEAD")
    init.run(repo)
    assert repo.head("HEAD") == head


def test_init_leaves_a_different_wrapper_uncommitted(repo: Git) -> None:
    put(repo, "aw/aw.py", "# của người\n")
    lines = init.run(repo)
    assert repo.run("ls-files", "aw/aw.py").strip() == ""
    assert not any("đã commit aw/aw.py" in line for line in lines)


def test_init_on_unborn_repo_says_what_happened_to_the_wrapper(tmp_path: Path) -> None:
    git = init_repo(tmp_path / "dự án mới")
    lines = init.run(git)
    said = [line for line in lines if "aw/aw.py" in line and ("đã commit" in line or "chưa commit" in line)]
    assert len(said) == 1 and "chưa commit" in said[0]  # init does not make the first commit
    assert git.head("HEAD") is None


def test_init_says_what_a_release_needs(repo: Git) -> None:
    said = [line for line in init.run(repo) if "Release: yes" in line]
    assert len(said) == 1 and "`release`" in said[0] and "`signals`" in said[0], said


def test_init_declares_the_pull_request_where_it_can(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    here = {"gh": "/usr/bin/gh"}
    monkeypatch.setattr(github, "find_program", lambda root, name: here.get(name))
    assert "## Pull request\nnone\n" in init.draft(repo.root)  # no `origin`
    repo.run("remote", "add", "origin", "git@github.com:acme/shop.git")
    line = "## Pull request\n- Open: `python3 aw/aw.py forge github`\n- Merge: `python3 aw/aw.py forge github-merge`\n"
    text = init.draft(repo.root)
    assert line in text
    here.clear()
    assert "## Pull request\nnone\n" in init.draft(repo.root)
    filled = text.replace("- Engine: TODO", "- Engine: %s sha256:%s" % (aw.__version__, "a" * 64)).replace("| verify | e2e | TODO | none |", "| verify | e2e | `python e2e.py` | none |")
    filled = filled.replace("| implement | test | TODO | TODO |", "| implement | test | `pytest` | `.aw/junit.xml` |").replace("TODO", "- `src/**`")
    found, problems = parse_declaration(filled)
    assert problems == [] and found is not None and found.pull_request() == "python3 aw/aw.py forge github"
    assert found.merge() == "python3 aw/aw.py forge github-merge"
