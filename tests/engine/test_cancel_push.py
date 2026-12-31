"""A work that ends, or rests, while its pull request is open: the gate of the forge reads what is on `origin` (SP10b,
spec SP10 §5.4, SP14)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pytest

from aw import person, publish
from aw.git import Git

from .deploy_data import Deploy
from .publish_data import URL
from .test_git import commit_files, copy_clone
from .test_loop_deploy import at_deploy  # noqa: F401
from .test_person import now, send
from .test_publish import BRANCH, PUSH, Site, site  # noqa: F401
from .test_send import approve, go_on, to_package

ENDS = "huỷ việc: khách không cần nữa"


def remote_gate(d: Deploy, folder: Path) -> Dict[str, Any]:
    """What the check of the pull request finds: a fresh clone at what was pushed."""
    d.repo.run("clone", "-q", "--branch", BRANCH, str(d.origin.root), str(folder))
    with pytest.MonkeyPatch.context() as there:
        there.chdir(folder)
        _, said = d.flow.run("gate", "--commit", str(d.origin.head("refs/heads/" + BRANCH)), "--json")
    found: Dict[str, Any] = json.loads(said.strip().splitlines()[-1])
    return found


@pytest.fixture
def opened(site: Site) -> Site:  # noqa: F811
    """The branch is on `origin`, and the engine opened its pull request."""
    to_package(site)
    approve(site)
    assert site.there() == site.here()
    return site


def test_ending_the_work_closes_the_gate_of_the_pull_request(opened: Site, tmp_path: Path) -> None:
    flow = opened.d.flow
    assert remote_gate(opened.d, tmp_path / "before")["open"]
    shown = send(flow, "aw", ENDS).text
    assert "engine đẩy dấu huỷ lên nhánh, để cổng của PR đóng" in shown and "đóng PR " + URL in shown, shown
    assert opened.there() != opened.here()  # nothing goes out before the code is typed
    said = send(flow, "aw-approve", now(flow.work).code).text
    assert "đã huỷ việc này" in said and "Đã đẩy dấu huỷ: cổng của PR đóng" in said, said
    assert opened.there() == opened.here()
    found = remote_gate(opened.d, tmp_path / "after")
    assert not found["open"] and "huỷ" in "".join(found["problems"])


def test_taking_the_end_back_opens_it_again(opened: Site, tmp_path: Path) -> None:
    flow = opened.d.flow
    send(flow, "aw", ENDS)
    send(flow, "aw-approve", now(flow.work).code)
    go_on(opened)
    said = go_on(opened).text
    assert "đã rút lệnh huỷ" in said and "Đã đẩy lên nhánh" in said, said
    assert opened.there() == opened.here() and remote_gate(opened.d, tmp_path / "again")["open"]
    assert go_on(opened).text.startswith("aw · PR đang mở: %s; chưa thấy merge" % URL)  # its own commits are no stranger's


def test_a_push_that_fails_leaves_the_line_to_type(opened: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    flow = opened.d.flow
    send(flow, "aw", ENDS)
    monkeypatch.setattr(Git, "push", lambda *a, **k: "git push lỗi (mã 128): fatal: hết giờ")
    said = send(flow, "aw-approve", now(flow.work).code).text
    assert "đã huỷ việc này" in said and "cổng của PR vẫn mở" in said and "hết giờ" in said and PUSH in said, said
    assert "CHƯA ghi" not in said  # the end itself is kept


def test_a_strangers_commit_on_the_branch_is_left_alone(opened: Site, tmp_path: Path) -> None:
    flow = opened.d.flow
    other = copy_clone(tmp_path, "other")
    other.run("checkout", "-q", BRANCH)
    commit_files(other, {"khác.txt": b"x\n"}, "ai đó đẩy")
    other.run("push", "-q", "origin", "HEAD:refs/heads/" + BRANCH)
    strange = opened.there()
    send(flow, "aw", ENDS)
    said = send(flow, "aw-approve", now(flow.work).code).text
    assert "cổng của PR vẫn mở" in said and opened.there() == strange, said


def test_code_written_since_is_not_sent_with_the_mark(opened: Site) -> None:
    """Nobody reviewed it: the person closes the pull request, or pushes by hand."""
    flow = opened.d.flow
    commit_files(opened.git, {"src/app/more.py": b"y = 1\n"}, "sửa tiếp")
    was = opened.there()
    shown = send(flow, "aw", ENDS).text
    assert "engine đẩy" not in shown and "đóng PR " + URL in shown, shown
    said = send(flow, "aw-approve", now(flow.work).code).text
    assert opened.there() == was and "cổng của PR vẫn mở" in said, said


def test_a_branch_the_person_pushed_is_theirs_to_push_again(at_deploy: Deploy, tmp_path: Path) -> None:  # noqa: F811
    at_deploy.to_gate()
    flow = at_deploy.flow
    flow.git.run("push", "-q", "origin", BRANCH)
    shown = send(flow, "aw", ENDS).text
    assert "đóng pull request của nhánh này, nếu đã mở" in shown and PUSH in shown, shown
    said = send(flow, "aw-approve", now(flow.work).code).text
    assert "chỉ đóng khi bạn đẩy" in said and PUSH in said, said
    flow.git.run("push", "-q", "origin", BRANCH)
    assert not remote_gate(at_deploy, tmp_path / "ci")["open"]


def test_a_branch_that_never_left_the_machine_asks_for_nothing(site: Site) -> None:  # noqa: F811
    flow = site.d.flow
    shown = send(flow, "aw", ENDS).text
    assert "bạn tự làm" not in shown and "đẩy" not in shown, shown
    said = send(flow, "aw-approve", now(flow.work).code).text
    assert said == "aw · đã huỷ việc này. Nhánh, hồ sơ và worktree còn nguyên; đổi ý thì gõ /aw tiếp."
    assert site.there() is None


def test_resting_does_not_reach_the_pull_request_and_says_so(opened: Site) -> None:
    was = opened.there()
    said = send(opened.d.flow, "aw", "dừng: chờ đối tác").text
    assert "tạm dừng" in said and "PR đang mở chưa biết điều này" in said, said
    said = send(opened.d.flow, "aw", "bỏ khoá theo IP đi nhé").text
    assert "PR đang mở chưa biết điều này" in said and opened.there() == was, said


def test_a_branch_pushed_with_no_pull_request_known_is_not_called_open(at_deploy: Deploy) -> None:  # noqa: F811
    at_deploy.to_gate()
    at_deploy.flow.git.run("push", "-q", "origin", BRANCH)
    for words in ("dừng: chờ đối tác", "bỏ khoá theo IP đi nhé"):
        said = send(at_deploy.flow, "aw", words).text
        assert "PR đang mở" not in said and "Nhánh ở origin chưa biết điều này: có PR thì đừng merge lúc này." in said, said


def test_the_terminal_pushes_too(opened: Site) -> None:
    flow = opened.d.flow
    send(flow, "aw", ENDS)
    said = flow.ok("confirm", "DIR-1", answers=["yes"])
    assert "Đã đẩy dấu huỷ" in said and opened.there() == opened.here(), said
    said = flow.ok("reject", "DIR-1", "làm tiếp", answers=["yes"])
    assert "Đã đẩy lên nhánh" in said and opened.there() == opened.here(), said
    assert publish.kept(opened.ctx()) is not None and person.waiting(flow.work) is not None
