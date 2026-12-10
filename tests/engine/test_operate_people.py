"""What the person sets at `operate`, and `aw start --ops` (spec SP4d3 §5.5)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aw import approvals, commands, work
from aw.console import Refused
from aw.formats import OPERATIONAL_FEEDBACK
from aw.formats.read import parse
from aw.git import Git
from aw.store import save_files

from .conftest import FakeConsole
from .test_people import Work, at_verify, yes  # noqa: F401

FEEDBACK = (
    "# Operational feedback\n\n- Window: none\n\n"
    "## OPS-1\n- Source: sig:1.s1\n- Requirement: none\n- Rollback: none\n- Decision: none\n\nđăng nhập thất bại tăng gấp ba\n\n"
    "## OPS-2\n- Source: delivery-result\n- Requirement: none\n- Rollback: none\n- Decision: none\n\nlỗi đã gây hoàn tác\n"
)


def put_feedback(w: Work, text: str = FEEDBACK) -> None:
    human = approvals.human_values(w.ctx().records, parse(OPERATIONAL_FEEDBACK, text, "operational-feedback.md")[0])
    result = save_files(w.work, {"operational-feedback.md": text}, "aw: agent lưu", human)
    assert result.ok, result.messages()


def saved(w: Work) -> str:
    return w.work.read("operational-feedback.md") or ""


@pytest.mark.parametrize("value", ["0d", "7", "7w", "-1d", "none", ""])
def test_set_window_refuses_a_bad_value(at_verify: Work, value: str) -> None:
    put_feedback(at_verify)
    with pytest.raises(Refused, match="Window"):
        commands.set_field(yes(), at_verify.work, "head", "Window", value)
    assert "- Window: none" in saved(at_verify)


def test_set_window(at_verify: Work) -> None:
    put_feedback(at_verify)
    commands.set_field(yes(), at_verify.work, "head", "Window", "7d")
    assert "- Window: 7d" in saved(at_verify)


def test_set_window_needs_a_person(at_verify: Work) -> None:
    put_feedback(at_verify)
    with pytest.raises(Refused):
        commands.set_field(FakeConsole([], interactive=False), at_verify.work, "head", "Window", "7d")


def test_set_decision(at_verify: Work) -> None:
    put_feedback(at_verify)
    commands.set_field(yes(), at_verify.work, "OPS-1", "Decision", "new-work")
    commands.set_field(yes(), at_verify.work, "OPS-1", "Rollback", "yes")
    text = saved(at_verify)
    assert "- Rollback: yes" in text and "- Decision: new-work" in text


def test_dismiss_needs_a_reason(at_verify: Work) -> None:
    put_feedback(at_verify)
    with pytest.raises(Refused, match="lý do"):
        commands.set_field(yes(), at_verify.work, "OPS-1", "Decision", "dismiss")
    commands.set_field(yes(), at_verify.work, "OPS-1", "Decision", "dismiss: nhiễu của một khách")
    assert "- Decision: dismiss: nhiễu của một khách" in saved(at_verify)


def test_a_rollback_caused_item_refuses_dismiss(at_verify: Work) -> None:
    put_feedback(at_verify)
    with pytest.raises(Refused, match="hoàn tác"):
        commands.set_field(yes(), at_verify.work, "OPS-2", "Decision", "dismiss: bỏ")
    commands.set_field(yes(), at_verify.work, "OPS-2", "Decision", "new-work")


def test_dismiss_is_refused_once_rollback_is_decided_and_the_other_way(at_verify: Work) -> None:
    put_feedback(at_verify)
    commands.set_field(yes(), at_verify.work, "OPS-1", "Decision", "new-work")
    commands.set_field(yes(), at_verify.work, "OPS-1", "Rollback", "yes")
    with pytest.raises(Refused, match="hoàn tác"):
        commands.set_field(yes(), at_verify.work, "OPS-1", "Decision", "dismiss: bỏ")
    commands.set_field(yes(), at_verify.work, "OPS-1", "Rollback", "no")
    commands.set_field(yes(), at_verify.work, "OPS-1", "Decision", "dismiss: bỏ")
    with pytest.raises(Refused, match="dismiss"):
        commands.set_field(yes(), at_verify.work, "OPS-1", "Rollback", "yes")


def test_a_decision_is_void_when_the_agent_changes_the_item(at_verify: Work) -> None:
    from aw.checks import operate

    put_feedback(at_verify)
    commands.set_field(yes(), at_verify.work, "OPS-1", "Decision", "dismiss: nhiễu")
    assert "OPS-1" not in operate.undecided(at_verify.ctx())
    put_feedback(at_verify, saved(at_verify).replace("sig:1.s1", "sig:1.s2").replace("đăng nhập thất bại tăng gấp ba", "máy chủ sập"))
    assert "- Decision: dismiss: nhiễu" in saved(at_verify)  # the field is kept...
    assert "OPS-1" in operate.undecided(at_verify.ctx())  # ...but it no longer counts


# --- aw start --ops ---------------------------------------------------------------------------------

NAME = "2026-12-10-dang-nhap"
NEXT = "2026-12-11-sua-dang-nhap"


def source_work(repo: Git, decision: str) -> None:
    tree = work.start(repo, NAME, "main")
    path = tree / "docs" / "aw" / NAME / "operational-feedback.md"
    path.write_text(FEEDBACK.replace("- Decision: none", "- Decision: %s" % decision, 1), encoding="utf-8")
    Git(tree).commit(["docs/aw/%s/operational-feedback.md" % NAME], "mục operate")


def test_start_with_ops_drafts_an_operate_source(repo: Git) -> None:
    source_work(repo, "new-work")
    tree = work.start(repo, NEXT, "main", ops="%s:OPS-1" % NAME)
    item = work.current(Git(tree))
    draft = (item.draft / "work-item.md").read_text(encoding="utf-8")
    assert "| 1 | operate | %s:OPS-1 | untrusted | none |" % NAME in draft
    assert "> đăng nhập thất bại tăng gấp ba" in (item.draft / "sources" / "1.md").read_text(encoding="utf-8")


def test_start_with_ops_of_an_undecided_item_is_refused(repo: Git) -> None:
    source_work(repo, "none")
    with pytest.raises(Refused, match="new-work"):
        work.start(repo, NEXT, "main", ops="%s:OPS-1" % NAME)
    assert not (repo.root.parent / (repo.root.name + ".aw") / NEXT).exists()


def test_start_with_an_unknown_or_malformed_ops_is_refused(repo: Git) -> None:
    source_work(repo, "new-work")
    for ops in ("%s:OPS-9" % NAME, "%s:REQ-1" % NAME, "khong-co:OPS-1", "OPS-1"):
        with pytest.raises(Refused):
            work.start(repo, NEXT, "main", ops=ops)


