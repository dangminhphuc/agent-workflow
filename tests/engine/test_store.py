"""The single save path: format, ids, human fields, secret scan, atomic write, state.json, commit."""

from __future__ import annotations

import re

import json
import os
from pathlib import Path
from typing import Any, List, Sequence

import pytest

from aw.git import Git, GitError
from aw.secrets import DEFAULT_PII, scan_secrets
from aw.state import Reopen, State
from aw.store import WorkDir, save_files, save_json, save_sources, tampered
from aw.text import digest, normalise, set_digest

from .test_formats import ESCAPE_AND_AUTOLINK_BYPASSES, HIDDEN, HTML_HIDING, RAW_HTML, OPEN_QUESTIONS_TEXT, REQUIREMENTS_TEXT, WORK_ITEM_TEXT

NAME = "2026-11-29-khoa tài khoản"  # a space and Vietnamese in the path, on purpose
MASK_ON = (True, DEFAULT_PII)
MASK_OFF = (False, ())

WORK_ITEM_DRAFT = WORK_ITEM_TEXT.split("## NOTICE-1")[0].rstrip() + "\n"


def fake_secret() -> str:
    return "x9K!" + "mQ2#vL7p" + "Zt4$"


def log(git: Git) -> List[str]:
    return git.run("log", "--format=%s").splitlines()


def files_under(path: Path) -> List[str]:
    if not path.exists():
        return []
    return sorted(p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file())


@pytest.fixture
def work(repo: Git) -> WorkDir:
    repo.exclude(".aw/")
    w = WorkDir(repo, NAME)
    w.draft.mkdir(parents=True)
    (w.draft / "work-item.md").write_text(WORK_ITEM_DRAFT, encoding="utf-8")
    return w


def write_draft(work: WorkDir, rel: str, text: str) -> None:
    path = work.draft / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def test_workdir_paths(work: WorkDir) -> None:
    assert work.rel == "docs/aw/" + NAME
    assert work.path == work.git.root / "docs" / "aw" / NAME
    assert work.draft == work.git.root / ".aw" / "draft" / NAME
    assert work.read("requirements.md") is None
    assert work.version("requirements") is None


def test_save_requirements_writes_state_and_commits(work: WorkDir) -> None:
    write_draft(work, "requirements.md", REQUIREMENTS_TEXT)
    result = save_files(work, {"requirements.md": REQUIREMENTS_TEXT}, "aw: lưu requirements")
    assert result.ok, result.problems
    assert result.commit is not None
    assert work.read("requirements.md") == REQUIREMENTS_TEXT
    state = State.load(work.path)
    assert state.files == {"requirements.md": digest(REQUIREMENTS_TEXT)}
    assert state.ids == {"REQ": 2, "ALERT": 1}
    assert state.artifacts["requirements"]["version"] == work.version("requirements")
    assert set(state.artifacts["requirements"]["parts"]) >= {"head", "REQ-1", "REQ-2", "Out of scope"}
    assert not (work.draft / "requirements.md").exists()
    assert log(work.git)[0] == "aw: lưu requirements"
    committed = work.git.run("show", "--name-only", "--format=", "HEAD").splitlines()
    assert sorted(committed) == [work.rel + "/requirements.md", work.rel + "/state.json"]
    assert work.git.dirty() == []
    assert tampered(work) == []


def test_built_from_is_recorded(work: WorkDir) -> None:
    result = save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m", built_from={"work-item": "sha256:" + "0" * 64})
    assert result.ok, result.problems
    assert State.load(work.path).artifacts["open-questions"]["built_from"] == {"work-item": "sha256:" + "0" * 64}


def test_crlf_draft_saves_normalised(work: WorkDir) -> None:
    result = save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT.replace("\n", "\r\n")}, "m")
    assert result.ok
    assert (work.path / "open-questions.md").read_bytes() == OPEN_QUESTIONS_TEXT.encode("utf-8")


def test_checkout_with_crlf_keeps_digest(work: WorkDir) -> None:
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    path = work.path / "open-questions.md"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))  # as Windows autocrlf would check it out
    assert tampered(work) == []
    assert work.version("open-questions") == digest(OPEN_QUESTIONS_TEXT)


