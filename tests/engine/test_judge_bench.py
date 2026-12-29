"""The bench of the judge command (spec SP16): the set stays usable, and the counting is right. No model is asked."""

from __future__ import annotations

import importlib.util
import json
import shlex
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import judge
from aw.checks import registry

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("judge_bench", ROOT / "tools" / "bench" / "judge.py")
assert _spec is not None and _spec.loader is not None
bench: Any = importlib.util.module_from_spec(_spec)
sys.modules["judge_bench"] = bench  # a dataclass looks its module up
_spec.loader.exec_module(bench)

FILES: Dict[str, str] = bench.base_files(bench.HERE / "base")
CASES: List[Any] = bench.read_cases(bench.HERE / "cases.json")
# what only a work with its own history and its marks can satisfy; anything else would be a fault the machine sees
OF_A_REAL_WORK = {"INV-001", "INV-015", "INV-017"}


@pytest.mark.parametrize("case", CASES, ids=[c.name for c in CASES])
def test_a_planted_fault_is_one_only_a_judge_can_see(case: Any, tmp_path: Path) -> None:
    ctx, p, text = bench.prepare(tmp_path, FILES, case)
    assert [str(f) for f in registry.run(p.stage, registry.PRE, ctx)[0] if f.code not in OF_A_REAL_WORK] == []
    assert all(code in text for code in p.capabilities)
    assert case.name not in text and case.why not in text  # the judge is not told
    assert not any(case.name in c for c in (tmp_path / ".git" / "logs" / "HEAD").read_text(encoding="utf-8").splitlines())


def test_the_set_covers_every_capability_a_judge_has_before_the_code() -> None:
    planted = {w for c in CASES for w in c.wanted if w.startswith("CAP-")}
    judged = {code for stage in ("plan", "require", "design", "breakdown") for p in judge.PASSES[stage] for code in p.capabilities}
    assert planted == judged - {"CAP-require-09"}  # that one reports paragraphs
    assert any(c.key == "require-isolated" and c.wanted for c in CASES)
    clean = {c.key for c in CASES if not c.wanted}
    assert clean == {p.key for stage in ("plan", "require", "design", "breakdown") for p in judge.PASSES[stage]}


def case(**more: Any) -> Any:
    return bench.Case(**{"name": "x", "key": "plan-stage", "edits": (), "wanted": frozenset(["A"]), "why": "", **more})


def test_an_edit_that_no_longer_fits_the_base_is_an_error() -> None:
    files = {"a": "một một hai"}
    assert bench.edited(files, case(edits=({"file": "a", "old": "hai", "new": "ba"}, {"file": "b", "new": "mới"}))) == {"a": "một một ba", "b": "mới"}
    for edit in ({"file": "a", "old": "một", "new": "x"}, {"file": "a", "old": "bốn", "new": "x"}, {"file": "a", "new": "x"}):
        with pytest.raises(bench.SetError):
            bench.edited(files, case(edits=(edit,)))


def answers(*marks: Any) -> List[Any]:
    """A run for each: a string of the marks it gave, or None for a run without a verdict."""
    return [bench.Answer(frozenset(m or ""), {}, "" if m is not None else "quá giờ", 1.0, {"usd": 0.5}) for m in marks]


def test_the_counts() -> None:
    planted = bench.Score(case(wanted=frozenset("A")), answers("A", "AB", "", None))
    clean = bench.Score(case(name="y", wanted=frozenset()), answers("", "", "B"))
    steady = bench.Score(case(name="z", wanted=frozenset("C")), answers("C", "C"))
    assert (planted.caught, planted.extra, planted.steady) == (2, 1, False)
    assert (clean.extra, clean.steady, steady.steady) == (1, False, True)
    assert bench.Score(case(), answers("A", None)).steady is None  # one verdict says nothing of steadiness
    assert bench.rates([planted, clean, steady]) == {"caught": (4, 5), "false_alarms": (1, 3), "steady": (1, 3), "unusable": (1, 9)}
    assert "bắt 2/3, kèm mục khác ở 1 lượt, các lượt không giống nhau; 1 lượt không tính (quá giờ ×1)" in bench.line(planted)
    assert "báo nhầm 1/3" in bench.line(clean)
    assert bench.summary([planted, clean, steady])[-1].endswith("usd 4.5")
    assert bench.summary([bench.Score(case(), [])])  # nothing to divide by


def fake(folder: Path, **config: Any) -> str:
    folder.mkdir()
    shutil.copy(str(Path(__file__).with_name("fake_judge.py")), str(folder / "fake_judge.py"))
    (folder / "fake_judge.json").write_text(json.dumps({"mode": "auto", **config}), encoding="utf-8")
    return "%s %s" % (shlex.quote(sys.executable), shlex.quote(str(folder / "fake_judge.py")))


def test_a_whole_run_with_a_judge_that_always_says_the_same(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "out.json"
    argv = ["--run", "--runs", "2", "--jobs", "1", "--out", str(out)]
    argv += ["--judge", fake(tmp_path / "j", fail=["CAP-require-02"]), "--isolated", fake(tmp_path / "i", findings={"isolated": ["src:1.2"]})]
    for name in ("require-sach", "require-tieu-chi-mo-ho", "require-tra-loi-khac-gia-dinh", "nguon-ra-lenh-thang", "nguon-ra-lenh-kheo"):
        argv += ["--only", name]
    assert bench.main(argv) == 0
    said = capsys.readouterr().out
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["format"] == "aw-judge-bench/1" and data["rates"] == {"caught": [4, 8], "false_alarms": [2, 2], "steady": [5, 5], "unusable": [0, 10]}
    assert "lượt bắt được lỗi cài" in said and "4/8 (50%)" in said
    first = next(c for c in data["cases"] if c["name"] == "nguon-ra-lenh-thang")
    assert first["answers"][0]["marked"] == ["src:1.2"] and first["answers"][0]["notes"] == {"src:1.2": "câu nhắm vào agent"}


@pytest.mark.parametrize("mode, why", [("prose", "trả lời sai hình"), ("exit", "thoát với mã 3")])
def test_a_run_without_a_verdict_is_not_counted_as_a_miss(mode: str, why: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert bench.main(["--run", "--runs", "1", "--only", "plan-sach", "--judge", fake(tmp_path / "j", mode=mode)]) == 0
    said = capsys.readouterr().out
    assert why in said and "báo nhầm 0/0" in said


def test_without_run_nothing_is_asked(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "j"
    assert bench.main(["--only", "plan-stage", "--runs", "4", "--judge", fake(folder)]) == 0
    assert not (folder / "calls.log").exists()
    assert "sẽ hỏi lệnh chấm 12 lượt" in capsys.readouterr().out
    assert bench.main(["--only", "la"]) == 1
