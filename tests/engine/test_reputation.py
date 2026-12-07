"""The dependency reputation check (SP4d1 Task 5): the contract `aw-reputation/1`, the thresholds, the evidence."""

from __future__ import annotations

import json
import shlex
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from aw import deps, evidence, exceptions, reputation
from aw.checks import Context, implement
from aw.git import Git

from .implement_data import commit_tests, declared, implement_context
from .test_deps import LISTER

TODAY = date(2026, 12, 7)


def dep(name: str = "left-pad", version: str = "1.0", eco: str = "npm", direct: bool = True, pinned: bool = True) -> deps.Dep:
    return deps.Dep(eco, name, version, direct, pinned)


def answer(**kw: Any) -> Dict[str, Any]:
    return {"exists": True, "package_first_published": "2020-01-01", "version_published": "2026-11-01", "malicious": False, **kw}


def verdicts(new: List[deps.Dep], answers: Optional[Dict[str, Dict[str, Any]]] = None, changed: Optional[List[deps.Dep]] = None) -> Dict[str, bool]:
    given = {("npm", deps.key(n), "1.0"): a for n, a in (answers or {}).items()}
    got = reputation.check_all(TODAY, new, changed or [], given, 14, 7)
    return {v.item: v.ok for v in got}


def test_a_good_new_package_passes_all_four_checks() -> None:
    assert verdicts([dep()], {"left-pad": answer()}) == {
        "dep:npm:left-pad@1.0:exists": True,
        "dep:npm:left-pad@1.0:age": True,
        "dep:npm:left-pad@1.0:fresh": True,
        "dep:npm:left-pad@1.0:pinned": True,
        "dep:npm:left-pad@1.0:malicious": True,
    }


@pytest.mark.parametrize(
    "answer_kw, failing",
    [
        ({"exists": False}, "exists"),
        ({"exists": None}, "exists"),
        ({"package_first_published": "2026-11-24"}, "age"),  # 13 days
        ({"package_first_published": None}, "age"),
        ({"package_first_published": "hôm qua"}, "age"),
        ({"package_first_published": "2999-01-01"}, "age"),
        ({"version_published": "2026-12-02"}, "fresh"),  # 5 days
        ({"version_published": None}, "fresh"),
        ({"malicious": True}, "malicious"),
        ({"malicious": None}, "malicious"),
    ],
)
def test_each_failing_answer_blocks_its_own_check(answer_kw: Dict[str, Any], failing: str) -> None:
    got = verdicts([dep()], {"left-pad": answer(**answer_kw)})
    assert [k.rsplit(":", 1)[1] for k, ok in got.items() if not ok] == [failing]


def test_the_limits_are_inclusive() -> None:
    edge = answer(package_first_published="2026-11-23", version_published="2026-11-30")  # 14 and 7 days
    assert all(verdicts([dep()], {"left-pad": edge}).values())


def test_a_package_that_is_not_pinned_blocks() -> None:
    got = verdicts([dep(pinned=False)], {"left-pad": answer()})
    assert [k for k, ok in got.items() if not ok] == ["dep:npm:left-pad@1.0:pinned"]


def test_a_changed_dependency_is_only_asked_about_malice() -> None:
    got = verdicts([], {"left-pad": answer(package_first_published="2026-12-06", malicious=True)}, [dep(direct=False, pinned=False)])
    assert got == {"dep:npm:left-pad@1.0:malicious": False}


def test_a_package_the_command_did_not_answer_for_blocks_every_answered_check() -> None:
    got = verdicts([dep()])
    assert sorted(k.rsplit(":", 1)[1] for k, ok in got.items() if not ok) == ["age", "exists", "fresh", "malicious"]


def test_an_empty_version_is_a_version_like_in_aw_deps() -> None:
    raw = json.dumps({"format": "aw-reputation/1", "results": [{"ecosystem": "pypi", "name": "requests", "version": "", **answer()}]}).encode()
    assert list(reputation.read(raw)) == [("pypi", "requests", "")]


