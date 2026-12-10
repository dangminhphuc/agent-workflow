"""Approval records (spec SP3a §5.7)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

import pytest

from aw import approvals
from aw.approvals import Record
from aw.console import Refused
from aw.formats import OPEN_QUESTIONS, REQUIREMENTS
from aw.formats.read import parse
from aw.git import Git

from .conftest import FakeConsole

DIGEST = "sha256:" + "a" * 64
BY = {"name": "Người Thử", "email": "thu@example.invalid"}


def fake_secret() -> str:
    return "gh" + "p_" + "aB3dE6gH9jK2mN5pQ8sT1vW4yZ7bC0eF3hJ6"


def make(kind: str = "approve", target: str = "requirements", digest: str = DIGEST, **extra: object) -> Record:
    return approvals.record(kind, target, digest, BY, extra=extra)


def test_stamp_asks_and_returns_the_record(repo: Git) -> None:
    console = FakeConsole(["yes"])
    found = approvals.stamp(console, repo, "approve", "requirements", DIGEST, {"head": DIGEST}, extra={"differs": "no"})
    assert console.output == ["Gõ yes để ghi dấu: "]
    assert (found.kind, found.target, found.digest, found.parts) == ("approve", "requirements", DIGEST, {"head": DIGEST})
    assert found.by == BY and found.note is None and found.signature is None and found.extra == {"differs": "no"}
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z", found.at)


def test_stamp_needs_a_terminal(repo: Git) -> None:
    console = FakeConsole(["yes"], interactive=False)
    with pytest.raises(Refused, match="terminal"):
        approvals.stamp(console, repo, "approve", "requirements", DIGEST)
    assert console.output == []


@pytest.mark.parametrize("missing", ["user.name", "user.email"])
def test_missing_user_name_refuses_and_writes_nothing(repo: Git, missing: str) -> None:
    repo.run("config", "--unset", missing)
    console = FakeConsole(["yes"])
    with pytest.raises(Refused, match="git config user.name"):
        approvals.stamp(console, repo, "approve", "requirements", DIGEST)
    assert console.output == [] and repo.dirty() == []


@pytest.mark.parametrize("answer", ["", "y", "Yes", "yes ", "no"])
def test_answer_not_yes_refuses(repo: Git, answer: str) -> None:
    with pytest.raises(Refused):
        approvals.stamp(FakeConsole([answer]), repo, "approve", "requirements", DIGEST)


def at(record: Record, when: str) -> Record:
    record.at = when
    return record


def test_valid_takes_the_newest_record_of_the_target_by_time() -> None:
    first, second = at(make(), "2026-11-30T10:00:00Z"), at(make("confirm"), "2026-11-30T11:00:00Z")
    other = at(make(digest="sha256:" + "b" * 64), "2026-11-30T12:00:00Z")
    assert approvals.valid([first, second], "requirements", DIGEST) is second
    assert approvals.valid([first], "design", DIGEST) is None
    assert approvals.valid([other], "requirements", DIGEST) is None
    # a newer word on other content supersedes the old one: going back is not approved again
    assert approvals.valid([first, second, other], "requirements", DIGEST) is None
    reject = at(make("reject"), "2026-11-30T13:00:00Z")
    assert approvals.valid([first, reject], "requirements", DIGEST) is None
    assert approvals.valid([at(make("reject"), "2026-11-30T09:00:00Z"), first], "requirements", DIGEST) is first
    # time, not place in the file
    assert approvals.valid([second, first], "requirements", DIGEST) is second
    # only the kinds asked about
    assert approvals.valid([first, other], "requirements", DIGEST, kinds=("approve",)) is None
    assert approvals.valid([first, at(make("set"), "2026-11-30T12:00:00Z")], "requirements", DIGEST, ("approve", "reject")) is first


def test_records_that_disagree_or_have_no_time_do_not_count() -> None:
    one = at(make(), "2026-11-30T10:00:00Z")
    same_time = at(make(digest="sha256:" + "b" * 64), "2026-11-30T10:00:00Z")
    assert approvals.in_force([one, same_time], "requirements") is None
    assert approvals.valid([one, at(make(), "2026-11-30T10:00:00Z")], "requirements", DIGEST) is one
    assert approvals.valid([at(make(), "hôm qua")], "requirements", DIGEST) is None


def test_time_of_a_record() -> None:
    early = approvals.moment("2026-11-30T10:00:00Z")
    late = approvals.moment("2026-11-30T10:00:00.000001Z")
    assert early is not None and late is not None and early < late
    assert approvals.moment("hôm qua") is None and approvals.moment("2026-11-30") is None
    # a record made after another one is later, whatever the clock says
    ahead = approvals.moment("2999-01-01T00:00:00Z")
    made = approvals.record("approve", "requirements", DIGEST, BY, after=ahead)
    found = approvals.moment(made.at)
    assert found is not None and ahead is not None and found > ahead
    with pytest.raises(Refused):
        approvals.record("approve", "requirements", DIGEST, BY, after=approvals.moment("9999-12-31T23:59:59.999999Z"))


def test_human_values_by_file_kind_and_order() -> None:
    requirements = parse(REQUIREMENTS, "# Requirements\n", "requirements.md")[0]
    questions = parse(OPEN_QUESTIONS, "# Open questions\n", "open-questions.md")[0]
    records = [
        make("set", artifact="requirements", values={"head.Risk": "normal", "REQ-1.Durable": "yes"}),
        make("set", artifact="requirements", values={"head.Risk": "high"}),
        make("reject", artifact="requirements", values={"head.Risk": "normal"}),
        make("set", artifact="open-questions", values={"Q-1.Answer": "15 phút"}),
    ]
    assert approvals.human_values(records, requirements) == {"head.Risk": "high", "REQ-1.Durable": "yes"}
    assert approvals.human_values(records, questions) == {"Q-1.Answer": "15 phút"}


def test_append_and_load_keep_old_records(tmp_path: Path) -> None:
    path = tmp_path / "2026-11-30-viec" / "approvals.json"
    assert approvals.load(path) == []
    first, second = make(), make("set", differs="yes")
    approvals.append(path, first)
    approvals.append(path, second)
    assert approvals.load(path) == [first, second]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert (data["format"], data["work"]) == (1, "2026-11-30-viec")
    assert data["records"][1]["differs"] == "yes" and data["records"][0]["signature"] is None
    assert [p.name for p in path.parent.iterdir()] == ["approvals.json"]


@pytest.mark.parametrize("where", ["note", "extra"])
def test_append_refuses_a_secret(tmp_path: Path, where: str) -> None:
    path = tmp_path / "w" / "approvals.json"
    approvals.append(path, make())
    before = path.read_bytes()
    note: Optional[str] = "dùng " + fake_secret() if where == "note" else None
    extra = {"values": {"Q-1.Answer": fake_secret()}} if where == "extra" else None
    with pytest.raises(Refused) as refused:
        approvals.append(path, approvals.record("reject", "requirements", DIGEST, BY, note=note, extra=extra))
    assert fake_secret() not in str(refused.value)
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "content", [b"{", b"[]", b'{"format":2,"records":[]}', b'{"format":1,"records":[{}]}', b"\xff"]
)
def test_broken_file_is_refused_and_not_overwritten(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "approvals.json"
    path.write_bytes(content)
    with pytest.raises(Refused):
        approvals.load(path)
    with pytest.raises(Refused):
        approvals.append(path, make())
    assert path.read_bytes() == content


def test_a_newer_reject_of_the_same_content_takes_the_approval_back() -> None:
    approved = at(make(), "2026-11-30T10:00:00Z")
    rejected = at(make("reject"), "2026-11-30T11:00:00Z")
    assert approvals.valid([approved, rejected], "requirements", DIGEST) is None
    assert approvals.in_force([approved, rejected], "requirements") is rejected


def test_identity_is_stable_across_key_order() -> None:
    one = make(a="1", b="2")
    two = make(b="2", a="1")
    two.at = one.at
    assert approvals.record_id(one) == approvals.record_id(two)
    assert approvals.record_id(one).startswith("sha256:")


def test_identity_changes_with_any_field() -> None:
    base = make(a="1")
    other_at = make(a="1")
    other_at.at = "2001-01-01T00:00:00.000000Z"
    signed = make(a="1")
    signed.at = base.at
    signed.signature = "x"
    extra = make(a="2")
    extra.at = base.at
    ids = {approvals.record_id(r) for r in (base, other_at, signed, extra)}
    assert len(ids) == 4


def test_records_in_file_skips_bad_records() -> None:
    good = [make(target="a").to_dict(), make(target="b").to_dict()]
    bad = {**make().to_dict(), "kind": "strange"}
    raw = json.dumps({"format": approvals.FORMAT, "work": "w", "records": [good[0], bad, good[1]]}).encode()
    assert [r.target for r in approvals.records_in_file(raw)] == ["a", "b"]
    assert approvals.records_in_file(b'{"format": 1, "records": [') == []
    assert approvals.records_in_file(json.dumps({"format": 99, "records": good}).encode()) == []
    assert approvals.records_in_file(b"\xff\xfe") == []
