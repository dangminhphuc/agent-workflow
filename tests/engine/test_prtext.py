"""`aw.prtext` (spec SP25 §5.6): the title and the words of a pull request, out of what the person approved."""

from __future__ import annotations

from pathlib import Path

import pytest

from aw import prtext
from aw.checks import Context
from aw.git import Git

from .checks_data import NAME
from .deploy_data import ROLLBACK, Deploy
from .verify_flow import adopt_verify


@pytest.fixture
def at_gate(
    deploy_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Deploy:
    d = Deploy.adopt(adopt_verify(deploy_template, tmp_path, monkeypatch, capsys), Git(tmp_path / "origin.git"))
    d.to_gate()
    return d


def with_requirements(d: Deploy, change: "tuple[str, str]") -> Context:
    """The context of the work with its requirements reworded by hand (the words are all these tests look at)."""
    path = d.flow.work.path / "requirements.md"
    text = path.read_text(encoding="utf-8")
    assert change[0] in text
    path.write_bytes(text.replace(*change).encode("utf-8"))
    found: Context = d.ctx()
    return found


REQ = "## REQ-%d — %s\n- Sources: src:1.1\n- Durable: no\n\nMô tả.\n\n### Criteria\n%s\n\n"


def test_the_title_is_the_first_requirement(at_gate: Deploy) -> None:
    assert prtext.title(at_gate.ctx()) == "Khoá sau 5 lần sai"
    two = REQ % (2, "Báo người dùng", "- có thư") + REQ % (3, "Ghi nhật ký", "- có dòng")
    ctx = with_requirements(at_gate, ("## Out of scope", two + "## Out of scope"))
    assert prtext.title(ctx) == "Khoá sau 5 lần sai (+2 yêu cầu)"
    long = prtext.title(with_requirements(at_gate, ("Khoá sau 5 lần sai", "Khoá " * 80)))
    assert len(long) == 200 and long.endswith("… (+2 yêu cầu)")


def test_without_a_requirement_the_title_is_the_work(at_gate: Deploy) -> None:
    (at_gate.flow.work.path / "requirements.md").unlink()
    ctx = at_gate.ctx()
    assert prtext.title(ctx) == NAME
    assert "## Yêu cầu" in prtext.body(ctx)


def test_the_body_has_what_the_person_approved(at_gate: Deploy) -> None:
    body = prtext.body(at_gate.ctx())
    heads = [line for line in body.splitlines() if line.startswith("## ")]
    assert heads == ["## Yêu cầu", "## Máy đã chạy", "## Tự kiểm", "## Phát hành", "## Đọc thêm"]
    assert "- **REQ-1 — Khoá sau 5 lần sai**: đạt\n  - lần sai thứ 5 thì khoá\n" in body
    ran = body.split("## Máy đã chạy\n")[1].split("## ")[0]
    assert "- e2e: đạt" in ran, ran
    assert "run_tests.py" in body.split("## Tự kiểm\n")[1].split("## ")[0]
    assert "Không phát hành: không cần phát hành" in body and ROLLBACK.strip() in body
    assert "`docs/aw/%s/review/1.md`" % NAME in body
    assert body.endswith("\n") and "TODO" not in body and " *" not in body.split("## Tự kiểm\n")[1].split("## ")[0]


def test_a_release_is_said_with_its_place(at_gate: Deploy) -> None:
    at_gate.write_delivery(environment="chính thức")
    at_gate.release("yes")
    assert "Có phát hành, ở: chính thức" in prtext.body(at_gate.ctx())


def test_a_long_body_is_cut_at_a_line_and_says_where_the_rest_is(at_gate: Deploy) -> None:
    many = "\n".join("- điều thứ %d phải đúng" % n for n in range(2000))
    body = prtext.body(with_requirements(at_gate, ("- lần sai thứ 5 thì khoá", many)))
    assert len(body) <= prtext.BODY_LIMIT
    kept = body.split("## Yêu cầu\n")[1].split("## Máy đã chạy")[0].strip().splitlines()
    n = len(kept) - 2  # the requirement itself, and the last line
    assert kept[-1] == "… và %d dòng nữa ở `docs/aw/%s/requirements.md`" % (2000 - n, NAME)
    assert kept[-2] == "  - điều thứ %d phải đúng" % (n - 1)
    assert "## Phát hành" in body and ROLLBACK.strip() in body  # the rest stands whole


def test_a_long_way_back_is_cut_too(at_gate: Deploy) -> None:
    at_gate.write_delivery("Chạy lệnh dưới.\n\n" + "bước tiếp theo\n" * 3000)
    body = prtext.body(at_gate.ctx())
    assert len(body) <= prtext.BODY_LIMIT and "docs/aw/%s" % NAME in body.splitlines()[-1]
