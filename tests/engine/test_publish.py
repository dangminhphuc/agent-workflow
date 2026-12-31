"""`aw.publish` (spec SP25 §5.2-§5.5): the branch goes to `origin`, the declared command opens the pull request."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, List, Optional

import pytest

from aw import publish
from aw.checks import Context
from aw.declaration import Declaration
from aw.git import Git

from .checks_data import NAME
from .deploy_data import Deploy
from .publish_data import URL, Opener
from .test_declaration import fake_secret
from .test_git import commit_files, copy_clone, hook
from .verify_flow import adopt_verify

BRANCH = "aw/" + NAME
PUSH = "! git push origin " + BRANCH


class Site:
    """A work whose report is approved, `origin` a bare repo, and the command that opens the pull request."""

    def __init__(self, d: Deploy, opener: Opener) -> None:
        self.d, self.opener = d, opener
        self.git, self.origin = d.flow.git, d.origin

    def ctx(self) -> Context:
        found: Context = self.d.ctx()
        return found

    def run(self) -> publish.Kept:
        return publish.run(self.ctx(), "Tiêu đề", "Lời.\n")

    def there(self) -> Optional[str]:
        """The head of the branch of the work on `origin`."""
        return self.origin.head("refs/heads/" + BRANCH)

    def here(self) -> str:
        head = self.git.head("HEAD")
        assert head is not None
        return head

    def lines(self) -> List[str]:
        return publish.lines(self.ctx())


@pytest.fixture
def site(
    deploy_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Site:
    d = Deploy.adopt(adopt_verify(deploy_template, tmp_path, monkeypatch, capsys), Git(tmp_path / "origin.git"))
    opener = Opener(tmp_path / "opener")
    monkeypatch.setattr(Declaration, "pull_request", lambda self: opener.command)
    return Site(d, opener)


def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refused(*args: Any, **more: Any) -> Any:
        raise AssertionError("git ra mạng: %r" % (args,))

    monkeypatch.setattr(Git, "_asked", refused)


# --- done ------------------------------------------------------------------------------------------


def test_the_branch_is_pushed_and_the_pull_request_opened(site: Site) -> None:
    assert site.there() is None
    found = site.run()
    assert site.there() == site.here()
    assert site.opener.asked() == [
        {"format": "aw-pr/1", "base": "main", "head": BRANCH, "commit": site.here(), "title": "Tiêu đề", "body": "Lời.\n"}
    ]
    assert (found.pushed, found.url, found.problem) == (True, URL, "")
    assert publish.kept(site.ctx()) == found
    assert publish.answer(found) == "Đã đẩy nhánh, đã mở PR: " + URL
    reviewed = publish.reviewed(site.ctx())
    assert site.lines() == ["PR đã mở: %s (đã đẩy đúng bản đã rà ở %s)" % (URL, reviewed[:7]), "Merge PR đó xong thì nhắn “tiếp”."]


def test_nothing_is_said_where_nothing_is_declared(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Declaration, "pull_request", lambda self: None)
    assert publish.command(site.ctx()) is None and site.lines() == []


def test_a_declaration_not_approved_declares_nothing(site: Site) -> None:
    ctx = site.ctx()
    assert ctx.declaration is not None and publish.command(ctx) == site.opener.command
    ctx.declaration.unapproved_parts.append("Pull request")
    assert publish.command(ctx) is None and publish.lines(ctx) == []


def test_running_again_pushes_nothing_new(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    first = site.run()
    monkeypatch.setattr(Git, "push", lambda *a, **k: pytest.fail("đẩy lần nữa"))
    assert site.run() == first
    assert len(site.opener.asked()) == 2  # the command finds its own pull request again


def test_a_push_done_by_hand_is_enough(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    site.git.run("push", "-q", "origin", "HEAD:refs/heads/" + BRANCH)
    monkeypatch.setattr(Git, "push", lambda *a, **k: pytest.fail("đẩy lần nữa"))
    assert site.run().url == URL


def test_the_branch_goes_on_from_where_origin_is(site: Site) -> None:
    site.run()
    commit_files(site.git, {"docs/aw/%s/ghi.txt" % NAME: b"x\n"})
    assert site.run().pushed and site.there() == site.here()


def test_cut_between_the_push_and_the_pull_request(site: Site) -> None:
    assert site.git.push(site.here(), "refs/heads/" + BRANCH) is None
    assert publish.kept(site.ctx()) is None
    assert site.lines() == ["Chưa đẩy nhánh, chưa mở PR: chạy `aw publish`."]
    assert site.run().url == URL


# --- not pushed ------------------------------------------------------------------------------------


def test_someone_elses_commit_is_never_overwritten(site: Site, tmp_path: Path) -> None:
    site.run()
    other = copy_clone(tmp_path, "other")
    other.run("checkout", "-q", BRANCH)
    theirs = commit_files(other, {"theirs.txt": b"x\n"})
    assert other.push("refs/heads/" + BRANCH, "refs/heads/" + BRANCH) is None
    commit_files(site.git, {"src/app/more.py": b"y = 1\n"})
    found = site.run()
    assert not found.pushed and found.url is None and "có commit máy này chưa có" in found.problem
    assert site.there() == theirs
    # also when this repo has seen that commit
    assert site.git.fetch(BRANCH) is None
    assert "có commit máy này chưa có" in site.run().problem and site.there() == theirs


def test_a_repo_without_origin_is_told_so(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    site.git.run("remote", "remove", "origin")
    no_network(monkeypatch)
    found = site.run()
    assert not found.pushed and "`origin`" in found.problem
    assert publish.answer(found).startswith("CHƯA đẩy được nhánh: ") and site.opener.asked() == []


def test_a_push_that_fails_says_why_and_how_to_go_on(site: Site, tmp_path: Path) -> None:
    site.git.run("config", "remote.origin.url", str(tmp_path / "khong-co.git"))
    found = site.run()
    assert not found.pushed and "does not appear to be a git repository" in found.problem, found
    said = publish.answer(found)
    assert said == "CHƯA đẩy được nhánh: " + found.problem and "\n" not in said
    assert site.lines() == [said, "Sửa xong thì chạy `aw publish` để engine thử lại, hay tự đẩy:", PUSH]


@pytest.mark.parametrize(
    "said, told",
    [
        (
            "git@github.com: Permission denied (publickey).\r\nfatal: Could not read from remote repository.\n\n"
            "Please make sure you have the correct access rights\nand the repository exists.",
            "git@github.com: Permission denied (publickey).",
        ),
        (
            "Warning: Permanently added 'github.com' to the list of known hosts.\nHost key verification failed.\nfatal: Could not read",
            "Host key verification failed.",
        ),
        ("To /x/origin.git\n ! [rejected]        a -> b (fetch first)\nerror: failed\nhint: Updates", "! [rejected]        a -> b (fetch first)"),
    ],
)
def test_the_line_of_git_that_says_why(said: str, told: str) -> None:
    assert publish.git_reason("git push lỗi (mã 128): " + said) == told


# --- secrets ---------------------------------------------------------------------------------------


def test_a_secret_only_in_an_old_commit_stops_the_push(site: Site) -> None:
    secret = fake_secret()
    old = commit_files(site.git, {"src/app/k.py": ("KEY = '%s'\n" % secret).encode()})
    (site.git.root / "src" / "app" / "k.py").unlink()
    site.git.commit(["src/app/k.py"], "bỏ khoá")
    found = site.run()
    assert publish.leaked(site.ctx(), site.here()) == ["%s src/app/k.py" % old[:7]]
    assert not found.pushed and "%s src/app/k.py" % old[:7] in found.problem and "thu hồi" in found.problem
    assert site.there() is None and site.opener.asked() == []
    assert secret not in " ".join([*site.lines(), publish.answer(found), kept_file(site)])


def test_a_secret_still_in_the_reviewed_change_does_not(site: Site) -> None:
    commit_files(site.git, {"src/app/k.py": ("KEY = '%s'\n" % fake_secret()).encode()})
    commit_files(site.git, {"src/app/k.py": ("KEY = '%s'\n# giả\n" % fake_secret()).encode()})
    assert publish.leaked(site.ctx(), site.here()) == [] and site.run().pushed


def test_a_secret_of_the_target_does_not(site: Site) -> None:
    line = "KEY = '%s'\n" % fake_secret()
    commit_files(site.d.repo, {"src/lib/conf.py": line.encode()})
    assert site.d.repo.push("refs/heads/main", "refs/heads/main") is None and site.git.fetch("main") is None
    commit_files(site.git, {"src/lib/conf.py": (line + "x = 1\n").encode()})
    (site.git.root / "src" / "lib" / "conf.py").unlink()
    site.git.commit(["src/lib/conf.py"], "bỏ")
    assert publish.leaked(site.ctx(), site.here()) == []


def pem(words: str) -> bytes:
    """A block with the shape of a private key; the first line is the same for every one of them."""
    return ("-----BEGIN RSA %s KEY-----\n%s\n%s\n-----END RSA %s KEY-----\n" % ("PRIVATE", words * 8, words * 4, "PRIVATE")).encode()


def test_a_private_key_is_not_cleared_by_another_one(site: Site) -> None:
    """All private keys start with the same line: a dummy one in the place of the real one says nothing of it."""
    old = commit_files(site.git, {"src/app/test.pem": pem("dGhhdA")})
    commit_files(site.git, {"src/app/test.pem": pem("Z2lh"), "src/app/other.pem": pem("a2hhYw")})
    assert publish.leaked(site.ctx(), site.here()) == ["%s src/app/test.pem" % old[:7]]
    assert not site.run().pushed and site.there() is None


def test_a_private_key_is_not_cleared_by_the_dummy_of_the_target(site: Site) -> None:
    """Put back as the target has it, the file is no longer part of the change that was reviewed."""
    commit_files(site.d.repo, {"src/lib/test.pem": pem("Z2lh")})
    assert site.d.repo.push("refs/heads/main", "refs/heads/main") is None and site.git.fetch("main") is None
    old = commit_files(site.git, {"src/lib/test.pem": pem("dGhhdA")})
    commit_files(site.git, {"src/lib/test.pem": pem("Z2lh")})
    assert publish.leaked(site.ctx(), site.here()) == ["%s src/lib/test.pem" % old[:7]]


def test_a_private_key_that_still_stands_is_cleared(site: Site) -> None:
    """The same key, moved in its file or saved with other line ends, was seen in the change."""
    commit_files(site.git, {"src/app/test.pem": pem("Z2lh")})
    commit_files(site.git, {"src/app/test.pem": b"# gi\xe1\xba\xa3\r\n" + pem("Z2lh").replace(b"\n", b"\r\n")})
    assert publish.leaked(site.ctx(), site.here()) == []


def test_a_private_key_without_an_end_is_read_to_the_end_of_the_file(site: Site) -> None:
    cut = pem("dGhhdA").rsplit(b"-----END", 1)[0]
    old = commit_files(site.git, {"src/app/test.pem": cut})
    commit_files(site.git, {"src/app/test.pem": pem("Z2lh")})
    assert publish.leaked(site.ctx(), site.here()) == ["%s src/app/test.pem" % old[:7]]


def test_a_file_that_is_no_text_is_not_read(site: Site) -> None:
    raw = ("KEY = '%s'\n" % fake_secret()).encode()
    commit_files(site.git, {"src/app/a.bin": b"\0" + raw, "src/app/b.bin": b"\xff\xfe" + raw})
    for name in ("a.bin", "b.bin"):
        (site.git.root / "src" / "app" / name).unlink()
    site.git.commit(["src/app/a.bin", "src/app/b.bin"], "bỏ")
    assert publish.leaked(site.ctx(), site.here()) == []


# --- where the push goes ---------------------------------------------------------------------------


def test_no_tag_goes_along(site: Site) -> None:
    """A tag can start a release: only the branch was approved."""
    site.git.run("config", "push.followTags", "true")
    site.git.run("tag", "-a", "v9.9.9", "-m", "thử")
    assert site.run().pushed and site.origin.run("tag", "--list") == ""


def test_an_origin_that_pushes_to_another_repo_is_refused(site: Site, tmp_path: Path) -> None:
    """A fork: the pull request would be opened inside it, and its merge never reach the target."""
    fork = tmp_path / "me" / "shop.git"
    site.git.run("init", "-q", "--bare", str(fork))
    site.git.run("config", "remote.origin.pushurl", str(fork))
    found = site.run()
    assert not found.pushed and not found.by_hand and "repo khác" in found.problem
    assert site.there() is None and Git(fork).head("refs/heads/" + BRANCH) is None and site.opener.asked() == []
    assert publish.before(site.ctx()) == ["duyệt gói này thì engine chưa đẩy được: " + found.problem]


@pytest.mark.parametrize(
    "one, other, same",
    [
        ("https://github.com/acme/shop", "git@github.com:Acme/shop.git", True),
        ("https://github.com/acme/shop.git", "git@github-work:acme/shop.git", True),  # an alias of ~/.ssh/config
        ("https://mirror.local/github/acme/shop.git", "git@github.com:acme/shop.git", True),
        ("https://host/scm/acme/shop.git", "ssh://git@host:7999/acme/shop.git", True),
        ("https://dev.azure.com/o/p/_git/shop", "git@ssh.dev.azure.com:v3/o/p/shop", True),
        ("https://github.com/acme/shop", "git@github.com:me/shop.git", False),
        ("https://github.com/acme/shop", "https://github.com/acme/shop-fork", False),
        ("", "", False),
    ],
)
def test_whether_two_addresses_are_of_one_repo(one: str, other: str, same: bool) -> None:
    assert publish.same_repo(one, other) is same and publish.same_repo(other, one) is same


# --- the person pushes -----------------------------------------------------------------------------


def by_hand(site: Site, reason: str) -> None:
    assert reason in (publish.by_hand(site.ctx()) or "")
    assert site.lines()[0].startswith("Bạn tự đẩy nhánh, vì ")  # said before anything ran
    found = site.run()
    assert not found.pushed and site.there() is None and site.opener.asked() == []
    assert publish.answer(found) == "Bạn đẩy nhánh rồi gõ `/aw tiếp`: " + found.problem and reason in found.problem
    assert site.lines() == ["Bạn tự đẩy nhánh, vì %s:" % found.problem, PUSH, "Đẩy xong thì chạy `aw publish` để engine mở PR."]
    site.git.run("push", "-q", "origin", "HEAD:refs/heads/" + BRANCH)
    assert site.run().url == URL and site.lines()[0].startswith("PR đã mở: ")


def test_a_repo_with_a_pre_push_hook_is_left_to_the_person(site: Site) -> None:
    hook(site.d.repo, "pre-push", "exit 0")
    by_hand(site, "`pre-push`")


def test_an_origin_with_two_places_to_push_to_is_too(site: Site, tmp_path: Path) -> None:
    """The package names one place; git would send the branch to both."""
    backup = tmp_path / "backup.git"
    site.git.run("init", "-q", "--bare", str(backup))
    for url in (str(tmp_path / "origin.git"), str(backup)):
        site.git.run("config", "--add", "remote.origin.pushurl", url)
    by_hand(site, "2 địa chỉ đẩy")


def test_a_change_with_a_large_file_pointer_is_too(site: Site) -> None:
    commit_files(site.git, {".gitattributes": b"*.bin filter=lfs -text\n", "src/app/m.bin": b"version https://git-lfs\n"})
    by_hand(site, "src/app/m.bin")


# --- the command that opens it ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "said, why",
    [
        ({"out": "https://x/1"}, "aw-pr/1"),
        ({"out": '["aw-pr/1"]'}, "aw-pr/1"),
        ({"out": '{"format": "aw-pr/2", "url": "%s"}' % URL}, "aw-pr/1"),
        ({"out": '{"format": "aw-pr/1"}'}, "`url`"),
        ({"out": '{"format": "aw-pr/1", "url": "ftp://h/x"}'}, "`url`"),
        ({"out": '{"format": "aw-pr/1", "url": "https://u:p@h/x"}'}, "`url`"),
        ({"out": '{"format": "aw-pr/1", "url": "https://h/%s"}' % ("x" * 300)}, "`url`"),
        ({"out": '{"format": "aw-pr/1", "url": "https://h/a b"}'}, "`url`"),
        ({"out": '{"format": "aw-pr/1", "url": "https://"}'}, "`url`"),
        ({"out": '{"format": "aw-pr/1", "url": "%s", "x": "%s"}' % (URL, "y" * 70000)}, "64 KiB"),
        ({"code": 1}, "mã 1"),
        ({"code": 1, "err": "dòng đầu\nchưa đăng nhập\n\n"}, "chưa đăng nhập"),
        ({"sleep": 30}, "giây"),
    ],
    ids=lambda v: v if isinstance(v, str) else "-".join(sorted(v)),
)
def test_an_answer_that_is_not_the_contract(site: Site, said: Any, why: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(publish, "TIMEOUT", 1.0 if "sleep" in said else 60.0)
    site.opener.say(**said)
    found = site.run()
    assert found.pushed and found.url is None and why in found.problem, found
    said_now = publish.answer(found)
    assert said_now == "Đã đẩy nhánh, CHƯA mở được PR: " + found.problem and "p@h" not in said_now
    assert site.lines() == [said_now, "Tự mở PR trên web, hay chạy `aw publish` để engine thử lại."]


def test_a_program_that_is_not_there(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Declaration, "pull_request", lambda self: "khong-co-lenh-nay mo")
    found = site.run()
    assert found.pushed and found.url is None and "không tìm thấy" in found.problem


def test_no_user_or_password_is_shown_or_kept(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    with monkeypatch.context() as same:
        same.setattr(Git, "fetch_url", lambda self: "https://127.0.0.1:9/acme/shop.git")
        site.git.run("config", "remote.origin.pushurl", "https://me:tok123@127.0.0.1:9/acme/shop.git")
        found = site.run()
        assert not found.pushed and "127.0.0.1" in found.problem
    site.git.run("config", "--unset", "remote.origin.pushurl")
    site.opener.say(err="lỗi ở https://me:tok123@host/x\n", code=1)
    later = site.run()
    assert later.pushed and "https://host/x" in later.problem
    site.opener.say(err="token %s\n" % fake_secret(), code=1)
    hidden = site.run()
    everything = " ".join([found.problem, later.problem, hidden.problem, *site.lines(), kept_file(site)])
    assert "tok123" not in everything and "me:" not in everything and fake_secret() not in everything


@pytest.mark.parametrize(
    "url, wanted",
    [
        ("https://github.com/acme/shop.git", "github.com/acme/shop"),
        ("https://me:tok@github.com:8443/acme/shop", "github.com/acme/shop"),
        ("git@github.com:acme/shop.git", "github.com/acme/shop"),
        ("ssh://git@host.vn:22/acme/shop.git/", "host.vn/acme/shop"),
        ("https://a@b:p@ss@host/acme/shop", "host/acme/shop"),
        ("/srv/git/shop.git", "/srv/git/shop"),
        ("file:///srv/git/shop.git", "/srv/git/shop"),
        ("C:\\git\\shop.git", "C:\\git\\shop"),
        # what is left may hold a password or a token: no place is named then
        ("https://me:p/ss@host/acme/shop", "`origin`"),
        ("https://host/acme/shop.git?private_token=abc", "`origin`"),
        ("https://host/acme/shop#abc", "`origin`"),
        ("me:p/ss@host:acme/shop", "`origin`"),
    ],
)
def test_the_place_named_to_the_person(url: str, wanted: str) -> None:
    assert publish.place(url) == wanted


# --- what is kept ----------------------------------------------------------------------------------


def kept_file(site: Site) -> str:
    path = site.git.root / ".aw" / "publish" / (NAME + ".json")
    return path.read_text(encoding="utf-8") if path.exists() else ""


def test_another_version_of_the_change_starts_over(site: Site) -> None:
    site.run()
    commit_files(site.git, {"docs/aw/%s/ghi.txt" % NAME: b"x\n"})
    assert publish.kept(site.ctx()) is not None  # a record of the work is not the change
    commit_files(site.git, {"src/app/more.py": b"y = 1\n"})
    assert publish.kept(site.ctx()) is None
    assert site.lines() == ["PR đang mở (%s) chưa có phần mới sửa: chạy `aw publish`." % URL]
    site.opener.say(code=1)
    site.run()
    commit_files(site.git, {"src/app/more.py": b"y = 2\n"})  # and this time no link is known
    assert site.lines() == ["Chưa đẩy nhánh, chưa mở PR: chạy `aw publish`."]


@pytest.mark.parametrize("text", ["", "[]", '{"format": 2}', '{"format": 1, "version": "x"}', "{"])
def test_a_broken_file_is_as_if_it_never_ran(site: Site, text: str) -> None:
    site.run()
    (site.git.root / ".aw" / "publish" / (NAME + ".json")).write_text(text, encoding="utf-8")
    assert publish.kept(site.ctx()) is None
    assert site.run().url == URL


def test_git_does_not_see_what_is_kept(site: Site) -> None:
    before = site.git.dirty()
    site.run()
    assert json.loads(kept_file(site))["format"] == 1 and site.git.dirty() == before


def test_the_log_holds_no_place(site: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from aw import journal

    monkeypatch.delenv("AW_LOG", raising=False)
    with journal.timed("cli", "publish", here=site.git.root):
        site.run()
        site.opener.say(code=1)
        site.run()
    lines = [
        json.loads(line)
        for path in (site.d.repo.root / ".aw" / "log").glob("*.jsonl")
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    told = [(x["name"], x.get("outcome")) for x in lines if x["kind"] == "publish"]
    assert told == [("push", "done"), ("open", "done"), ("push", "done"), ("open", "failed")]
    text = json.dumps(lines)
    assert "acme" not in text and BRANCH not in text and os.fspath(tmp_path) not in text
