"""`aw spec` (spec SP23): the requirements of the works in the code, and whether what kept them is still there."""

from __future__ import annotations

import json
from typing import Dict, Optional

import pytest

from aw import living
from aw.cli import main
from aw.git import Git

from .checks_data import REQUIREMENTS
from .conftest import FakeConsole

NAME = "2026-01-01-khoa-tai-khoan"
CODE = "import os\n\n\ndef lock(n):\n    return n >= 5\n"
TESTS = "def test_lock():\n    assert lock(5)\n"
VERDICTS = "# Review 1\n\n## Verdicts\n\n| Requirement | Verdict | Pointers | Questions | Kept from |\n|---|---|---|---|---|\n| REQ-1 | %s | %s | none | none |\n"
KEEPS = "# Change\n\n## Tests\n\n| Requirement | Test |\n|---|---|\n| REQ-1 | `test:tests/t.py::test_lock[5]` |\n"


def commit(git: Git, files: Dict[str, Optional[str]]) -> None:
    for rel, text in files.items():
        path = git.root / rel
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git.commit(sorted(files), "đổi")


def add_work(git: Git, name: str = NAME, verdict: str = "met", keeps: str = KEEPS) -> None:
    folder = "docs/aw/%s/" % name
    commit(git, {"src/lock.py": CODE, "tests/t.py": TESTS, folder + "requirements.md": REQUIREMENTS, folder + "change.md": keeps})
    commit(git, {folder + "review/1.md": VERDICTS % (verdict, "code:src/lock.py#L4-L5, test:tests/t.py::test_lock[5]")})


def one(git: Git) -> living.Requirement:
    [found] = living.read(git)
    return found


def test_a_requirement_comes_with_what_keeps_it(repo: Git) -> None:
    add_work(repo)
    found = one(repo)
    assert (found.work, found.id, found.verdict, found.loose) == (NAME, "REQ-1", "met", False)
    assert [(p.ref, p.state) for p in found.pointers] == [("test:tests/t.py::test_lock[5]", living.KEPT), ("code:src/lock.py#L4-L5", living.KEPT)]
    assert found.criteria and "không còn gì giữ" not in living.text([found], None)


def test_the_name_of_a_test_may_hold_a_comma(repo: Git) -> None:
    folder = "docs/aw/%s/" % NAME
    named = "test:tests/t.js::khoá sau 5 lần, kể cả quản trị"
    add_work(repo, keeps=KEEPS.replace("test:tests/t.py::test_lock[5]", named))
    commit(repo, {"tests/t.js": "it('khoá sau 5 lần, kể cả quản trị', () => {})\n", folder + "review/1.md": VERDICTS % ("met", named + ", code:src/lock.py#L4-L5")})
    assert [(p.ref, p.state) for p in one(repo).pointers] == [(named, living.KEPT), ("code:src/lock.py#L4-L5", living.KEPT)]


def test_code_that_only_moved_is_the_same_code(repo: Git) -> None:
    add_work(repo)
    commit(repo, {"src/lock.py": "# thêm\n# dòng\n" + CODE})
    assert one(repo).pointers[1].state == living.KEPT
    commit(repo, {"src/lock.py": CODE.replace(">= 5", ">= 6")})
    assert one(repo).pointers[1].state == living.CHANGED and not one(repo).loose
    assert "1 chỗ mã đã đổi sau lượt rà" in living.text(living.read(repo), None)


def test_a_requirement_whose_tests_are_gone_is_told_first(repo: Git) -> None:
    add_work(repo)
    commit(repo, {"tests/t.py": "def test_other():\n    pass\n"})
    assert one(repo).loose
    said = living.text(living.read(repo), None)
    assert "! 1 yêu cầu không còn gì giữ" in said and "! REQ-1" in said and "1 test, 1 không còn" in said
    commit(repo, {"tests/t.py": None})
    assert one(repo).loose


def test_without_tests_the_code_is_what_keeps_it(repo: Git) -> None:
    folder = "docs/aw/%s/" % NAME
    commit(repo, {"src/lock.py": CODE, folder + "requirements.md": REQUIREMENTS, folder + "review/1.md": VERDICTS % ("partial", "code:src/lock.py#L4")})
    assert not one(repo).loose and "lượt rà cuối: partial, không có test" in living.text(living.read(repo), None)
    commit(repo, {"src/lock.py": None})
    assert one(repo).loose


def test_what_nobody_reviewed_or_pointed_at_is_not_called_loose(repo: Git) -> None:
    commit(repo, {"docs/aw/%s/requirements.md" % NAME: REQUIREMENTS})
    assert not one(repo).loose and "chưa rà, không có test" in living.text(living.read(repo), None)


def test_the_files_and_the_words_a_person_asks_about(repo: Git) -> None:
    add_work(repo)
    add_work(repo, "2026-01-02-viec-khac", keeps="# Change\n")
    found = living.read(repo)
    assert [r.work for r in found if r.about("src/")] == [NAME, "2026-01-02-viec-khac"]
    assert not any(r.about("src/lo") for r in found) and not any(r.about("khongco") for r in found)
    said = living.text(found, "src/lock.py")
    assert said.startswith("2 yêu cầu dựa vào") and "  tiêu chí:\n    - lần sai thứ 5 thì khoá" in said
    assert all(r.about("LẦN SAI THỨ 5") for r in found)


def test_the_command(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(repo.root)
    console = FakeConsole([])
    assert main(["spec"], console) == 0 and "chưa có việc nào" in console.output[0]
    add_work(repo)
    for argv, wanted in ((["spec", "--json"], 1), (["spec", "khongco", "--json"], 0)):
        console = FakeConsole([])
        assert main(argv, console) == 0
        said = json.loads(console.output[0])
        assert said["format"] == living.FORMAT and len(said["requirements"]) == wanted
