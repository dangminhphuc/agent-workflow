"""`aw comment` and the decision on each comment (SP4c2 Task 8)."""

from __future__ import annotations

from pathlib import Path
from typing import List

import pytest

from aw import approvals, comments, commands, review
from aw.console import Refused
from aw.formats import COMMENTS
from aw.formats.read import parse
from aw.store import SaveResult, save_files

from .conftest import FakeConsole
from .test_people import FIND, Work, at_verify, yes  # noqa: F401

TOKEN = "ghp_" + "a1B2c3D4e5" * 4


def put(tmp_path: Path, text: str, name: str = "góp ý.txt") -> Path:
    path = tmp_path / name
    path.write_bytes(text.encode("utf-8"))
    return path


def saved(w: Work) -> str:
    return w.work.read("comments.md") or ""


def agent_save(w: Work, text: str) -> SaveResult:
    """`aw save comments.md`: the person's fields stay as recorded."""
    human = approvals.human_values(w.ctx().records, parse(COMMENTS, text, "comments.md")[0])
    return save_files(w.work, {"comments.md": text}, "aw: agent lưu", human)


def fill(w: Work, cmt: str, **fields: str) -> None:
    text = saved(w)
    for name, value in fields.items():
        head, _, tail = text.partition("## %s\n" % cmt)
        tail = tail.replace("- %s: unknown" % name, "- %s: %s" % (name, value), 1)
        text = head + "## %s\n" % cmt + tail
    result = agent_save(w, text)
    assert result.ok, result.messages()


def test_comment_from_file_gets_cmt_1_then_2(at_verify: Work, tmp_path: Path) -> None:
    said = comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "đặt tên khác\ndòng hai\n"))
    assert "CMT-1" in said
    assert "## CMT-1" in saved(at_verify) and "> đặt tên khác\n> dòng hai" in saved(at_verify)
    assert "- Decision: none" in saved(at_verify) and "- Proposed: unknown" in saved(at_verify)
    assert "CMT-2" in comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "thêm một"))
    assert [i.id for i in comments.items(at_verify.ctx())] == ["CMT-1", "CMT-2"]


def test_comment_from_terminal(at_verify: Work) -> None:
    comments.add(FakeConsole(["dòng một", "", "dòng ba"]), at_verify.work, None)
    assert "> dòng một\n>\n> dòng ba" in saved(at_verify)


def test_comment_crlf_bom_and_control_chars_normalised(at_verify: Work, tmp_path: Path) -> None:
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "﻿một\r\nhai\x07‮\r\n\r\n"))
    assert "> một\n> hai\n" in saved(at_verify) and "\r" not in saved(at_verify) and "‮" not in saved(at_verify)


def test_comment_empty_and_too_long_refused(at_verify: Work, tmp_path: Path) -> None:
    for text in ("", " \r\n\t\n", "﻿"):
        with pytest.raises(Refused, match="rỗng"):
            comments.add(FakeConsole([]), at_verify.work, put(tmp_path, text))
    with pytest.raises(Refused, match="dài quá"):
        comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "x" * (comments.COMMENT_LIMIT + 1)))
    assert saved(at_verify) == ""


def test_comment_with_secret_refused_and_not_echoed(at_verify: Work, tmp_path: Path) -> None:
    console = FakeConsole([])
    with pytest.raises(Refused) as caught:
        comments.add(console, at_verify.work, put(tmp_path, "bình thường\ntoken là %s\n" % TOKEN))
    assert TOKEN not in str(caught.value) and "dòng 2" in str(caught.value)
    assert TOKEN not in "\n".join(console.output) and saved(at_verify) == ""


def test_comment_needs_terminal(at_verify: Work, tmp_path: Path) -> None:
    with pytest.raises(Refused, match="terminal"):
        comments.add(FakeConsole([], interactive=False), at_verify.work, put(tmp_path, "x"))


def test_comment_file_not_utf8_or_missing_refused(at_verify: Work, tmp_path: Path) -> None:
    bad = tmp_path / "bad.txt"
    bad.write_bytes(b"\xff\xfe\x00x")
    with pytest.raises(Refused, match="UTF-8"):
        comments.add(FakeConsole([]), at_verify.work, bad)
    with pytest.raises(Refused, match="đọc"):
        comments.add(FakeConsole([]), at_verify.work, tmp_path / "không có")


def test_agent_fills_fields_and_unclassified_clears(at_verify: Work, tmp_path: Path) -> None:
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "đổi tên hàm"))
    assert comments.unclassified(at_verify.ctx()) == ["CMT-1"] and comments.undecided(at_verify.ctx()) == ["CMT-1"]
    fill(at_verify, "CMT-1", Author="bình", Location="src/a.py:3", Proposed="code")
    assert comments.unclassified(at_verify.ctx()) == []
    assert "góp ý `CMT-1` chưa được người quyết" in " ".join(comments.blocking(at_verify.ctx()))


