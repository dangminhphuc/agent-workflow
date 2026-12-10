"""The dependency contract `aw-deps/1` (SP4d1 Task 4): read, listed by a command of the repo, new and changed."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Dict, List, Optional

import pytest

from aw import deps
from aw.checks import Context
from aw.checks import implement
from aw.git import Git

from .implement_data import commit_tests, declared, implement_context

OK = {"ecosystem": "npm", "name": "left-pad", "version": "1.3.0", "direct": True, "pinned": True}


def head(repo: Git) -> str:
    found = repo.head("HEAD")
    assert found is not None
    return found


def raw(*found: Dict[str, object], format: str = "aw-deps/1") -> bytes:
    return json.dumps({"format": format, "dependencies": list(found)}).encode()


def dep(name: str, version: str = "1", eco: str = "npm", direct: bool = True, pinned: bool = False) -> deps.Dep:
    return deps.Dep(eco, name, version, direct, pinned)


def test_read_a_good_report() -> None:
    assert deps.read(raw(OK, {**OK, "name": "inner", "direct": False})) == [
        deps.Dep("npm", "left-pad", "1.3.0", True, True),
        deps.Dep("npm", "inner", "1.3.0", False, True),
    ]


@pytest.mark.parametrize(
    "bad",
    [
        b"{",
        b"[]",
        raw(OK, format="aw-deps/2"),
        json.dumps({"format": "aw-deps/1"}).encode(),
        json.dumps({"format": "aw-deps/1", "dependencies": {}}).encode(),
        raw({k: v for k, v in OK.items() if k != "pinned"}),
        raw({**OK, "direct": "yes"}),
        raw({**OK, "name": ""}),
        raw({**OK, "ecosystem": 5}),
        raw({**OK, "name": "AKIA" + "IOSFODNN7EXAMPLE"}),
        raw({**OK, "version": "x" * 400}),
    ],
    ids=lambda _bad: "bad",  # not the bytes: one of them looks like a secret, and a test name is kept as evidence
)
def test_read_refuses_what_is_not_the_contract(bad: bytes) -> None:
    with pytest.raises(deps.DepsError):
        deps.read(bad)


def test_key_is_lenient_about_case_and_separators() -> None:
    assert deps.key(" Python_Dateutil ") == "python-dateutil" == deps.key("python.dateutil")


def test_changes_without_a_base_makes_every_direct_one_new() -> None:
    new, changed = deps.changes(None, [dep("a"), dep("b", direct=False)])
    assert [d.name for d in new] == ["a"] and [d.name for d in changed] == ["b"]


def test_changes_new_direct_and_changed() -> None:
    base = [dep("a", "1"), dep("b", "1"), dep("c", "1", direct=False)]
    now = [dep("a", "1"), dep("b", "2"), dep("d", "1"), dep("c", "1", direct=False), dep("e", "1", direct=False)]
    new, changed = deps.changes(base, now)
    assert [d.name for d in new] == ["d"]
    assert sorted(d.name for d in changed) == ["b", "e"]  # a version moved; an indirect one added


def test_a_dependency_that_was_indirect_and_is_now_direct_is_new() -> None:
    new, _ = deps.changes([dep("a", direct=False)], [dep("a")])
    assert [d.name for d in new] == ["a"]


def test_the_same_name_in_two_ecosystems_is_two_dependencies() -> None:
    new, _ = deps.changes([dep("a", eco="npm")], [dep("a", eco="npm"), dep("a", eco="cargo")])
    assert [(d.ecosystem, d.name) for d in new] == [("cargo", "a")]


# --- a command of the repo lists them ----------------------------------------------------------------

LISTER = """\
import json, pathlib, sys
rows = []
manifest = pathlib.Path("manifest.txt")
for line in (manifest.read_text().splitlines() if manifest.exists() else []):
    eco, name, version, direct, pinned = line.split()
    rows.append({"ecosystem": eco, "name": name, "version": version, "direct": direct == "1", "pinned": pinned == "1"})
if len(sys.argv) > 1 and sys.argv[1] == "broken":
    pathlib.Path("list.json").write_text("{")
else:
    pathlib.Path("list.json").write_text(json.dumps({"format": "aw-deps/1", "dependencies": rows}))
