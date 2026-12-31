"""Spec SP5a §5.1: `decide`, by stage, path, network and unknown tool.

The step is chosen by replacing `loop.peek`; the work, its worktree and its files are real.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Iterator, List, Optional, Sequence

import pytest

from aw import guard, loop, work
from aw.declaration import approve
from aw.git import Git
from aw.guard import Allow, Deny, decide

from .conftest import FakeConsole, declaration_text, write_declaration

NAME = "2026-12-14-thu"


class Tree:
    def __init__(self, repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
        self.root = work.start(repo, NAME, "main")
        self.monkeypatch = monkeypatch
        self.at("implement", "work")

    def at(self, stage: str, kind: str, items: Sequence[str] = ()) -> None:
        self.monkeypatch.setattr(loop, "peek", lambda factory: loop.Step(stage, kind, list(items)))
        # every real stage move is an `aw next`, which writes `state.json`; the guard cache keys on it
        state = self.root / "docs" / "aw" / NAME / "state.json"
        state.write_bytes(state.read_bytes() + b"\n")

    def go(self, kind: str, tool: str = "t", cwd: Optional[Path] = None, **payload: Any) -> Any:
        return decide(kind, tool, payload, cwd or self.root)

    def write(self, rel: str) -> Any:
        return self.go("write", "Edit", path=str(self.root / rel))


@pytest.fixture
def tree(declared_repo: Git, monkeypatch: pytest.MonkeyPatch) -> Iterator[Tree]:
    yield Tree(declared_repo, monkeypatch)


def denied(d: Any, *words: str) -> None:
    assert isinstance(d, Deny), d
    for word in words:
        assert word in d.reason, (word, d.reason)


# --- read, inert, outside a work -----------------------------------------------------------------


def test_read_and_inert_are_always_allowed(tree: Tree) -> None:
    for stage, kind in (("plan", "work"), ("design", "human"), ("verify", "stuck"), ("deploy", "done")):
        tree.at(stage, kind)
        assert tree.go("read", "Read") == Allow()
        assert tree.go("inert", "TodoWrite") == Allow()


def test_outside_a_work_everything_passes(declared_repo: Git) -> None:
    assert decide("shell", "Bash", {"command": "rm x"}, declared_repo.root) == Allow()
    assert decide("write", "Edit", {"path": str(declared_repo.root / "aw" / "repo.md")}, declared_repo.root) == Allow()


def test_outside_any_repo_everything_passes(tmp_path: Path) -> None:
    assert decide("shell", "Bash", {"command": "rm x"}, tmp_path) == Allow()


# --- a person is awaited ----------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["human", "stuck"])
def test_waiting_for_a_person(tree: Tree, kind: str) -> None:
    tree.at("design", kind)
    denied(tree.write(".aw/draft/%s/x.md" % NAME), "aw show")
    assert tree.go("shell", "Bash", command="aw next") == Allow()
    denied(tree.go("shell", "Bash", command="git status"), "aw show")
    denied(tree.go("fetch", "WebFetch", url="https://x.example/"), "aw show")
    denied(tree.go("subagent", "Agent"), "aw show")


@pytest.mark.parametrize("kind, said", [("directive", ("DIR-2", "aw next", "xếp loại")), ("paused", ("tạm dừng", "/aw tiếp")), ("cancelled", ("huỷ",))])
def test_no_code_is_written_while_words_wait(tree: Tree, kind: str, said: Any) -> None:
    tree.at("implement", kind, ["DIR-2"])
    for _ in range(2):  # worked out, then from the cache
        for found in (tree.write("src/a.py"), tree.write(".aw/draft/%s/requirements.md" % NAME), tree.go("subagent", "Agent")):
            denied(found, *said)
            assert "aw show" not in found.reason
    assert tree.go("shell", "Bash", command="aw next") == Allow() and tree.go("read", "Read") == Allow()


def test_a_finished_work_waits_for_no_one(tree: Tree) -> None:
    """The person of 2026-12-29 asked twice whether it was over: the hook said that the machine waited for them."""
    tree.at("operate", "done")
    for _ in range(2):  # worked out, then from the cache
        for found in (tree.write("src/a.py"), tree.go("shell", "Bash", command="git status"), tree.go("subagent", "Agent")):
            denied(found, "đã xong", "aw next")
            assert "chờ người" not in found.reason, found
    assert tree.go("shell", "Bash", command="aw next") == Allow()


# --- write ------------------------------------------------------------------------------------------


def test_write_at_plan_only_drafts(tree: Tree) -> None:
    tree.at("plan", "work")
    assert tree.write(".aw/draft/%s/work-item.md" % NAME) == Allow()
    denied(tree.write("src/a.py"), ".aw/draft")


@pytest.mark.parametrize("rel", ["aw/repo.md", ".claude/settings.local.json", "docs/aw/%s/state.json" % NAME, ".git/config", ".aw/draft/other-work/x.md", ".aw/adapter/x.json", "src/.git/hooks/pre-commit"])
def test_write_at_implement_spares_protected_paths(tree: Tree, rel: str) -> None:
    tree.at("implement", "work")
    denied(tree.write(rel))


def test_write_at_implement_allows_code_and_drafts(tree: Tree) -> None:
    assert tree.write("src/a.py") == Allow()
    assert tree.write(".aw/draft/%s/task-plan.md" % NAME) == Allow()


def test_write_at_verify_only_review_drafts(tree: Tree) -> None:
    tree.at("verify", "work")
    assert tree.write(".aw/draft/%s/review/1.md" % NAME) == Allow()
    denied(tree.write("src/a.py"))
    denied(tree.write(".aw/draft/%s/task-plan.md" % NAME), "review")


def test_a_judging_session_writes_its_result_where_the_package_says(tree: Tree) -> None:
    """D-223: without a `Judge` command the package names `.aw/judge/<work>/<pass>.result.json`, and `aw save`
    takes the result from there only; the guard held that very path, so no session could hand one in."""
    folder = ".aw/judge/%s/" % NAME
    for stage in ("plan", "require", "design", "breakdown", "operate"):
        tree.at(stage, "session")
        assert tree.write(folder + "%s-stage.result.json" % stage) == Allow(), stage
    tree.at("require", "session")
    assert tree.write(folder + "require-isolated.result.json") == Allow()
    tree.at("verify", "session")
    assert tree.write(folder + "verify-review.result.json") == Allow()


def test_only_a_result_file_of_this_work_is_open_among_the_judge_files(tree: Tree) -> None:
    tree.at("design", "session")
    denied(tree.write(".aw/judge/%s/design-stage.md" % NAME))  # the package itself
    denied(tree.write(".aw/judge/%s/other.result.json" % NAME))
    denied(tree.write(".aw/judge/%s/sub/design-stage.result.json" % NAME))
    denied(tree.write(".aw/judge/2026-01-01-khac/design-stage.result.json"))
    denied(tree.write("docs/aw/%s/judgements/design-1.json" % NAME))
    tree.at("design", "human")
    denied(tree.write(".aw/judge/%s/design-stage.result.json" % NAME), "chờ người")


def test_a_denied_write_to_the_declaration_says_who_changes_it_and_where(tree: Tree) -> None:
    """`aw save` takes no `aw/repo.md`: sending the agent to a draft of it leads nowhere."""
    found = tree.write("aw/repo.md")
    denied(found, "nhánh đích", "aw approve declaration", "aw sync")
    assert "draft" not in found.reason and "aw save" not in found.reason
    denied(tree.write("docs/aw/%s/state.json" % NAME), "aw save")


def test_write_detours_are_seen_through(tree: Tree) -> None:  # Review Focus 2
    denied(tree.go("write", "Edit", path=str(tree.root / ".aw" / "draft" / NAME / ".." / ".." / ".." / "aw" / "repo.md")))
    denied(tree.go("write", "Edit", path="/etc/passwd"))
    denied(tree.go("write", "Edit", path=str(tree.root.parent / "elsewhere.txt")))
    draft = tree.root / ".aw" / "draft" / NAME
    draft.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(tree.root / "aw", draft / "link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("no symlinks here")
    denied(tree.go("write", "Edit", path=str(draft / "link" / "repo.md")))
    outside = tree.root.parent / "outside-dir"
    outside.mkdir()
    os.symlink(outside, draft / "out", target_is_directory=True)
    denied(tree.go("write", "Edit", path=str(draft / "out" / "x.md")))


# --- the stage cache (Task 9: `aw guard` trên repo bằng chứng dày) --------------------------------


def test_second_decide_reuses_the_cache(tree: Tree, monkeypatch: pytest.MonkeyPatch) -> None:
    """(D-163 phát hiện 2) bước đã tính được cache theo digest `state.json` + `aw/repo.md`: state
    không đổi thì lệnh `decide` thứ hai trả lời mà không tính lại (`loop.peek` không được gọi)."""
    calls: List[int] = []
    real = loop.peek
    def counting(factory: Any) -> Any:
        calls.append(1)
        return real(factory)

    monkeypatch.setattr(loop, "peek", counting)
    assert isinstance(tree.write("src/app/a.py"), Allow)
    assert (tree.root / ".aw" / "guard-step.json").is_file()
    assert isinstance(tree.write("src/app/a.py"), Allow)
    assert calls == [1]


def test_cache_is_left_behind_when_the_state_moves(tree: Tree, monkeypatch: pytest.MonkeyPatch) -> None:
    assert isinstance(tree.write("src/app/a.py"), Allow)
    state = tree.root / "docs/aw" / NAME / "state.json"
    state.write_bytes(state.read_bytes() + b"\n")  # digest mới, nội dung vẫn hợp lệ
    tree.at("verify", "human")
    calls: List[int] = []
    real = loop.peek
    def counting(factory: Any) -> Any:
        calls.append(1)
        return real(factory)

    monkeypatch.setattr(loop, "peek", counting)
    denied(tree.write("src/app/a.py"), "chờ người")
    assert calls == [1]


def test_a_broken_cache_file_is_ignored(tree: Tree) -> None:
    cache = tree.root / ".aw" / "guard-step.json"
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(b"not json")
    assert isinstance(tree.write("src/app/a.py"), Allow)


def test_relative_path_is_taken_from_cwd(tree: Tree) -> None:
    assert decide("write", "Edit", {"path": "src/a.py"}, tree.root) == Allow()
    denied(decide("write", "Edit", {"path": "aw/repo.md"}, tree.root))


# --- shell is the shell rule ------------------------------------------------------------------------


def test_shell_goes_through_the_shell_rule(tree: Tree) -> None:
    assert tree.go("shell", "Bash", command="aw next") == Allow()
    denied(tree.go("shell", "Bash", command="rm x"))
    assert tree.go("shell", "Bash", command="git diff") == guard.Rewrite("git diff --no-textconv --no-ext-diff")


# --- fetch (Review Focus 5) -------------------------------------------------------------------------


def set_sources(tree: Tree, kind: str, ref: str) -> None:
    """A saved work item with one source of `kind` whose `Ref` is `ref`."""
    base = Git(tree.root).head("HEAD")
    text = (
        "# Work item\n- Job type: feature\n- Base: %s\n- Target: main\n\n## Sources\n\n"
        "| Source | Kind | Ref | Trust | Replaces |\n|---|---|---|---|---|\n| 1 | %s | %s | trusted | none |\n" % (base, kind, ref)
    )
    (tree.root / "docs" / "aw" / NAME / "work-item.md").write_text(text, encoding="utf-8")


def test_fetch_follows_a_source_the_person_added(tree: Tree) -> None:
    set_sources(tree, "person", "https://docs.example.com/api/")
    assert tree.go("fetch", "WebFetch", url="https://docs.example.com/api/v1/x") == Allow()
    for url in (
        "https://docs.example.com.evil.io/api/",
        "https://user:pw@docs.example.com/api/",
        "https://evil.io@docs.example.com/api/",
        "http://docs.example.com/api/",
        "https://docs.example.com/other",
        "https://docs.example.com/apix/",
        "https://docs.example.com/api/../admin",
        "https://docs.example.com/api/%2e%2e/admin",
        "https://docs.example.com:8443/api/",
        "ftp://docs.example.com/api/",
        "",
    ):
        denied(tree.go("fetch", "WebFetch", url=url))


def test_fetch_ignores_sources_the_agent_wrote(tree: Tree) -> None:
    """I2: a `Ref` the agent can write itself (`ticket`, `document`, …) grants nothing; only the kinds
    the engine holds to the person (`person` via `aw source add`, `operate` via `aw start --ops`) count."""
    for kind in ("url", "ticket", "document"):
        set_sources(tree, kind, "https://docs.example.com/api/")
        denied(tree.go("fetch", "WebFetch", url="https://docs.example.com/api/v1/x"))
    set_sources(tree, "operate", "https://docs.example.com/api/")
    assert tree.go("fetch", "WebFetch", url="https://docs.example.com/api/v1/x") == Allow()


def test_fetch_follows_extra_sources(declared_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    text = declaration_text(Extra_sources="| Where | Purpose |\n|---|---|\n| https://wiki.example.org/team/ | wiki |")
    write_declaration(declared_repo, text)
    approve(FakeConsole(["yes"]), declared_repo)
    tree = Tree(declared_repo, monkeypatch)
    assert tree.go("fetch", "WebFetch", url="https://wiki.example.org/team/page") == Allow()
    denied(tree.go("fetch", "WebFetch", url="https://wiki.example.org/other"))


# --- search, other, subagent ------------------------------------------------------------------------


def test_search_and_other_are_closed_by_default(tree: Tree) -> None:
    denied(tree.go("search", "WebSearch"), "Agent tools")
    denied(tree.go("other", "mcp__x__y"), "Agent tools")
    assert tree.go("subagent", "Agent") == Allow()


def test_a_closed_tool_is_told_how_the_declaration_takes_effect(tree: Tree) -> None:
    """The guard reads the declaration at the base of the work: a row written in the worktree opens nothing."""
    tree.at("design", "work")
    denied(tree.go("other", "mcp__x__y"), "| design | mcp__x__y |", "nhánh đích", "aw approve declaration", "aw sync")


def test_agent_tools_open_search_and_other(declared_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    text = declaration_text(Agent_tools="| Stage | Tool |\n|---|---|\n| design | WebSearch |\n| all | mcp__x__* |")
    write_declaration(declared_repo, text)
    approve(FakeConsole(["yes"]), declared_repo)
    tree = Tree(declared_repo, monkeypatch)
    tree.at("design", "work")
    assert tree.go("search", "WebSearch") == Allow()
    assert tree.go("other", "mcp__x__y") == Allow()
    denied(tree.go("other", "mcp__z__y"))
    tree.at("implement", "work")
    denied(tree.go("search", "WebSearch"))
    assert tree.go("other", "mcp__x__y") == Allow()
    denied(tree.go("shell", "Bash", command="rm x"))  # `Agent tools` opens neither shell, write nor fetch


# --- trouble (Review Focus 4) -----------------------------------------------------------------------


def test_a_stage_of_a_later_slice_keeps_only_the_narrow_rule(tree: Tree, monkeypatch: pytest.MonkeyPatch) -> None:
    def later(factory: Any) -> loop.Step:
        raise loop.NotImplementedStage("operate", "SP4d")

    monkeypatch.setattr(loop, "peek", later)
    assert tree.go("read", "Read") == Allow()
    assert tree.go("shell", "Bash", command="aw next") == Allow()
    denied(tree.write("src/a.py"))
    denied(tree.go("shell", "Bash", command="git status"))


def test_a_broken_state_keeps_only_the_narrow_rule(tree: Tree, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    (tree.root / "docs" / "aw" / NAME / "state.json").write_text("{not json", encoding="utf-8")
    assert tree.go("read", "Read") == Allow()
    assert tree.go("shell", "Bash", command="aw next") == Allow()
    denied(tree.write("src/a.py"), "aw next")
    denied(tree.go("shell", "Bash", command="rm x"))
    denied(tree.go("fetch", "WebFetch", url="https://x.example/"))


def test_a_missing_state_file_is_not_outside_a_work(tree: Tree, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    (tree.root / "docs" / "aw" / NAME / "state.json").unlink()
    denied(tree.go("shell", "Bash", command="rm x"))
    assert tree.go("shell", "Bash", command="aw next") == Allow()


def test_reasons_hide_secrets(tree: Tree) -> None:
    secret = "gh" + "p_" + "aB3dE6gH9jK2mN5pQ8sT1vW4yZ7bC0eF3hJ6"
    d = tree.go("fetch", "WebFetch", url="https://x.example/?t=" + secret)
    denied(d)
    assert secret not in d.reason


def test_protected_table() -> None:
    assert guard.PROTECTED(["aw", "repo.md"], NAME)
    assert guard.PROTECTED(["docs", "aw", NAME, "state.json"], NAME)
    assert not guard.PROTECTED([".aw", "draft", NAME, "x.md"], NAME)
    assert guard.PROTECTED([".aw", "draft", "other", "x.md"], NAME)
    assert not guard.PROTECTED(["docs", "guide.md"], NAME)


# --- review findings (SP5a, fresh reviewer) ---------------------------------------------------------


def test_a_call_made_from_outside_the_project_root_is_not_free(tree: Tree, tmp_path: Path) -> None:  # C1
    elsewhere = tmp_path / "isolated-subagent"
    elsewhere.mkdir()
    assert decide("read", "Read", {}, elsewhere, root=tree.root) == Allow()
    denied(decide("shell", "Bash", {"command": "rm x"}, elsewhere, root=tree.root), "worktree")
    denied(decide("write", "Edit", {"path": str(elsewhere / "a.py")}, elsewhere, root=tree.root), "worktree")
    denied(decide("shell", "Bash", {"command": "aw next"}, elsewhere, root=tree.root))
    assert decide("shell", "Bash", {"command": "aw next"}, tree.root / "src" if (tree.root / "src").is_dir() else tree.root, root=tree.root) == Allow()


def test_a_root_that_is_no_work_passes(declared_repo: Git, tmp_path: Path) -> None:
    assert decide("shell", "Bash", {"command": "rm x"}, declared_repo.root, root=declared_repo.root) == Allow()


def test_git_failing_inside_a_repo_is_a_denial(tree: Tree, monkeypatch: pytest.MonkeyPatch) -> None:  # I1
    from aw.git import GitError

    def broken(self: Git, *args: str) -> str:
        raise GitError("git không trả lời")

    monkeypatch.setattr(Git, "run", broken)
    denied(tree.go("shell", "Bash", command="rm x"), "aw next")
    denied(tree.write("src/a.py"), "aw next")


def test_fetch_backslash_and_encoded_detours(tree: Tree) -> None:  # I3
    set_sources(tree, "person", "https://docs.example.com/api/")
    for url in (
        "https://docs.example.com/api/..\\admin",
        "https://docs.example.com/api/%5c..%5cadmin",
        "https://docs.example.com/api/%5C..%5Cadmin",
        "https://docs.example.com/api/a%2f..%2f..%2fadmin",
        "https://docs.example.com/api/a;x/../../admin",
    ):
        denied(tree.go("fetch", "WebFetch", url=url))


def test_a_command_that_only_reads_passes_while_a_person_is_waited_for(tree: Tree) -> None:
    tree.at("design", "human")
    assert tree.go("shell", "Bash", command="ls docs") == Allow()
    denied(tree.go("shell", "Bash", command="sed -i s/a/b/ f"))


def test_a_bare_aw_runs_the_engine_the_repo_pins(tree: Tree) -> None:
    """D-225: `aw` on `PATH` may be another engine; an agent ran the `aw init` of v1 that way."""
    assert tree.go("shell", "Bash", command="aw next") == Allow()  # nothing to run instead
    (tree.root / "aw" / "aw.py").write_text("", encoding="utf-8")
    assert tree.go("shell", "Bash", command="aw next") == guard.Rewrite("python3 aw/aw.py next")
    assert tree.go("shell", "Bash", command="aw run -- pytest 'a b' t*") == guard.Rewrite("python3 aw/aw.py run -- pytest 'a b' t*")
    assert tree.go("shell", "Bash", command="python3 aw/aw.py next") == Allow()
    tree.at("design", "human")
    assert tree.go("shell", "Bash", command="aw show") == guard.Rewrite("python3 aw/aw.py show")