def test_fix_code_reopens_verify_and_requirement_reopens_plan(at_verify: Work, tmp_path: Path) -> None:
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "đổi tên hàm"))
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "cần thêm yêu cầu"))
    fill(at_verify, "CMT-1", Proposed="code")
    fill(at_verify, "CMT-2", Proposed="requirement")
    commands.set_field(yes(), at_verify.work, "CMT-1", "Decision", "fix")
    commands.set_field(yes(), at_verify.work, "CMT-2", "Decision", "fix")
    reopened = [(r.stage, r.because, r.by) for r in at_verify.ctx().state.reopen]
    assert reopened == [("verify", "CMT-1", "machine"), ("plan", "CMT-2", "machine")]
    assert "CMT-1" in at_verify.ctx().state.reopen[0].reason and "đổi tên hàm" in at_verify.ctx().state.reopen[0].reason


def test_open_fix_until_finding_names_the_comment(at_verify: Work, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "đổi tên hàm"))
    fill(at_verify, "CMT-1", Proposed="code")
    commands.set_field(yes(), at_verify.work, "CMT-1", "Decision", "fix")
    assert comments.open_fixes(at_verify.ctx()) == ["CMT-1"]  # the reopening is still asked
    ctx = at_verify.ctx()
    ctx.state.reopen.clear()
    assert comments.open_fixes(ctx) == ["CMT-1"]  # the report names it nowhere
    at_verify.report("do-not-merge", (FIND % (1, "block")).replace("— tên", "— CMT-1 đổi tên hàm"))
    monkeypatch.setattr(review, "_stands", lambda c, number: number == 1)
    again = at_verify.ctx()
    again.state.reopen.clear()
    assert comments.open_fixes(again) == []


def test_a_fix_stays_closed_when_the_next_round_found_it_done(at_verify: Work, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The round that says the fix is good names it no more: a report that still blocks on it cannot say `merge`."""
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "đổi tên hàm"))
    fill(at_verify, "CMT-1", Proposed="code")
    commands.set_field(yes(), at_verify.work, "CMT-1", "Decision", "fix")
    at_verify.report("merge")
    clean = at_verify.work.read(review.path(1)) or ""
    at_verify.report("do-not-merge", (FIND % (1, "block")).replace("— tên", "— CMT-1 đổi tên hàm"))
    assert save_files(at_verify.work, {review.path(2): clean}, "aw: rà", engine=True).ok

    def open_when_approved(*rounds: int) -> List[str]:
        monkeypatch.setattr(review, "_stands", lambda c, number: number in rounds)
        ctx = at_verify.ctx()
        ctx.state.reopen.clear()
        return comments.open_fixes(ctx)

    assert open_when_approved(1, 2) == []
    assert open_when_approved(2) == ["CMT-1"]  # nobody approved the report that names it


def test_reply_needs_reply_text(at_verify: Work, tmp_path: Path) -> None:
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "tại sao lại thế?"))
    fill(at_verify, "CMT-1", Proposed="question")
    commands.set_field(yes(), at_verify.work, "CMT-1", "Decision", "reply")
    assert comments.unreplied(at_verify.ctx()) == ["CMT-1"]
    text = saved(at_verify).replace("- Decision: reply\n", "- Decision: reply\n- Reply: vì lý do này\n")
    assert agent_save(at_verify, text).ok
    assert comments.unreplied(at_verify.ctx()) == [] and comments.blocking(at_verify.ctx()) == []


def test_skip_with_reason_decides(at_verify: Work, tmp_path: Path) -> None:
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "nit"))
    fill(at_verify, "CMT-1", Proposed="code")
    commands.set_field(yes(), at_verify.work, "CMT-1", "Decision", "skip: không đáng")
    assert comments.blocking(at_verify.ctx()) == [] and at_verify.ctx().state.reopen == []



def test_agent_cannot_reclassify_after_the_person_decided(at_verify: Work, tmp_path: Path) -> None:
    comments.add(FakeConsole([]), at_verify.work, put(tmp_path, "sửa chỗ này"))
    fill(at_verify, "CMT-1", Proposed="code")
    commands.set_field(yes(), at_verify.work, "CMT-1", "Decision", "reply")
    text = saved(at_verify).replace("- Proposed: code", "- Proposed: question", 1)
    result = agent_save(at_verify, text)
    assert not result.ok and "Proposed" in " ".join(result.messages())
