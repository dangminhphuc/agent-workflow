"""Pushing the branch and opening its pull request from the commands of the person (spec SP25 §5.1, §5.2)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Optional

import pytest

from aw import cli, commands, loop, person, publish, records
from aw.console import Refused
from aw.declaration import Declaration
from aw.git import Git
from aw.store import APPROVALS_FILE

from .checks_data import NAME
from .conftest import FakeConsole
from .publish_data import URL
from .test_declaration import fake_secret
from .test_git import commit_files, copy_clone
from .test_person import now, printed, send
from .test_publish import BRANCH, Site, site  # noqa: F401

OPENED = "Đã đẩy nhánh, đã mở PR: " + URL
MOVED = "CHƯA đẩy nhánh: nhánh đích vừa có commit mới, agent phải `aw sync` trước"
NOTHING = "aw · không có bộ đếm lỗi nào, cũng không chờ phiên nào"


def to_package(site: Site) -> None:
    """The way back is written: what is left waits on the person."""
    site.d.step()
    site.d.write_delivery()
    site.d.step()


def approve(site: Site) -> person.Answer:
    return send(site.d.flow, "aw-approve", now(site.d.flow.work).code)


def go_on(site: Site) -> person.Answer:
    return send(site.d.flow, "aw", "tiếp")


def look(site: Site) -> str:
    return send(site.d.flow, "aw").text


def merge_there(site: Site) -> None:
    """The person merges the pull request on the server, which then deletes the branch."""
    site.origin.run("update-ref", "refs/heads/main", "refs/heads/" + BRANCH)
    site.origin.run("update-ref", "-d", "refs/heads/" + BRANCH)


def confirmed(site: Site) -> bool:
    return "delivery:rollback" in (site.d.flow.work.path / APPROVALS_FILE).read_text(encoding="utf-8")


# --- `/aw-approve` ---------------------------------------------------------------------------------


def test_approving_the_way_back_sends_the_branch(site: Site) -> None:
    to_package(site)
    code = now(site.d.flow.work).code
    assert approve(site) == person.Answer(True, "aw · đã duyệt gói %s. %s" % (code, OPENED))
    assert confirmed(site) and site.there() == site.here()
    [asked] = site.opener.asked()
    assert asked["title"] == "Khoá sau 5 lần sai" and "## Yêu cầu" in asked["body"] and asked["commit"] == site.here()
    seen = look(site)
    assert "PR đã mở: %s (đã đẩy đúng bản đã rà ở " % URL in seen and "Merge PR đó xong thì gõ `/aw tiếp`." in seen
    assert "nhắn “tiếp”" not in seen and "lần fetch cuối" in seen


def test_the_package_says_so_before(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Git, "fetch_url", lambda self: "https://github.com/acme/shop.git")
    site.git.run("remote", "set-url", "--push", "origin", "https://me:tok123@github.com/acme/shop.git")
    to_package(site)
    first = now(site.d.flow.work)
    text = person.screen(site.d.flow.work, first)
    assert "  đẩy, mở PR    duyệt gói này là đẩy nhánh %s lên github.com/acme/shop\n" % BRANCH in text
    assert "                và mở PR vào main; bạn vẫn là người merge\n" in text and "tok123" not in text
    site.git.run("remote", "set-url", "--push", "origin", "git@github-work:acme/shop.git")
    second = now(site.d.flow.work)
    assert "github-work/acme/shop" in person.screen(site.d.flow.work, second) and second.code != first.code
    site.git.run("remote", "set-url", "--push", "origin", "https://github.com/me/shop.git")  # a fork
    text = " ".join(person.screen(site.d.flow.work, now(site.d.flow.work)).split())
    assert "engine chưa đẩy được" in text and "github.com/me/shop" in text and "duyệt gói này là đẩy" not in text


def test_the_package_says_who_pushes(site: Site) -> None:
    from .test_git import hook

    hook(site.d.repo, "pre-push", "exit 0")
    to_package(site)
    text = person.screen(site.d.flow.work, now(site.d.flow.work))
    assert "đẩy, mở PR    bạn tự đẩy nhánh rồi engine mở PR vào main, vì repo có hook `pre-push`" in text, text
    said = approve(site)
    assert said.go_on and "Bạn đẩy nhánh rồi gõ `/aw tiếp`: " in said.text and site.there() is None
    seen = look(site)
    assert "! git push origin " + BRANCH in seen and "Đẩy xong thì gõ `/aw tiếp` để engine mở PR." in seen
    site.git.run("push", "-q", "origin", "HEAD:refs/heads/" + BRANCH)
    assert go_on(site).text == "aw · " + OPENED


def test_a_repo_without_origin_says_so_before(site: Site) -> None:
    to_package(site)
    site.git.run("remote", "remove", "origin")
    assert "engine chưa đẩy được: repo chưa có remote `origin`" in person.screen(site.d.flow.work, now(site.d.flow.work))


def test_nothing_changes_where_nothing_is_declared(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Declaration, "pull_request", lambda self: None)
    to_package(site)
    package = now(site.d.flow.work)
    assert [i.id for i in package.items] == ["release", "rollback"]
    assert approve(site) == person.Answer(True, "aw · đã duyệt gói %s" % package.code)
    assert site.there() is None and site.opener.asked() == []
    seen = look(site)
    assert "mọi điều kiện đã đạt: người merge bằng cách của bạn (git hay GitHub), đẩy lên `main`, rồi gõ `/aw tiếp`." in seen
    assert "PR" not in seen
    assert go_on(site).text == NOTHING and site.there() is None


def test_a_push_that_fails_leaves_the_approval(site: Site) -> None:
    to_package(site)
    refusing = site.origin.root / "hooks" / "pre-receive"  # only the push fails
    refusing.parent.mkdir(exist_ok=True)
    refusing.write_text("#!/bin/sh\necho 'nhánh bị khoá' >&2\nexit 1\n", encoding="utf-8")
    refusing.chmod(0o755)
    code = now(site.d.flow.work).code
    said = approve(site)
    assert said.go_on and said.text.startswith("aw · đã duyệt gói %s. CHƯA đẩy được nhánh: " % code), said
    assert "\n" not in said.text and confirmed(site) and site.opener.asked() == []
    seen = look(site)
    assert "CHƯA đẩy được nhánh: " in seen and "Sửa xong thì gõ `/aw tiếp`" in seen and "! git push origin " + BRANCH in seen
    refusing.unlink()
    assert go_on(site).text == "aw · " + OPENED


def test_a_target_that_cannot_be_fetched_stops_before_the_push(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    to_package(site)
    site.git.run("remote", "set-url", "origin", str(site.d.repo.root.parent / "khong-co.git"))
    said = approve(site)
    assert said.go_on and "CHƯA đẩy được nhánh: " in said.text and "does not appear to be a git repository" in said.text
    assert confirmed(site) and site.opener.asked() == []


def test_whatever_breaks_the_approval_is_told_as_written(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object) -> publish.Kept:
        raise ValueError("lỗi ở https://me:tok123@h/x")

    to_package(site)
    monkeypatch.setattr(publish, "run", broken)
    said = approve(site)
    assert said.go_on and "đã duyệt gói" in said.text and "CHƯA đẩy được nhánh: " in said.text and "tok123" not in said.text


def test_a_secret_in_the_words_stops_it(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    from aw import prtext

    to_package(site)
    monkeypatch.setattr(prtext, "body", lambda ctx: "x\nKEY = '%s'\n" % fake_secret())
    said = approve(site)
    assert "CHƯA đẩy được nhánh: hồ sơ có chữ giống secret" in said.text and fake_secret() not in said.text
    assert site.there() is None and site.opener.asked() == []


# --- `/aw tiếp` ------------------------------------------------------------------------------------


def test_going_on_after_the_merge_sends_nothing(site: Site) -> None:
    to_package(site)
    approve(site)
    merge_there(site)
    assert go_on(site).text == NOTHING
    assert site.there() is None and len(site.opener.asked()) == 1
    step = site.d.step()  # and the merge is seen
    assert "Merged version" in (records.read(site.git, NAME, "delivery-result.md") or ""), step


def test_going_on_twice_opens_one(site: Site) -> None:
    to_package(site)
    approve(site)
    for _ in range(2):
        assert go_on(site) == person.Answer(True, "aw · PR đang mở: %s; chưa thấy merge." % URL)
    assert len(site.opener.asked()) == 1


def test_a_record_added_since_is_pushed_too(site: Site) -> None:
    """A comment of the pull request, answered: the record is one more commit, and the change is the same."""
    to_package(site)
    approve(site)
    note = site.d.repo.root.parent / "góp ý.md"
    note.write_text("Tên hàm hơi dài.\n", encoding="utf-8")
    site.d.flow.ok("comment", str(note), answers=["yes"])
    site.d.flow.draft("comments.md", (site.d.flow.work.read("comments.md") or "").replace("- Proposed: unknown", "- Proposed: code"))
    site.d.flow.ok("save", "comments.md")
    assert send(site.d.flow, "aw", "CMT-1 bỏ qua: để sau").go_on
    assert site.there() != site.here() and "PR đã mở: " in look(site)
    assert go_on(site).text == "aw · " + OPENED and site.there() == site.here()


def test_going_on_where_it_was_cut(site: Site) -> None:
    to_package(site)
    site.d.release()
    site.d.confirm()  # as from a terminal: nothing is sent
    assert site.there() is None and "Chưa đẩy nhánh, chưa mở PR: gõ `/aw tiếp`." in look(site)
    assert site.git.push(site.here(), "refs/heads/" + BRANCH) is None  # and cut before the pull request
    assert go_on(site).text == "aw · " + OPENED


def test_a_target_that_moved_is_not_pushed_over(site: Site) -> None:
    to_package(site)
    site.d.release()
    site.d.confirm()
    before = site.git.head("refs/remotes/origin/main")
    site.d.advance_target()
    site.git.run("update-ref", "refs/remotes/origin/main", before or "")  # nothing here has heard of it
    assert go_on(site).text == "aw · " + MOVED and site.there() is None and site.opener.asked() == []


def test_a_target_that_moved_is_told_to_who_approves(site: Site) -> None:
    """The package said that approving it pushes the branch."""
    to_package(site)
    before = site.git.head("refs/remotes/origin/main")
    site.d.advance_target()
    site.git.run("update-ref", "refs/remotes/origin/main", before or "")
    code = now(site.d.flow.work).code
    assert approve(site).text == "aw · đã duyệt gói %s. %s" % (code, MOVED)
    assert confirmed(site) and site.there() is None and site.opener.asked() == []


def theirs(site: Site, tmp_path: Path) -> str:
    """Someone adds a commit to the pull request, as with “Commit suggestion” on the web."""
    other = copy_clone(tmp_path, "other")
    other.run("checkout", "-q", BRANCH)
    commit = commit_files(other, {"theirs.txt": b"x\n"})
    assert other.push("refs/heads/" + BRANCH, "refs/heads/" + BRANCH) is None
    return commit


def test_someone_elses_commit_in_the_open_pull_request_is_told(site: Site, tmp_path: Path) -> None:
    to_package(site)
    approve(site)
    commit = theirs(site, tmp_path)
    said = go_on(site).text
    assert said.startswith("aw · PR đang mở: %s, nhưng nhánh trên `origin` có commit máy này chưa có" % URL)
    assert "CHƯA rà" in said and len(site.opener.asked()) == 1 and site.there() == commit
    seen = look(site)  # and the screen no longer vouches for what is in it
    assert "đã đẩy đúng bản đã rà" not in seen and "có commit máy này chưa có" in seen and URL in seen
    # the person puts the reviewed one back
    site.git.run("push", "-q", "--force", "origin", "HEAD:refs/heads/" + BRANCH)
    assert go_on(site).text == "aw · PR đang mở: %s; chưa thấy merge." % URL
    assert "đã đẩy đúng bản đã rà" in look(site)


def test_going_on_where_origin_cannot_be_asked(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    to_package(site)
    approve(site)
    monkeypatch.setattr(Git, "remote_head", lambda *a, **k: (None, "git ls-remote lỗi (mã 128): fatal: hết giờ"))
    assert go_on(site).text == "aw · PR đang mở: %s; chưa hỏi được `origin`: fatal: hết giờ" % URL


def test_a_second_round_pushes_on_and_keeps_the_pull_request(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    to_package(site)
    approve(site)
    first = site.here()
    # a round of changes, reviewed and at the gate again: another version of the change
    commit_files(site.git, {"src/app/more.py": b"y = 1\n"})
    assert publish.kept(site.ctx()) is None
    monkeypatch.setattr(loop, "peek", lambda factory: loop.Step("deploy", "human", ["merge"], ""))
    assert commands.send(site.d.flow.work, False) == OPENED
    assert site.there() == site.here() != first and site.git.is_ancestor(first, site.here())
    assert [a["head"] for a in site.opener.asked()] == [BRANCH, BRANCH]


# --- the agent -------------------------------------------------------------------------------------


def test_the_agent_never_sends(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(site.git.root)
    to_package(site)
    site.d.release()
    site.d.confirm()
    before = site.origin.run("for-each-ref")
    for call in (["next"], ["next", "--json"], ["show"], ["show", "--package"]):
        assert cli.main(call) == 0, call
    text = person.screen(site.d.flow.work, now(site.d.flow.work))
    assert person.stop(site.d.flow.work, "xong", False, "s1") is not None
    assert person.stop(site.d.flow.work, "```text\n%s\n```" % text, False, "s1") is None
    assert site.origin.run("for-each-ref") == before and site.opener.asked() == []


def test_the_screen_is_the_same_the_second_time(site: Site) -> None:
    to_package(site)
    approve(site)
    work = site.d.flow.work
    first = person.screen(work, now(work))
    assert "PR đã mở: " in first
    assert person.screen(work, now(work)) == first
    assert person.stop(work, "xong\n" + printed(now(work)), False, "s1") is None


# --- `aw publish` ----------------------------------------------------------------------------------


def terminal(site: Site, answers: List[str], interactive: bool = True) -> "tuple[Optional[str], str]":
    """(what was done, everything shown), or (None, why it was refused)."""
    console = FakeConsole(answers, interactive)
    try:
        return commands.publish(console, site.d.flow.work), "\n".join(console.output)
    except Refused as e:
        return None, str(e)


def test_publish_needs_a_person_and_a_yes(site: Site) -> None:
    site.d.to_gate()
    done, _ = terminal(site, [], interactive=False)
    assert done is None and site.there() is None
    done, why = terminal(site, ["no"])
    assert done is None and "`yes`" in why and site.there() is None
    done, seen = terminal(site, ["yes"])
    assert done == OPENED and BRANCH in seen and "main" in seen and site.there() == site.here()


def test_publish_says_what_is_missing(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    done, why = terminal(site, [])
    assert done is None and "`deploy`" in why and "aw next" in why  # not at the gate yet
    monkeypatch.setattr(Declaration, "pull_request", lambda self: None)
    done, why = terminal(site, [])
    assert done is None and "## Pull request" in why and "aw/repo.md" in why


def test_publish_from_the_command_line(site: Site, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    site.d.to_gate()
    monkeypatch.chdir(site.git.root)
    console = FakeConsole(["yes"])
    assert cli.main(["publish"], console) == 0
    assert console.output[-1] == OPENED and "publish" in cli.PERSONAL
    assert re.search(r"publish +đẩy nhánh", cli._parser().format_help())


def test_the_text_of_the_step_names_the_command_of_the_terminal(site: Site) -> None:
    step = site.d.to_gate()
    assert (step.stage, step.kind, step.items) == ("deploy", "human", ["merge"])
    assert step.text.startswith("Chưa đẩy nhánh, chưa mở PR: chạy `aw publish`.\n") and "lần fetch cuối" in step.text
    assert json.dumps(step.text, ensure_ascii=False)