def test_read_a_report() -> None:
    raw = json.dumps({"format": "aw-reputation/1", "results": [{"ecosystem": "npm", "name": "Left_Pad", "version": "1.0", **answer()}]}).encode()
    assert list(reputation.read(raw)) == [("npm", "left-pad", "1.0")]


@pytest.mark.parametrize("bad", [b"{", b"[]", json.dumps({"format": "x", "results": []}).encode(), json.dumps({"format": "aw-reputation/1"}).encode(), json.dumps({"format": "aw-reputation/1", "results": [{"name": "a"}]}).encode()])
def test_read_refuses_what_is_not_the_contract(bad: bytes) -> None:
    with pytest.raises(reputation.ReputationError):
        reputation.read(bad)


# --- on a work --------------------------------------------------------------------------------------

CHECKER = """\
import json, pathlib, sys
here = pathlib.Path(sys.argv[1])
config = json.loads((here / "check.json").read_text())
with open(here / "asked.log", "a") as f:
    f.write("asked\\n")
if config.get("exit"):
    sys.exit(config["exit"])
request = json.loads(pathlib.Path(sys.argv[2]).read_text())
results = []
for p in request["packages"]:
    given = config.get("answers", {}).get(p["name"])
    if given is not None:
        results.append({"ecosystem": p["ecosystem"], "name": p["name"], "version": p["version"], **given})
pathlib.Path("check-out.json").write_text(json.dumps({"format": "aw-reputation/1", "results": results}))
"""


def scans(tmp_path: Path, check: bool = True, lister: bool = True, reputation_on: bool = True) -> str:
    (tmp_path / "lister.py").write_text(LISTER, encoding="utf-8")
    (tmp_path / "checker.py").write_text(CHECKER, encoding="utf-8")
    py = shlex.quote(sys.executable)
    rows = ["| Role | Command | Report |", "|---|---|---|"]
    if lister:
        rows.append("| list | `%s %s ok` | `list.json` |" % (py, shlex.quote(str(tmp_path / "lister.py"))))
    if check:
        rows.append("| check | `%s %s %s *` | `check-out.json` |" % (py, shlex.quote(str(tmp_path / "checker.py")), shlex.quote(str(tmp_path))))
    head = "- Dependency reputation: %s\n\n### Disabled groups\nnone\n\n### Added groups\nnone\n\n" % ("on" if reputation_on else "off — repo không có phụ thuộc")
    return head + ("### Dependency commands\n" + "\n".join(rows) if len(rows) > 2 else "")


def configure(tmp_path: Path, **config: Any) -> None:
    (tmp_path / "check.json").write_text(json.dumps(config), encoding="utf-8")


def asked(tmp_path: Path) -> int:
    log = tmp_path / "asked.log"
    return len(log.read_text().split()) if log.exists() else 0


def make(repo: Git, tmp_path: Path, manifest: str, **kw: Any) -> Context:
    first = commit_tests(repo, {"t::a": "passed"}, {"manifest.txt": "npm old 1 1 1\n", ".gitignore": ".aw/\nlist.json\ncheck-out.json\n"})
    commit_tests(repo, {"t::a": "passed"}, {"manifest.txt": "npm old 1 1 1\n" + manifest, "touch.txt": "x"}, message="thay đổi")
    return implement_context(repo, first, loaded=declared(Security_scans=scans(tmp_path, **kw)))


def saved(ctx: Context) -> Dict[str, Any]:
    out: Dict[str, Any] = json.loads((ctx.work.path / "evidence" / "security.json").read_text(encoding="utf-8"))
    return out


def run(ctx: Context) -> Dict[str, Any]:
    evidence.run_final_security(ctx)
    return saved(ctx)


def said(found: List[Any]) -> str:
    return " | ".join(f.message for f in found)


def test_a_good_new_dependency_passes_and_is_recorded(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, answers={"fresh": answer(package_first_published="2020-01-01", version_published="2020-02-01")})
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n")
    found = run(ctx)
    assert found["groups"]["reputation"] == "run"
    assert all(v["ok"] for v in found["dependencies"]["verdicts"]) and found["dependencies"]["today"] == date.today().isoformat()
    assert implement.implement_08(ctx) == []


