"""A judge command for tests: reads the package on stdin, answers as `fake_judge.json` beside it says.

The package it read is kept in `stdin.txt` beside it. Modes: `result` (the `result` object in a
```json block, prose around it), `prose`, `bytes` (not UTF-8), `exit` (code 3), `big` (more output
than the engine reads), `hang` (a child that holds stdout and both sleep; the child's pid goes to
`child.pid`).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> int:
    data = sys.stdin.buffer.read()
    with open(os.path.join(HERE, "stdin.txt"), "wb") as f:
        f.write(data)
    with open(os.path.join(HERE, "fake_judge.json"), encoding="utf-8") as f:
        config = json.load(f)
    mode = config.get("mode", "result")
    out = sys.stdout.buffer
    if mode == "result":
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
