"""A work driven to the gate of `deploy`: the report says `merge` and is approved, `origin` is a bare repo (SP4c2)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple

import pytest

from aw import commands, loop
from aw.declaration import Command, Declaration
from aw.git import Git

from .checks_data import NAME
from .implement_data import CMD_PY
from .test_git import commit_files, with_origin
from .test_loop_verify import accept, approve_report
from .verify_flow import VerifyFlow

ROLLBACK = "Không phát hành: thay đổi chỉ nằm trong nhánh đích, không có gì để hoàn tác.\n"


# the stand-in for a deployment system: prints the control file, `@SHA@` being the commit the engine gives it
RELEASE_SCRIPT = """import pathlib, sys
src = pathlib.Path(%r)
out = pathlib.Path(".aw/release.json")
out.parent.mkdir(exist_ok=True)
out.write_text(src.read_text(encoding="utf-8").replace("@SHA@", sys.argv[-1]), encoding="utf-8")
"""


def declare_release(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The `release` and `signals` commands of the work, both scripts of the test; the file it returns holds what
    `release` prints next."""
    control = tmp_path / "release.out"
    control.write_text('{"format": "aw-release/1", "status": "pending"}', encoding="utf-8")
    script = tmp_path / "release.py"
    script.write_text(RELEASE_SCRIPT % str(control), encoding="utf-8")
    release = Command("deploy", "release", "%s %s" % (CMD_PY, script), ".aw/release.json")
    signals = Command("operate", "signals", "%s %s" % (CMD_PY, script), ".aw/signals.json")
    monkeypatch.setattr(Declaration, "release_command", lambda self: release)
    monkeypatch.setattr(Declaration, "signals_command", lambda self: signals)
    return control


class Deploy:
    def __init__(self, v: VerifyFlow, tmp_path: Path) -> None:
        self.v = v
        self.flow = v.flow
        self.repo = v.flow.repo
        self.origin = with_origin(self.repo, tmp_path)
        v.next()
        accept(v)
        approve_report(v)

    @classmethod
    def adopt(cls, v: VerifyFlow, origin: Git) -> "Deploy":
        """A Deploy of a copy of `deploy_template` (tests/engine/conftest.py): no replay, the state is
        the template's; only the directories moved (`adopt_verify` rewrote the gitdir links, and the
        `origin` url of the common config was rewritten to the copied bare repo)."""
        self = cls.__new__(cls)
        self.v = v
        self.flow = v.flow
        self.repo = v.flow.repo
        self.origin = origin
        return self

    def step(self) -> loop.Step:
        return loop.next_step(commands.factory(self.flow.work))

    def next(self) -> Tuple[int, str]:
        return self.flow.run("next", "--json")

    def write_delivery(self, rollback: str = ROLLBACK, environment: str = "none") -> None:
        drafted = self.flow.work.draft / "delivery.md"
        text = (drafted.read_text(encoding="utf-8") if drafted.exists() else self.flow.work.read("delivery.md") or "").replace("TODO (tuỳ chọn)", "none")
        head, _, _ = text.partition("## Rollback")
        head = "\n".join("- Environment: " + environment if line.startswith("- Environment:") else line for line in head.split("\n"))
        self.flow.draft("delivery.md", head + "## Rollback\n\n" + rollback)
        self.flow.ok("save", "delivery.md")

    def release(self, value: str = "no: không cần phát hành") -> None:
        self.flow.ok("set", "head", "Release", value, answers=["yes"])

    def confirm(self) -> None:
        self.flow.ok("confirm", "rollback", answers=["yes"])

    def to_gate(self) -> loop.Step:
        """Everything the person and the agent do before the merge."""
        self.step()  # the frame of `delivery.md`
        self.write_delivery()
        self.release()
        self.confirm()
        return self.step()

    def merge_ff(self) -> None:
        """What a person does: fast-forward the target to the branch of the work and push it."""
        self.repo.run("merge", "-q", "--ff-only", "aw/" + NAME)
        assert self.repo.push("refs/heads/main", "refs/heads/main") is None

    def advance_target(self, name: str = "nhánh-đích.txt") -> str:
        head = commit_files(self.repo, {name: b"x\n"}, "nhánh đích đi tiếp")
        assert self.repo.push("refs/heads/main", "refs/heads/main") is None
        return head

    def ctx(self) -> Any:
        return commands.build(self.flow.work)


def state_of(d: Deploy) -> Dict[str, Any]:
    return {"reopen": [(r.stage, r.because) for r in d.ctx().state.reopen]}
