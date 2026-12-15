"""The reproducing test of REQ-1 (INV-008): a file of its own, as `aw repro` demands a new file."""

from __future__ import annotations

from aw import review
from aw.git import Git

from .test_review import made


def test_reopening_the_same_number_keeps_the_draft_being_written(repo: Git) -> None:
    """REQ-1: opening round 1 with a draft of the same number already being written keeps it byte for
    byte, and the round's entry says the draft is kept."""
    ctx = made(repo)
    draft = ctx.work.draft / review.path(1)
    draft.parent.mkdir(parents=True, exist_ok=True)
    written = (
        "## FIND-7 — đang soạn dỡ\n- Level: block\n- Location: a\n- Requirement: REQ-1\n"
        "- By: agent\n- Items: none\n- Choice: none\n\nCâu của agent đang viết, chưa lưu.\n"
    )
    draft.write_text(written, encoding="utf-8")
    assert review.open_round(ctx) == 1
    assert draft.read_text(encoding="utf-8") == written  # byte for byte
    assert "nháp soạn dỡ có sẵn" in repo.run("log", "--format=%s", "-1")  # the entry says the draft is kept