def test_nothing_written_when_one_file_fails(work: WorkDir) -> None:
    before = log(work.git)
    bad = OPEN_QUESTIONS_TEXT.replace("Level: blocking", "Level: urgent")
    result = save_files(work, {"requirements.md": REQUIREMENTS_TEXT, "open-questions.md": bad}, "m")
    assert not result.ok
    assert [(p.path, p.line) for p in result.problems] == [("open-questions.md", 4)]
    assert files_under(work.path) == []
    assert log(work.git) == before


def test_secret_blocks_the_whole_save(work: WorkDir) -> None:
    leaked = REQUIREMENTS_TEXT.replace("p95 dưới 1 giây", "password = " + fake_secret())
    result = save_files(work, {"requirements.md": leaked, "open-questions.md": OPEN_QUESTIONS_TEXT}, "m")
    assert not result.ok
    assert [(path, hit.line, hit.kind) for path, hit in result.secrets] == [("requirements.md", 23, "assignment")]
    assert fake_secret() not in repr(result)
    assert files_under(work.path) == []


def test_commit_failure_leaves_no_partial_file(work: WorkDir, monkeypatch: pytest.MonkeyPatch) -> None:
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "first").ok
    before_files = {p: (work.path / p).read_bytes() for p in files_under(work.path)}
    before_log = log(work.git)
    write_draft(work, "requirements.md", REQUIREMENTS_TEXT)
    changed = OPEN_QUESTIONS_TEXT.replace("15 phút", "20 phút")

    def broken(self: Git, paths: Sequence[str], message: str) -> str:
        raise GitError("git commit lỗi (mã 1): hết chỗ")

    with monkeypatch.context() as m:
        m.setattr(Git, "commit", broken)
        result = save_files(work, {"requirements.md": REQUIREMENTS_TEXT, "open-questions.md": changed}, "second")
    assert not result.ok
    assert any("commit" in p.message for p in result.problems)
    assert {p: (work.path / p).read_bytes() for p in files_under(work.path)} == before_files
    assert log(work.git) == before_log
    assert (work.draft / "requirements.md").exists()
    assert work.git.dirty() == []

    again = save_files(work, {"requirements.md": REQUIREMENTS_TEXT, "open-questions.md": changed}, "second")
    assert again.ok, again.problems
    assert log(work.git)[0] == "second"


def test_write_failure_leaves_no_partial_file(work: WorkDir, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: List[Any] = []
    real = os.replace

    def flaky(src: Any, dst: Any) -> None:
        calls.append(dst)
        if len(calls) == 2:
            raise OSError(28, "No space left on device")
        real(src, dst)

    monkeypatch.setattr(os, "replace", flaky)
    result = save_files(work, {"requirements.md": REQUIREMENTS_TEXT, "open-questions.md": OPEN_QUESTIONS_TEXT}, "m")
    assert not result.ok
    assert files_under(work.path) == []
    assert files_under(work.git.root / "docs") == []


def test_unchanged_save_needs_no_commit(work: WorkDir) -> None:
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    before = log(work.git)
    write_draft(work, "open-questions.md", OPEN_QUESTIONS_TEXT)
    result = save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m")
    assert result.ok and result.commit is None
    assert log(work.git) == before
    assert not (work.draft / "open-questions.md").exists()


def test_new_ids_follow_the_counter(work: WorkDir) -> None:
    text = OPEN_QUESTIONS_TEXT.replace("## Q-1", "## Q-2")
    result = save_files(work, {"open-questions.md": text}, "m")
    assert [(p.line, "Q-1" in p.message) for p in result.problems] == [(3, True)]


def test_deleted_id_cannot_be_reused(work: WorkDir) -> None:
    # Q-2 is not blocking: a blocking one may not be deleted at all (D-094)
    two = OPEN_QUESTIONS_TEXT + OPEN_QUESTIONS_TEXT.split("\n", 2)[2].replace("Q-1", "Q-2").replace("Level: blocking", "Level: non-blocking")
    assert save_files(work, {"open-questions.md": two}, "m").ok
    assert State.load(work.path).ids["Q"] == 2
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "xoá Q-2").ok
    assert State.load(work.path).ids["Q"] == 2
    reused = save_files(work, {"open-questions.md": two}, "m")
    assert not reused.ok
    assert "Q-2" in reused.problems[0].message and "Q-3" in reused.problems[0].message
    renumbered = two.replace("## Q-2", "## Q-3")
    assert save_files(work, {"open-questions.md": renumbered}, "m").ok


