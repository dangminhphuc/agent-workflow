"""The trial P3 of SP10 (spec §9): do the hooks of the checkout a session was opened in still run once the session is in
the worktree of a work?

`tao` makes a small repo with two branches to enter, `ghi` is the hook that writes down every event, `doc` reads them
into the table of the plan. Nothing here uses the engine, and the hook lets everything through.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

HOME = "goc"  # the label of the hooks of the checkout the session is opened in
WORKS = ("thu-1", "thu-2")
EVENTS = ("SessionStart", "UserPromptSubmit", "UserPromptExpansion", "PreToolUse", "Stop")
LOG = "su-kien.jsonl"
_COMMAND = "---\ndescription: phép thử P3\ndisable-model-invocation: true\n---\nTrả lời đúng một chữ: xong. Không gọi tool nào.\n"


# --- the repo --------------------------------------------------------------------------------------------


def _git(root: Path, *args: str) -> None:
    who = ("-c", "user.name=p3", "-c", "user.email=p3@example.invalid", "-c", "commit.gpgsign=false")
    subprocess.run(["git", *who, *args], cwd=str(root), check=True, stdout=subprocess.DEVNULL)


def _settings(label: str, log: Path) -> str:
    """Hooks that say which checkout they were read from. Absolute paths: they must work from any directory."""
    command = " ".join(shlex.quote(part) for part in (sys.executable, str(Path(__file__).resolve()), "ghi", label, str(log)))
    hook = {"hooks": [{"type": "command", "command": command}]}
    hooks = {name: [{**hook, "matcher": "*"} if name == "PreToolUse" else hook] for name in EVENTS}
    allowed = ["Bash(git worktree add *)", "Bash(pwd)", "Bash(cd *)", "EnterWorktree", "ExitWorktree"]
    return json.dumps({"permissions": {"allow": allowed}, "hooks": hooks}, ensure_ascii=False, indent=2) + "\n"


def make(folder: Path) -> Path:
    """The repo in `folder`, which must be new; returns it."""
    root, log = folder / "shop", folder / LOG
    root.mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    (root / ".claude" / "commands").mkdir(parents=True)
    (root / ".claude" / "commands" / "thu.md").write_text(_COMMAND, encoding="utf-8")
    (root / "README.md").write_text("Repo mẫu của phép thử P3.\n", encoding="utf-8")
    for label in (HOME, *WORKS):
        if label != HOME:
            _git(root, "switch", "-q", "-c", label, "main")
        (root / ".claude" / "settings.json").write_text(_settings(label, log), encoding="utf-8")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "p3: " + label)
    _git(root, "switch", "-q", "main")
    return root


# --- the hook --------------------------------------------------------------------------------------------


def write_down(label: str, log: Path, given: str) -> str:
    """Add the event to `log`; what the hook prints. Never in the way of the session."""
    try:
        event = json.loads(given)
    except ValueError:
        event = {}
    if not isinstance(event, dict):
        event = {}
    tool = event.get("tool_input")
    row = {
        "hook": label,
        "event": event.get("hook_event_name"),
        "session": event.get("session_id"),
        "cwd": event.get("cwd"),
        "project_dir": os.environ.get("CLAUDE_PROJECT_DIR"),
        "source": event.get("source"),
        "tool": event.get("tool_name"),
        "asked": {k: str(tool[k])[:200] for k in ("command", "path", "action", "file_path") if k in tool} if isinstance(tool, dict) else None,
        "typed": event.get("command_args") if event.get("hook_event_name") == "UserPromptExpansion" else None,
    }
    with open(str(log), "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    if event.get("hook_event_name") == "UserPromptExpansion":
        return json.dumps({"systemMessage": "p3 · hook của `%s` đã nhận" % label}, ensure_ascii=False)
    return "{}"


# --- what it came to --------------------------------------------------------------------------------------


def _rows(log: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _step(rows: Sequence[Dict[str, Any]], number: str) -> List[Dict[str, Any]]:
    """The events from `/thu <number>` up to the next `/thu`, or to a session opened anew."""
    out: List[Dict[str, Any]] = []
    inside = False
    for row in rows:
        if row["event"] == "UserPromptExpansion":
            inside = str(row["typed"] or "").strip() == number
        inside = inside and row["event"] != "SessionStart"
        if inside:
            out.append(row)
    return out


def _seen(rows: Sequence[Dict[str, Any]], label: str) -> str:
    names = [n for n in ("PreToolUse", "UserPromptExpansion", "Stop") if any(r["event"] == n and r["hook"] == label for r in rows)]
    return ", ".join(names) or "không có gì"


def _places(rows: Sequence[Dict[str, Any]], root: Path) -> str:
    """The directories the events were in, by their short names."""
    names = {str(root): "checkout chính", **{str(root) + ".aw/" + w: "worktree " + w for w in WORKS}}
    return ", ".join(dict.fromkeys(names.get(str(r["cwd"]), str(r["cwd"])) for r in rows)) or "không có gì"


def _sessions(rows: Sequence[Dict[str, Any]]) -> List[str]:
    return list(dict.fromkeys(str(r["session"]) for r in rows))


def told(folder: Path) -> str:
    """The table of the plan, filled from the log."""
    root, rows = (folder / "shop").resolve(), _rows(folder / LOG)
    first, inside, back, second, again = (_step(rows, n) for n in ("1", "2", "3", "4", "5"))
    before, after = _sessions(first), _sessions(inside + back)
    resumed = [str(r["source"]) for r in rows if r["event"] == "SessionStart"]
    same: Optional[bool] = None if not again else _sessions(again)[:1] == before[:1]
    lines = [
        "1. Ở worktree, hook của checkout chính chạy : %s" % _seen(inside, HOME),
        "2. session_id khi vào worktree               : %s; cwd: %s" % ("không đổi" if after and after == before else "ĐỔI hay thiếu bước", _places(inside, root)),
        "3. Agent `cd` về checkout chính              : hook của checkout chính: %s; cwd: %s" % (_seen(back, HOME), _places(back, root)),
        "4. Hook của chính worktree chạy thêm         : %s" % _seen(inside, WORKS[0]),
        "5. Vào worktree thứ hai                      : cwd: %s; hook của checkout chính: %s" % (_places(second, root), _seen(second, HOME)),
        "6. Mở lại bằng --continue                    : session_id %s; các lần mở: %s"
        % ("chưa làm bước này" if same is None else "không đổi" if same else "MỚI", ", ".join(resumed) or "không ghi được"),
        "",
        "CLAUDE_PROJECT_DIR đã thấy: %s" % ", ".join(dict.fromkeys(str(r["project_dir"]) for r in rows)),
        "Tổng %d sự kiện ở %s" % (len(rows), folder / LOG),
    ]
    return "\n".join(lines)


def main(argv: Sequence[str]) -> int:
    if len(argv) == 3 and argv[0] == "ghi":
        print(write_down(argv[1], Path(argv[2]), sys.stdin.buffer.read().decode("utf-8", "replace")))
        return 0
    if len(argv) == 2 and argv[0] == "tao":
        folder = Path(argv[1]).expanduser().resolve()
        if folder.exists():
            print("%s đã có; chọn một thư mục chưa có" % folder, file=sys.stderr)
            return 1
        print("Đã tạo repo mẫu. Mở phiên ở đó:\n\n  cd %s && claude" % shlex.quote(str(make(folder))))
        return 0
    if len(argv) == 2 and argv[0] == "doc":
        print(told(Path(argv[1]).expanduser().resolve()))
        return 0
    print("cách dùng: p3.py tao <thư mục mới> | p3.py doc <thư mục đó>", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
