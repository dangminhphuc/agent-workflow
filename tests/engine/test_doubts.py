"""What the judge of `require` doubts in the requirements (spec SP19): told to the person, never a gate."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import pytest

from aw import judge, packages
from aw.checks import Context
from aw.git import Git

from .checks_data import REQUIREMENTS
from .flow_data import Flow
from .test_judge import STAGE, configure, make, stage_result
from .test_judge import judge_dir as judge_dir  # noqa: PLC0414 — a fixture
from .test_pending import found as package_of

SAID = "sai 5 lần rồi nhập đúng ở phút thứ 3: một bên cho vào, một bên không"
TWO = REQUIREMENTS.replace("## Out of scope", "## REQ-2 — Mở khoá\n- Sources: src:1.1\n- Durable: no\n\nMở.\n\n### Criteria\n- vào được\n\n## Out of scope")


def doubting(*entries: Any) -> Dict[str, Any]:
    return {**stage_result(), "findings": [{"pointer": p, "note": n} for p, n in entries]}


def judged(repo: Git, folder: Path, *entries: Any) -> Context:
    configure(folder, result=doubting(*entries))
    ctx = make(repo, folder, changes={"requirements.md": TWO})
    assert judge.run(ctx, STAGE).kind == "judged"
    return ctx


def test_the_judge_is_asked_and_told_it_changes_no_verdict(repo: Git, judge_dir: Path) -> None:
    ctx = make(repo, judge_dir)
    text = judge.package(ctx, STAGE)
    assert "## Đối chiếu yêu cầu" in text and all(kind in text for kind in judge.DOUBTS)
    assert "không đổi phán quyết" in text and "`REQ-1, REQ-3`" in text
    alone = judge.package(ctx, next(p for p in judge.PASSES["require"] if p.name == judge.ISOLATED))
    assert "Đối chiếu yêu cầu" not in alone
    assert "Đối chiếu yêu cầu" not in judge.package(ctx, judge.PASSES["plan"][0])


def test_a_doubt_is_no_finding_and_reaches_the_person(repo: Git, judge_dir: Path) -> None:
    ctx = judged(repo, judge_dir, ("REQ-1, REQ-2", SAID))
    judgement = judge.current(ctx, STAGE)
    assert judgement is not None and judge.evaluate(ctx, judgement) == []
    assert judge.doubts(ctx, "require") == ["REQ-1, REQ-2: " + SAID]
    assert judge.doubts(ctx, "design") == []
    lines = package_of(ctx, "require", "requirements").items[0].lines
    assert lines[0].startswith("! agent chấm ngờ REQ-1, REQ-2: sai 5 lần") and any("không chặn" in x for x in lines)
    assert "agent chấm ngờ (không chặn): REQ-1, REQ-2" in "\n".join(packages.judge_view(ctx, "require"))


def test_the_code_of_the_package_follows_what_was_doubted(repo: Git, judge_dir: Path) -> None:
    ctx = judged(repo, judge_dir, ("REQ-1", SAID))
    first = package_of(ctx, "require", "requirements").code
    configure(judge_dir, result=doubting(("REQ-1", "chỗ khác")))
    path = ctx.work.path / "requirements.md"
    path.write_text(path.read_text(encoding="utf-8").replace("Mở khoá", "Mở khoá sớm"), encoding="utf-8")
    ctx._parsed.clear()
    assert judge.run(ctx, STAGE).kind == "judged"
    assert package_of(ctx, "require", "requirements").code != first


def test_what_a_judge_points_at_that_is_not_there_is_not_shown(repo: Git, judge_dir: Path) -> None:
    ctx = judged(repo, judge_dir, ("REQ-1, REQ-9; rm -rf", SAID), ("", "không trỏ đâu"))
    assert judge.doubts(ctx, "require") == ["REQ-1: " + SAID, "không rõ mục nào: không trỏ đâu"]


def test_many_doubts_do_not_flood_the_screen(repo: Git, judge_dir: Path) -> None:
    ctx = judged(repo, judge_dir, *[("REQ-1", "chỗ %d" % n) for n in range(9)])
    got = judge.doubts(ctx, "require")
    assert len(got) == 7 and got[-1] == "và 3 chỗ nữa trong `judgements/require-1.json`"


def test_through_the_loop(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    flow = Flow(judged_repo, monkeypatch, capsys)
    flow.to_plan_approved()
    text = flow.ok("next")
    assert "## Tự đối chiếu trước khi lưu" in text and all(kind in text for kind in judge.DOUBTS)
    flow.judge.findings["require-stage"] = [{"pointer": "REQ-1", "note": SAID}]
    flow.to_require_saved()
    step = flow.next()
    assert (step["step"], step["items"]) == ("human", ["requirements"])  # nothing is held back for it
    assert step["warnings"] == ["agent chấm ngờ: REQ-1: " + SAID]
    assert "! agent chấm ngờ REQ-1: " in flow.ok("show", "--package")
    flow.ok("approve", "requirements", answers=["yes"])
    assert flow.next()["stage"] == "design"