def test_agent_cannot_set_human_field(work: WorkDir) -> None:
    text = REQUIREMENTS_TEXT.replace("- Durable: no\n\nSau", "- Durable: yes\n\nSau")
    result = save_files(work, {"requirements.md": text}, "m")
    assert not result.ok
    assert [(p.line, "Durable" in p.message) for p in result.problems] == [(8, True)]
    granted = save_files(work, {"requirements.md": text}, "m", human_values={"REQ-1.Durable": "yes"})
    assert granted.ok, granted.problems


def test_human_record_must_be_kept(work: WorkDir) -> None:
    result = save_files(work, {"requirements.md": REQUIREMENTS_TEXT}, "m", human_values={"head.Risk": "high"})
    assert [(p.line, "Risk" in p.message) for p in result.problems] == [(4, True)]


def test_an_item_holding_a_person_value_cannot_be_deleted(work: WorkDir) -> None:
    durable = REQUIREMENTS_TEXT.replace("- Durable: no\n\nSau", "- Durable: yes\n\nSau")
    assert save_files(work, {"requirements.md": durable}, "m", human_values={"REQ-1.Durable": "yes"}).ok
    gone = durable.split("## REQ-1")[0] + "## REQ-2" + durable.split("## REQ-2")[1]
    result = save_files(work, {"requirements.md": gone}, "m", human_values={"REQ-1.Durable": "yes"})
    assert not result.ok and "`REQ-1` giữ `Durable`" in result.problems[0].message
    # a value back at its default, or one of another file, holds nothing of the person's
    assert save_files(work, {"requirements.md": gone}, "m", human_values={"REQ-1.Durable": "no", "Q-1.Answer": "x"}).ok


def test_a_confirmed_source_is_never_written_again(work: WorkDir) -> None:
    from aw import approvals

    assert save_sources(work, {1: "Khoá sau 15 phút.\n"}, MASK_ON).ok
    entry = State.load(work.path).artifacts["work-item"]
    confirmed = approvals.record("approve", "work-item", entry["version"], {"name": "A", "email": "a@x.invalid"}, entry["parts"])
    approvals.append(work.path / "approvals.json", confirmed)
    result = save_sources(work, {1: "Khoá sau 30 phút.\n"}, MASK_ON)
    assert not result.ok and "Replaces" in result.problems[0].message
    assert "15 phút" in (work.read("sources/1.md") or "")
    assert save_sources(work, {1: "Khoá sau 15 phút.\n"}, MASK_ON).ok
    assert save_sources(work, {2: "Khoá sau 30 phút.\n"}, MASK_ON).ok


@pytest.mark.parametrize("level", ["non-blocking", "review-blocking"])
def test_a_saved_blocking_question_is_not_lowered(work: WorkDir, level: str) -> None:
    # D-094: lowering it would skip the person's answer
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    lowered = OPEN_QUESTIONS_TEXT.replace("- Level: blocking", "- Level: " + level)
    result = save_files(work, {"open-questions.md": lowered}, "m")
    assert not result.ok and "`Q-1`" in result.problems[0].message and "blocking" in result.problems[0].message


def test_a_saved_blocking_question_is_not_deleted(work: WorkDir) -> None:
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    result = save_files(work, {"open-questions.md": "# Open questions\n"}, "m")
    assert not result.ok and "`Q-1`" in result.problems[0].message
    # a question that was never blocking may go
    lower = OPEN_QUESTIONS_TEXT.replace("- Level: blocking", "- Level: non-blocking")
    other = WorkDir(work.git, NAME + "-2")
    assert save_files(other, {"open-questions.md": lower}, "m").ok
    assert save_files(other, {"open-questions.md": "# Open questions\n"}, "m").ok


def test_a_hand_edited_saved_file_is_no_baseline(work: WorkDir) -> None:
    # the agent lowers the saved blocking question by hand, then saves the lowered draft
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    lowered = OPEN_QUESTIONS_TEXT.replace("- Level: blocking", "- Level: non-blocking")
    (work.path / "open-questions.md").write_bytes(lowered.encode("utf-8"))
    result = save_files(work, {"open-questions.md": lowered}, "m")
    assert not result.ok and "không hạ mức" in result.problems[0].message
    assert tampered(work) == ["open-questions.md"]


def test_a_deleted_saved_file_is_no_baseline(work: WorkDir) -> None:
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    (work.path / "open-questions.md").unlink()
    result = save_files(work, {"open-questions.md": "# Open questions\n"}, "m")
    assert not result.ok and "`Q-1`" in result.problems[0].message


