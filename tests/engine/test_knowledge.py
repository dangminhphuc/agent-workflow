"""Lasting knowledge: which documents relate to which files (spec SP3c §5.7)."""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import List, Mapping

import pytest

from aw import judge, knowledge
from aw.cli import main
from aw.git import Git

from .checks_data import DESIGN, context
from .conftest import FakeConsole, declaration_text, write_declaration


def document(covers: str) -> str:
    return "# Phiên\n- Kind: module\n- Covers: %s\n- From: none\n\n## Vì sao\nPhiên không lưu ở máy chủ.\n" % covers


def add_files(git: Git, files: Mapping[str, str]) -> str:
    for rel, text in files.items():
        path = git.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    return git.commit(list(files), "tài liệu")


def paths(found: List[knowledge.Document]) -> List[str]:
    return [d.path for d in found]


def test_covers_selects_only_related_documents(repo: Git) -> None:
    commit = add_files(
        repo,
        {
            "aw/knowledge/2026-01-01-phien.md": document("`src/session/**`"),
            "aw/knowledge/2026-01-02-auth.md": document("src/auth/**, src/login/*.py"),
        },
    )
    found = knowledge.documents(repo, commit, [])
    assert all(d.problem is None for d in found)
    assert paths(knowledge.relevant(found, ["src/auth/a/b.py"])) == ["aw/knowledge/2026-01-02-auth.md"]
    assert paths(knowledge.relevant(found, ["src/login/x.py"])) == ["aw/knowledge/2026-01-02-auth.md"]
    assert knowledge.relevant(found, ["docs/x.md"]) == []
    assert knowledge.relevant(found, []) == []


def test_declared_document_covers_its_folder(repo: Git) -> None:
    commit = add_files(repo, {"src/auth/README.md": "# Auth\n", "ARCH.md": "# Kiến trúc\n"})
    found = knowledge.documents(repo, commit, ["src/auth/README.md", "ARCH.md"])
    assert paths(knowledge.relevant(found, ["src/auth/x.py"])) == ["ARCH.md", "src/auth/README.md"]
    assert paths(knowledge.relevant(found, ["src/other.py"])) == ["ARCH.md"]


@pytest.mark.parametrize(
    "text",
    [
        "# X\nkhông có trường\n",
        "# X\n- Kind: note\n- Covers: src/**\n- From: none\n",
        "# X\n- Kind: module\n- From: none\n",
        "chữ trơn\n",
    ],
)
def test_broken_header_is_listed_and_says_so(repo: Git, text: str) -> None:
    commit = add_files(repo, {"aw/knowledge/2026-01-01-x.md": text})
    found = knowledge.relevant(knowledge.documents(repo, commit, []), ["any.py"])
    assert paths(found) == ["aw/knowledge/2026-01-01-x.md"] and found[0].problem


def test_non_utf8_document_is_listed(repo: Git) -> None:
    path = repo.root / "aw" / "knowledge" / "2026-01-01-x.md"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"caf\xe9\n")
    commit = repo.commit(["aw/knowledge/2026-01-01-x.md"], "latin1")
    assert knowledge.documents(repo, commit, [])[0].problem


def test_command_prints_relevant_documents(
    repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    add_files(repo, {"aw/knowledge/2026-01-02-auth.md": document("src/auth/**"), "src/auth/a.py": "x = 1\n"})
    monkeypatch.chdir(repo.root)
    console = FakeConsole([], interactive=False)
    assert main(["knowledge", "src/auth/a.py"], console) == 0
    assert "aw/knowledge/2026-01-02-auth.md" in "\n".join(console.output)
    assert main(["knowledge", "src/**"], console) == 0
    console = FakeConsole([], interactive=False)
    assert main(["knowledge", "docs/x.md"], console) == 0
    assert "không có tri thức liên quan" in "\n".join(console.output)


def test_files_committed_decomposed_are_related(
    repo: Git, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rel = unicodedata.normalize("NFD", "src/đăng nhập/tệp.py")
    commit = add_files(repo, {rel: "x = 1\n", "aw/knowledge/2026-01-02-auth.md": document("`src/đăng nhập/**`")})
    assert knowledge.relevant(knowledge.documents(repo, commit, []), [rel])
    design = DESIGN.replace("`src/app/*.py`", "`src/đăng nhập/*.py`")
    assert "src/đăng nhập" in design
    ctx = context(tmp_path / "work", {"design.md": design}, git=repo, base=commit)
    assert "aw/knowledge/2026-01-02-auth.md" in "\n".join(judge._knowledge(ctx))
    monkeypatch.chdir(repo.root)
    console = FakeConsole([], interactive=False)
    assert main(["knowledge", "src/đăng nhập/*.py"], console) == 0
    assert "aw/knowledge/2026-01-02-auth.md" in "\n".join(console.output)
