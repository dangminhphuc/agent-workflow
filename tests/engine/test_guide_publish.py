"""The part of `docs/guide/sau-khi-merge.md` on the pull request the engine opens (spec SP25), against the engine: the
declaration it shows is one, the words it quotes are the engine's, and its example for another forge does what it says."""

from __future__ import annotations

import http.server
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple
from urllib.parse import parse_qs, urlsplit

import pytest

from aw import merging, publish
from aw.adapters import github
from aw.declaration import parse_declaration

from .conftest import declaration_text

REPO = Path(__file__).resolve().parents[2]
PAGE = (REPO / "docs" / "guide" / "sau-khi-merge.md").read_text(encoding="utf-8")
PART = PAGE.split("### Để engine đẩy nhánh và mở pull request\n")[1].split("\n### Để engine merge khi bạn gõ mã\n")[0]
MERGES = PAGE.split("\n### Để engine merge khi bạn gõ mã\n")[1].split("\n## 2. ")[0]


def block(language: str) -> str:
    found = re.search(r"```%s\n(.*?)```" % language, PART, re.S)
    assert found is not None, language
    return found.group(1)


def test_the_declaration_it_shows_is_one() -> None:
    title, _, body = block("text").partition("\n")
    assert title == "## Pull request"
    declared, findings = parse_declaration(declaration_text(Pull_request=body.strip()))
    assert declared is not None and not findings, findings
    assert "- Open: `%s`" % github.COMMAND == body.strip()


def test_the_words_it_quotes_are_the_engines() -> None:
    said = "".join((REPO / "src" / "aw" / name).read_text(encoding="utf-8") for name in ("publish.py", "adapters/github.py", "pending.py"))
    for words in (
        "CHƯA đẩy được nhánh: ",
        "nhánh trên `origin` có commit máy này chưa có",
        "commit cũ có chữ giống secret mà bản hiện tại đã bỏ",
        "repo có hook `pre-push`, mà engine không chạy hook của repo",
        "CHƯA mở được PR: ",
        "chưa đăng nhập",
        "không thấy chương trình `gh`",
        "Đã đẩy nhánh, đã mở PR: ",
        "đẩy, mở PR",
    ):
        assert words in PART and words in said, words


def test_the_merge_it_describes_is_the_engines() -> None:
    blocks = re.findall(r"```(text|json)\n(.*?)```", MERGES, re.S)
    assert [kind for kind, _ in blocks] == ["text", "text", "json"]
    title, _, body = blocks[0][1].partition("\n")
    declared, findings = parse_declaration(declaration_text(Pull_request=body.strip()))
    assert title == "## Pull request" and declared is not None and not findings, findings
    assert (declared.pull_request(), declared.merge()) == (github.COMMAND, github.MERGE_COMMAND)
    for way in ("git", "`%s --method squash`" % github.MERGE_COMMAND, "none"):
        assert parse_declaration(declaration_text(Pull_request="- Open: none\n- Merge: %s" % way))[1] == []
    said = "".join(
        (REPO / "src" / "aw" / name).read_text(encoding="utf-8") for name in ("merging.py", "commands.py", "adapters/github.py", "pending.py", "person.py")
    )
    for words in (
        "duyệt là merge ngay, dưới tên bạn", "bản đã rà", "merge vào", "đường lui", "engine không đọc CI của PR; xem ở link trước khi gõ",
        "CHƯA merge: ", "GitHub: ", "vừa có commit mới, agent phải `aw sync` trước", "pull request không còn là của nhánh",
        "không phải người đã xác nhận đường lui", "lệnh merge nói đã merge, nhưng chưa thấy ở",
    ):
        assert words in MERGES and words in said, words
    asked, answered = [json.loads(line) for line in blocks[2][1].splitlines()]
    assert set(asked) == {"format", "url", "head", "base", "commit", "title"} and asked["format"] == answered["format"] == merging.FORMAT


class Forge(http.server.BaseHTTPRequestHandler):
    """As much of a GitLab as the example asks: the merge requests of one project."""

    seen: List[Tuple[str, str, Dict[str, Any]]] = []
    opened: List[Dict[str, Any]] = []

    def _answer(self, code: int, data: Any) -> None:
        self.send_response(code)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def do_GET(self) -> None:
        at = urlsplit(self.path)
        asked = {k: v[0] for k, v in parse_qs(at.query).items()}
        self.seen.append(("GET", at.path, asked))
        if self.headers["PRIVATE-TOKEN"] != "mã thử".encode("utf-8").hex():
            return self._answer(401, {"message": "401 Unauthorized"})
        self._answer(200, [m for m in self.opened if all(m.get(k) == v for k, v in asked.items())])

    def do_POST(self) -> None:
        sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        self.seen.append(("POST", self.path, sent))
        made = {"state": "opened", "web_url": "https://gitlab.example.invalid/acme/shop/-/merge_requests/%d" % (len(self.opened) + 1), **sent}
        self.opened.append(made)
        self._answer(201, made)

    def log_message(self, format: str, *args: Any) -> None:
        pass


@pytest.fixture
def forge(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setattr(Forge, "seen", [])
    monkeypatch.setattr(Forge, "opened", [])
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Forge)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d" % server.server_address[1]
    server.shutdown()
    server.server_close()


def test_the_example_for_another_forge_opens_once_and_finds_it_again(forge: str, tmp_path: Path) -> None:
    script = tmp_path / "open_mr.py"
    script.write_text(block("python"), encoding="utf-8")
    asked, answered = [json.loads(line) for line in block("json").splitlines()]
    assert asked["format"] == answered["format"] == publish.FORMAT

    def run(token: str) -> "subprocess.CompletedProcess[str]":
        env = {**os.environ, "GITLAB_URL": forge, "GITLAB_TOKEN": token, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        return subprocess.run([sys.executable, str(script)], input=json.dumps(asked), stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, env=env)

    good = "mã thử".encode("utf-8").hex()
    first, again = run(good), run(good)
    assert (first.returncode, again.returncode) == (0, 0), first.stderr + again.stderr
    assert first.stdout == again.stdout
    assert json.loads(first.stdout) == {"format": "aw-pr/1", "url": "https://gitlab.example.invalid/acme/shop/-/merge_requests/1"}
    assert [way for way, _, _ in Forge.seen] == ["GET", "POST", "GET"]
    way, path, sent = Forge.seen[1]
    assert path == "/api/v4/projects/acme%2Fshop/merge_requests"
    assert (sent["source_branch"], sent["target_branch"], sent["title"]) == (asked["head"], asked["base"], asked["title"])
    refused = run("sai")
    assert refused.returncode != 0 and "401" in refused.stderr.strip().splitlines()[-1] and not refused.stdout