def test_no_baseline_matching_the_record_refuses_and_says_how_to_restore(work: WorkDir) -> None:
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    state = State.load(work.path)
    state.files["open-questions.md"] = "sha256:" + "0" * 64
    state.save()
    result = save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m")
    assert not result.ok and "git checkout HEAD --" in result.problems[0].message


def test_a_hand_edit_is_saved_again_through_the_save_path(work: WorkDir) -> None:
    # spec SP3a §5.8: who edits by hand runs the save for that file
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    edited = OPEN_QUESTIONS_TEXT.replace("15 phút", "20 phút")
    (work.path / "open-questions.md").write_bytes(edited.encode("utf-8"))
    assert save_files(work, {"open-questions.md": edited}, "m").ok
    assert tampered(work) == []
    # saved twice, NOTICE kept, a source recorded again
    assert save_sources(work, {1: "a\n\ntoken: " + fake_secret() + "\n"}, MASK_ON).ok
    assert save_sources(work, {1: "b\n\na\n\ntoken: " + fake_secret() + "\n"}, MASK_ON).ok
    assert "NOTICE-2" in (work.read("work-item.md") or "") and tampered(work) == []


def test_a_hand_edit_saved_again_is_committed_with_the_state(work: WorkDir) -> None:
    """The file edited in place is committed with the `state.json` that records its digest, not left
    as an uncommitted change (it was, because the file on disk already held the text to save)."""
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    edited = OPEN_QUESTIONS_TEXT.replace("15 phút", "20 phút")
    (work.path / "open-questions.md").write_bytes(edited.encode("utf-8"))
    assert save_files(work, {"open-questions.md": edited}, "m").ok
    rel = work.rel + "/open-questions.md"
    assert work.git.show("HEAD", rel) == edited.encode("utf-8")
    assert work.git.run("status", "--porcelain", "--", work.rel).strip() == ""


def test_sources_go_through_save_sources(work: WorkDir) -> None:
    result = save_files(work, {"sources/1.md": "# Source 1\n\n## P1\n> a\n"}, "m")
    assert not result.ok and "nguồn" in result.problems[0].message
    assert files_under(work.path) == []


def test_unknown_file_refused(work: WorkDir) -> None:
    result = save_files(work, {"../evil.md": "x\n"}, "m")
    assert not result.ok
    assert files_under(work.git.root / "docs") == []


def test_source_split_redacts_whole_paragraph(work: WorkDir) -> None:
    result = save_sources(work, {1: "dòng một\n\npassword = " + fake_secret() + "\n"}, MASK_ON)
    assert result.ok, result.problems
    src = work.read("sources/1.md")
    assert src is not None and work.read("work-item.md") is not None
    assert "## P2\n> [redacted: secret]" in src and fake_secret() not in src
    assert "## P1\n> dòng một" in src
    item = work.read("work-item.md") or ""
    assert "NOTICE-1" in item and "- Paragraph: src:1.2" in item
    state = State.load(work.path)
    assert state.ids["NOTICE"] == 1
    assert set(state.files) == {"work-item.md", "sources/1.md"}
    expected = set_digest({p: digest(work.read(p) or "") for p in ("work-item.md", "sources/1.md")})
    assert work.version("work-item") == state.artifacts["work-item"]["version"] == expected
    assert not (work.draft / "work-item.md").exists()
    assert scan_secrets(src) == []


def test_source_blocks_each_get_a_paragraph(work: WorkDir) -> None:
    text = "# Tiêu đề\n\nđoạn một\ndòng hai\n\n- a\n- b\n\n```\nx\n\ny\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n"
    assert save_sources(work, {1: text}, MASK_OFF).ok
    src = work.read("sources/1.md") or ""
    assert src == (
        "# Source 1\n\n## P1\n> # Tiêu đề\n\n## P2\n> đoạn một\n> dòng hai\n\n## P3\n> - a\n\n## P4\n> - b\n\n"
        "## P5\n> ```\n> x\n>\n> y\n> ```\n\n## P6\n> | a | b |\n> |---|---|\n> | 1 | 2 |\n"
    )


@pytest.mark.parametrize("packed", ["# Source 1\n\n## P1\n> Một câu.\n\n## P2\n> Câu hai.\n", "\n## P1\n\n> Một câu.\n", "# Source 1\r\n## P1\r\n>\r\n"])
def test_a_source_draft_already_packed_is_refused(work: WorkDir, packed: str) -> None:
    """D-206 (a): a draft written in the form of a saved source was quoted once more, and nothing said so."""
    result = save_sources(work, {1: packed}, MASK_ON)
    assert not result.ok
    assert result.problems[0].path == "sources/1.md" and "chữ thô" in result.problems[0].message
    assert files_under(work.path) == []