"""


def scans(tmp_path: Path, how: str = "ok", reputation: str = "on") -> str:
    (tmp_path / "lister.py").write_text(LISTER, encoding="utf-8")
    run = "%s %s %s" % (shlex.quote(sys.executable), shlex.quote(str(tmp_path / "lister.py")), how)
    head = "- Dependency reputation: %s\n\n### Disabled groups\nnone\n\n### Added groups\nnone\n\n" % ("on" if reputation == "on" else "off — repo không có phụ thuộc")
    return head + "### Dependency commands\n| Role | Command | Report |\n|---|---|---|\n| list | `%s` | `list.json` |" % run


def ctx_of(repo: Git, tmp_path: Path, base: Dict[str, str], change: Dict[str, str], **kw: str) -> Context:
    first = commit_tests(repo, {"t::a": "passed"}, {**base, ".gitignore": ".aw/\nlist.json\n"})
    commit_tests(repo, {"t::a": "passed"}, change, message="thay đổi")
    return implement_context(repo, first, loaded=declared(Security_scans=scans(tmp_path, **kw)))


def test_listing_runs_the_command_at_a_commit(repo: Git, tmp_path: Path) -> None:
    ctx = ctx_of(repo, tmp_path, {}, {"manifest.txt": "npm left-pad 1.3.0 1 1\nnpm inner 1 0 1\n"})
    found, why = deps.listing_at(ctx, head(repo))
    assert why == "" and [(d.name, d.direct) for d in found or []] == [("left-pad", True), ("inner", False)]
    assert deps.listing_at(ctx, ctx.base or "") == ([], "")  # the starting commit has no manifest: an empty list


def test_listing_without_a_command_says_so(repo: Git, tmp_path: Path) -> None:
    ctx = implement_context(repo, commit_tests(repo, {"t::a": "passed"}), loaded=declared(Security_scans="default"))
    found, why = deps.listing_at(ctx, head(repo))
    assert found is None and "list" in why


def test_listing_that_breaks_says_why(repo: Git, tmp_path: Path) -> None:
    ctx = ctx_of(repo, tmp_path, {}, {"manifest.txt": "npm a 1 1 1\n"}, how="broken")
    found, why = deps.listing_at(ctx, head(repo))
    assert found is None and "aw-deps" in why or "JSON" in why


# --- the checks read what the command says -------------------------------------------------------------


@pytest.mark.parametrize("eco", ["npm", "cargo"])
def test_new_deps_do_not_depend_on_the_ecosystem(repo: Git, tmp_path: Path, eco: str) -> None:
    ctx = ctx_of(repo, tmp_path, {"manifest.txt": "%s old 1 1 1\n" % eco}, {"manifest.txt": "%s old 1 1 1\n%s Fresh_Pkg 2 1 1\n" % (eco, eco)})
    new, bad = implement.new_deps(ctx)
    assert new == {"fresh-pkg": "2"} and bad == []


def test_the_same_name_in_two_ecosystems_is_reported_not_guessed(repo: Git, tmp_path: Path) -> None:
    ctx = ctx_of(repo, tmp_path, {}, {"manifest.txt": "npm a 1 1 1\ncargo a 2 1 1\n"})
    new, bad = implement.new_deps(ctx)
    assert any("`a`" in b and "hai hệ sinh thái" in b for b in bad)


def test_no_list_command_blocks_while_reputation_is_on(repo: Git, tmp_path: Path) -> None:
    ctx = implement_context(repo, commit_tests(repo, {"t::a": "passed"}), loaded=declared(Security_scans="default"))
    commit_tests(repo, {"t::a": "passed"}, {"x.txt": "x"}, message="đổi")
    new, bad = implement.new_deps(ctx)
    assert new == {} and any("`list`" in b for b in bad)


def test_no_list_command_is_quiet_when_reputation_is_off(repo: Git, tmp_path: Path) -> None:
    ctx = implement_context(repo, commit_tests(repo, {"t::a": "passed"}), loaded=declared(Security_scans="- Dependency reputation: off — không có phụ thuộc\n\n### Disabled groups\nnone\n\n### Added groups\nnone"))
    commit_tests(repo, {"t::a": "passed"}, {"x.txt": "x"}, message="đổi")
    assert implement.new_deps(ctx) == ({}, [])


def test_a_command_that_breaks_blocks_even_when_reputation_is_off(repo: Git, tmp_path: Path) -> None:
    ctx = ctx_of(repo, tmp_path, {}, {"manifest.txt": "npm a 1 1 1\n"}, how="broken", reputation="off")
    new, bad = implement.new_deps(ctx)
    assert new == {} and bad
