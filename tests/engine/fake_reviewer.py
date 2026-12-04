"""A review command for tests: reads the package on stdin, answers as `fake_reviewer.json` beside it says.

The package it read is kept in `stdin.txt`. The answer is built from the frame in the package: the
report is the frame itself (`report` replaces it), every capability the package asks about passes
with `pointers`. `replace`: pairs [pattern, text] applied to the report (multi-line regex). `mode`: `ok`, `prose`, `exit`, `hang`. `edit`: a file (relative to the cwd) it appends
to first; `commit`: whether it then commits that file.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> int:
    text = sys.stdin.buffer.read().decode("utf-8")
    with open(os.path.join(HERE, "stdin.txt"), "w", encoding="utf-8") as f:
        f.write(text)
    with open(os.path.join(HERE, "fake_reviewer.json"), encoding="utf-8") as f:
        config = json.load(f)
    mode = config.get("mode", "ok")
    if config.get("edit"):
        with open(config["edit"], "a", encoding="utf-8") as f:
            f.write("agent rà sửa\n")
        if config.get("commit"):
            who = ["git", "-c", "user.name=r", "-c", "user.email=r@example.com"]
            subprocess.run(who + ["add", config["edit"]], check=True)
            subprocess.run(who + ["commit", "-qm", "x"], check=True)
    if mode == "exit":
        return 3
    if mode == "hang":
        time.sleep(60)
    if mode == "prose":
        print("Mọi thứ đều ổn.")
        return 0
    frame = re.search(r"^BEGIN frame (\S+)\n(`{3,})\n(.*?)\n\2\nEND frame \1$", text, re.MULTILINE | re.DOTALL)
    assert frame is not None
    capabilities = [
        {"id": code, "verdict": "pass", "pointers": config.get("pointers", ["artifact:work-item"]), "note": "ổn"}
        for code in re.findall(r"^### (CAP-verify-[0-9]+) — ", text, re.MULTILINE)
    ]
    report = config.get("report") or frame.group(3) + "\n"
    for pattern in config.get("strip", []):
        report = re.sub(pattern, "", report, flags=re.MULTILINE)
    for pattern, said in config.get("replace", []):
        report = re.sub(pattern, lambda m: said, report, count=1, flags=re.MULTILINE)
    for name, rows in config.get("rows", {}).items():
        pattern = r"(^## %s\n\n\|.*\n\|[-| ]*\|\n)(?:\|.*\n)*" % re.escape(name)
        filled = "".join(row + "\n" for row in rows)
        report = re.sub(pattern, lambda m: m.group(1) + filled, report, count=1, flags=re.MULTILINE)
    added = config.get("add", "")
    used = [int(n) for n in re.findall(r"^## FIND-([0-9]+)", report, re.MULTILINE)]
    free = max(used, default=0)
    while "{next}" in added:
        free += 1
        added = added.replace("{next}", str(free), 1)
    if added:
        report = re.sub(r"^## Verdicts", lambda m: added + "## Verdicts", report, count=1, flags=re.MULTILINE)
    answer = {"format": 1, "report": report, "capabilities": capabilities, "findings": []}
    sys.stdout.buffer.write(("```json\n%s\n```\n" % json.dumps(answer)).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
