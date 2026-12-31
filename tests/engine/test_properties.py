"""Properties of requirements (spec SP21): carried from the requirement to who approves, plans, tests and reviews."""

from __future__ import annotations

from pathlib import Path

import pytest

from aw import packages, properties, review, reviewer, rules
from aw.checks import require
from aw.formats.read import parse
from aw.formats.requirements import REQUIREMENTS as SPEC
from aw.git import Git
from aw.loop import Step

from .checks_data import REQUIREMENTS, TASK_PLAN, context
from .implement_data import at_implement as at_implement  # noqa: PLC0414 — a fixture
from .implement_data import implement_context, two_commits
from .flow_data import Flow
from .test_pending import found

SAID = "với mọi dãy đăng nhập không có 5 lần sai liên tiếp, tài khoản không bị khoá"


def stating(said: str) -> str:
    return REQUIREMENTS.replace("- Durable: no\n", "- Durable: no\n- Property: %s\n" % said, 1)


def test_the_field_is_optional_and_a_blank_one_says_nothing(tmp_path: Path) -> None:
    doc, problems = parse(SPEC, stating(SAID), "requirements.md")
    assert problems == [] and doc.items[0].fields["Property"] == SAID
    ctx = context(tmp_path, {"requirements.md": stating(SAID)})
    assert properties.of(ctx) == {"REQ-1": SAID} and require.require_01(ctx) == []
    for n, text in enumerate((REQUIREMENTS, stating("none"))):
        (tmp_path / str(n)).mkdir()
        plain = context(tmp_path / str(n), {"requirements.md": text})
        assert properties.of(plain) == {} and properties.for_plan(plain) == properties.for_review(plain) == properties.for_task(plain, "TSK-1") == []


def test_the_person_reads_it_with_the_requirement(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rules, "load", lambda git: [])  # a folder, not a repo
    ctx = context(tmp_path, {"requirements.md": stating(SAID)})
    lines = found(ctx, "require", "requirements").items[0].lines
    assert "  tính chất: %s" % SAID in lines


def test_the_agent_is_told_when_to_state_one_and_who_must_test_it(repo: Git) -> None:
    ctx = context(repo.root, {"requirements.md": stating(SAID)})
    assert "## Tính chất" in packages.work(ctx, Step("require", "work", [], "viết"))
    plan = packages.work(ctx, Step("breakdown", "work", [], "viết"))
    assert "## Tính chất phải có test" in plan and "- `REQ-1`: " + SAID in plan
    assert "Tính chất" not in packages.work(ctx, Step("design", "work", [], "viết"))


def test_the_task_that_serves_it_gets_the_way_to_test_it(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::b": "passed"})
    ctx = implement_context(repo, base, requirements=stating(SAID), task_plan=TASK_PLAN)
    told = "\n".join(properties.for_task(ctx, "TSK-1"))
    assert SAID in told and "Cố định hạt giống" in told and "phản ví dụ" in told
    assert properties.for_task(ctx, "TSK-9") == []


def test_while_a_task_is_open(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(properties, "of", lambda ctx: {"REQ-1": SAID, "REQ-7": "khác"})
    assert "## Tính chất phải có test" not in at_implement.ok("next")
    at_implement.ok("task", "start")
    text = at_implement.ok("next")
    assert "- `REQ-1`: " + SAID in text and "REQ-7" not in text


def test_the_reviewer_looks_for_the_test(repo: Git) -> None:
    base, _ = two_commits(repo, {"t::a": "passed"}, {"t::a": "passed", "t::b": "passed"})
    ctx = implement_context(repo, base, requirements=stating(SAID))
    review.open_round(ctx)
    text = reviewer.package(ctx, 1, [])
    assert "## Properties" in text and "- `REQ-1`: " + SAID in text and "should-fix" in text
