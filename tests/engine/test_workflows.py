"""The release workflow (spec SP27 §4): what runs when, and who may write. Read as text: no YAML reader is installed."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict

FOLDER = Path(__file__).resolve().parents[2] / ".github" / "workflows"
CI = (FOLDER / "ci.yml").read_text(encoding="utf-8")
RELEASE = (FOLDER / "release.yml").read_text(encoding="utf-8")


def jobs(text: str) -> Dict[str, str]:
    parts = re.split(r"(?m)^  ([a-z]+):\n", text[text.index("\njobs:\n") + 7:])
    return dict(zip(parts[1::2], parts[2::2]))


def test_a_push_to_main_runs_ci_once() -> None:
    assert '    branches: ["**", "!main"]\n' in CI
    assert '    branches: [main]\n    tags: ["v*"]\n' in RELEASE
    assert "uses: ./.github/workflows/ci.yml" in jobs(RELEASE)["ci"]


def test_ci_tests_the_bumped_tree() -> None:
    steps = re.findall(r"(?m)^      - .*(?:\n        .*)*", jobs(CI)["test"])
    bump = next(i for i, s in enumerate(steps) if "tools/bump.py" in s)
    assert "if: inputs.version != ''" in steps[bump]
    assert all("run:" not in s for s in steps[:bump])  # nothing is installed, built or tested before
    assert "version: ${{ needs.plan.outputs.version }}" in jobs(RELEASE)["ci"]


def test_the_release_waits_for_ci_and_only_it_may_write() -> None:
    found = jobs(RELEASE)
    assert list(found) == ["tag", "plan", "ci", "release"]
    assert "needs: [plan, ci]" in found["release"] and "needs.ci.result == 'success'" in found["release"]
    assert [name for name, text in found.items() if "contents: write" in text] == ["release"]
    assert "write" not in RELEASE[: RELEASE.index("\njobs:\n")] + CI


def test_the_order_of_the_release() -> None:
    text = jobs(RELEASE)["release"]
    order = ["tools/bump.py", "--out dist/again.pyz", "dist/aw.pyz --version", "tools/release_publish.py", "gh release create"]
    assert [text.index(o) for o in order] == sorted(text.index(o) for o in order)
    assert "if: steps.publish.outputs.state != 'overtaken'" in text


def test_a_draft_an_earlier_run_left_is_published() -> None:
    """`gh release create` makes a draft, uploads, then publishes: a run killed between leaves the draft."""
    text = jobs(RELEASE)["release"]
    assert 'if [ -n "$VERSION" ]; then gh release edit "$tag" --draft=false; fi' in text[text.index("gh release upload"):text.index("gh release create")]


def test_no_value_of_github_is_put_in_a_shell_line() -> None:
    for text in (CI, RELEASE):
        for body in re.findall(r"(?m)^(?:      - | {8})run: (.*(?:\n {10}.*)*)", text):
            assert "${{" not in body, body
