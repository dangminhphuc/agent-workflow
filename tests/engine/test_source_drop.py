"""Taking back a source nobody approved: `aw source drop <n>`, `/aw bỏ nguồn <n>` (D-225)."""

from __future__ import annotations

from typing import List

import pytest

from aw import person, work
from aw.console import Refused
from aw.git import Git, GitError
from aw.store import WorkDir, save_sources, tampered
from aw.work import add_person_source

from .conftest import FakeConsole
from .flow_data import Flow
from .test_work import person as typing
from .test_work import rows, started, valid_item

ON = (True, ["default"])
BOTH = "| 1 | ticket | none | trusted | none |\n| 2 | ticket | none | trusted | none |\n"


def numbers(text: str) -> List[str]:
    return [row[0] for row in rows(text)]


def two_sources(git: Git) -> WorkDir:
    """A work whose saved work item holds two sources of the agent."""
    item = started(git)
    text = valid_item().replace("| 1 | ticket | PROJ-1 | untrusted | none |\n", BOTH)
    assert text.count("| ticket |") == 2, text
    (item.draft / "work-item.md").write_bytes(text.encode("utf-8"))
    found = save_sources(item, {1: "nguồn agent tự đặt", 2: "phiếu"}, ON)
    assert found.ok, found.messages()
    return item


def test_a_saved_source_goes_with_its_row(declared_repo: Git) -> None:
    item = two_sources(declared_repo)
    work.drop_source(item, 1)
    assert item.read("sources/1.md") is None and "sources/1.md" not in item.state().files
    assert numbers(item.read("work-item.md") or "") == ["2"]
    assert item.git.show("HEAD", item.rel + "/sources/1.md") is None
    assert item.state().artifacts["work-item"]["version"] == item.version("work-item")
    assert tampered(item) == [] and item.git.dirty() == []


def test_the_draft_loses_it_too_and_still_saves(declared_repo: Git) -> None:
    item = two_sources(declared_repo)
    (item.draft / "sources").mkdir(parents=True, exist_ok=True)
    (item.draft / "sources" / "1.md").write_bytes(b"ban moi\n")
    newer = (item.read("work-item.md") or "").replace("feature", "bugfix")
    (item.draft / "work-item.md").write_bytes(newer.encode("utf-8"))
    work.drop_source(item, 1)
    assert not (item.draft / "sources" / "1.md").exists()
    after = (item.draft / "work-item.md").read_text(encoding="utf-8")
    assert "Job type: bugfix" in after and numbers(after) == ["2"]
    assert save_sources(item, {}, ON).ok


def test_a_source_that_is_only_drafted(declared_repo: Git) -> None:
    item = started(declared_repo)
    add_person_source(item, typing("lời tôi"))
    (item.draft / "sources").mkdir(parents=True, exist_ok=True)
    (item.draft / "sources" / "2.md").write_bytes(b"agent\n")
    path = item.draft / "work-item.md"
    path.write_bytes((path.read_text(encoding="utf-8").replace("| 1 | person", "| 2 | ticket | none | trusted | none |\n| 1 | person")).encode("utf-8"))
    head = item.git.head("HEAD")
    work.drop_source(item, 2)
    assert not (item.draft / "sources" / "2.md").exists()
    assert numbers(path.read_text(encoding="utf-8")) == ["1"] and item.git.head("HEAD") == head


def test_the_notices_of_the_source_go_with_it(declared_repo: Git) -> None:
    item = started(declared_repo)
    text = valid_item().replace("| 1 | ticket | PROJ-1 | untrusted | none |\n", BOTH)
    (item.draft / "work-item.md").write_bytes(text.encode("utf-8"))
    secret = "AKIA" + "Q7RT2MXWPLK3VN8D"
    assert save_sources(item, {1: "khoá " + secret, 2: "phiếu"}, ON).ok
    assert "NOTICE-1" in (item.read("work-item.md") or "")
    work.drop_source(item, 1)
    assert "NOTICE" not in (item.read("work-item.md") or "")
    assert save_sources(item, {2: "phiếu khác"}, ON).ok


def test_the_words_of_the_person_are_theirs_to_drop(declared_repo: Git) -> None:
    item = two_sources(declared_repo)
    assert add_person_source(item, typing("lời tôi")) == 3
    with pytest.raises(Refused, match="/aw bỏ nguồn 3"):
        work.drop_source(item, 3)
    assert item.read("sources/3.md") is not None
    work.drop_source(item, 3, by_person=True)
    assert item.read("sources/3.md") is None and item.state().person_sources == {}
    assert numbers(item.read("work-item.md") or "") == ["1", "2"] and tampered(item) == []


@pytest.mark.parametrize("number, why", [(7, "không có nguồn 7; đang có 1, 2"), (0, "không có nguồn 0")])
def test_a_number_nobody_has(declared_repo: Git, number: int, why: str) -> None:
    with pytest.raises(Refused, match=why):
        work.drop_source(two_sources(declared_repo), number)


def test_the_last_source_stays(declared_repo: Git) -> None:
    item = two_sources(declared_repo)
    work.drop_source(item, 1)
    with pytest.raises(Refused, match="nguồn duy nhất"):
        work.drop_source(item, 2)


def test_a_source_another_one_replaces_stays(declared_repo: Git) -> None:
    item = started(declared_repo)
    text = valid_item().replace("| 1 | ticket | PROJ-1 | untrusted | none |\n", BOTH.replace("| 2 | ticket | none | trusted | none |", "| 2 | ticket | none | trusted | 1 |"))
    (item.draft / "work-item.md").write_bytes(text.encode("utf-8"))
    assert save_sources(item, {1: "cũ", 2: "mới"}, ON).ok
    with pytest.raises(Refused, match="nguồn 2 đang thay nó"):
        work.drop_source(item, 1)


def test_an_approved_source_stays_even_for_the_person(flow: Flow) -> None:
    flow.to_plan_approved()
    for by_person in (False, True):
        with pytest.raises(Refused, match="đã nằm trong dấu xác nhận"):
            work.drop_source(flow.work, 1, by_person=by_person)


def test_a_commit_that_fails_leaves_all_as_it_was(declared_repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    item = two_sources(declared_repo)
    before = item.texts()

    def broken(*a: object) -> str:
        raise GitError("hỏng")

    monkeypatch.setattr(item.git, "commit", broken)
    with pytest.raises(Refused, match="hỏng"):
        work.drop_source(item, 1)
    assert item.texts() == before and tampered(item) == []


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


def test_the_agent_drops_what_it_drafted_wrongly_and_the_person_what_they_typed(flow: Flow) -> None:
    flow.next()
    first = "Hiện tên tỉnh thành khi gõ số cố định"
    person.command(flow.work, "aw", first, "/aw " + first, "s1")
    flow.draft("work-item.md", flow.item_draft().replace("| 1 | person", "| 2 | ticket | none | trusted | none |\n| 1 | person"))
    flow.draft("sources/2.md", "agent tự nghĩ ra")
    flow.ok("save", "work-item.md")
    code, said = flow.run("source", "drop", "2", interactive=False)
    assert code == 0 and "đã bỏ nguồn 2" in said, said
    more = "Thêm cả nút xoá ô nhập"
    person.command(flow.work, "aw", more, "/aw " + more, "s1")
    assert sorted(flow.work.state().person_sources) == ["1", "2"]
    found = person.command(flow.work, "aw", "bỏ nguồn 2", "/aw bỏ nguồn 2", "s1")
    assert found.go_on and found.text.startswith("aw · đã bỏ nguồn 2"), found
    assert sorted(flow.work.state().person_sources) == ["1"]
