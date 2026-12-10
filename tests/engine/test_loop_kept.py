"""`aw next` and `aw status` stop when a committed approval record is gone (spec SP4d2 §5.2)."""

from __future__ import annotations

import re

import pytest

from aw import kept_records
from aw.declaration import APPROVALS_DIR
from aw.git import Git, GitError

from .flow_data import Flow
from .test_loop import flow  # noqa: F401  (the fixture)


def delete_a_declaration_record(flow: Flow) -> str:
    rel = flow.git.ls("HEAD", APPROVALS_DIR)[0]
    (flow.git.root / rel).unlink()
    flow.git.commit([rel], "xoá dấu")
    return rel


def test_next_stops_when_a_record_file_was_deleted(flow: Flow) -> None:
    rel = delete_a_declaration_record(flow)
    head = flow.git.head("HEAD")
    step = flow.next()
    assert step["step"] == "human" and len(step["items"]) == 1
    assert re.fullmatch(r"declaration:[\w ]+@\d{4}-\d\d-\d\dT[\d:.]+Z", step["items"][0])
    out = flow.ok("next")
    assert rel.rsplit("/", 1)[1] in out and "reject" in out and "git checkout" in out
    assert flow.git.head("HEAD") == head and flow.git.dirty() == []


def test_status_gives_the_same_stop_and_writes_nothing(flow: Flow) -> None:
    delete_a_declaration_record(flow)
    head = flow.git.head("HEAD")
    out = flow.ok("status", "--json")
    assert '"step": "human"' in out and "declaration:" in out
    assert flow.git.head("HEAD") == head and flow.git.dirty() == []


def test_next_goes_on_after_the_record_is_restored(flow: Flow) -> None:
    delete_a_declaration_record(flow)
    assert flow.next()["step"] == "human"
    flow.git.run("revert", "--no-edit", "HEAD")
    step = flow.next()
    assert (step["stage"], step["step"]) == ("plan", "work")


def test_the_message_holds_no_person_data(flow: Flow) -> None:
    delete_a_declaration_record(flow)
    out = flow.ok("next") + flow.ok("next", "--json") + flow.ok("status", "--json")
    assert "thu@example.invalid" not in out


def test_a_git_error_in_the_check_does_not_stop_the_work(flow: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(git: Git, work_rel: str) -> None:
        raise GitError("hỏng")

    monkeypatch.setattr(kept_records, "verify", broken)
    out = flow.ok("next")
    assert out.startswith("step: work") and "Báo sớm" in out and "dấu" in out


def test_status_full_ignores_a_forged_cache(flow: Flow) -> None:
    assert flow.next()["step"] == "work"  # a clean check is remembered
    delete_a_declaration_record(flow)
    kept_records.remember(flow.git, str(flow.git.head("HEAD")))
    assert '"step": "work"' in flow.ok("status", "--json")  # the cache hides it: for speed, not trust
    assert '"step": "human"' in flow.ok("status", "--json", "--full")
