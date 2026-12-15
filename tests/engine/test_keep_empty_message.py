"""The reproducing test of REQ-1 (D-151 finding 5): a file of its own, as `aw repro` demands a new
file; the declared directory-based test command covers it (D-166)."""

from __future__ import annotations

from aw import review
from aw.formats.read import render
from aw.git import Git
from aw.text import normalise_str

from .test_keep import save_agent, started


def test_kept_from_when_nothing_kept_says_the_list_is_empty(repo: Git) -> None:
    """REQ-1: with no approved round the kept list is empty; the check says so, not that the row is
    missing from a list that is not there."""
    ctx = started(repo)
    doc = review.doc(ctx, 1)
    assert doc is not None
    doc.tables["Verdicts"][0]["Kept from"] = "1"
    said = save_agent(ctx, normalise_str(render(doc)))
    assert "danh sách được giữ rỗng" in said
    assert "không có trong danh sách được giữ" not in said
