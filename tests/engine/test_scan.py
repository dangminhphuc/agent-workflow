"""The scan of `implement` (spec SP4b2 §5.5): secrets and rules on two trees, compared; the groups; the value of
a secret never leaves the tree it is in."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List

from aw import evidence, scan
from aw.git import Git

from .implement_data import TOKEN, commit_tests, implement_context, scanned

SECRET_LINE = 'TOKEN = "%s"\n' % TOKEN


def hit(**kw: Any) -> scan.Hit:
    base = dict(group="secret", file="a.py", line=1, kind="github", line_hash="sha256:1", suppressed_by=None)
    return scan.Hit(**{**base, **kw})


def only(found: List[Dict[str, Any]]) -> Dict[str, Any]:
    assert len(found) == 1
    return found[0]


def test_base_none_all_new() -> None:
    assert only(scan.compare(None, [hit()], set()))["new"] is True


def test_new_secret_blocks_even_suppressed() -> None:
    found = only(scan.compare([], [hit(suppressed_by="nosec")], set()))
    assert found["blocking"] is True and found["suppressed"] is True


def test_old_secret_untouched_file_not_blocking() -> None:
    found = only(scan.compare([hit()], [hit(line=9)], set()))
    assert found["new"] is False and found["blocking"] is False


def test_old_secret_in_touched_file_blocks() -> None:
    assert only(scan.compare([hit()], [hit()], {"a.py"}))["blocking"] is True


def test_old_suppressed_secret_line_untouched_stays_free() -> None:
    old = hit(suppressed_by="nosec")
    assert only(scan.compare([old], [old], {"a.py"}))["blocking"] is False


def test_old_suppressed_secret_line_edited_blocks() -> None:
    found = only(scan.compare([hit(suppressed_by="nosec")], [hit(line_hash="sha256:2", suppressed_by="nosec")], {"a.py"}))
    assert found["new"] is True and found["blocking"] is True


def test_new_switch_does_not_free_an_old_secret() -> None:
    assert only(scan.compare([hit()], [hit(suppressed_by="nosec")], {"a.py"}))["blocking"] is True


def test_rule_new_violation_blocks_old_recorded() -> None:
    old = hit(group="rule:layers", kind="gọi ngược")
    fresh = hit(group="rule:layers", kind="gọi ngược", file="b.py", line_hash="sha256:9")
    found = scan.compare([old], [old, fresh], {"a.py", "b.py"})
    assert [(f["new"], f["blocking"]) for f in found] == [(False, False), (True, True)]
    assert scan.item_of(found[1]) == "rule:layers:b.py#L1"
    freed = scan.compare([], [hit(group="rule:layers", suppressed_by="noqa")], set())
    assert freed[0]["blocking"] is False


def test_suppression_same_or_previous_line() -> None:
    lines = ["a", "x  # nosec", "b", "c"]
    assert scan.suppressed(lines, 2, ["nosec"]) == "nosec"
    assert scan.suppressed(lines, 3, ["nosec"]) == "nosec"
    assert scan.suppressed(lines, 4, ["nosec"]) is None


def test_secrets_in_skips_binary_and_own_files(tmp_path: Path) -> None:
    (tmp_path / "ok.py").write_text(SECRET_LINE, encoding="utf-8")
    (tmp_path / "bin.dat").write_bytes(b"\0" + SECRET_LINE.encode())
    (tmp_path / "latin.txt").write_bytes(b"\xff\xfe" + SECRET_LINE.encode())
    own = tmp_path / "docs" / "aw"
    own.mkdir(parents=True)
    (own / "x.md").write_text(SECRET_LINE, encoding="utf-8")
    found = scan.secrets_in(tmp_path, ["ok.py", "bin.dat", "latin.txt", "docs/aw/x.md"])
    assert {(h.file, h.line) for h in found} == {("ok.py", 1)} and "github" in {h.kind for h in found}
    assert TOKEN not in repr(found)


def test_rule_hits_read_lines_and_bad_exit_is_broken(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x\ny\n", encoding="utf-8")
    py = shlex.quote(sys.executable)
    ok = "%s -c \"print('a.py:2: gọi ngược'); print('noise')\"" % py
    hits, problem = scan.rule_hits(tmp_path, "layers", ok, 30)
    assert problem is None and [(h.group, h.file, h.line, h.kind) for h in hits] == [("rule:layers", "a.py", 2, "gọi ngược")]
    bad = "%s -c \"import sys; sys.exit(2)\"" % py
    assert scan.rule_hits(tmp_path, "layers", bad, 30) == ([], "lệnh thoát với mã 2")
    assert scan.rule_hits(tmp_path, "layers", "no-such-program-aw", 30)[1] is not None


def test_groups_iac_by_file_name(repo: Git, tmp_path: Path) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    ctx = scanned(repo, base)
    none = scan.groups(ctx, [(tmp_path, ["a.py"])])
    assert none["iac"] == "not-applicable" and none["container"] == "not-applicable"
    (tmp_path / "k8s.yaml").write_text("apiVersion: v1\nkind: Pod\n", encoding="utf-8")
    both = scan.groups(ctx, [(tmp_path, ["a.py", "main.tf", "k8s.yaml", "Dockerfile.dev"])])
    assert both["iac"] == "not-declared" and both["container"] == "not-declared"  # such code, and no command for it
    assert scan.groups(ctx, [(tmp_path, ["k8s.yaml"])])["iac"] == "not-declared"


def test_groups_sast_disabled_by_declaration(repo: Git, tmp_path: Path) -> None:
    ctx = scanned(repo, commit_tests(repo, {"t::a": "passed"}))
    got = scan.groups(ctx, [(tmp_path, [])])
    assert got["secret"] == "run" and got["sast"] == "disabled" and got["sca"] == "disabled" and got["reputation"] == "disabled"
    plain = scan.groups(implement_context(repo, None), [(tmp_path, [])])
    assert plain["sast"] == "not-declared" and plain["reputation"] == "pending"


def test_secret_value_never_in_json(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    commit_tests(repo, {"t::a": "passed"}, {"src/leak.py": SECRET_LINE}, message="rò")
    ctx = scanned(repo, base)
    evidence.run_final_security(ctx)
    raw = (ctx.work.path / "evidence" / "security.json").read_text(encoding="utf-8")
    assert TOKEN not in raw and "ghp_" not in raw
    saved = json.loads(raw)
    leaked = [f for f in saved["findings"] if f["group"] == "secret"]
    assert {scan.item_of(f) for f in leaked} == {"secret:src/leak.py#L1:github", "secret:src/leak.py#L1:assignment"}
    assert all(f["blocking"] and f["new"] for f in leaked)
    assert saved["scanner"] and saved["groups"]["secret"] == "run"