def test_a_source_that_only_mentions_the_saved_form_is_kept(work: WorkDir) -> None:
    for number, text in enumerate(("# Source 1\n\nmột đoạn\n", "Lỗi ở file này:\n\n# Source 1\n\n## P1\n> a\n", "> trích\n\n## P1\n\nchữ\n"), start=1):
        assert save_sources(work, {number: text}, MASK_ON).ok, text


def test_source_masks_pii_and_marks(work: WorkDir) -> None:
    text = "gọi 0912345678 hoặc {{pii: anh Nam}}\n"
    assert save_sources(work, {1: text}, MASK_ON).ok
    assert "> gọi [redacted: pii] hoặc [redacted: pii]" in (work.read("sources/1.md") or "")


def test_source_masking_off_keeps_text(work: WorkDir) -> None:
    assert save_sources(work, {1: "gọi {{pii: anh Nam}}\n"}, MASK_OFF).ok
    assert "> gọi anh Nam" in (work.read("sources/1.md") or "")


def test_source_html_comment_is_shown_not_hidden(work: WorkDir) -> None:
    assert save_sources(work, {1: "xem <!-- ẩn --> nhé\n"}, MASK_ON).ok
    assert "<!--" not in (work.read("sources/1.md") or "")


def test_sources_saved_with_work_item_draft_atomically(work: WorkDir) -> None:
    write_draft(work, "work-item.md", WORK_ITEM_DRAFT.replace("Job type: feature", "Job type: TODO"))
    result = save_sources(work, {1: "a\n"}, MASK_ON)
    assert not result.ok and result.problems[0].path == "work-item.md"
    assert files_under(work.path) == []


def test_source_without_work_item_refused(work: WorkDir) -> None:
    (work.draft / "work-item.md").unlink()
    result = save_sources(work, {1: "a\n"}, MASK_ON)
    assert not result.ok and "work-item.md" in result.problems[0].message


def test_second_source_uses_saved_work_item_and_next_notice(work: WorkDir) -> None:
    assert save_sources(work, {1: "token: " + fake_secret() + "\n"}, MASK_ON).ok
    assert save_sources(work, {2: "ok\n\napi_key=" + fake_secret() + "\n"}, MASK_ON).ok
    item = work.read("work-item.md") or ""
    assert "## NOTICE-1\n- Paragraph: src:1.1" in item and "## NOTICE-2\n- Paragraph: src:2.2" in item
    assert State.load(work.path).ids["NOTICE"] == 2


def test_hand_edit_is_tampered(work: WorkDir) -> None:
    assert save_files(work, {"open-questions.md": OPEN_QUESTIONS_TEXT}, "m").ok
    assert tampered(work) == []
    path = work.path / "open-questions.md"
    path.write_bytes(path.read_bytes().replace(b"15", b"16"))
    (work.path / "extra.md").write_bytes(b"x\n")
    (work.path / "approvals.json").write_bytes(b"{}\n")
    assert tampered(work) == ["extra.md", "open-questions.md"]
    path.unlink()
    assert tampered(work) == ["extra.md", "open-questions.md"]


