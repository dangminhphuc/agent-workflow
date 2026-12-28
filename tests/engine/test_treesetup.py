"""`## Worktree setup` of the declaration (D-225): the engine prepares the trees it makes before a command of the
project runs in them."""

from __future__ import annotations

import json
import shlex
import sys
from typing import List, Optional

import pytest

from aw import commands, evidence, loop, person, treesetup
from aw.checks import Context
from aw.declaration import parse_declaration
from aw.git import Git

from .conftest import declaration_text
from .flow_data import Flow
from .implement_data import at_implement, commit_tests, declared, implement_context, two_commits  # noqa: F401

PY = shlex.quote(sys.executable)
# `prepare.py` leaves a file; `run_tests.py` of `NEEDS` gives no result where that file is missing
PREPARE = "import pathlib, sys\nif 'fail' in sys.argv: sys.exit('registry không trả lời')\npathlib.Path('ready.txt').write_text('x')\n"
SETUP = "- `%s prepare.py`" % PY


def setup_of(text: str) -> List[str]:
    found, problems = parse_declaration(declaration_text(Worktree_setup=text))
    assert found is not None, problems
    return [c.argv_text for c in found.setup()]


def test_the_section_is_one_command_a_line() -> None:
    assert setup_of("- `npm ci`\n- `npx prisma generate`") == ["npm ci", "npx prisma generate"]
    assert setup_of("none") == []


def test_a_declaration_made_before_has_none() -> None:
    text = declaration_text()
    assert "## Worktree setup\nnone\n\n" in text
    found, problems = parse_declaration(text.replace("## Worktree setup\nnone\n\n", ""))
    assert found is not None and found.setup() == [], problems


@pytest.mark.parametrize("bad", ["npm ci", "- `a` rồi `b`", '- `npm "ci`', "- `TODO`", "- `npm ci — nhanh`"])
def test_a_line_that_is_no_command_is_a_problem(bad: str) -> None:
    found, problems = parse_declaration(declaration_text(Worktree_setup=bad))
    assert found is None and problems, bad


def prepared_repo(repo: Git) -> str:
    """Tests that only pass in a tree that was prepared; the base commit."""
    (repo.root / ".gitignore").write_text(".aw/\nready.txt\n", encoding="utf-8")
    (repo.root / "prepare.py").write_text(PREPARE, encoding="utf-8")
    repo.commit([".gitignore", "prepare.py"], "chuẩn bị")
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::b": "passed"})
    path = repo.root / "run_tests.py"
    path.write_text("import pathlib\nassert pathlib.Path('ready.txt').is_file(), 'thieu phu thuoc'\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
    return repo.commit(["run_tests.py"], "test cần phụ thuộc")


def test_the_tree_of_the_starting_point_is_prepared(repo: Git) -> None:
    base = prepared_repo(repo)
    assert "điểm xuất phát hỏng" in str(evidence.ensure_base(implement_context(repo, base)))
    assert evidence.ensure_base(implement_context(repo, base, loaded=declared(Worktree_setup=SETUP))) is None
    assert not (repo.root / "ready.txt").exists()  # only in the tree made for the run


def test_a_setup_that_fails_there_says_which_and_why(repo: Git) -> None:
    base = prepared_repo(repo)
    ctx = implement_context(repo, base, loaded=declared(Worktree_setup=SETUP[:-1] + " fail`"))
    why = str(evidence.ensure_base(ctx))
    assert "prepare.py fail`" in why and "`## Worktree setup`" in why and "registry không trả lời" in why, why
    assert not any("aw-base-" in str(p) for p, _ in repo.worktrees())


def test_the_worktree_is_prepared_once_for_a_starting_point(repo: Git) -> None:
    base = prepared_repo(repo)
    ctx = implement_context(repo, base, loaded=declared(Worktree_setup=SETUP))
    ready = repo.root / "ready.txt"
    assert treesetup.needed(ctx) and treesetup.ensure(ctx) is None and ready.is_file()
    ready.unlink()
    assert not treesetup.needed(ctx) and treesetup.ensure(ctx) is None and not ready.exists()
    # the starting point moved (`aw sync`), so what the project depends on may have too
    moved = implement_context(repo, repo.head("HEAD~1"), loaded=declared(Worktree_setup=SETUP))
    assert treesetup.needed(moved) and treesetup.ensure(moved) is None and ready.is_file()
    assert json.loads((repo.root / treesetup.STAMP).read_text(encoding="utf-8"))["format"] == 1


def test_a_worktree_that_could_not_be_prepared_is_tried_again(repo: Git) -> None:
    base = prepared_repo(repo)
    ctx = implement_context(repo, base, loaded=declared(Worktree_setup=SETUP[:-1] + " fail`"))
    assert "registry không trả lời" in str(treesetup.ensure(ctx)) and treesetup.needed(ctx)


def test_what_git_would_see_as_code_is_said(repo: Git) -> None:
    base = prepared_repo(repo)
    (repo.root / ".gitignore").write_text(".aw/\n", encoding="utf-8")
    repo.commit([".gitignore"], "quên bỏ qua")
    why = str(treesetup.ensure(implement_context(repo, base, loaded=declared(Worktree_setup=SETUP))))
    assert "ready.txt" in why and ".gitignore" in why, why


def test_nothing_to_prepare(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    ctx = implement_context(repo, base)
    assert not treesetup.needed(ctx) and treesetup.ensure(ctx) is None
    assert not (repo.root / treesetup.STAMP).exists()


def test_next_prepares_the_worktree_before_the_first_task(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: List[str] = []

    def said(ctx: Context) -> Optional[str]:
        seen.append(ctx.git.root.name)
        return "lệnh chuẩn bị `npm ci` hỏng: mất mạng" if len(seen) == 1 else None

    monkeypatch.setattr(treesetup, "ensure", said)
    step = at_implement.next()
    assert (step["stage"], step["step"], step["items"]) == ("implement", "human", ["declaration"]), step
    screen = person.command(at_implement.work, "aw", "", "/aw", "s1")
    assert not screen.go_on and "npm ci" in screen.text and "/aw tiếp" in screen.text, screen.text
    assert at_implement.next()["step"] == "work" and len(seen) == 2
    loop.peek(commands.factory(at_implement.work))
    assert len(seen) == 2  # looking runs nothing
