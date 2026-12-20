"""Helpers for the install guide's tests: read its runnable blocks and error table, build a local release and a repo to run in.

Standard library plus this package's `conftest` only; the wrapper is read from `src/`, byte for byte.
"""

from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path
from typing import List, Optional

from .conftest import init_repo

REPO = Path(__file__).resolve().parents[2]
WRAPPER = REPO / "src" / "aw" / "assets" / "aw_wrapper.py"
ERROR_HEADING = "## Lỗi thường gặp"
_BACKTICKED = re.compile(r"`([^`]+)`")


def runnable_blocks(md: str) -> List[str]:
    """The body of each ```bash fenced block, in order, newlines kept."""
    blocks: List[str] = []
    current: Optional[List[str]] = None
    for line in md.splitlines(keepends=True):
        stripped = line.strip()
        if current is None:
            if stripped == "```bash":
                current = []
        elif stripped == "```":
            blocks.append("".join(current))
            current = None
        else:
            current.append(line)
    return blocks


def error_messages(md: str) -> List[str]:
    """The message quoted in the first cell of each row of the error table under `ERROR_HEADING`."""
    messages: List[str] = []
    in_table = False
    for line in md.splitlines():
        if line.startswith("## "):
            in_table = line.strip() == ERROR_HEADING
            continue
        if in_table and line.startswith("|"):
            first_cell = line.split("|")[1]
            found = _BACKTICKED.search(first_cell)
            if found:
                messages.append(found.group(1))
    return messages


def make_release(root: Path, pyz: Path, version: str) -> Path:
    """A release folder as `release.yml` lays it out: `v<version>/aw.pyz` and `aw.pyz.sha256` (`<hex>  aw.pyz`)."""
    folder = root / ("v%s" % version)
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(str(pyz), str(folder / "aw.pyz"))
    digest = hashlib.sha256((folder / "aw.pyz").read_bytes()).hexdigest()
    (folder / "aw.pyz.sha256").write_text("%s  aw.pyz\n" % digest, encoding="utf-8")
    return root


def make_repo(root: Path, pin: Optional[str]) -> Path:
    """A git repo with `aw/repo.md` (its `- Engine:` line only when `pin` is given) and `aw/aw.py` copied from the wrapper."""
    init_repo(root)
    (root / "aw").mkdir(parents=True, exist_ok=True)
    lines = ["# Lời khai\n"]
    if pin is not None:
        lines.append("- Engine: %s\n" % pin)
    (root / "aw" / "repo.md").write_text("".join(lines), encoding="utf-8")
    shutil.copyfile(str(WRAPPER), str(root / "aw" / "aw.py"))
    return root
