"""Pointers (spec SP3a §5.6): one that resolves and ones that do not, for each of the six forms."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator, List, Optional

import pytest

from aw.git import Git
from aw.pointers import anchors, resolve, shown, slug, split_list

from .checks_data import DESIGN, TASK_PLAN, context
from .conftest import init_repo, no_git_config

APP = "".join("line %d\n" % n for n in range(1, 31))
TEST = "def test_lock_after_five_failures():\n    pass\n"
GUIDE = "# Hướng dẫn\n\n## Khoá tài khoản\n\n```\n# không phải heading\n```\n\n## Khoá tài khoản\n"


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Git]:
    """One repo for the module: `src/app.py`, `tests/test_app.py`, `docs/guide.md`, a file not UTF-8."""
    tmp = tmp_path_factory.mktemp("pointers")
    with no_git_config(tmp):
        git = init_repo(tmp / "repo")
        files = {"src/app.py": APP, "tests/test_app.py": TEST, "docs/guide.md": GUIDE}
        for rel, text in files.items():
            (git.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (git.root / rel).write_bytes(text.encode("utf-8"))
        (git.root / "latin1.txt").write_bytes(b"caf\xe9\n")
        git.commit([*files, "latin1.txt"], "base")
        yield git


def why(ref: str, tmp_path: Path, git: Optional[Git] = None, with_base: bool = True) -> Optional[str]:
    head = git.head("main") if git is not None and with_base else None
    return resolve(ref, context(tmp_path, git=git, base=head))


def test_source_paragraph(tmp_path: Path) -> None:
    assert why("src:1.2", tmp_path) is None
    for ref, said in [("src:1.3", "không có đoạn 3"), ("src:2.1", "không có nguồn 2"), ("src:1", "dạng"), ("src:01.1", "dạng")]:
        error = why(ref, tmp_path)
        assert error is not None and said in error, (ref, error)


def test_item_of_the_work(tmp_path: Path) -> None:
    assert why("REQ-1", tmp_path) is None and why("Q-1", tmp_path) is None
    assert "không có mục `REQ-9`" in (why("REQ-9", tmp_path) or "")
    assert "chưa có `design.md`" in (why("DEC-3", tmp_path) or "")
    assert "không có trong kết quả quét" in (why("EXC-1", tmp_path) or "")
    assert "không có trong báo cáo rà" in (why("FIND-1", tmp_path) or "")
    assert "không thuộc dạng nào" in (why("PROJ-42", tmp_path) or "")


def test_design_and_task_items_resolve(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"design.md": DESIGN, "task-plan.md": TASK_PLAN})
    assert [resolve(r, ctx) for r in ("DEC-1", "DES-1", "TSK-1")] == [None, None, None]
    assert "không có mục `DEC-9`" in (resolve("DEC-9", ctx) or "")


def test_item_in_a_file_that_is_missing_or_wrong(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"open-questions.md": None, "requirements.md": "# Requirements\n"})
    assert "chưa có `open-questions.md`" in (resolve("Q-1", ctx) or "")
    assert "sai khuôn" in (resolve("REQ-1", ctx) or "")


def test_code_lines(tmp_path: Path, base: Git) -> None:
    assert why("code:src/app.py#L10-L20", tmp_path, base) is None
    assert why("code:src/app.py#L30", tmp_path, base) is None
    for ref, said in [
        ("code:src/app.py#L10-L31", "chỉ có 30 dòng"),
        ("code:src/app.py#L20-L10", "ngược"),
        ("code:src/gone.py#L1", "không có file"),
        ("code:src/app.py", "dạng"),
        ("code:../app.py#L1", "đường dẫn"),
        ("code:/etc/passwd#L1", "đường dẫn"),
        ("code:src\\app.py#L1", "đường dẫn"),
        ("code:latin1.txt#L1", "không phải UTF-8"),
    ]:
        error = why(ref, tmp_path, base)
        assert error is not None and said in error, (ref, error)
    # no base: nothing of the code exists
    assert "Base: none" in (why("code:src/app.py#L1", tmp_path, base, with_base=False) or "")


def test_test_name(tmp_path: Path, base: Git) -> None:
    assert why("test:tests/test_app.py::test_lock_after_five_failures", tmp_path, base) is None
    assert "không chứa" in (why("test:tests/test_app.py::test_unlock", tmp_path, base) or "")
    assert "dạng" in (why("test:tests/test_app.py", tmp_path, base) or "")


def test_doc_heading(tmp_path: Path, base: Git) -> None:
    assert why("doc:docs/guide.md#khoá-tài-khoản", tmp_path, base) is None
    assert why("doc:docs/guide.md#khoá-tài-khoản-1", tmp_path, base) is None
    assert why("doc:docs/guide.md#Khoá tài khoản", tmp_path, base) is None
    assert "không có heading" in (why("doc:docs/guide.md#không-phải-heading", tmp_path, base) or "")
    assert "không có heading" in (why("doc:docs/guide.md#khoá-tài-khoản-2", tmp_path, base) or "")


def test_whole_artifact(tmp_path: Path) -> None:
    assert why("artifact:work-item", tmp_path) is None
    assert "chưa có artifact `design`" in (why("artifact:design", tmp_path) or "")
    assert "không có artifact tên" in (why("artifact:ticket", tmp_path) or "")


def test_no_secret_in_a_message(tmp_path: Path) -> None:
    secret = "gh" + "p_" + "aB3dE6gH9jK2mN5pQ8sT1vW4yZ7bC0eF3hJ6"
    for ref in (secret, "test:a.py::" + secret, "artifact:" + secret):
        error = why(ref, tmp_path)
        assert error is not None and secret not in error
    assert shown("x" * 200).endswith("…") and len(shown("x" * 200)) == 80


def test_helpers() -> None:
    assert slug("Khoá tài khoản (mới)!") == "khoá-tài-khoản-mới"
    assert anchors("# A\n# A\n")[::2] == ["a", "a-1"]
    assert split_list("src:1.1, Q-1,") == ["src:1.1", "Q-1", ""]
    assert resolve("  ", None) == "con trỏ rỗng"  # type: ignore[arg-type]


FIND = "## FIND-%d — lỗi\n- Level: block\n- Location: a\n- Requirement: none\n- By: agent\n- Items: none\n- Choice: none\n\nMô tả.\n"


def test_code_pointer_at_change(base: Git, tmp_path: Path) -> None:
    head = base.head("main")
    assert head is not None
    (base.root / "src/new.py").write_bytes(b"x = 1\n")
    changed = base.commit(["src/new.py"], "change")
    ctx = context(tmp_path, git=base, base=head)
    assert "ở điểm xuất phát" in (resolve("code:src/new.py#L1-L1", ctx) or "")
    seen = ctx.at(changed)
    assert resolve("code:src/new.py#L1-L1", seen) is None
    assert resolve("test:src/new.py::x", seen) is None
    assert "phiên bản được rà" in (resolve("code:src/none.py#L1-L1", seen) or "")
    assert seen.base == head and seen.declaration is ctx.declaration
    assert resolve("code:src/new.py#L1-L1", ctx) is not None


def test_find_resolves_in_any_round(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"review/1.md": FIND % 1, "review/2.md": FIND % 2})
    assert resolve("FIND-1", ctx) is None and resolve("FIND-2", ctx) is None
    assert "không có trong báo cáo rà" in (resolve("FIND-3", ctx) or "")


def test_sig_pointer_resolves(tmp_path: Path) -> None:
    import json

    stored = {"format": 1, "work": "x", "rounds": [{"n": 1, "at": "2026-12-10T09:00:00Z", "signals": [{"id": "s1"}]}]}
    ctx = context(tmp_path, {"evidence/signals.json": json.dumps(stored)})
    assert resolve("sig:1.s1", ctx) is None
    assert "không có tín hiệu" in (resolve("sig:1.zz", ctx) or "")
    assert "không có lượt" in (resolve("sig:2.s1", ctx) or "")
    assert resolve("sig:x", ctx) is not None
    assert "chưa có tín hiệu" in (resolve("sig:1.s1", context(tmp_path / "other")) or "")


def test_ops_item_is_read_now(tmp_path: Path) -> None:
    text = "# Operational feedback\n\n- Window: 7d\n\n## OPS-1\n- Source: delivery-result\n- Requirement: none\n- Rollback: none\n- Decision: none\n\nlỗi\n"
    ctx = context(tmp_path, {"operational-feedback.md": text})
    assert resolve("OPS-1", ctx) is None
    assert "không có mục" in (resolve("OPS-2", ctx) or "")


@pytest.mark.parametrize(
    "cell, parts",
    [
        ("test:t.js::khoá sau 5 lần, kể cả quản trị", ["test:t.js::khoá sau 5 lần, kể cả quản trị"]),
        ("test:t.js::a, b,c, code:src/a.py#L1", ["test:t.js::a, b,c", "code:src/a.py#L1"]),
        ("REQ-1, test:t.js::a, b, test:t.js::c, d, Q-1", ["REQ-1", "test:t.js::a, b", "test:t.js::c, d", "Q-1"]),
        ("`test:t.js::a, b`, `code:a.py#L1`", ["`test:t.js::a, b`", "`code:a.py#L1`"]),
        ("doc:README.md#Cài đặt, gỡ bỏ, REQ-2", ["doc:README.md#Cài đặt, gỡ bỏ", "REQ-2"]),
        ("test:t.js::trả lỗi, HTTP-500", ["test:t.js::trả lỗi, HTTP-500"]),  # no item of a work is named so
        # what is wrong stays seen: an empty one, and words after a pointer that holds no free text
        ("test:t.js::a,, REQ-1,", ["test:t.js::a", "", "REQ-1", ""]),
        ("REQ-1, chữ thừa", ["REQ-1", "chữ thừa"]),
        ("test:t.js::a, none", ["test:t.js::a", "none"]),
    ],
)
def test_a_comma_in_the_name_of_a_test_does_not_cut_the_pointer(cell: str, parts: List[str]) -> None:
    """In the trial of 2026-12-29 the agent had to rename the test of the user (D-243)."""
    assert split_list(cell) == parts
