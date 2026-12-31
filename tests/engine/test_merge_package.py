"""The package of the merge: what the person sees, and that only their command merges (spec SP10 §5.6)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any, List, Optional

import pytest

from aw import commands, merging, pending, person, publish, records, rules
from aw.checks.deploy import RESULT_FILE
from aw.console import Refused
from aw.declaration import Declaration
from aw.git import Git

from .checks_data import NAME
from .conftest import FakeConsole
from .publish_data import URL
from .test_git import commit_files, copy_clone
from .test_person import now, send
from .test_publish import BRANCH, Site, site  # noqa: F401
from .test_rules import add
from .test_send import approve, confirmed, go_on, look, to_package

MERGED = "Đã merge vào `main`. Agent ghi kết quả."


@pytest.fixture
def merging_site(site: Site, monkeypatch: pytest.MonkeyPatch) -> Site:  # noqa: F811
    """Nothing opens a pull request here, and the engine may merge."""
    monkeypatch.setattr(Declaration, "pull_request", lambda self: None)
    monkeypatch.setattr(Declaration, "merge", lambda self: "git")
    return site


@pytest.fixture
def opened(site: Site, monkeypatch: pytest.MonkeyPatch) -> Site:  # noqa: F811
    """The pull request is open; only the merge is left."""
    monkeypatch.setattr(Declaration, "merge", lambda self: "git")
    to_package(site)
    assert approve(site).go_on
    site.d.step()
    return site


def main(site: Site) -> Optional[str]:  # noqa: F811
    return site.origin.head("refs/heads/main")


def ids(site: Site) -> List[str]:  # noqa: F811
    return [i.id for i in now(site.d.flow.work).items]


def screen(site: Site) -> str:  # noqa: F811
    return person.screen(site.d.flow.work, now(site.d.flow.work))


def result(site: Site) -> str:  # noqa: F811
    site.d.step()
    return records.read(site.git, NAME, RESULT_FILE) or ""


def refuse_main(site: Site) -> Path:  # noqa: F811
    refusing = site.origin.root / "hooks" / "pre-receive"
    refusing.parent.mkdir(exist_ok=True)
    refusing.write_text(
        "#!/bin/sh\nwhile read a b ref; do case $ref in refs/heads/main) echo 'nhánh main được bảo vệ' >&2; exit 1;; esac; done\n",
        encoding="utf-8",
    )
    refusing.chmod(0o755)
    return refusing


def moved(tmp_path: Path) -> str:
    other = copy_clone(tmp_path, "other")
    theirs = commit_files(other, {"theirs.txt": b"x\n"})
    assert other.push("refs/heads/main", "refs/heads/main") is None
    return theirs


# --- a package of its own, once the pull request is open ------------------------------------------


def test_the_package_shows_what_is_merged_and_where(opened: Site) -> None:
    assert pending.MERGE in ids(opened) and "rollback" not in ids(opened)
    text = screen(opened)
    head = main(opened)
    assert head is not None and now(opened.d.flow.work).needs_code
    assert "CHỜ BẠN DUYỆT · duyệt là merge ngay, dưới tên bạn\n" in text
    [version] = [line for line in text.split("\n") if line.startswith("  bản đã rà     ")]
    assert "báo cáo lượt 1" in version and version.endswith(" file đổi")
    assert "  merge vào     main ở %s, đầu nhánh %s" % (publish.place(str(opened.origin.root)), head[:7]) in text
    assert "  phát hành     không: " in text and "  đường lui     Không phát hành: thay đổi chỉ nằm trong nhánh đích" in text
    assert "  PR            %s\n                engine không đọc CI của PR; xem ở link trước khi gõ\n" % URL in text
    assert "/aw-approve %s" % now(opened.d.flow.work).code in text and "merge ngay" in text


def test_before_the_pull_request_is_open_the_merge_is_announced_not_asked(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(Declaration, "merge", lambda self: "git")
    to_package(site)
    assert pending.MERGE not in ids(site)
    assert "và mở PR vào main; việc merge bạn duyệt riêng sau đó" in screen(site)
    site.opener.say("", "chưa đăng nhập", 1)
    assert approve(site).go_on
    site.d.step()
    assert now(site.d.flow.work).items == () and "CHƯA mở được PR" in look(site)  # no pull request, no merge


def test_a_branch_with_more_than_was_reviewed_is_not_offered(opened: Site, tmp_path: Path) -> None:
    other = copy_clone(tmp_path, "other")
    other.run("checkout", "-q", BRANCH)
    commit_files(other, {"theirs.txt": b"x\n"})
    assert other.push("refs/heads/" + BRANCH, "refs/heads/" + BRANCH) is None
    go_on(opened)
    assert now(opened.d.flow.work).items == () and "CHƯA rà" in look(opened)


def test_typing_the_code_merges(opened: Site) -> None:
    code, before, here = now(opened.d.flow.work).code, main(opened), opened.here()
    assert approve(opened) == person.Answer(True, "aw · " + MERGED)
    now_there = main(opened)
    assert now_there is not None and opened.git.parents(now_there) == [before, here]
    assert opened.git.tree(now_there, "") == opened.git.tree(here, "")
    assert "- Merged with: engine, mã %s\n" % code in result(opened)
    assert opened.d.step().kind == "done"


def test_the_result_names_the_person_and_the_code(opened: Site) -> None:
    code = now(opened.d.flow.work).code
    approve(opened)
    user = opened.git.user()
    assert user is not None
    text = result(opened)
    assert "- Merged by: %s <%s>\n- Merged with: engine, mã %s\n" % (user[0], user[1], code) in text
    assert "- Commit author: %s <%s>\n" % user in text and "- Detected: merge-commit\n" in text


def test_without_a_code_nothing_is_merged(opened: Site) -> None:
    before = main(opened)
    assert "duyệt là merge ngay" in look(opened)
    said = send(opened.d.flow, "aw-approve")
    assert not said.go_on and said.text.startswith("aw · CHƯA duyệt: gói này luôn cần gõ mã")
    assert send(opened.d.flow, "aw-approve", "0000").text.startswith("aw · CHƯA duyệt: mã 0000 không phải")
    opened.d.step()
    assert send(opened.d.flow, "aw", "ok").go_on in (True, False) and main(opened) == before


def test_the_code_changes_with_each_of_the_four(opened: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    codes = [now(opened.d.flow.work).code]
    plan = merging.planned(opened.ctx())
    assert plan is not None
    for changed in (replace(plan, version="sha256:" + "0" * 64), replace(plan, head=opened.here())):
        with monkeypatch.context() as patched:
            patched.setattr(merging, "planned", lambda ctx, found=changed: found)
            codes.append(now(opened.d.flow.work).code)
    delivery = opened.d.flow.work.path / "delivery.md"
    text = delivery.read_text(encoding="utf-8")
    for old, new in (("- Release: no: ", "- Release: no: lý do khác, "), ("Không phát hành: thay đổi", "Không phát hành; thay đổi")):
        assert old in text
        delivery.write_text(text.replace(old, new), encoding="utf-8")
        ctx = opened.ctx()
        codes.append(pending.code_of(pending.merge_items(ctx, plan, True)))
    delivery.write_text(text, encoding="utf-8")
    assert pending.code_of(pending.merge_items(opened.ctx(), plan, True)) == codes[0]
    assert len(set(codes)) == 5


def test_a_merge_that_fails_leaves_nothing_to_run_later(opened: Site) -> None:
    refusing, before = refuse_main(opened), main(opened)
    said = approve(opened)
    assert not said.go_on and said.text.startswith("aw · CHƯA merge: ") and "nhánh main được bảo vệ" in said.text.split("\n")[0]
    assert said.text.endswith(screen(opened))  # the package again, for the person to decide anew
    refusing.unlink()
    opened.d.step()
    go_on(opened)
    look(opened)
    opened.d.step()
    commands.send(opened.d.flow.work, True)
    assert main(opened) == before


def test_a_target_that_moves_after_the_package_was_seen(opened: Site, tmp_path: Path) -> None:
    code = now(opened.d.flow.work).code
    theirs = moved(tmp_path)
    said = send(opened.d.flow, "aw-approve", code)
    assert said == person.Answer(True, "aw · CHƯA merge: `main` vừa có commit mới, agent phải `aw sync` trước") and main(opened) == theirs
    assert opened.d.step().items == ["aw sync"]


def test_an_answer_that_was_lost_is_not_merged_twice(opened: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    push, fetch = Git.push, Git.fetch
    gone: List[int] = []

    def cut(self: Git, *args: Any, **more: Any) -> Optional[str]:
        known = self.run("rev-parse", "refs/remotes/origin/main").strip()
        assert push(self, *args, **more) is None
        self.run("update-ref", "refs/remotes/origin/main", known)  # git had no answer: it knows of no merge
        gone.append(1)
        return "git push lỗi (mã 128): fatal: the remote end hung up unexpectedly"

    monkeypatch.setattr(Git, "push", cut)
    monkeypatch.setattr(Git, "fetch", lambda self, *a, **k: "git fetch lỗi (mã 128): fatal: no route" if gone else fetch(self, *a, **k))
    code = now(opened.d.flow.work).code
    said = approve(opened)
    assert not said.go_on and "the remote end hung up" in said.text
    there = main(opened)
    monkeypatch.setattr(Git, "fetch", fetch)
    monkeypatch.setattr(Git, "push", lambda *a, **k: pytest.fail("merge lần hai"))
    assert send(opened.d.flow, "aw-approve", code) == person.Answer(True, "aw · " + MERGED) and main(opened) == there
    monkeypatch.setattr(Git, "push", push)
    assert "- Merged with: engine, mã %s\n" % code in result(opened)


def test_merging_by_hand_still_works(opened: Site) -> None:
    opened.origin.run("update-ref", "refs/heads/main", "refs/heads/" + BRANCH)
    go_on(opened)
    text = result(opened)
    assert "- Merged by: " in text and "Merged with" not in text
    assert opened.d.step().kind == "done"


def test_a_merge_by_hand_after_one_that_failed_is_theirs(opened: Site) -> None:
    refusing = refuse_main(opened)
    approve(opened)
    refusing.unlink()
    opened.origin.run("update-ref", "refs/heads/main", "refs/heads/" + BRANCH)
    assert "Merged with" not in result(opened)


def test_somebody_else_does_not_merge_in_the_name_of_who_confirmed(opened: Site) -> None:
    before = main(opened)
    opened.git.run("config", "user.email", "khac@example.com")
    said = approve(opened)
    assert not said.go_on and "không phải người đã xác nhận đường lui" in said.text and main(opened) == before


def test_rejecting_says_where_to(opened: Site) -> None:
    before = main(opened)
    said = send(opened.d.flow, "aw-reject", "chưa đúng ý tôi")
    assert "CHƯA ghi: chưa merge gì" in said.text and "/aw-reject review-report: <lý do>" in said.text and main(opened) == before


def test_a_rule_cannot_merge(opened: Site) -> None:
    for line in ("tự quyết: phát hiện nên sửa → sửa", "uỷ quyền: phạm vi, yêu cầu, thiết kế"):
        add(opened.git, line, NAME)
    for line in ("tự quyết: merge", "uỷ quyền: merge", "uỷ quyền: phát hành"):
        with pytest.raises(Refused):
            rules.parse(line)
    before = main(opened)
    assert opened.d.step().items == ["merge"]
    assert pending.MERGE in ids(opened) and main(opened) == before


# --- one package, when nothing opens a pull request -------------------------------------------------


def test_one_package_when_no_pull_request_is_declared(merging_site: Site) -> None:
    to_package(merging_site)
    assert ids(merging_site)[:2] == ["release", "rollback"] and pending.MERGE in ids(merging_site)
    text = screen(merging_site)
    assert "duyệt là merge ngay, dưới tên bạn" in text and text.count("  đường lui     ") == 1 and "  PR  " not in text
    assert "engine không biết CI có xanh không" in text
    code, here = now(merging_site.d.flow.work).code, merging_site.here()
    said = approve(merging_site)
    assert said == person.Answer(True, "aw · đã duyệt gói %s. %s" % (code, MERGED))
    assert confirmed(merging_site) and merging_site.there() is None
    there = main(merging_site)
    assert there is not None and merging_site.git.tree(there, "src") == merging_site.git.tree(here, "src")
    assert "- Merged with: engine, mã %s\n" % code in result(merging_site)


def test_the_marks_stay_when_the_merge_fails(merging_site: Site) -> None:
    refuse_main(merging_site)
    to_package(merging_site)
    code = now(merging_site.d.flow.work).code
    said = approve(merging_site)
    assert not said.go_on and said.text.startswith("aw · đã duyệt gói %s. CHƯA merge: " % code) and confirmed(merging_site)
    assert "rollback" not in ids(merging_site) and pending.MERGE in ids(merging_site)
    assert said.text.endswith(screen(merging_site)) and now(merging_site.d.flow.work).code != code


def test_work_of_the_agent_that_is_left_keeps_the_merge_out(merging_site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    from aw.checks import deploy

    to_package(merging_site)
    holds = deploy.holds
    monkeypatch.setattr(deploy, "holds", lambda ctx: [*holds(ctx), deploy.Hold("work", ["aw sync"], "…")])
    assert ids(merging_site) == ["release", "rollback"]


def test_nothing_declared_nothing_changes(merging_site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Declaration, "merge", lambda self: None)
    to_package(merging_site)
    before = main(merging_site)
    assert ids(merging_site) == ["release", "rollback"] and "CHỜ BẠN DUYỆT · một mã duyệt cả gói" in screen(merging_site)
    assert approve(merging_site).go_on and main(merging_site) == before
    assert "người merge bằng cách của bạn" in merging_site.d.step().text


# --- `aw merge` ------------------------------------------------------------------------------------


def test_merging_at_a_terminal(opened: Site) -> None:
    step = opened.d.step()
    assert "`aw merge`" in step.text and "tự merge" in step.text
    console = FakeConsole(["yes"])
    assert commands.merge(console, opened.d.flow.work) == "đã merge vào `main`; agent gọi `aw next` để ghi kết quả"
    assert "merge vào" in "\n".join(console.output) and "đường lui" in "\n".join(console.output) and URL in "\n".join(console.output)
    assert "- Merged with: engine, `aw merge`\n" in result(opened)


def test_a_terminal_merge_needs_a_yes_and_its_time(merging_site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    before = main(merging_site)
    with pytest.raises(Refused, match="chỉ còn chờ merge"):
        commands.merge(FakeConsole(["yes"]), merging_site.d.flow.work)
    merging_site.d.to_gate()
    with pytest.raises(Refused, match="không merge"):
        commands.merge(FakeConsole(["no"]), merging_site.d.flow.work)
    with pytest.raises(Refused):
        commands.merge(FakeConsole([], interactive=False), merging_site.d.flow.work)
    refusing = refuse_main(merging_site)
    with pytest.raises(Refused, match="CHƯA merge: .*được bảo vệ"):
        commands.merge(FakeConsole(["yes"]), merging_site.d.flow.work)
    refusing.unlink()
    monkeypatch.setattr(Declaration, "merge", lambda self: None)
    with pytest.raises(Refused, match="`Merge`"):
        commands.merge(FakeConsole(["yes"]), merging_site.d.flow.work)
    assert main(merging_site) == before
