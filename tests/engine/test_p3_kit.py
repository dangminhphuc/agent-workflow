"""The trial kit of SP10d (`tests/manual/p3/`): a person gives ten minutes to it once, so it is tried here first."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

KIT = Path(__file__).resolve().parents[1] / "manual" / "p3"
SCRIPT = str(KIT / "p3.py")


def run(*args: str, given: str = "") -> "subprocess.CompletedProcess[str]":
    return subprocess.run([sys.executable, SCRIPT, *args], input=given, capture_output=True, text=True, encoding="utf-8")


def hook(root: Path, tree: Path, event: Dict[str, Any]) -> Dict[str, Any]:
    """Run the hook that the settings of `tree` name for `event`, as Claude Code does."""
    settings = json.loads((tree / ".claude" / "settings.json").read_text(encoding="utf-8"))
    command = settings["hooks"][event["hook_event_name"]][0]["hooks"][0]["command"]
    ran = subprocess.run(command, shell=True, cwd=str(root), input=json.dumps(event), capture_output=True, text=True, encoding="utf-8")
    assert ran.returncode == 0 and ran.stderr == "", ran
    found: Dict[str, Any] = json.loads(ran.stdout)
    return found


@pytest.mark.skipif(sys.platform == "win32", reason="hook gọi qua sh")
def test_the_kit_makes_a_repo_and_reads_what_happened(tmp_path: Path) -> None:
    folder = tmp_path / "aw p3"
    assert run("tao", str(folder)).returncode == 0
    assert run("tao", str(folder)).returncode == 1  # nothing is written over
    root = folder / "shop"
    for work in ("thu-1", "thu-2"):
        subprocess.run(["git", "worktree", "add", "-q", "../shop.aw/" + work, work], cwd=str(root), check=True, capture_output=True)
    trees = [root, folder / "shop.aw" / "thu-1", folder / "shop.aw" / "thu-2"]

    def types(number: str, tree: Path, session: str, both: bool = False) -> None:
        events: List[Dict[str, Any]] = [
            {"hook_event_name": "UserPromptExpansion", "command_name": "thu", "command_args": number, "prompt": "/thu " + number},
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "pwd"}},
            {"hook_event_name": "Stop", "last_assistant_message": "xong"},
        ]
        for event in events:
            sent = {"session_id": session, "cwd": str(tree), **event}
            said = hook(root, root, sent)
            assert said == ({"systemMessage": "p3 · hook của `goc` đã nhận"} if event["hook_event_name"] == "UserPromptExpansion" else {})
            if both:
                hook(root, tree, sent)

    hook(root, root, {"hook_event_name": "SessionStart", "session_id": "a", "cwd": str(root), "source": "startup"})
    types("1", root, "a")
    types("2", trees[1], "a", both=True)
    types("3", root, "a")
    types("4", trees[2], "a")
    hook(root, root, {"hook_event_name": "SessionStart", "session_id": "b", "cwd": str(root), "source": "resume"})
    types("5", root, "b")
    said = run("doc", str(folder)).stdout.splitlines()
    every = "PreToolUse, UserPromptExpansion, Stop"
    assert [re.sub(r"\s+:", ":", line) for line in said[:6]] == [
        "1. Ở worktree, hook của checkout chính chạy: " + every,
        "2. session_id khi vào worktree: không đổi; cwd: worktree thu-1",
        "3. Agent `cd` về checkout chính: hook của checkout chính: %s; cwd: checkout chính" % every,
        "4. Hook của chính worktree chạy thêm: " + every,
        "5. Vào worktree thứ hai: cwd: worktree thu-2; hook của checkout chính: " + every,
        "6. Mở lại bằng --continue: session_id MỚI; các lần mở: startup, resume",
    ]


@pytest.mark.skipif(sys.platform == "win32", reason="hook gọi qua sh")
def test_a_trial_left_half_way_says_what_is_missing(tmp_path: Path) -> None:
    folder = tmp_path / "p3"
    run("tao", str(folder))
    root = folder / "shop"
    hook(root, root, {"hook_event_name": "UserPromptExpansion", "session_id": "a", "cwd": str(root), "command_args": "1"})
    said = run("doc", str(folder)).stdout
    assert "không có gì" in said and "thiếu bước" in said and "chưa làm bước này" in said


def test_the_page_names_what_the_kit_has() -> None:
    page = (KIT / "HUONG-DAN.md").read_text(encoding="utf-8")
    assert re.findall(r"`/thu (\d)`", page) == ["1", "2", "3", "4", "5"]
    for words in ("p3.py tao ~/aw-p3", "p3.py doc ~/aw-p3", "thu-1", "thu-2", "su-kien.jsonl"):
        assert words in page, words
