"""The person's side of the end-to-end tests: `python e2e_driver.py <aw.pyz> <aw argument>...`.

Runs a command of the built `.pyz` in this process with a console that answers from a script: stdin
holds one JSON object, `{"answers": [...], "interactive": true}` (ASCII, so no console code page
changes it). What the console showed is printed to stdout after the command's own output, then the
process exits with the command's code.

This file stands alone: it must not import `aw` from anywhere but the `.pyz`, so it takes nothing
from the tests' own packages (which import the checkout's `src/`).
"""

from __future__ import annotations

import json
import os
import sys
from typing import List


class FakeConsole:
    """A console that answers from a list; everything shown, prompts included, goes to `output`."""

    def __init__(self, answers: List[str], interactive: bool) -> None:
        self.answers = list(answers)
        self.output: List[str] = []
        self._interactive = interactive

    def interactive(self) -> bool:
        return self._interactive

    def write(self, text: str) -> None:
        self.output.append(text)

    def ask(self, prompt: str) -> str:
        self.output.append(prompt)
        if not self.answers:
            raise SystemExit("e2e_driver: hết câu trả lời cho %r" % prompt)
        return self.answers.pop(0)


def main(argv: List[str]) -> int:
    pyz, args = os.path.abspath(argv[0]), argv[1:]
    script = json.loads(sys.stdin.buffer.read().decode("ascii") or "{}")
    sys.path.insert(0, pyz)
    import aw.cli

    assert str(aw.cli.__file__).startswith(pyz), "đã nạp aw từ %s, không phải từ %s" % (aw.cli.__file__, pyz)
    console = FakeConsole(script.get("answers", []), script.get("interactive", True))
    code = aw.cli.main(args, console=console)
    # `main` made stdout UTF-8; the text of the console goes out the same way
    sys.stdout.write("\n".join(console.output) + "\n")
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
