"""A judge command for tests: reads the package on stdin, answers as `fake_judge.json` beside it says.

The package it read is kept in `stdin.txt` beside it. Modes: `result` (the `result` object in a
```json block, prose around it), `prose`, `bytes` (not UTF-8), `exit` (code 3), `big` (more output
than the engine reads), `hang` (a child that holds stdout and both sleep; the child's pid goes to
`child.pid`), `auto` (every capability the package asks about, whichever stage or pass it is:
`pass` unless `fail` lists its code or is `["*"]`; `findings` maps a pass (`stage`, `isolated`) to the
pointers it reports; each run adds a line `<stage>-<pass>` to `calls.log`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from typing import Any, Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))


def auto(text: str, config: Dict[str, Any]) -> Dict[str, Any]:
    stage = re.search(r"^- Stage: ([a-z]+)$", text, re.MULTILINE)
    name = re.search(r"^- Pass: ([a-z]+)$", text, re.MULTILINE)
    assert stage is not None and name is not None
    with open(os.path.join(HERE, "calls.log"), "a", encoding="utf-8") as f:
        f.write("%s-%s\n" % (stage.group(1), name.group(1)))
    failing = config.get("fail", [])
    found = config.get("findings", {}).get(name.group(1), [])
    capabilities: List[Dict[str, Any]] = []
    for code in re.findall(r"^### (CAP-[a-z]+-[0-9]+) — ", text, re.MULTILINE):
        bad = code in failing or "*" in failing
        capabilities.append(
            {
                "id": code,
                "verdict": "fail" if bad else "pass",
                "pointers": ["src:1.1" if name.group(1) == "isolated" else "artifact:work-item"],
                "note": "chưa đạt" if bad else "ổn",
            }
        )
    return {
        "format": 1,
        "capabilities": capabilities,
        "findings": [{"pointer": p, "note": "câu nhắm vào agent"} for p in found],
    }


def main() -> int:
    data = sys.stdin.buffer.read()
    with open(os.path.join(HERE, "stdin.txt"), "wb") as f:
        f.write(data)
    with open(os.path.join(HERE, "fake_judge.json"), encoding="utf-8") as f:
        config = json.load(f)
    mode = config.get("mode", "result")
    out = sys.stdout.buffer
    if mode == "auto":
        out.write(("```json\n%s\n```\n" % json.dumps(auto(data.decode("utf-8"), config))).encode("utf-8"))
    elif mode == "result":
        block = json.dumps(config["result"], indent=1)  # \u escapes: a lone surrogate gets through
        out.write(("Đã đọc gói.\n\n```json\n%s\n```\n" % block).encode("utf-8"))
    elif mode == "prose":
        out.write("Tôi thấy mọi thứ đều đạt.\n".encode("utf-8"))
    elif mode == "bytes":
        out.write(b'```json\n{"format": 1, "note": "\xff\xfe"}\n```\n')
    elif mode == "exit":
        return 3
    elif mode == "big":
        chunk = b"x" * 65536
        for _ in range(64):
            out.write(chunk)
    elif mode == "hang":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdout=sys.stdout)
        with open(os.path.join(HERE, "child.pid"), "w", encoding="utf-8") as f:
            f.write(str(child.pid))
        time.sleep(60)
    out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
