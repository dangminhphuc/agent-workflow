"""`tools/waves.py`: what running tasks side by side could have saved (spec SP22 §2)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

_spec = importlib.util.spec_from_file_location("waves", Path(__file__).resolve().parents[2] / "tools" / "waves.py")
assert _spec is not None and _spec.loader is not None
waves: Any = importlib.util.module_from_spec(_spec)
sys.modules["waves"] = waves  # a dataclass looks its module up
_spec.loader.exec_module(waves)
Plan, Task, overlap = waves.Plan, waves.Task, waves.overlap


@pytest.mark.parametrize(
    "one, other, meets",
    [
        ("src/a.py", "src/a.py", True),
        ("src/a.py", "src/b.py", False),
        ("src/*.py", "src/a.py", True),
        ("src/*.py", "src/x/a.py", False),
        ("src/**", "src/x/a.py", True),
        ("src/**/a.py", "src/a.py", True),
        ("src/a*", "src/*b", True),  # `src/ab` is in both, neither pattern matches the text of the other
        ("src/a*", "src/b*", False),
        ("**", "docs/x.md", True),
        ("src/**", "docs/**", False),
    ],
)
def test_two_patterns_that_some_path_matches(one: str, other: str, meets: bool) -> None:
    assert overlap(one, other) is meets and overlap(other, one) is meets


def test_a_task_waits_for_every_earlier_one_it_meets() -> None:
    tasks = [Task("TSK-1", ["a"], 10), Task("TSK-2", ["b"], 30), Task("TSK-3", ["a", "c"], 5), Task("TSK-4", ["d"], 7, round=1)]
    plan = Plan("w", tasks, whole=100)
    assert [[t.id for t in wave] for wave in plan.waves()] == [["TSK-1", "TSK-2"], ["TSK-3"], ["TSK-4"]]
    assert plan.one_by_one == 52 and plan.side_by_side == 37  # 30, then 7: the one planned after a review waits for all


def test_idle_spans_are_not_counted() -> None:
    assert waves.busy([0, 60, 60 + waves.IDLE + 1, 100 + waves.IDLE + 1]) == 100


def test_the_works_of_this_repo_are_read(capsys: pytest.CaptureFixture[str]) -> None:
    assert waves.main([]) == 0
    assert "đợt 1:" in capsys.readouterr().out