def test_save_json(work: WorkDir) -> None:
    obj = {"format": 1, "capabilities": [{"id": "CAP-plan-02", "verdict": "pass", "note": "chữ"}]}
    result = save_json(work, "judgements/plan-1.json", obj, "aw: lưu kết quả chấm")
    assert result.ok, result.problems
    raw = (work.path / "judgements" / "plan-1.json").read_bytes()
    assert raw == (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    assert State.load(work.path).files["judgements/plan-1.json"] == digest(normalise(raw))
    assert tampered(work) == []
    leaked = save_json(work, "judgements/plan-2.json", {"note": "token: " + fake_secret()}, "m")
    assert not leaked.ok and leaked.secrets
    assert not (work.path / "judgements" / "plan-2.json").exists()


def test_state_round_trip_and_scan(work: WorkDir) -> None:
    state = State.load(work.path)
    assert state.ids == {} and state.reopen == [] and state.proposed_base is None
    state.ids["REQ"] = 4
    state.files["sources/1.md"] = "sha256:" + "ab" * 32
    state.artifacts["design"] = {"version": "sha256:" + "cd" * 32, "built_from": {"work-item": "sha256:" + "ef" * 32}}
    state.reopen.append(Reopen("require", "Q-1", "câu trả lời khác giả định", "human"))
    state.redo.append({"id": "DEC-1", "reason": "đổi yêu cầu"})
    state.failures["CAP-plan-01"] = {"count": 2, "seen": "sha256:" + "12" * 32}
    state.pending["require"] = {"work-item": "sha256:" + "34" * 32}
    state.proposed_base = "a" * 40
    state.save()
    text = (work.path / "state.json").read_text(encoding="utf-8")
    assert scan_secrets(text) == []
    again = State.load(work.path)
    assert again.to_text() == state.to_text()
    assert again.reopen == [Reopen("require", "Q-1", "câu trả lời khác giả định", "human")]
    assert json.loads(text)["format"] == 1


# --- fix round 1 -----------------------------------------------------------------------------------

NOTICE = "## NOTICE-1\n- Paragraph: src:1.2\n\nĐã bỏ.\n"


def private_key(blank: bool) -> str:
    dashes = "-" * 5
    middle = "Proc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,0A1B2C3D\n" + ("\n" if blank else "")
    return (
        dashes + "BEGIN RSA " + "PRIVATE KEY" + dashes + "\n" + middle
        + "MIIEowIBAAKCAQEAq7" + "Zt4xY2wPq9\n" + dashes + "END RSA " + "PRIVATE KEY" + dashes + "\n"
    )


def test_forged_notice_in_draft_refused(work: WorkDir) -> None:
    write_draft(work, "work-item.md", WORK_ITEM_DRAFT + "\n" + NOTICE)
    result = save_sources(work, {1: "dòng một\n\npassword = " + fake_secret() + "\n"}, MASK_ON)
    assert not result.ok and "NOTICE-1" in result.problems[0].message
    assert files_under(work.path) == []


def test_notice_cannot_be_added_by_save_files(work: WorkDir) -> None:
    result = save_files(work, {"work-item.md": WORK_ITEM_DRAFT + "\n" + NOTICE}, "m")
    assert not result.ok and "NOTICE-1" in result.problems[0].message


def test_deleted_or_changed_notice_refused(work: WorkDir) -> None:
    assert save_sources(work, {1: "a\n\ntoken: " + fake_secret() + "\n"}, MASK_ON).ok
    saved = work.read("work-item.md") or ""
    assert "NOTICE-1" in saved
    deleted = save_files(work, {"work-item.md": saved.split("## NOTICE-1")[0]}, "m")
    assert not deleted.ok and "NOTICE-1" in deleted.problems[0].message
    changed = save_files(work, {"work-item.md": saved.replace("src:1.2", "src:1.1")}, "m")
    assert not changed.ok and "NOTICE-1" in changed.problems[0].message
    kept = save_files(work, {"work-item.md": saved.replace("Target: main", "Target: develop")}, "m")
    assert kept.ok, kept.problems


def test_draft_notice_does_not_stop_the_real_one(work: WorkDir) -> None:
    assert save_sources(work, {1: "a\n\ntoken: " + fake_secret() + "\n"}, MASK_ON).ok
    saved = work.read("work-item.md") or ""
    write_draft(work, "work-item.md", saved)  # a draft carrying the saved notices unchanged is fine
    assert save_sources(work, {2: "secret = " + fake_secret() + "\n"}, MASK_ON).ok
    assert "## NOTICE-2\n- Paragraph: src:2.1" in (work.read("work-item.md") or "")


@pytest.mark.parametrize(
    "line",
    [
        "## password = {S}",
        "### password = {S}",
        "- Owner: password = {S}",
        "password = {S}",
    ],
)
def test_no_message_carries_a_secret(work: WorkDir, line: str) -> None:
    text = REQUIREMENTS_TEXT + "\n" + line.format(S=fake_secret()) + "\n"
    result = save_files(work, {"requirements.md": text}, "m")
    assert not result.ok and result.secrets
    assert fake_secret() not in repr(result) and fake_secret() not in "\n".join(result.messages())


def test_secret_in_work_item_draft_of_save_sources_not_echoed(work: WorkDir) -> None:
    write_draft(work, "work-item.md", WORK_ITEM_DRAFT + "\n## token = " + fake_secret() + "\n")
    result = save_sources(work, {1: "a\n"}, MASK_ON)
    assert not result.ok and result.secrets
    assert fake_secret() not in repr(result)


@pytest.mark.parametrize("blank", [False, True])
def test_private_key_redacted_across_blank_lines(work: WorkDir, blank: bool) -> None:
    text = "trước\n\n" + private_key(blank) + "\nsau\n"
    assert save_sources(work, {1: text}, MASK_ON).ok
    src = work.read("sources/1.md") or ""
    assert "MIIEow" not in src and "Proc-Type" not in src and "END RSA" not in src
    assert src == "# Source 1\n\n## P1\n> trước\n\n## P2\n> [redacted: secret]\n\n## P3\n> sau\n"


def test_private_key_without_end_redacts_to_the_end(work: WorkDir) -> None:
    text = "trước\n\n" + private_key(True).split("MIIEow")[0] + "\nMIIEowAAA\n\nđuôi\n"
    assert save_sources(work, {1: text}, MASK_ON).ok
    src = work.read("sources/1.md") or ""
    assert src == "# Source 1\n\n## P1\n> trước\n\n## P2\n> [redacted: secret]\n"


@pytest.mark.parametrize("line", ["[//]: # (ẩn đi)", "> [ghi chú]: http://x.invalid", "- [a]: b"])
def test_source_link_definition_stays_visible(work: WorkDir, line: str) -> None:
    assert save_sources(work, {1: line + "\n"}, MASK_OFF).ok
    src = work.read("sources/1.md") or ""
    assert "\\[" in src


@pytest.mark.parametrize("rel", ["state.json", "approvals.json", "notes.md", "judgements/x.txt"])
def test_save_json_paths(work: WorkDir, rel: str) -> None:
    assert not save_json(work, rel, {"a": 1}, "m").ok


# --- fix round 2 -----------------------------------------------------------------------------------


def test_adjacent_private_keys_redacted_whole(work: WorkDir) -> None:
    keys = private_key(True).rstrip("\n") + "\n" + private_key(True)
    assert save_sources(work, {1: "trước\n\n" + keys + "\nsau\n"}, MASK_ON).ok
    src = work.read("sources/1.md") or ""
    assert "MIIEow" not in src and "Proc-Type" not in src and "END RSA" not in src
    assert src == "# Source 1\n\n## P1\n> trước\n\n## P2\n> [redacted: secret]\n\n## P3\n> sau\n"


@pytest.mark.parametrize("snippet", HIDDEN + HTML_HIDING)
def test_source_with_hiding_text_saves_visible(work: WorkDir, snippet: str) -> None:
    result = save_sources(work, {1: snippet + "\n"}, MASK_OFF)
    assert result.ok, result.problems
    shown = (work.read("sources/1.md") or "").replace("\\", "")
    for line in snippet.replace("\\", "").split("\n"):
        assert line.strip() in shown, line


@pytest.mark.parametrize("rel", ["./approvals.json", "State.json", "APPROVALS.JSON", "a//b.json", "a/./b.json"])
def test_save_json_needs_a_plain_path(work: WorkDir, rel: str) -> None:
    assert not save_json(work, rel, {"a": 1}, "m").ok


# --- fix round 4 -----------------------------------------------------------------------------------


def test_source_code_span_kept_as_written(work: WorkDir) -> None:
    assert save_sources(work, {1: "kiểu `List<String>` và <b>đậm</b>\n"}, MASK_OFF).ok
    src = work.read("sources/1.md") or ""
    assert "> kiểu `List<String>` và \\<b>đậm&lt;/b>" in src


# --- fix round 5 -----------------------------------------------------------------------------------


@pytest.mark.parametrize("snippet", RAW_HTML + ESCAPE_AND_AUTOLINK_BYPASSES)
def test_source_neutralised_where_an_autolink_could_take_the_backslash(work: WorkDir, snippet: str) -> None:
    result = save_sources(work, {1: snippet + "\n"}, MASK_OFF)
    assert result.ok, result.problems
    src = work.read("sources/1.md") or ""
    # a `<` that may open HTML is either escaped by a backslash standing after a space, or `&lt;`
    assert re.search(r"(?:^|[^ \t>\\])\\+<[A-Za-z!?/]", src, re.M) is None, src
    shown = src.replace("\\", "").replace("&lt;", "<")
    for line in snippet.replace("\\", "").split("\n"):
        assert line.strip() in shown, line
