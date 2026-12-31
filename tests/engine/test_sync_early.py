"""`aw sync` before `implement`: what the target brought is not a change of the work (INV-017, spec SP26)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

import pytest

from aw import sync, work
from aw.checks import build
from aw.checks.invariants import inv_017
from aw.declaration import approve
from aw.git import Git
from aw.store import WorkDir, save_sources
from aw.secrets import DEFAULT_PII

from .checks_data import CONTRACT, NAME, WORK_ITEM
from .conftest import FakeConsole, declaration_text, init_repo, write_declaration
from .test_git import commit_files, with_origin


class Early:
    """A work at `plan`, with an `origin`."""

    def __init__(self, tmp: Path, source: bool = False) -> None:
        self.repo = init_repo(tmp / "repo")
        commit_files(self.repo, {"README.md": b"repo\n", "src/cu.py": b"a = 1\n"}, "init")
        write_declaration(self.repo, declaration_text())
        approve(FakeConsole(["yes"]), self.repo)
        base = self.repo.head("main")
        if source:  # a branch that already has code, for `aw start --from`
            self.repo.run("checkout", "-q", "-b", "san")
            commit_files(self.repo, {"src/san.py": b"s = 1\n", "src/cu.py": b"a = 1\nb = 1\n"}, "mã có sẵn")
            self.repo.run("checkout", "-q", "main")
        with_origin(self.repo, tmp)
        self.git = Git(work.start(self.repo, NAME, "main", from_branch="san" if source else None))
        self.work: WorkDir = work.current(self.git)
        self.work.draft.mkdir(parents=True, exist_ok=True)
        (self.work.draft / "work-item.md").write_bytes(WORK_ITEM.replace("- Base: none", "- Base: %s" % base).encode("utf-8"))
        saved = save_sources(self.work, {1: "Khoá tài khoản sau 5 lần sai.\n"}, (True, DEFAULT_PII))
        assert saved.ok, saved.messages()

    def target(self, files: "dict[str, bytes]") -> None:
        commit_files(self.repo, files, "nhánh đích đi tiếp")
        assert self.repo.push("refs/heads/main", "refs/heads/main") is None

    def agent(self, files: "dict[str, bytes]") -> str:
        return commit_files(self.git, files, "agent tự commit")

    def sync(self) -> str:
        return sync.start(self.work)

    def told(self) -> List[str]:
        return [f.message for f in inv_017(build(self.work, CONTRACT), "plan")]


@pytest.fixture
def early(tmp_path: Path) -> Early:
    return Early(tmp_path)


def test_what_the_target_brought_is_not_told(early: Early) -> None:
    early.target({"src/moi.py": b"y = 1\n"})
    early.sync()
    assert early.told() == []
    early.target({"src/moi.py": b"y = 2\n", "src/khac.py": b"z = 1\n"})
    early.sync()
    assert early.told() == []


def test_a_file_the_target_deleted_is_not_told_and_bringing_it_back_is(early: Early) -> None:
    early.repo.run("rm", "-q", "src/cu.py")
    early.repo.run("commit", "-q", "-m", "đích xoá")
    assert early.repo.push("refs/heads/main", "refs/heads/main") is None
    early.sync()
    assert early.told() == []
    early.agent({"src/cu.py": b"a = 1\n"})
    assert "src/cu.py" in early.told()[0]


@pytest.mark.parametrize("before", [True, False])
def test_code_of_the_agent_is_told_whenever_it_came(early: Early, before: bool) -> None:
    if before:
        early.agent({"src/agent.py": b"x = 1\n"})
    early.target({"src/moi.py": b"y = 1\n"})
    early.sync()
    if not before:
        early.agent({"src/agent.py": b"x = 1\n"})
    (said,) = early.told()
    assert "src/agent.py" in said and "src/moi.py" not in said


@pytest.mark.parametrize("text", [b"a = 9\n", b"a = 1\n"])  # changed further, and put back as it was
def test_an_edit_of_a_file_the_target_brought_is_told(early: Early, text: bytes) -> None:
    early.target({"src/cu.py": b"a = 2\n"})
    early.sync()
    assert early.told() == []
    early.agent({"src/cu.py": text})
    assert "src/cu.py" in early.told()[0]


@pytest.mark.parametrize("then_sync", [True, False])
def test_moving_the_ref_of_the_target_hides_nothing(early: Early, then_sync: bool) -> None:
    early.target({"src/moi.py": b"y = 1\n"})
    early.sync()
    head = early.agent({"src/agent.py": b"x = 1\n"})
    early.git.run("update-ref", "refs/remotes/origin/main", head)
    early.git.run("update-ref", "refs/heads/main", head)
    if then_sync:
        early.sync()
    assert "src/agent.py" in early.told()[0]


def test_a_merge_by_hand_is_told_until_the_engine_records_it(early: Early) -> None:
    early.target({"src/moi.py": b"y = 1\n"})
    early.git.run("fetch", "-q", "origin")
    early.git.run("merge", "-q", "--no-ff", "-m", "gộp tay", "origin/main")
    assert "src/moi.py" in early.told()[0]


def _record(early: Early, head: str) -> None:
    path = early.work.path / "state.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["sync"] = {"target_head": head, "merge": head}
    path.write_text(json.dumps(data), encoding="utf-8")
    early.git.run("commit", "-q", "-a", "-m", "sửa state.json")


def test_a_record_alone_is_not_believed(early: Early) -> None:
    _record(early, early.agent({"src/agent.py": b"x = 1\n"}))  # no commit of the target
    assert "src/agent.py" in early.told()[0]
    _record(early, "không phải commit")
    assert "src/agent.py" in early.told()[0]


def test_a_record_and_the_ref_forged_together_pass_and_plan_still_stops(early: Early) -> None:
    """The limit the person accepted (spec SP26 §4, as D-095): what is left is the new starting point, theirs to approve."""
    from aw.checks.plan import plan_01, plan_03

    head = early.agent({"src/agent.py": b"x = 1\n"})
    early.git.run("update-ref", "refs/remotes/origin/main", head)
    _record(early, head)
    assert early.told() == []
    ctx = build(early.work, CONTRACT)
    assert any(head in f.message for f in plan_01(ctx)) and plan_03(ctx) != []


def test_a_work_from_a_branch_with_code(tmp_path: Path) -> None:
    early = Early(tmp_path, source=True)
    assert early.told() == []
    early.target({"src/moi.py": b"y = 1\n"})
    early.sync()
    assert early.told() == []


def test_a_file_changed_on_both_branches_says_the_way_out(tmp_path: Path) -> None:
    early = Early(tmp_path, source=True)
    early.target({"src/cu.py": b"c = 1\na = 1\n"})
    if early.git.merging() or "xung đột" in early.sync():
        (early.git.root / "src" / "cu.py").write_bytes(b"c = 1\na = 1\nb = 1\n")
        early.git.add(["src/cu.py"])
        early.git.merge_commit("ghép")
        _record(early, str(early.git.head("refs/remotes/origin/main")))
    (said,) = early.told()
    assert "src/cu.py" in said and "`--from`" in said and "mở lại" in said
