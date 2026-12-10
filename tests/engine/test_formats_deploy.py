"""`delivery.md`, `delivery-result.md`, `comments.md` and the person's fields of them (SP4c2 Task 3)."""

from __future__ import annotations

import pytest

from aw import approvals, commands
from aw.console import Refused
from aw.formats import ARTIFACT_FILES, COMMENTS, DELIVERY, DELIVERY_RESULT
from aw.formats.read import parse, render
from aw.store import APPROVALS_FILE, save_files

from .test_people import Work, at_verify, yes  # noqa: F401

DELIVERY_TEXT = "# Delivery\n\n- Release: none\n- Environment: none\n\n## Rollback\n\nKhông phát hành: không có gì để hoàn tác.\n"
RESULT_TEXT = (
    "# Delivery result\n\n- Merged version: sha256:ab\n- Merge commit: " + "a" * 40 + "\n- Merged by: Người Thử <thu@example.invalid>\n"
    "- Detected: fast-forward\n- Commit author: Người Thử <thu@example.invalid>\n- Released version: none\n"
)


def comments_text(*items: str) -> str:
    return "# Comments\n\n" + "\n\n".join(items) + "\n"


def cmt(n: int, quote: str = "> nên đặt tên khác", proposed: str = "code", decision: str = "none", extra: str = "") -> str:
    return (
        "## CMT-%d\n- Author: an\n- Link: unknown\n- Location: src/a.py:3\n- Proposed: %s\n- Decision: %s\n%s\n%s"
        % (n, proposed, decision, extra, quote)
    )


def test_delivery_round_trips() -> None:
    doc, problems = parse(DELIVERY, DELIVERY_TEXT, "delivery.md")
    assert problems == [] and render(doc) == DELIVERY_TEXT
    assert ARTIFACT_FILES["delivery.md"] is DELIVERY


def test_release_value_set() -> None:
    for value in ("yes", "no: không cần phát hành"):
        _, problems = parse(DELIVERY, DELIVERY_TEXT.replace("Release: none", "Release: " + value), "delivery.md")
        assert problems == []
    _, problems = parse(DELIVERY, DELIVERY_TEXT.replace("Release: none", "Release: maybe"), "delivery.md")
    assert problems


def test_delivery_result_round_trips() -> None:
    doc, problems = parse(DELIVERY_RESULT, RESULT_TEXT, "delivery-result.md")
    assert problems == [] and render(doc) == RESULT_TEXT
    assert "delivery-result.md" not in ARTIFACT_FILES  # lives on the records branch only: no agent save path


def test_comments_round_trips() -> None:
    text = comments_text(cmt(1), cmt(2, proposed="question", extra="- Reply: để tôi giải thích\n"))
    doc, problems = parse(COMMENTS, text, "comments.md")
    assert problems == [], [str(p) for p in problems]
    assert render(doc) == text


def test_agent_cannot_write_release(at_verify: Work) -> None:
    result = save_files(at_verify.work, {"delivery.md": DELIVERY_TEXT.replace("Release: none", "Release: yes")}, "aw: giao")
    assert not result.ok and "Release" in " ".join(result.messages())
    assert save_files(at_verify.work, {"delivery.md": DELIVERY_TEXT}, "aw: giao").ok


def test_set_release_no_needs_reason(at_verify: Work) -> None:
    assert save_files(at_verify.work, {"delivery.md": DELIVERY_TEXT}, "aw: giao").ok
    with pytest.raises(Refused, match="lý do"):
        commands.set_field(yes(), at_verify.work, "head", "Release", "no")
    with pytest.raises(Refused, match="lý do"):
        commands.set_field(yes(), at_verify.work, "head", "Release", "no:   ")
    with pytest.raises(Refused):
        commands.set_field(yes(), at_verify.work, "head", "Release", "maybe")
    commands.set_field(yes(), at_verify.work, "head", "Release", "no: chỉ đổi tài liệu")
    assert "- Release: no: chỉ đổi tài liệu" in (at_verify.work.read("delivery.md") or "")
    records = approvals.load(at_verify.work.path / APPROVALS_FILE)
    assert approvals.human_values(records, parse(DELIVERY, DELIVERY_TEXT, "delivery.md")[0]) == {"head.Release": "no: chỉ đổi tài liệu"}


def test_agent_cannot_add_or_change_comments(at_verify: Work) -> None:
    refused = save_files(at_verify.work, {"comments.md": comments_text(cmt(1))}, "aw: góp ý")
    assert not refused.ok  # the engine writes the items, an agent adds none
    assert save_files(at_verify.work, {"comments.md": comments_text(cmt(1))}, "aw: góp ý", engine=True).ok
    changed = save_files(at_verify.work, {"comments.md": comments_text(cmt(1, quote="> chữ khác"))}, "aw: sửa")
    assert not changed.ok and "CMT-1" in " ".join(changed.messages())
    assert not save_files(at_verify.work, {"comments.md": comments_text(cmt(1), cmt(2))}, "aw: thêm").ok
    filled = comments_text(cmt(1).replace("Author: an", "Author: bình"))
    assert save_files(at_verify.work, {"comments.md": filled}, "aw: điền").ok


def test_agent_cannot_write_decision(at_verify: Work) -> None:
    assert save_files(at_verify.work, {"comments.md": comments_text(cmt(1))}, "aw: góp ý", engine=True).ok
    result = save_files(at_verify.work, {"comments.md": comments_text(cmt(1, decision="fix"))}, "aw: quyết")
    assert not result.ok and "Decision" in " ".join(result.messages())


def test_set_decision_rules(at_verify: Work) -> None:
    text = comments_text(cmt(1), cmt(2, proposed="question"))
    assert save_files(at_verify.work, {"comments.md": text}, "aw: góp ý", engine=True).ok
    with pytest.raises(Refused, match="code"):
        commands.set_field(yes(), at_verify.work, "CMT-2", "Decision", "fix")
    with pytest.raises(Refused, match="lý do"):
        commands.set_field(yes(), at_verify.work, "CMT-2", "Decision", "skip")
    commands.set_field(yes(), at_verify.work, "CMT-2", "Decision", "reply")
    commands.set_field(yes(), at_verify.work, "CMT-1", "Decision", "skip: đã sửa ở commit khác")
    saved = at_verify.work.read("comments.md") or ""
    assert "- Decision: reply" in saved and "- Decision: skip: đã sửa ở commit khác" in saved


def test_delivery_result_reads_released_at_and_rolled_back() -> None:
    text = RESULT_TEXT + "- Released at: 2026-12-10T08:00:00Z\n- Rolled back: none\n"
    doc, problems = parse(DELIVERY_RESULT, text, "delivery-result.md")
    assert problems == [] and render(doc) == text
    assert doc.head["Released at"] == "2026-12-10T08:00:00Z"


def test_old_delivery_result_without_them_reads_as_none() -> None:
    doc, problems = parse(DELIVERY_RESULT, RESULT_TEXT, "delivery-result.md")
    assert problems == []
    assert doc.head.get("Released at", "none") == "none" and doc.head.get("Rolled back", "none") == "none"