def test_a_package_that_is_too_young_blocks_by_item(repo: Git, tmp_path: Path) -> None:
    recent = date.today().isoformat()
    configure(tmp_path, answers={"fresh": answer(package_first_published=recent, version_published="2020-02-01")})
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n")
    run(ctx)
    assert "dep:npm:fresh@1.0:age" in said(implement.implement_08(ctx))
    assert "dep:npm:fresh@1.0:age" in exceptions.blocking(ctx)


def test_an_exception_for_one_item_frees_only_that_item(repo: Git, tmp_path: Path) -> None:
    recent = date.today().isoformat()
    configure(tmp_path, answers={"fresh": answer(package_first_published=recent, version_published=recent)})
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n")
    run(ctx)
    items = sorted(i for i in exceptions.blocking(ctx) if i.startswith("dep:"))
    assert items == ["dep:npm:fresh@1.0:age", "dep:npm:fresh@1.0:fresh"]
    assert exceptions.blocking(ctx)["dep:npm:fresh@1.0:age"] != exceptions.blocking(ctx)["dep:npm:fresh@1.0:fresh"]


def test_nothing_new_asks_nothing(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)
    ctx = make(repo, tmp_path, "", check=False)
    found = run(ctx)
    assert found["groups"]["reputation"] == "run" and asked(tmp_path) == 0
    assert implement.implement_08(ctx) == []


def test_new_dependencies_and_no_check_command_blocks(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n", check=False)
    assert run(ctx)["groups"]["reputation"] == "not-declared"
    assert "group:reputation" in said(implement.implement_08(ctx))


def test_no_list_command_blocks(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n", lister=False, check=False)
    assert run(ctx)["groups"]["reputation"] == "not-declared"
    assert "group:reputation" in said(implement.implement_08(ctx))


def test_a_check_command_that_breaks_blocks(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, exit=3)
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n")
    assert run(ctx)["groups"]["reputation"] == "failed"
    assert "group:reputation" in said(implement.implement_08(ctx))


def test_a_check_command_without_the_star_cannot_take_the_list(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n")
    text = scans(tmp_path).replace(" *` |", "` |")
    ctx = implement_context(repo, ctx.base, loaded=declared(Security_scans=text))
    assert run(ctx)["groups"]["reputation"] == "failed"


def test_turned_off_is_recorded_and_not_asked(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path)
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n", reputation_on=False)
    found = run(ctx)
    assert found["groups"]["reputation"] == "disabled" and asked(tmp_path) == 0
    assert implement.implement_08(ctx) == []


def test_the_key_of_a_dependency_item_follows_the_answer(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, answers={"fresh": answer(malicious=None)})
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n")
    run(ctx)
    item = "dep:npm:fresh@1.0:malicious"
    before = exceptions.blocking(ctx)[item]
    configure(tmp_path, answers={"fresh": answer(malicious=True)})
    run(ctx)
    assert exceptions.blocking(ctx)[item] != before  # a person's mark on "not checked" does not cover "malicious"


def test_a_check_that_failed_is_asked_again_and_a_day_that_passed_judges_again(repo: Git, tmp_path: Path) -> None:
    configure(tmp_path, exit=3)
    ctx = make(repo, tmp_path, "npm fresh 1.0 1 1\n")
    assert run(ctx)["groups"]["reputation"] == "failed" and evidence.security_retry(ctx)
    configure(tmp_path, answers={"fresh": answer(package_first_published=date.today().isoformat())})
    found = run(ctx)
    assert found["groups"]["reputation"] == "run" and not evidence.security_retry(ctx)
    found["dependencies"]["today"] = "2000-01-01"  # the verdicts are those of another day
    (ctx.work.path / "evidence" / "security.json").write_text(json.dumps(found), encoding="utf-8")
    assert evidence.security_retry(ctx)
