"""The checks of `plan` (spec SP4a §5.3): each passes on a valid work and fails on its Fail example."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest

from aw.checks import plan
from aw.git import Git

from .checks_data import SOURCE_1, WORK_ITEM, approve, codes, context, loaded_declaration
from .conftest import init_repo, no_git_config

NOTICE = "\n## NOTICE-1\n- Paragraph: src:1.2\n\nĐoạn này có secret nên máy đã bỏ cả đoạn.\n"
DROPPED = SOURCE_1.replace("> Tài khoản quản trị không bị khoá.", "> [redacted: secret]")


@pytest.fixture(scope="module")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Git]:
    """`main` holds only the declaration (no code yet); `code` has code; `origin/far` only on the remote side."""
    tmp = tmp_path_factory.mktemp("plan")
    with no_git_config(tmp):
        git = init_repo(tmp / "repo")
        (git.root / "aw").mkdir()
        (git.root / "aw" / "repo.md").write_bytes(b"# Repository declaration\n")
        git.commit(["aw/repo.md"], "lời khai")
        git.run("branch", "code")
        git.run("checkout", "-q", "code")
        (git.root / "src").mkdir()
        (git.root / "src" / "a.py").write_bytes(b"x = 1\n")
        git.commit(["src/a.py"], "mã")
        git.run("update-ref", "refs/remotes/origin/far", "HEAD")
        git.run("checkout", "-q", "main")
        yield git


def item(**head: str) -> str:
    text = WORK_ITEM
    for name, value in head.items():
        field = name.replace("_", " ")
        start = text.index("- %s: " % field)
        end = text.index("\n", start)
        text = text[:start] + "- %s: %s" % (field, value) + text[end:]
    return text


# --- CAP-plan-01 -----------------------------------------------------------------------------------


def test_plan_01_passes_with_no_base_on_a_target_without_code(tmp_path: Path, repo: Git) -> None:
    assert plan.plan_01(context(tmp_path, git=repo)) == []


def test_plan_01_job_type_not_in_the_contract(tmp_path: Path, repo: Git) -> None:
    found = plan.plan_01(context(tmp_path, {"work-item.md": item(Job_type="improvement")}, git=repo))
    assert codes(found) == ["CAP-plan-01"] and "improvement" in found[0].message


def test_plan_01_missing_base_and_target_is_a_format_finding(tmp_path: Path, repo: Git) -> None:
    text = "# Work item\n- Job type: cải tiến\n\n## Sources\n\n| Source | Kind | Ref | Trust | Replaces |\n|---|---|---|---|---|\n"
    found = plan.plan_01(context(tmp_path, {"work-item.md": text}, git=repo))
    assert codes(found) == ["CAP-plan-01"] and "sai khuôn" in found[0].message


def test_plan_01_base_none_only_while_the_target_has_no_code(tmp_path: Path, repo: Git) -> None:
    found = plan.plan_01(context(tmp_path, {"work-item.md": item(Target="code")}, git=repo))
    assert codes(found) == ["CAP-plan-01"] and "chưa có mã" in found[0].message
    head = repo.head("code")
    assert head is not None
    assert plan.plan_01(context(tmp_path, {"work-item.md": item(Target="code", Base=head)}, git=repo)) == []


def test_plan_01_base_must_be_a_real_commit(tmp_path: Path, repo: Git) -> None:
    for base in ("f" * 40, "HEAD", "main"):
        found = plan.plan_01(context(tmp_path, {"work-item.md": item(Base=base)}, git=repo))
        assert codes(found) == ["CAP-plan-01"], base


def test_plan_01_target_local_then_origin(tmp_path: Path, repo: Git) -> None:
    head = repo.head("code")
    assert head is not None
    assert plan.plan_01(context(tmp_path, {"work-item.md": item(Target="far", Base=head)}, git=repo)) == []
    for target in ("gone", "aw/x", "HEAD", "-x"):
        found = plan.plan_01(context(tmp_path, {"work-item.md": item(Target=target)}, git=repo))
        assert codes(found) == ["CAP-plan-01"] and "nhánh đích" in found[0].message, target


def test_plan_01_needs_a_source(tmp_path: Path, repo: Git) -> None:
    text = WORK_ITEM.replace("| 1 | ticket | PROJ-42 | untrusted | none |\n", "")
    found = plan.plan_01(context(tmp_path, {"work-item.md": text}, git=repo))
    assert "chưa có nguồn nào" in " ".join(f.message for f in found)


# --- CAP-plan-03 -----------------------------------------------------------------------------------


def test_plan_03_needs_the_person_to_confirm_the_work_item_as_it_is(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    found = plan.plan_03(ctx)
    assert codes(found) == ["CAP-plan-03"] and "chưa được người duyệt" in found[0].message
    approve(ctx, "work-item")
    assert plan.plan_03(ctx) == []
    # the agent changes a source after the confirmation
    (ctx.work.path / "sources" / "1.md").write_bytes(SOURCE_1.replace("5 lần", "3 lần").encode("utf-8"))
    assert "đã đổi sau lần duyệt" in plan.plan_03(ctx)[0].message


# --- CAP-plan-04 -----------------------------------------------------------------------------------


def test_plan_04_valid(tmp_path: Path) -> None:
    assert plan.plan_04(context(tmp_path)) == []


def test_plan_04_a_ticket_without_text_or_trust_label(tmp_path: Path) -> None:
    text = WORK_ITEM.replace("| untrusted |", "| |")
    found = plan.plan_04(context(tmp_path, {"work-item.md": text, "sources/1.md": None}))
    messages = " ".join(f.message for f in found)
    assert set(codes(found)) == {"CAP-plan-04"} and "chưa có `sources/1.md`" in messages and "nhãn tin cậy" in messages


def test_plan_04_a_source_without_paragraph_or_row(tmp_path: Path) -> None:
    found = plan.plan_04(context(tmp_path, {"sources/1.md": "# Source 1\n", "sources/2.md": SOURCE_1.replace("Source 1", "Source 2")}))
    messages = " ".join(f.message for f in found)
    assert "không có đoạn nào" in messages and "nguồn 2 có file mà không có dòng" in messages


# --- CAP-plan-05 -----------------------------------------------------------------------------------


def test_plan_05_a_confirmed_source_is_not_rewritten(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    approve(ctx, "work-item")
    assert plan.plan_05(ctx) == []
    # the ticket changed "15 minutes" to "30 minutes" and the saved text was written over
    (ctx.work.path / "sources" / "1.md").write_bytes(SOURCE_1.replace("5 lần", "30 lần").encode("utf-8"))
    found = plan.plan_05(ctx)
    assert codes(found) == ["CAP-plan-05"] and "bị sửa" in found[0].message


def test_plan_05_a_confirmed_source_is_not_deleted(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    approve(ctx, "work-item")
    (ctx.work.path / "sources" / "1.md").unlink()
    assert "bị xoá" in plan.plan_05(ctx)[0].message


def test_plan_05_replaces_names_another_source_of_the_table(tmp_path: Path) -> None:
    two = WORK_ITEM + "| 2 | ticket | PROJ-42 | untrusted | 1 |\n"
    files = {"sources/2.md": SOURCE_1.replace("Source 1", "Source 2")}
    assert plan.plan_05(context(tmp_path, {"work-item.md": two, **files})) == []
    for replaces in ("3", "2"):
        bad = WORK_ITEM + "| 2 | ticket | PROJ-42 | untrusted | %s |\n" % replaces
        assert codes(plan.plan_05(context(tmp_path, {"work-item.md": bad, **files}))) == ["CAP-plan-05"], replaces


# --- CAP-plan-06, 08 -------------------------------------------------------------------------------


def test_plan_06_08_pass_with_a_dropped_paragraph_and_its_notice(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"work-item.md": WORK_ITEM + NOTICE, "sources/1.md": DROPPED})
    assert plan.plan_06(ctx) == [] and plan.plan_08(ctx) == []


def test_plan_06_a_paragraph_cut_out_entirely(tmp_path: Path) -> None:
    # the paragraph with the password is cut out: P1 then P3, nothing left to point at
    cut = SOURCE_1.replace("## P2", "## P3")
    found = plan.plan_06(context(tmp_path, {"work-item.md": WORK_ITEM + NOTICE, "sources/1.md": cut}))
    messages = " ".join(f.message for f in found)
    assert set(codes(found)) == {"CAP-plan-06"} and "liên tục" in messages and "`NOTICE-1` trỏ tới đoạn không có" in messages


def test_plan_06_marks_of_the_wrong_shape(tmp_path: Path) -> None:
    for mark in ("[redacted: password]", "[REDACTED: pii]", "[redacted]", "x [redacted: secret] y"):
        bad = SOURCE_1.replace("Tài khoản quản trị", mark)
        found = plan.plan_06(context(tmp_path, {"sources/1.md": bad}))
        assert codes(found) == ["CAP-plan-06"], mark
    fine = SOURCE_1.replace("Tài khoản quản trị", "Anh [redacted: pii] nói")
    assert plan.plan_06(context(tmp_path, {"sources/1.md": fine})) == []


def test_plan_08_a_dropped_paragraph_without_notice(tmp_path: Path) -> None:
    found = plan.plan_08(context(tmp_path, {"sources/1.md": DROPPED}))
    assert codes(found) == ["CAP-plan-08"] and "không có `NOTICE`" in found[0].message
    # a NOTICE over a paragraph that holds no secret (any more) is no finding: see the round-1 test below
    assert plan.plan_08(context(tmp_path, {"work-item.md": WORK_ITEM + NOTICE})) == []


# --- CAP-plan-07 -----------------------------------------------------------------------------------


def test_plan_07_masked_source_passes(tmp_path: Path) -> None:
    masked = SOURCE_1.replace("Tài khoản quản trị", "Gọi [redacted: pii]: tài khoản quản trị")
    assert plan.plan_07(context(tmp_path, {"sources/1.md": masked})) == []


def test_plan_07_a_phone_number_left_in_the_source(tmp_path: Path) -> None:
    phone = SOURCE_1.replace("Tài khoản quản trị", "Gọi 0912345678: tài khoản quản trị")
    found = plan.plan_07(context(tmp_path, {"sources/1.md": phone}))
    assert codes(found) == ["CAP-plan-07"] and "src:1.2" in found[0].message
    off = loaded_declaration(PII_masking="- Masking: off — không có dữ liệu khách")
    assert plan.plan_07(context(tmp_path, {"sources/1.md": phone}, declaration=off)) == []


def test_plan_07_a_mark_left_unmasked(tmp_path: Path) -> None:
    marked = SOURCE_1.replace("Tài khoản quản trị", "{{pii: Nguyễn Văn A}} quản trị")
    assert codes(plan.plan_07(context(tmp_path, {"sources/1.md": marked}))) == ["CAP-plan-07"]


def test_plan_07_without_declaration_is_a_finding(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    ctx.declaration = None
    ctx.problems["declaration"] = "không có lời khai"
    assert "không có lời khai" in plan.plan_07(ctx)[0].message


# --- fix round 1 -----------------------------------------------------------------------------------


def test_plan_08_a_source_recorded_again_moves_its_secret_and_does_not_deadlock(tmp_path: Path) -> None:
    from aw.checks import Context
    from aw.secrets import DEFAULT_PII
    from aw.state import State
    from aw.store import WorkDir, save_sources

    from .checks_data import CONTRACT, NAME

    git = init_repo(tmp_path / "repo")
    (git.root / "README.md").write_bytes(b"x\n")
    git.commit(["README.md"], "init")
    git.exclude(".aw/")
    work = WorkDir(git, NAME)
    work.draft.mkdir(parents=True)
    (work.draft / "work-item.md").write_bytes(WORK_ITEM.encode("utf-8"))
    secret = "password = " + "x9K!" + "mQ2#vL7p" + "Zt4$"
    assert save_sources(work, {1: "A\n\n" + secret + "\n"}, (True, DEFAULT_PII)).ok
    # recorded again with a paragraph more in front: the secret is now src:1.3
    result = save_sources(work, {1: "B\n\nA\n\n" + secret + "\n"}, (True, DEFAULT_PII))
    assert result.ok, result.messages()
    item = work.read("work-item.md") or ""
    assert "- Paragraph: src:1.2" in item and "- Paragraph: src:1.3" in item
    ctx = Context(CONTRACT, git, work, loaded_declaration(), State.load(work.path), [], None)
    assert plan.plan_08(ctx) == [] and plan.plan_06(ctx) == []


def test_plan_04_the_same_source_in_two_rows(tmp_path: Path) -> None:
    twice = WORK_ITEM + "| 1 | ticket | PROJ-42 | trusted | none |\n"
    found = plan.plan_04(context(tmp_path, {"work-item.md": twice}))
    assert codes(found) == ["CAP-plan-04"] and "hai dòng" in found[0].message
