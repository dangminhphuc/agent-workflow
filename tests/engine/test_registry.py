"""The checker registry (spec SP4a §5.3, F2): it matches the contract both ways, and `run` on a real work."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator, List, Set

import pytest

from aw import work
from aw.checks import Context, Finding, build
from aw.checks.registry import HUMAN, IMPLEMENTED, REGISTRY, SLICE, Check, Pending, run, stages_of
from aw.contract import Contract
from aw.declaration import approve
from aw.git import Git
from aw.secrets import DEFAULT_PII
from aw.store import WorkDir, save_sources

from .checks_data import CONTRACT, NAME, WORK_ITEM, codes, context
from .conftest import FakeConsole, declaration_text, init_repo, no_git_config, write_declaration


def capability_codes(contract: Contract, judged_by: str) -> Set[str]:
    return {c["id"] for s in contract.stage_ids() for c in contract.capabilities(s) if c["judged_by"] == judged_by}


def invariant_codes(contract: Contract) -> Set[str]:
    return {i["id"] for i in contract.invariants()}


def all_stages(code: str) -> Set[str]:
    checked, warned = stages_of(CONTRACT, code)
    return checked | warned


def codes_checked_at(stages: List[str]) -> Set[str]:
    every = capability_codes(CONTRACT, "machine") | capability_codes(CONTRACT, "human") | invariant_codes(CONTRACT)
    return {code for code in every if set(stages) & all_stages(code)}


def test_registry_matches_contract() -> None:
    assert set(REGISTRY) == capability_codes(CONTRACT, "machine") | invariant_codes(CONTRACT)
    assert set(HUMAN) == capability_codes(CONTRACT, "human")


def test_no_pending_in_implemented_stages() -> None:
    assert IMPLEMENTED == ("plan", "require", "design", "breakdown", "implement")
    done = IMPLEMENTED[:4]  # `implement` joins when its last task lands (SP4b2 Task 11)
    for code in codes_checked_at(list(done)):
        entry = {**REGISTRY, **HUMAN}[code]
        assert isinstance(entry, Check), code
        assert set(entry.stages) >= set(done) & all_stages(code), code


# a rule that the person moved to a later slice than its stage (D-103.3)
DEFERRED = {"INV-011": "SP4c"}


def test_every_entry_covers_exactly_the_stages_of_its_code() -> None:
    order = CONTRACT.stage_ids()
    for code, entry in {**REGISTRY, **HUMAN}.items():
        checked, warned = stages_of(CONTRACT, code)
        if isinstance(entry, Check):
            assert set(entry.stages) | set(entry.pending_stages) == checked | warned, code
            assert entry.pre is not None or entry.post is not None or hasattr(entry, "staged_pre"), code
            assert all(SLICE[s] == entry.pending_stages[s] for s in entry.pending_stages), code
        else:
            assert isinstance(entry, Pending)
            first = min(checked | warned, key=order.index)
            assert entry.slice == DEFERRED.get(code, SLICE[first]), code


# --- run, on a work made by `aw start` and saved by the save path ----------------------------------


@pytest.fixture(scope="module")
def item(tmp_path_factory: pytest.TempPathFactory) -> Iterator[WorkDir]:
    """A started work with its work item and one source saved; the declaration approved."""
    tmp = tmp_path_factory.mktemp("registry")
    with no_git_config(tmp):
        repo = init_repo(tmp / "repo")
        (repo.root / "README.md").write_bytes(b"repo\n")
        repo.commit(["README.md"], "init")
        write_declaration(repo, declaration_text())
        approve(FakeConsole(["yes"]), repo)
        found = work.current(Git(work.start(repo, NAME, "main")))
        base = repo.head("main")
        draft = WORK_ITEM.replace("- Base: none", "- Base: %s" % base)
        found.draft.mkdir(parents=True, exist_ok=True)
        (found.draft / "work-item.md").write_bytes(draft.encode("utf-8"))
        saved = save_sources(found, {1: "Khoá tài khoản sau 5 lần sai.\n\nTài khoản quản trị không bị khoá.\n"}, (True, DEFAULT_PII))
        assert saved.ok, saved.messages()
        yield found


def messages(findings: List[Finding]) -> str:
    return "\n".join(str(f) for f in findings)


def test_a_saved_work_item_passes_the_checks_of_plan(item: WorkDir) -> None:
    ctx = build(item, CONTRACT)
    assert ctx.problems == {} and ctx.base == item.git.head("main")
    blocking, warnings = run("plan", "pre", ctx)
    assert blocking == [] and warnings == [], messages(blocking)
    # what the person has to do is left
    blocking, _ = run("plan", "post", ctx)
    assert sorted(set(codes(blocking))) == ["CAP-plan-03", "INV-001"], messages(blocking)


def test_require_before_the_work_item_is_confirmed(item: WorkDir) -> None:
    blocking, _ = run("require", "pre", build(item, CONTRACT))
    found = set(codes(blocking))
    assert "INV-001" in found and "CAP-require-01" in found, messages(blocking)
    assert "chưa làm" not in messages(blocking)


def test_a_later_stage_is_pending_with_its_slice(item: WorkDir) -> None:
    blocking, _ = run("implement", "pre", build(item, CONTRACT))
    pending = [f for f in blocking if isinstance({**REGISTRY, **HUMAN}[f.code], Pending)]
    assert {f.message for f in pending} == {"chưa làm, thuộc lát SP4b2"}
    assert "CAP-implement-01" in codes(blocking) and "INV-001" in codes(blocking)
    assert run("implement", "post", build(item, CONTRACT)) == ([], [])


def test_inv_017_a_file_changed_outside_the_work(item: WorkDir) -> None:
    readme = item.git.root / "README.md"
    readme.write_bytes(b"repo, changed\n")
    (item.git.root / ".aw" / "note.txt").write_bytes(b"draft\n")
    try:
        blocking, _ = run("plan", "pre", build(item, CONTRACT))
    finally:
        readme.write_bytes(b"repo\n")
        (item.git.root / ".aw" / "note.txt").unlink()
    assert codes(blocking) == ["INV-017"] and "README.md" in blocking[0].message and "note" not in blocking[0].message


def test_inv_017_a_commit_outside_the_work(item: WorkDir) -> None:
    git = item.git
    (git.root / "src.py").write_bytes(b"x = 1\n")
    git.commit(["src.py"], "agent tự commit mã")
    try:
        blocking, _ = run("plan", "pre", build(item, CONTRACT))
    finally:
        git.run("reset", "-q", "--hard", "HEAD~1")
    assert codes(blocking) == ["INV-017"] and "commit" in blocking[0].message


def test_inv_017_closed_stages_do_not_judge_the_code_of_implement(item: WorkDir) -> None:
    # once `implement` began (its run of the tests at the base is saved) the code changes under it are the
    # business of CAP-implement-03, not of the stages that are done
    git = item.git
    (git.root / "src.py").write_bytes(b"x = 1\n")
    from aw.store import save_json

    marker = item.path / "evidence" / "test.json"
    assert save_json(item, "evidence/test.json", {"format": 1}, "dấu hiệu implement đã bắt đầu").ok
    try:
        assert run("plan", "pre", build(item, CONTRACT))[0] == []
        marker.unlink()
        assert "INV-017" in codes(run("plan", "pre", build(item, CONTRACT))[0])
    finally:
        (git.root / "src.py").unlink()
        git.run("reset", "-q", "--hard", "HEAD~1")


def test_inv_015_016_a_file_written_by_hand(item: WorkDir) -> None:
    ctx = build(item, CONTRACT)
    judgement = {
        "format": 1,
        "versions": {"work-item": item.version("work-item")},
        "capabilities": [
            {"id": "CAP-plan-02", "verdict": "pass", "pointers": ["src:1.9"], "note": ""},
            {"id": "CAP-plan-09", "verdict": "pass", "pointers": [], "note": ""},
            {"id": "CAP-plan-02", "verdict": "fail", "pointers": [], "note": ""},
        ],
    }
    path = item.path / "judgements" / "plan-1.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(judgement), encoding="utf-8")
    secret = item.path / "notes.txt"
    secret.write_bytes(("token = " + "x9K!" + "mQ2#vL7p" + "Zt4$\n").encode("utf-8"))
    try:
        blocking, _ = run("plan", "pre", ctx)
    finally:
        path.unlink()
        path.parent.rmdir()
        secret.unlink()
    text = messages(blocking)
    assert "INV-016: judgements/plan-1.json: `CAP-plan-02` phán đạt với con trỏ không giải được" in text
    assert "`CAP-plan-09` phán đạt mà không có con trỏ" in text
    assert "INV-015: notes.txt:1: có secret (assignment)" in text and "mQ2#" not in text
    assert "INV-015: judgements/plan-1.json: file không đi qua đường lưu" in text


def test_a_stale_judgement_is_not_checked(item: WorkDir) -> None:
    from aw.checks.invariants import inv_016

    path = item.path / "judgements" / "plan-1.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"versions": {"work-item": "sha256:old"}, "capabilities": []}), encoding="utf-8")
    try:
        assert inv_016(build(item, CONTRACT)) == []
        path.write_text("{", encoding="utf-8")
        assert "không đọc được" in inv_016(build(item, CONTRACT))[0].message
    finally:
        path.unlink()
        path.parent.rmdir()


def test_inv_014_unapproved_declaration(item: WorkDir) -> None:
    ctx = build(item, CONTRACT)
    assert ctx.declaration is not None
    ctx.declaration.unapproved_parts.append("Limits")
    try:
        blocking, _ = run("plan", "pre", ctx)
    finally:
        ctx.declaration.unapproved_parts.remove("Limits")
    assert codes(blocking) == ["INV-014"] and "Limits" in blocking[0].message


# --- run, on contexts without git ------------------------------------------------------------------


def test_inv_009_is_only_a_warning_at_require(tmp_path: Path) -> None:
    refactor = WORK_ITEM.replace("- Job type: feature", "- Job type: refactor")
    blocking, warnings = run("require", "pre", context(tmp_path, {"work-item.md": refactor}))
    assert codes(warnings) == ["INV-009"] and "INV-009" not in codes(blocking)
    _, warnings = run("require", "pre", context(tmp_path))
    assert warnings == []


def test_a_checker_that_breaks_is_a_finding(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(ctx: Context) -> List[Finding]:
        raise KeyError("nội dung của agent")

    monkeypatch.setitem(REGISTRY, "CAP-plan-01", Check(("plan",), pre=boom))
    blocking, _ = run("plan", "pre", context(tmp_path))
    found = [f for f in blocking if f.code == "CAP-plan-01"]
    assert len(found) == 1 and "KeyError" in found[0].message and "nội dung" not in found[0].message


def test_no_finding_repeats_a_secret_of_a_hand_edited_file(tmp_path: Path) -> None:
    secret = "x9K!" + "mQ2#vL7p" + "Zt4$"
    from .checks_data import REQUIREMENTS

    blocking, _ = run("require", "pre", context(tmp_path, {"requirements.md": REQUIREMENTS + "\n## token = %s\n" % secret}))
    assert "CAP-require-01" in codes(blocking) and all(secret not in str(f) for f in blocking)


def test_run_needs_a_phase(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        run("plan", "during", context(tmp_path))


# --- fix round 1 -----------------------------------------------------------------------------------


def test_inv_016_an_unknown_verdict_is_a_finding(tmp_path: Path) -> None:
    from aw.checks.invariants import unresolved_passes

    result = {"capabilities": [{"id": "CAP-plan-02", "verdict": "đạt", "pointers": ["src:1.1"]}]}
    found = unresolved_passes(context(tmp_path), result, "judgements/plan-1.json")
    assert codes(found) == ["INV-016"] and "`verdict`" in found[0].message


def test_inv_017_a_moved_target_does_not_hide_a_commit(item: WorkDir) -> None:
    git = item.git
    main = git.head("main")
    assert main is not None
    (git.root / "src.py").write_bytes(b"x = 1\n")
    git.commit(["src.py"], "agent tự commit mã")
    git.run("update-ref", "refs/heads/main", "HEAD")  # the agent moves the target onto its commit
    try:
        blocking, _ = run("plan", "pre", build(item, CONTRACT))
    finally:
        git.run("update-ref", "refs/heads/main", main)
        git.run("reset", "-q", "--hard", "HEAD~1")
    assert "INV-017" in codes(blocking) and "src.py" in messages(blocking)


def test_inv_017_reads_the_command_log(tmp_path: Path) -> None:
    from aw.checks.invariants import inv_017

    def log(text: str) -> List[str]:
        ctx = context(tmp_path, {"evidence/commands.json": text})
        return [f.message for f in inv_017(ctx, "plan") if f.path == "evidence/commands.json"]

    assert log(json.dumps({"commands": [{"stage": "implement"}]})) == []
    assert "nhật ký ghi 1 lệnh" in log(json.dumps({"commands": [{"stage": "require"}]}))[0]
    assert "không đọc được" in log("{")[0]
    assert "không đọc được" in log(json.dumps({"commands": "x"}))[0]


def test_no_finding_path_repeats_a_secret(tmp_path: Path) -> None:
    name = "password=" + "x9K!" + "mQ2#vL7p" + "Zt4$" + ".txt"
    blocking, _ = run("plan", "pre", context(tmp_path, {name: "x\n"}))
    assert "INV-015" in codes(blocking) and all("mQ2#" not in str(f) for f in blocking)


def test_base_is_the_proposed_one_until_the_work_item_is_confirmed(item: WorkDir) -> None:
    from aw.checks.plan import plan_03

    path = item.path / "work-item.md"
    saved = path.read_bytes()
    other = "1" * 40
    try:
        path.write_bytes(saved.replace(("- Base: %s" % item.git.head("main")).encode(), ("- Base: " + other).encode()))
        assert build(item, CONTRACT).base == item.git.head("main")
        path.write_bytes(b"# Work item\n- Base: " + other.encode() + b"\n")  # malformed: its Base is not read
        assert build(item, CONTRACT).base == item.git.head("main")
    finally:
        path.write_bytes(saved)
    ctx = build(item, CONTRACT)
    assert plan_03(ctx) != []  # not confirmed in this fixture: the proposed base is the one read


# --- fix round 2 -----------------------------------------------------------------------------------


def _git_at(git: Git, when: str, *args: str) -> None:
    import os
    import subprocess

    env = {**os.environ, "GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when}
    subprocess.run(["git", *args], cwd=str(git.root), env=env, check=True, capture_output=True)


def test_inv_017_a_back_dated_state_json_merged_in_does_not_move_the_fork(item: WorkDir) -> None:
    from aw.checks.invariants import _fork

    git = item.git
    start = git.head("HEAD")
    fork = _fork(build(item, CONTRACT))
    state = item.path / "state.json"
    saved = state.read_bytes()
    try:
        (git.root / "src.py").write_bytes(b"x = 1\n")
        git.commit(["src.py"], "agent tự commit mã")
        git.run("checkout", "-q", "-b", "side")
        git.run("rm", "-q", item.rel + "/state.json")
        _git_at(git, "2001-01-01T00:00:00Z", "commit", "-q", "-m", "xoá")
        state.write_bytes(saved)
        git.run("add", item.rel + "/state.json")
        _git_at(git, "2001-01-01T00:00:01Z", "commit", "-q", "-m", "thêm lại, lùi ngày")
        git.run("checkout", "-q", "aw/" + NAME)
        git.run("merge", "-q", "--no-ff", "--no-commit", "side")
        state.write_bytes(saved + b" ")
        git.run("add", item.rel + "/state.json")
        git.run("commit", "-q", "-m", "gộp")
        ctx = build(item, CONTRACT)
        assert _fork(ctx) == fork
        blocking, _ = run("plan", "pre", ctx)
        assert "src.py" in messages(blocking)
    finally:
        git.run("reset", "-q", "--hard", str(start))
        git.run("branch", "-q", "-D", "side")


def test_inv_017_a_merge_of_the_target_keeps_the_fork_and_reports_its_files(item: WorkDir) -> None:
    from aw.checks.invariants import _fork

    git = item.git
    start = git.head("HEAD")
    fork = _fork(build(item, CONTRACT))
    try:
        git.run("checkout", "-q", "-b", "other", str(fork))
        (git.root / "notes.md").write_bytes(b"x\n")
        git.commit(["notes.md"], "đích đi tiếp")
        git.run("checkout", "-q", "aw/" + NAME)
        git.run("merge", "-q", "--no-ff", "-m", "gộp đích", "other")
        ctx = build(item, CONTRACT)
        assert _fork(ctx) == fork
        # what the target brought is counted as changed: `aw sync` (SP4c) must change how this is read
        blocking, _ = run("plan", "pre", ctx)
        assert "notes.md" in messages(blocking)
    finally:
        git.run("reset", "-q", "--hard", str(start))
        git.run("branch", "-q", "-D", "other")


def test_inv_017_a_branch_from_the_fork_fast_forwarded_in_does_not_move_the_fork(item: WorkDir) -> None:
    """Branch x from the fork, commit code (Q1), take the work's state.json (Q2), merge the work into x,
    fast-forward the work to x: the first-parent line is M, Q2, Q1, fork."""
    from aw.checks.invariants import _fork

    git = item.git
    start = git.head("HEAD")
    fork = _fork(build(item, CONTRACT))
    rel = item.rel + "/state.json"
    adders = git.run("log", "--format=%H", "--diff-filter=A", "--", rel).split()
    try:
        git.run("checkout", "-q", "-b", "x", str(fork))
        (git.root / "src.py").write_bytes(b"x = 1\n")
        git.commit(["src.py"], "Q1")
        git.run("checkout", "-q", str(start), "--", rel)
        git.run("commit", "-q", "-m", "Q2")
        git.run("merge", "-q", "--no-ff", "-m", "M", "aw/" + NAME)
        git.run("checkout", "-q", "aw/" + NAME)
        git.run("merge", "-q", "--ff-only", "x")
        # path simplification alone would only see Q2 and miss the commit of `aw start`
        plain = git.run("log", "--format=%H", "--diff-filter=A", "--", rel).split()
        assert len(plain) == 1 and not set(adders) & set(plain)
        ctx = build(item, CONTRACT)
        assert _fork(ctx) == fork
        blocking, _ = run("plan", "pre", ctx)
        assert "src.py" in messages(blocking)
    finally:
        git.run("reset", "-q", "--hard", str(start))
        git.run("branch", "-q", "-D", "x")


def test_inv_011_is_a_later_slice_than_implement() -> None:
    # the performance command is SP4c's (D-103.3): a `perf` job is held at `implement` until then
    assert REGISTRY["INV-011"] == Pending("SP4c")
