"""`AW_NOTIFY`, `aw adapter text` and the plugin (spec SP24)."""

from __future__ import annotations

import importlib.util
import json
import shlex
import sys
from pathlib import Path
from typing import Any, List

import pytest

from aw import notify, person
from aw.adapters import plain
from aw.cli import _parser, main
from aw.git import Git

from .conftest import FakeConsole
from .flow_data import Flow
from .test_person import asked, new_flow, now  # noqa: F401

_spec = importlib.util.spec_from_file_location("aw_plugin", Path(__file__).resolve().parents[2] / "tools" / "plugin.py")
assert _spec is not None and _spec.loader is not None
plugin: Any = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(plugin)


@pytest.fixture
def told(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The file a fake command writes: one line for each time it is run."""
    script, out = tmp_path / "tell.py", tmp_path / "told.txt"
    script.write_text("import sys\nopen(sys.argv[1], 'a', encoding='utf-8').write(repr(sys.argv[2:]) + '\\n')\n", encoding="utf-8")
    out.write_text("", encoding="utf-8")
    monkeypatch.setenv(notify.VARIABLE, " ".join(shlex.quote(x) for x in (sys.executable, str(script), str(out), "-t", "hai chữ")))
    return out


def lines(path: Path) -> List[str]:
    return path.read_text(encoding="utf-8").splitlines()


# --- the notice -------------------------------------------------------------------------------------


def test_the_person_is_told_once_when_the_turn_ends(asked: Flow, told: Path) -> None:  # noqa: F811
    package = now(asked.work)
    found = person.stop(asked.work, "Xong rồi.", False, "s1")
    assert found is not None and not found.go_on and lines(told) == []  # the agent goes on: it has to print the package
    printed = "```text\n%s\n```" % person.screen(asked.work, package)
    assert person.stop(asked.work, printed, True, "s1") is None
    assert lines(told) == [repr(["-t", "hai chữ", "aw · %s: chờ bạn duyệt ở require (2/8)" % package.work])]
    assert package.code not in lines(told)[0]
    assert person.stop(asked.work, printed, False, "s2") is None and len(lines(told)) == 1


def test_a_package_the_agent_never_printed_is_told_too(asked: Flow, told: Path) -> None:  # noqa: F811
    found = person.stop(asked.work, "Xong rồi.", True, "s1")
    assert found is not None and found.go_on and len(lines(told)) == 1


def test_nothing_is_told_while_the_agent_has_work(new_flow: Flow, told: Path) -> None:  # noqa: F811
    new_flow.next()
    assert person.stop(new_flow.work, "xong", False, "s1") is None and lines(told) == []


def test_a_command_that_fails_never_holds_the_turn_or_shows_itself(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    printed = "```text\n%s\n```" % person.screen(asked.work, now(asked.work))
    monkeypatch.setenv(notify.VARIABLE, "/khong/co/lenh --token abc123")
    found = person.stop(asked.work, printed, False, "s1")
    assert found is not None and found.go_on and "không chạy được" in found.text
    assert "abc123" not in found.text and "/khong/co" not in found.text
    assert person.stop(asked.work, printed, False, "s1") is None  # said once


def test_the_broken_command_is_told_when_the_package_was_not_printed(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(notify.VARIABLE, "/khong/co/lenh")
    found = person.stop(asked.work, "Xong rồi.", True, "s1")
    assert found is not None and found.go_on and "gõ /aw để xem" in found.text and "không báo ra ngoài được" in found.text


def test_slow_and_failing_commands_are_told_apart(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    package = now(asked.work)
    python = shlex.quote(sys.executable)
    monkeypatch.setenv(notify.VARIABLE, python + " -c 'import sys; sys.exit(3)'")
    assert "thoát với mã 3" in (notify.tell(asked.work, package) or "")
    monkeypatch.setattr(notify, "LIMIT", 0.2)
    monkeypatch.setattr(notify, "_key", lambda package: "khác")
    monkeypatch.setenv(notify.VARIABLE, python + " -c 'import time; time.sleep(5)'")
    assert "chạy quá" in (notify.tell(asked.work, package) or "")


def test_unset_means_nothing_is_run_or_written(asked: Flow, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.delenv(notify.VARIABLE, raising=False)
    assert notify.tell(asked.work, now(asked.work)) is None
    assert not (asked.work.git.root / (notify._TOLD % asked.work.name)).exists()


# --- another agent ----------------------------------------------------------------------------------


def test_the_words_for_another_agent_name_nothing_it_does_not_have(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(repo.root)
    for argv, wanted in ((["adapter", "text"], plain.LOOP), (["adapter", "text", "--judge"], plain.JUDGE)):
        console = FakeConsole([], interactive=False)
        assert main(argv, console) == 0 and console.output == [wanted.rstrip("\n")]
        for word in (".claude", "hook", "/aw-", "Claude", "`Bash`"):
            assert word not in wanted, word
    assert "adapter text --judge" in plain.LOOP and "(chỉ người)" in plain.LOOP


# --- the plugin -------------------------------------------------------------------------------------


def test_the_plugin_holds_the_engine_it_was_given_and_no_hook(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pyz, out = tmp_path / "aw.pyz", tmp_path / "plugin"
    pyz.write_text("print('aw 2.0.0.dev12')\n", encoding="utf-8")
    for _ in range(2):  # over an older one too
        assert plugin.main(["--pyz", str(pyz), "--out", str(out)]) == 0
    wrote = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert wrote == [".claude-plugin/marketplace.json", "aw/.claude-plugin/plugin.json", "aw/engine/aw.pyz", "aw/skills/install/SKILL.md"]
    about = json.loads((out / "aw/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
    assert (about["name"], about["version"]) == ("aw", "2.0.0-dev12") and "sha256" in capsys.readouterr().out
    assert (out / "aw/engine/aw.pyz").read_bytes() == pyz.read_bytes()
    market = json.loads((out / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    assert (out / market["plugins"][0]["source"] / ".claude-plugin/plugin.json").is_file()


@pytest.mark.parametrize("version,wanted", [("2.0.0.dev12", "2.0.0-dev12"), ("2027.01.1", "2027.1.1"), ("2027.12.10", "2027.12.10"), ("2.0.0", "2.0.0")])
def test_the_version_of_the_plugin_is_semver(version: str, wanted: str) -> None:
    assert plugin.semver(version) == wanted  # no number of semver starts with 0


def test_a_folder_of_something_else_is_left_alone(tmp_path: Path) -> None:
    pyz, out = tmp_path / "aw.pyz", tmp_path / "khac"
    pyz.write_text("print('aw 1')\n", encoding="utf-8")
    out.mkdir()
    (out / "a.txt").write_text("giữ", encoding="utf-8")
    with pytest.raises(SystemExit, match="không rỗng"):
        plugin.main(["--pyz", str(pyz), "--out", str(out)])
    assert (out / "a.txt").read_text(encoding="utf-8") == "giữ"


def test_the_commands_the_plugin_names_are_commands_of_the_engine() -> None:
    for argv in (["init"], ["adapter", "claude"]):
        assert " ".join(argv) in plugin.INSTALL
        assert _parser().parse_args(argv).command == argv[0]
