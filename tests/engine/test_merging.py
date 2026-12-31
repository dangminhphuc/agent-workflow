"""`aw.merging` (spec SP10 §5.6): the change the report reviewed, merged inside the command of the person."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw import merged, merging, publish, review
from aw.checks import Context
from aw.declaration import Declaration
from aw.git import Git

from .checks_data import NAME
from .deploy_data import Deploy
from .publish_data import URL, Opener
from .test_declaration import fake_secret
from .test_git import commit_files, copy_clone, hook
from .test_publish import no_network
from .verify_flow import adopt_verify

BRANCH = "aw/" + NAME
TITLE = "Khoá sau 5 lần sai"


class Place:
    """A work whose report is approved, `origin` a bare repo, and a declaration that lets the engine merge."""

    def __init__(self, d: Deploy, command: Opener) -> None:
        self.d, self.command = d, command
        self.git, self.origin = d.flow.git, d.origin
        self.way: Optional[str] = "git"

    def ctx(self) -> Context:
        found: Context = self.d.ctx()
        return found

    def plan(self) -> merging.Plan:
        found = merging.planned(self.ctx())
        assert found is not None
        return found

    def run(self, plan: Optional[merging.Plan] = None) -> Optional[str]:
        return merging.run(self.ctx(), plan or self.plan(), TITLE, "3F2A", "/aw-approve 3F2A")

    def main(self) -> str:
        head = self.origin.head("refs/heads/main")
        assert head is not None
        return head

    def found(self) -> Optional[merged.Merge]:
        ctx = self.ctx()
        number = review.approved(ctx)
        entry: Dict[str, Any] = review.rounds(ctx)[str(number)]
        return merged.find(self.git, self.main(), ctx.base, entry["commit"], entry["change_version"], self.git.head("HEAD"))

    def says(self, merged: bool, reason: str = "") -> None:
        self.command.say(json.dumps({"format": "aw-merge/1", "merged": merged, "reason": reason}))

    def target_moves(self, tmp_path: Path) -> str:
        other = copy_clone(tmp_path, "other")
        theirs = commit_files(other, {"theirs.txt": b"x\n"})
        assert other.push("refs/heads/main", "refs/heads/main") is None
        return theirs


@pytest.fixture
def place(
    deploy_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Place:
    d = Deploy.adopt(adopt_verify(deploy_template, tmp_path, monkeypatch, capsys), Git(tmp_path / "origin.git"))
    found = Place(d, Opener(tmp_path / "merger"))
    monkeypatch.setattr(Declaration, "merge", lambda self: found.way)
    return found


# --- with git --------------------------------------------------------------------------------------


def test_the_merge_commit_is_the_reviewed_tree(place: Place) -> None:
    before, here = place.main(), place.git.head("HEAD")
    assert here is not None and place.run() is None
    now = place.main()
    assert place.git.parents(now) == [before, here] and place.git.tree(now, "") == place.git.tree(here, "")
    seen = place.found()
    assert seen is not None and (seen.commit, seen.detected, seen.mismatch) == (now, "merge-commit", None)
    assert place.git.author(now) == place.git.user()
    assert place.git.run("log", "-1", "--format=%B", now).strip() == "Merge %s: %s" % (BRANCH, TITLE)
    assert merging.kept(place.ctx()) == merging.Kept(now, "3F2A", "/aw-approve 3F2A")


def test_no_checkout_changes(place: Place) -> None:
    main, tree = place.d.repo, place.git
    before = [(g.head("HEAD"), g.dirty(), g.run("status", "--porcelain", "--ignored=no")) for g in (main, tree)]
    assert place.run() is None
    assert [(g.head("HEAD"), g.dirty(), g.run("status", "--porcelain", "--ignored=no")) for g in (main, tree)] == before


def test_a_target_that_moved_is_not_merged_over(place: Place, tmp_path: Path) -> None:
    plan = place.plan()
    theirs = place.target_moves(tmp_path)
    said = place.run(plan)
    assert said is not None and "`main` vừa có commit mới" in said and place.main() == theirs
    # seen as it is now, the branch lacks what came: its files would undo it
    said = place.run()
    assert said is not None and "`aw sync`" in said and place.main() == theirs
    assert merging.kept(place.ctx()) is None


def test_a_target_that_moves_during_the_push_is_not_overwritten(place: Place, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    push = Git.push
    moved: List[str] = []

    def late(self: Git, *args: Any, **more: Any) -> Optional[str]:
        if not moved:
            moved.append("")  # its own push comes here too
            moved[0] = place.target_moves(tmp_path)
        return push(self, *args, **more)

    monkeypatch.setattr(Git, "push", late)
    said = place.run()
    assert said is not None and place.main() == moved[0] and merging.kept(place.ctx()) is None


def test_a_push_that_got_through_is_seen_the_second_time(place: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    push, fetch = Git.push, Git.fetch
    gone: List[int] = []

    def cut(self: Git, *args: Any, **more: Any) -> Optional[str]:
        assert push(self, *args, **more) is None
        gone.append(1)
        return "git push lỗi (mã 128): fatal: the remote end hung up unexpectedly"

    monkeypatch.setattr(Git, "push", cut)
    monkeypatch.setattr(Git, "fetch", lambda self, *a, **k: "git fetch lỗi (mã 128): fatal: no route to host" if gone else fetch(self, *a, **k))
    said = place.run()
    assert said is not None and "the remote end hung up" in said
    now = place.main()
    monkeypatch.setattr(Git, "fetch", fetch)
    monkeypatch.setattr(Git, "push", lambda *a, **k: pytest.fail("merge lần hai"))
    assert place.run() is None and place.main() == now
    kept = merging.kept(place.ctx())
    assert kept is not None and kept.commit == now  # it was the engine, all the same


def test_an_answer_that_was_lost_is_asked_for_at_once(place: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    push = Git.push

    def cut(self: Git, *args: Any, **more: Any) -> Optional[str]:
        assert push(self, *args, **more) is None
        return "git push lỗi (mã 128): fatal: the remote end hung up unexpectedly"

    monkeypatch.setattr(Git, "push", cut)
    assert place.run() is None


def test_a_protected_target_says_why(place: Place) -> None:
    refusing = place.origin.root / "hooks" / "pre-receive"
    refusing.parent.mkdir(exist_ok=True)
    refusing.write_text("#!/bin/sh\necho 'GH006: Protected branch update failed for refs/heads/main.' >&2\nexit 1\n", encoding="utf-8")
    refusing.chmod(0o755)
    before = place.main()
    said = place.run()
    assert said is not None and "Protected branch update failed" in said and place.main() == before
    assert merging.kept(place.ctx()) is None


def test_a_change_after_the_review_is_not_merged(place: Place) -> None:
    plan, before = place.plan(), place.main()
    commit_files(place.git, {"src/app/more.py": b"y = 1\n"})
    said = place.run(plan)
    assert said is not None and "chưa rà" in said and place.main() == before


def test_what_may_not_be_pushed_is_not_merged(place: Place, tmp_path: Path) -> None:
    before = place.main()
    hook(place.d.repo, "pre-push", "exit 0")
    said = place.run()
    assert said is not None and "hook `pre-push`" in said and place.main() == before


def test_an_old_secret_is_not_sent_along(place: Place) -> None:
    before = place.main()
    commit_files(place.git, {"docs/aw/%s/ghi.txt" % NAME: ("key = %s\n" % fake_secret()).encode()})
    commit_files(place.git, {"docs/aw/%s/ghi.txt" % NAME: b"\n"})
    said = place.run()
    assert said is not None and "giống secret" in said and place.main() == before


def test_another_repo_is_not_merged_into(place: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(publish, "elsewhere", lambda ctx: "`origin` đẩy tới một repo khác")
    before = place.main()
    assert place.run() == "`origin` đẩy tới một repo khác" and place.main() == before


@pytest.mark.parametrize("title, wanted", [("Fix #12", "Fix #\u206012"), ("Gọi @nam", "Gọi @\u2060nam")])
def test_the_message_calls_nobody_and_closes_nothing(place: Place, title: str, wanted: str) -> None:
    assert merging.run(place.ctx(), place.plan(), title, "", "") is None
    assert place.git.run("log", "-1", "--format=%B", place.main()).strip() == "Merge %s: %s" % (BRANCH, wanted)


def test_a_title_with_a_secret_is_left_out(place: Place) -> None:
    assert merging.run(place.ctx(), place.plan(), "Khoá %s" % fake_secret(), "", "") is None
    assert place.git.run("log", "-1", "--format=%B", place.main()).strip() == "Merge " + BRANCH


def test_a_merge_of_the_person_counts(place: Place) -> None:
    plan = place.plan()
    place.git.run("push", "-q", "origin", "HEAD:refs/heads/main")
    now = place.main()
    assert place.run(plan) is None and place.main() == now
    assert merging.kept(place.ctx()) is None  # not by the engine


def test_no_name_in_git_no_merge(place: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    before = place.main()
    monkeypatch.setattr(Git, "user", lambda self: None)
    said = place.run()
    assert said is not None and "user.name" in said and place.main() == before


# --- with a declared command -----------------------------------------------------------------------


@pytest.fixture
def forge(place: Place) -> Place:
    place.way = place.command.command
    assert place.git.push("HEAD", "refs/heads/" + BRANCH) is None
    return place


def test_a_declared_command_merges_what_is_on_origin(forge: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    here = forge.git.head("HEAD")
    forge.says(True)
    asking = publish.ask

    def merge_there(*args: Any) -> Any:
        forge.origin.run("update-ref", "refs/heads/main", "refs/heads/" + BRANCH)
        return asking(*args)

    monkeypatch.setattr(publish, "ask", merge_there)
    plan = replace(forge.plan(), url=URL)
    assert forge.run(plan) is None
    assert forge.command.asked() == [
        {"format": "aw-merge/1", "url": URL, "head": BRANCH, "base": "main", "commit": here, "title": TITLE}
    ]
    kept = merging.kept(forge.ctx())
    assert kept is not None and (kept.commit, kept.code) == (forge.main(), "3F2A")


def test_not_merged_yet_is_said(forge: Place) -> None:
    before = forge.main()
    forge.says(False, "Required status check “unit” is expected.")
    assert forge.run() == "Required status check “unit” is expected."
    forge.says(False)
    assert forge.run() == "lệnh merge nói chưa merge được mà không nêu lý do"
    forge.command.say(json.dumps({"format": "aw-merge/1", "merged": "yes"}))
    said = forge.run()
    assert said is not None and "`merged`" in said
    forge.command.say("", "gh: not signed in", 1)
    assert forge.run() == "gh: not signed in"
    forge.says(False, "token %s refused" % fake_secret())
    said = forge.run()
    assert said is not None and fake_secret() not in said
    assert forge.main() == before and merging.kept(forge.ctx()) is None


def test_a_command_that_says_merged_is_checked(forge: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(merging, "WAITS", (0.0,))
    forge.says(True)
    said = forge.run()
    assert said is not None and "chưa thấy" in said and merging.kept(forge.ctx()) is None


def test_what_is_on_origin_is_what_was_reviewed(forge: Place, tmp_path: Path) -> None:
    other = copy_clone(tmp_path, "other")
    other.run("checkout", "-q", BRANCH)
    commit_files(other, {"theirs.txt": b"x\n"})
    assert other.push("refs/heads/" + BRANCH, "refs/heads/" + BRANCH) is None
    forge.says(True)
    said = forge.run()
    assert said is not None and "CHƯA rà" in said and forge.command.asked() == []
    forge.origin.run("update-ref", "-d", "refs/heads/" + BRANCH)
    said = forge.run()
    assert said is not None and "chưa có trên `origin`" in said and forge.command.asked() == []


# --- what is planned -------------------------------------------------------------------------------


def test_the_plan_is_read_without_the_network(place: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    no_network(monkeypatch)
    ctx = place.ctx()
    entry = review.rounds(ctx)[str(review.approved(ctx))]
    assert place.plan() == merging.Plan("git", entry["change_version"], "main", place.main(), None)
    first = merging.digest_of(place.plan())
    changed = [("way", "x"), ("version", "x"), ("target", "x"), ("head", "x"), ("url", "x")]
    assert len({first, *(merging.digest_of(replace(place.plan(), **{name: value})) for name, value in changed)}) == 6


def test_nothing_declared_no_plan(place: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = place.ctx()
    assert ctx.declaration is not None
    ctx.declaration.unapproved_parts.append("Pull request")
    assert merging.planned(ctx) is None
    place.way = None
    assert merging.planned(place.ctx()) is None
    place.way = "git"
    monkeypatch.setattr(review, "approved", lambda ctx: None)
    assert merging.planned(place.ctx()) is None
    monkeypatch.undo()


def test_no_origin_no_plan(place: Place) -> None:
    place.git.run("remote", "remove", "origin")
    assert merging.planned(place.ctx()) is None


def test_a_kept_file_that_cannot_be_read_is_nothing(place: Place) -> None:
    assert place.run() is None
    path = place.git.root / (".aw/merge/%s.json" % NAME)
    assert path.is_file() and place.git.dirty() == []
    for text in ("", "[]", '{"format": 2}', '{"format": 1, "commit": 3, "code": "", "words": ""}'):
        path.write_text(text, encoding="utf-8")
        assert merging.kept(place.ctx()) is None
