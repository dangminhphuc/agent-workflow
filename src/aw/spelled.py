"""How a command of the engine is written for whoever is told to run it (D-225).

The engine's own words say `aw next`. In a repo that `aw init` set up the engine is `aw/aw.py`, which runs the
version the repo pins; a bare `aw` on `PATH` may be another one (D-161). So what leaves the engine names the
wrapper where there is one. Nothing the engine reads back or digests goes through here but whole packages.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from aw.console import Console

WRAPPER = "aw/aw.py"
CALL = "python3 " + WRAPPER
_BARE = re.compile(r"`aw (?=[a-z-])")


def pinned(root: Path) -> bool:
    return root.joinpath(*WRAPPER.split("/")).is_file()


def text(said: str, root: Path) -> str:
    """`said` with each command between backticks naming the engine of the repo at `root`."""
    return _BARE.sub("`%s " % CALL, said) if pinned(root) else said


def root_of(here: Path) -> Optional[Path]:
    """The tree `here` is in, without asking git: a command that fails before it finds the repo speaks too."""
    try:
        return next((p for p in (here, *here.parents) if (p / ".git").exists()), None)
    except OSError:
        return None


class Spelled:
    """A console whose words name the engine of the repo; what the person types is not touched."""

    def __init__(self, console: Console, root: Path) -> None:
        self._console = console
        self._root = root

    def interactive(self) -> bool:
        return self._console.interactive()

    def write(self, said: str) -> None:
        self._console.write(text(said, self._root))

    def ask(self, prompt: str) -> str:
        return self._console.ask(prompt)

    def read_all(self, prompt: str) -> str:
        return self._console.read_all(prompt)
