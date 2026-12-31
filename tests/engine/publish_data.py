"""A stand-in for the command of `## Pull request` (spec SP25 §5.3): it keeps what it is given and says what it is told."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List

URL = "https://forge.example.invalid/acme/shop/pull/12"

_SCRIPT = """import json, pathlib, sys, time
here = pathlib.Path(__file__).parent
with open(here / "asked.jsonl", "ab") as f:
    f.write(sys.stdin.buffer.read() + b"\\n")
say = json.loads((here / "say.json").read_text(encoding="utf-8"))
time.sleep(say["sleep"])
sys.stdout.write(say["out"])
sys.stderr.write(say["err"])
sys.exit(say["code"])
"""


class Opener:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir()
        (folder / "opener.py").write_text(_SCRIPT, encoding="utf-8")
        self.command = "%s %s" % (shlex.quote(sys.executable), shlex.quote((folder / "opener.py").as_posix()))
        self.opens()

    def say(self, out: str = "", err: str = "", code: int = 0, sleep: float = 0) -> None:
        (self.folder / "say.json").write_text(json.dumps({"out": out, "err": err, "code": code, "sleep": sleep}), encoding="utf-8")

    def opens(self, url: str = URL) -> None:
        self.say(json.dumps({"format": "aw-pr/1", "url": url}))

    def asked(self) -> List[Dict[str, Any]]:
        """What each run was given, the first one first."""
        path = self.folder / "asked.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
