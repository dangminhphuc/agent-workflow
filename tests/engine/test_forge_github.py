"""`aw forge github` (spec SP25 §5.3): the pull request of a branch, through the `gh` the person signed in with."""

from __future__ import annotations

import io
import json
import os
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw import cli
from aw.adapters import github
from aw.git import Git

URL = "https://github.com/acme/shop/pull/12"
HEAD = "aw/2026-11-30-khoa-tai-khoan"
REQUEST = {"format": "aw-pr/1", "base": "main", "head": HEAD, "commit": "3" * 40, "title": "Khoá", "body": "Lời mới.\n"}

_GH = """import json, os, pathlib, sys
here = pathlib.Path(__file__).parent
given = sys.stdin.read() if "--input" in sys.argv else ""
with open(here / "calls.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "given": given, "prompt": os.environ.get("GH_PROMPT_DISABLED")}) + "\\n")
say = json.loads((here / "say.json").read_text(encoding="utf-8"))
method = sys.argv[sys.argv.index("--method") + 1]
code, out, err = say.get(method, [0, "", ""])
sys.stdout.write(out)
sys.stderr.write(err)
sys.exit(code)
"""


class Gh:
    """A `gh` in `PATH` that keeps how it was called and answers what the test says."""

    def __init__(self, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.folder = folder
        folder.mkdir()
        (folder / "gh.py").write_text(_GH, encoding="utf-8")
        program = folder / "gh"
        program.write_text("#!/bin/sh\nexec %s %s \"$@\"\n" % (shlex.quote(sys.executable), shlex.quote(str(folder / "gh.py"))), encoding="utf-8")
        program.chmod(0o755)
        monkeypatch.setenv("PATH", os.pathsep.join([str(folder), os.environ["PATH"]]))
        self.say()

    def say(self, found: Any = (), code: int = 0, err: str = "", **more: Any) -> None:
        answers = {"GET": [code, json.dumps(list(found)), err], "POST": [0, json.dumps({"html_url": URL}), ""], "PATCH": [0, "{}", ""]}
        answers.update(more)
        (self.folder / "say.json").write_text(json.dumps(answers), encoding="utf-8")

    def calls(self) -> List[Dict[str, Any]]:
        path = self.folder / "calls.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def pull(body: Optional[str], head: str = HEAD, base: str = "main") -> Dict[str, Any]:
    return {"number": 12, "html_url": URL, "body": body, "head": {"ref": head}, "base": {"ref": base}}


@pytest.fixture
def gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Gh:
    if sys.platform == "win32":
        pytest.skip("chương trình giả là script sh")
    return Gh(tmp_path / "bin", monkeypatch)


@pytest.fixture
def shop(repo: Git, monkeypatch: pytest.MonkeyPatch) -> Git:
    repo.run("remote", "add", "origin", "https://github.com/acme/shop.git")
    monkeypatch.chdir(repo.root)
    return repo


def ask(monkeypatch: pytest.MonkeyPatch, request: Any = REQUEST) -> int:
    text = request if isinstance(request, str) else json.dumps(request)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8"))
    return cli.main(["forge", "github"])


# --- making it, finding it -------------------------------------------------------------------------


def test_no_pull_request_yet_one_is_made(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert ask(monkeypatch) == 0
    assert json.loads(capsys.readouterr().out) == {"format": "aw-pr/1", "url": URL}
    look, make = gh.calls()
    api = ["api", "--hostname", "github.com", "--method"]
    assert look["argv"] == [*api, "GET", "repos/acme/shop/pulls", "-f", "state=open", "-f", "head=acme:" + HEAD, "-f", "base=main"]
    assert make["argv"] == [*api, "POST", "repos/acme/shop/pulls", "--input", "-"]
    sent = json.loads(make["given"])
    assert (sent["title"], sent["head"], sent["base"]) == ("Khoá", HEAD, "main")
    assert sent["body"] == "<!-- aw:begin -->\nLời mới.\n<!-- aw:end -->\n"
    assert look["prompt"] == make["prompt"] == "1"


def test_an_open_one_is_used_and_its_part_rewritten(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh.say([pull("Của tôi.\r\n<!-- aw:begin -->\r\nLời cũ.\r\n<!-- aw:end -->\r\nCuối.")])
    assert ask(monkeypatch) == 0
    assert json.loads(capsys.readouterr().out)["url"] == URL
    _, change = gh.calls()
    assert change["argv"][3:] == ["--method", "PATCH", "repos/acme/shop/pulls/12", "--input", "-"]
    assert json.loads(change["given"]) == {"body": "Của tôi.\r\n<!-- aw:begin -->\nLời mới.\n<!-- aw:end -->\r\nCuối."}


@pytest.mark.parametrize("body", [None, "", "Lời của tôi.", "<!-- aw:end --> x <!-- aw:begin -->"])
def test_words_the_person_wrote_stay(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, body: Optional[str]) -> None:
    gh.say([pull(body)])
    assert ask(monkeypatch) == 0
    assert [c["argv"][4] for c in gh.calls()] == ["GET"]


def test_the_same_words_are_not_sent_again(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    gh.say([pull("<!-- aw:begin -->\nLời mới.\n<!-- aw:end -->\n")])
    assert ask(monkeypatch) == 0
    assert [c["argv"][4] for c in gh.calls()] == ["GET"]


def test_a_pull_request_whose_words_could_not_be_changed_is_still_the_one(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh.say([pull("<!-- aw:begin -->\nCũ.\n<!-- aw:end -->")], PATCH=[1, "", "gh: Resource not accessible (HTTP 403)\n"])
    assert ask(monkeypatch) == 0
    assert json.loads(capsys.readouterr().out)["url"] == URL


def test_a_pull_request_of_another_branch_is_not_taken(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    gh.say([pull("x", head="other"), pull("x", base="v1")])  # what GitHub lists when it takes no notice of a filter
    assert ask(monkeypatch) == 0
    assert [c["argv"][4] for c in gh.calls()] == ["GET", "POST"]


# --- the repo ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url, host",
    [
        ("https://github.com/acme/shop", "github.com"),
        ("https://me:tok123@github.com/acme/shop.git", "github.com"),
        ("https://git.acme.vn:8443/acme/shop.git/", "git.acme.vn"),
        ("git@github.com:acme/shop.git", "github.com"),
        ("ssh://git@git.acme.vn:22/acme/shop", "git.acme.vn"),
        ("ssh://git@ssh.github.com:443/acme/shop.git", "github.com"),
    ],
)
def test_the_repo_is_read_from_every_form_of_origin(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, url: str, host: str) -> None:
    shop.run("remote", "set-url", "origin", url)
    assert ask(monkeypatch) == 0
    assert all(c["argv"][2] == host and c["argv"][5] == "repos/acme/shop/pulls" for c in gh.calls())
    assert "tok123" not in json.dumps(gh.calls())


@pytest.mark.parametrize("url", ["/srv/git/shop.git", "file:///srv/git/shop.git", "https://github.com/shop", "C:\\git\\shop", "https://me:tok123@h/a b/c"])
def test_an_origin_that_is_no_repo_of_a_forge_is_said(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], url: str
) -> None:
    shop.run("remote", "set-url", "origin", url)
    assert ask(monkeypatch) == 1
    said = capsys.readouterr()
    assert said.out == "" and "`origin`" in said.err and "tok123" not in said.err and gh.calls() == []


# --- the words --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, wanted",
    [
        ("@ai xem", "@<!-- -->ai xem"),
        ("(@ai)", "(@<!-- -->ai)"),
        ("sửa #12", "sửa #<!-- -->12"),
        ("GH-12", "GH-<!-- -->12"),
        ("## Đầu mục", "## Đầu mục"),
        ("5 @ 3 giờ, C# 12", "5 @ 3 giờ, C# 12"),
        ("Closes https://github.com/a/b/issues/3", "C<!-- -->loses https://github.com/a/b/issues/3"),
        ("fixed: <https://github.com/a/b/issues/3>", "f<!-- -->ixed: <https://github.com/a/b/issues/3>"),
        ("Resolves [ba](https://github.com/a/b/issues/3)", "R<!-- -->esolves [ba](https://github.com/a/b/issues/3)"),
        ("đọc https://github.com/a/b/issues/3", "đọc https://github.com/a/b/issues/3"),
        ("a <!-- aw:end --> b", "a &lt;!-- aw:end --> b"),
        ("`@pytest.mark` và @ai", "`@pytest.mark` và @<!-- -->ai"),
        ("``a ` @b`` @ai", "``a ` @b`` @<!-- -->ai"),
        ("`<!-- aw:end -->`", "`&lt;!-- aw:end -->`"),
        ("```\n@a #1\n```\n@b", "```\n@a #1\n```\n@<!-- -->b"),
        ("~~~ py\n```\n@a\n~~~\n@b", "~~~ py\n```\n@a\n~~~\n@<!-- -->b"),
        # where GitHub and this may not agree on what is code, it is not
        ("x `a\nb` @ai `c`", "x `a\nb` @<!-- -->ai `c`"),
        ("- a ` @ai\n- b ` c", "- a ` @<!-- -->ai\n- b ` c"),
        ("\\` @ai `", "\\` @<!-- -->ai `"),
        ("- a\n  ```\n  x\n- b @ai\n  ```\n  @c", "- a\n  ```\n  x\n- b @<!-- -->ai\n  ```\n  @<!-- -->c"),
        ("<div>\n`@ai`\n</div>", "<div>\n`@<!-- -->ai`\n</div>"),
        # a fence in a list item closes at an indent counted from the item, so only one at the margin is trusted
        ("- a:\n  ```\n  x\n    ```\n  @ai #12", "- a:\n  ```\n  x\n    ```\n  @<!-- -->ai #<!-- -->12"),
        ("- ```\n  x\n  ```\n  @ai", "- ```\n  x\n  ```\n  @<!-- -->ai"),
        ("  ```\nx\n```\n@ai", "  ```\nx\n```\n@<!-- -->ai"),
        # a cell of a table ends at `|` also inside backticks; a link in `<…>` is read before them
        ("| `a | @ai` |", "| `a | @<!-- -->ai` |"),
        ("<https://a/`> @ai `", "<https://a/`> @<!-- -->ai `"),
        # a character by its name
        ("&commat;ai &num;12 &#64;ai &#x40;ai", "&amp;commat;ai &amp;num;12 &amp;#<!-- -->64;ai &amp;#x40;ai"),
        ("a & b &lt; `&#64;`", "a & b &lt; `&#64;`"),
        # a link that does not follow the word at once
        ("Fixes **https://github.com/a/b/issues/3**", "F<!-- -->ixes **https://github.com/a/b/issues/3**"),
        ("đã fixed:\nhttps://github.com/a/b/issues/3", "đã f<!-- -->ixed:\nhttps://github.com/a/b/issues/3"),
        ("fix lỗi, không đóng issue nào", "fix lỗi, không đóng issue nào"),
    ],
)
def test_nobody_is_called_and_no_issue_closed(text: str, wanted: str) -> None:
    assert github.quiet(text) == wanted
    assert github.quiet(text + "\n") == wanted + "\n"


def test_the_words_sent_are_quiet(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    assert ask(monkeypatch, dict(REQUEST, body="@ai <!-- aw:end --> #12", title="Khoá @ai #12")) == 0
    sent = json.loads(gh.calls()[1]["given"])
    assert sent["body"] == "<!-- aw:begin -->\n@<!-- -->ai &lt;!-- aw:end --> #<!-- -->12\n<!-- aw:end -->\n"
    assert sent["title"] == "Khoá @\u2060ai #\u206012"  # no comment can stand in a title: a mark that is not seen


@pytest.mark.parametrize(
    "text, wanted",
    [
        ("Fix #12", "Fix #\u206012"),
        ("closes GH-3", "closes GH-\u20603"),
        ("Fixes https://github.com/a/b/issues/3", "F\u2060ixes https://github.com/a/b/issues/3"),
        ("C# & @ 5", "C# & @ 5"),
    ],
)
def test_a_title_closes_no_issue(text: str, wanted: str) -> None:
    """A squash merge makes the title the message of the commit, and GitHub acts on that."""
    assert github.quiet_title(text) == wanted


# --- what goes wrong --------------------------------------------------------------------------------


def last(capsys: pytest.CaptureFixture[str]) -> str:
    """The line the engine shows: the last one of stderr (`aw-pr/1`)."""
    said = capsys.readouterr()
    assert said.out == ""
    return said.err.strip().splitlines()[-1]


def test_not_signed_in_is_said(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    gh.say(code=4, err="To get started with GitHub CLI, please run:  gh auth login\nAlternatively, populate the GH_TOKEN variable.\n")
    assert ask(monkeypatch) == 1
    said = last(capsys)
    assert "gh auth login" in said and "chưa đăng nhập" in said


def test_what_github_refuses_is_said_in_one_line(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    gh.say(POST=[1, '{"message":"Validation Failed"}', "gh: Validation Failed (HTTP 422)\nNo commits between main and x\n"])
    assert ask(monkeypatch) == 1
    assert last(capsys) == "gh: Validation Failed (HTTP 422); No commits between main and x"


def test_a_machine_without_gh(shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(github, "find_program", lambda root, name: None)
    assert ask(monkeypatch) == 1
    assert "`gh`" in last(capsys)


@pytest.mark.parametrize("answer", ["", "{}", "[1]", '[{"html_url": 3}]'])
def test_an_answer_of_gh_that_cannot_be_read(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], answer: str
) -> None:
    gh.say(GET=[0, answer, ""], POST=[0, "{}", ""])
    assert ask(monkeypatch) == 1 and last(capsys)


def test_a_gh_that_hangs_is_stopped(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    (gh.folder / "gh").write_text("#!/bin/sh\nexec sleep 30\n", encoding="utf-8")
    monkeypatch.setattr(github, "TIMEOUT", 0.3)
    assert ask(monkeypatch) == 1
    assert "giây" in last(capsys)


@pytest.mark.parametrize("request_", ["", "[]", '{"format": "aw-pr/2"}', '{"format": "aw-pr/1", "base": "main"}'])
def test_a_request_that_is_not_the_contract(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], request_: str
) -> None:
    assert ask(monkeypatch, request_) == 1
    assert "aw-pr/1" in last(capsys) and gh.calls() == []


# --- the declaration --------------------------------------------------------------------------------


def test_what_a_repo_can_declare(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    assert github.declared(shop) == "python3 aw/aw.py forge github"
    shop.run("remote", "set-url", "origin", "git@gitlab.com:acme/shop.git")
    assert github.declared(shop) is None
    shop.run("remote", "remove", "origin")
    assert github.declared(shop) is None
    shop.run("remote", "add", "origin", "git@github.com:acme/shop.git")
    monkeypatch.setattr(github, "find_program", lambda root, name: None)
    assert github.declared(shop) is None


# --- the merge (spec SP10 §5.6) ------------------------------------------------------------------------

MERGE = {"format": "aw-merge/1", "url": URL, "base": "main", "head": HEAD, "commit": "3" * 40, "title": "Khoá"}
PULL = "repos/acme/shop/pulls/12"


def merge(monkeypatch: pytest.MonkeyPatch, request: Any = MERGE, *more: str) -> int:
    text = request if isinstance(request, str) else json.dumps(request)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8"))
    return cli.main(["forge", "github-merge", *more])


def of(merged: bool = False, **more: Any) -> List[Any]:
    return [0, json.dumps({**pull("Lời."), "merged": merged, **more}), ""]


def test_the_merge_names_the_commit_it_was_shown(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh.say(GET=of(), PUT=[0, json.dumps({"merged": True, "sha": "9" * 40}), ""])
    assert merge(monkeypatch) == 0
    assert json.loads(capsys.readouterr().out) == {"format": "aw-merge/1", "merged": True}
    look, put = gh.calls()
    assert look["argv"][3:] == ["--method", "GET", PULL]
    assert put["argv"][3:] == ["--method", "PUT", PULL + "/merge", "--input", "-"]
    assert json.loads(put["given"]) == {"sha": "3" * 40, "merge_method": "merge"}


@pytest.mark.parametrize("method", ["merge", "squash", "rebase"])
def test_the_repo_says_how_it_merges(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, method: str) -> None:
    gh.say(GET=of(), PUT=[0, json.dumps({"merged": True}), ""])
    assert merge(monkeypatch, MERGE, "--method", method) == 0
    assert json.loads(gh.calls()[1]["given"])["merge_method"] == method


def test_another_way_to_merge_is_not_taken(gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    assert merge(monkeypatch, MERGE, "--method", "force") != 0
    assert gh.calls() == []


@pytest.mark.parametrize("code, said", [
    (405, 'Required status check "ci" is in progress.'),
    (409, "Head branch was modified. Review and try the merge again."),
    (422, "Validation Failed"),
])
def test_checks_still_running_is_said(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], code: int, said: str
) -> None:
    gh.say(GET=of(), PUT=[1, json.dumps({"message": said, "status": str(code)}), "gh: %s (HTTP %d)\n" % (said, code)])
    assert merge(monkeypatch) == 0
    assert json.loads(capsys.readouterr().out) == {"format": "aw-merge/1", "merged": False, "reason": "GitHub: " + said}
    assert [c["argv"][4] for c in gh.calls()] == ["GET", "PUT", "GET"]  # it looks whether it was merged after all


def test_a_pull_request_merged_already_counts(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh.say(GET=of(merged=True))
    assert merge(monkeypatch) == 0 and json.loads(capsys.readouterr().out)["merged"] is True
    assert [c["argv"][4] for c in gh.calls()] == ["GET"]


def test_an_answer_that_was_lost_is_looked_for(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real, asked = github._gh, []

    def cut(root: Path, host: str, args: List[str], given: Optional[Dict[str, str]] = None) -> Any:
        asked.append(args[1])
        if args[1] == "PUT":
            gh.say(GET=of(merged=True))
            raise github._Failed("`gh` không trả lời sau 20 giây")
        return real(root, host, args, given)

    gh.say(GET=of())
    monkeypatch.setattr(github, "_gh", cut)
    assert merge(monkeypatch) == 0 and json.loads(capsys.readouterr().out)["merged"] is True
    assert asked == ["GET", "PUT", "GET"]


@pytest.mark.parametrize("more, said", [
    ({"base": {"ref": "release"}}, "pull request không còn là của nhánh `%s` vào `main`" % HEAD),
    ({"head": {"ref": "khac"}}, "pull request không còn là của nhánh `%s` vào `main`" % HEAD),
    ({"state": "closed"}, "pull request đã đóng mà chưa merge"),
])
def test_a_pull_request_that_is_not_the_one_approved_is_not_merged(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], more: Dict[str, Any], said: str
) -> None:
    gh.say(GET=of(**more), PUT=[0, json.dumps({"merged": True}), ""])
    assert merge(monkeypatch) == 0
    assert json.loads(capsys.readouterr().out) == {"format": "aw-merge/1", "merged": False, "reason": said}
    assert [c["argv"][4] for c in gh.calls()] == ["GET"]


@pytest.mark.parametrize("url", ["", "https://evil.example/acme/shop/pull/12", "https://github.com/other/repo/pull/7"])
def test_without_a_link_of_this_repo_the_open_one_is_looked_for(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], url: str
) -> None:
    gh.say([pull("Lời.")], PUT=[0, json.dumps({"merged": True}), ""])
    assert merge(monkeypatch, {**MERGE, "url": url}) == 0
    look, put = gh.calls()
    assert look["argv"][3:] == ["--method", "GET", "repos/acme/shop/pulls", "-f", "state=open", "-f", "head=acme:" + HEAD, "-f", "base=main"]
    assert put["argv"][5] == PULL + "/merge" and json.loads(capsys.readouterr().out)["merged"] is True
    gh.say([])
    assert merge(monkeypatch, {**MERGE, "url": url}) == 0
    assert json.loads(capsys.readouterr().out)["reason"] == "không có pull request nào đang mở từ `%s` vào `main`" % HEAD


def test_a_merge_that_cannot_be_asked_for_says_why(
    gh: Gh, shop: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh.say(GET=[4, "", "To get started with GitHub CLI, please run: gh auth login"])
    assert merge(monkeypatch) == 1 and capsys.readouterr().err.strip() == "`gh` chưa đăng nhập ở github.com: chạy `gh auth login`"
    gh.say(GET=of(), PUT=[1, "{}", "gh: Resource not accessible by personal access token (HTTP 403)\n"])
    assert merge(monkeypatch) == 1 and "Resource not accessible" in capsys.readouterr().err
    gh.say(GET=of(), PUT=[0, json.dumps({"message": "?"}), ""])
    assert merge(monkeypatch) == 1 and capsys.readouterr().err.strip() == "không đọc được câu trả lời của `gh`"
    for request in ("[]", {**MERGE, "format": "aw-pr/1"}, {k: v for k, v in MERGE.items() if k != "commit"}):
        assert merge(monkeypatch, request) == 1
        assert capsys.readouterr().err.strip() == "cần một object `aw-merge/1` ở stdin; engine gọi lệnh này, không ai phải gõ"
