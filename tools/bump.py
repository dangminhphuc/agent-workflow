"""Spec SP27 §6: put a new version in the files that say the version of the engine, all of them or none.

    python tools/bump.py 2027.01.4

The release workflow runs it, in CI and again before it commits, so the same commit must give the same files.
`aw/repo.md` is not one of them: the engine it pins is the choice of a person (D-268).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "src/aw/__init__.py"
FILES = (SOURCE, "pyproject.toml", "tests/engine/test_guide.py", "README.md", "docs/guide/cai-dat-va-loi.md")
SHAPE = re.compile(r"[0-9]{4}\.(?:0[1-9]|1[0-2])\.[1-9][0-9]*")
_SAID = re.compile(r'^__version__ = "([^"\n]+)"$', re.MULTILINE)


def said_in(source: str) -> Optional[str]:
    """The version `source`, the text of `SOURCE`, says."""
    found = _SAID.search(source)
    return None if found is None else found.group(1)


def version_of(root: Path) -> str:
    found = said_in((root / SOURCE).read_text(encoding="utf-8"))
    if found is None:
        raise SystemExit("bump: %s không có dòng `__version__`" % SOURCE)
    return found


def bump(root: Path, new: str) -> List[str]:
    """The files changed. Nothing is written when one of them does not say the present version."""
    if SHAPE.fullmatch(new) is None:
        raise SystemExit("bump: phiên bản mới phải có dạng YYYY.MM.N, không phải %r" % new)
    old = re.compile((r"(?<![0-9.])%s(?![0-9])" % re.escape(version_of(root))).encode("utf-8"))
    made: Dict[str, bytes] = {}
    for rel in FILES:
        made[rel], times = old.subn(new.encode("utf-8"), (root / rel).read_bytes())
        if not times:
            raise SystemExit("bump: %s không nhắc phiên bản hiện hành %s; không sửa file nào" % (rel, version_of(root)))
    for rel, data in made.items():
        (root / rel).write_bytes(data)
    return list(made)


def main(argv: Optional[List[str]] = None, root: Path = ROOT) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("dùng: bump.py <YYYY.MM.N>", file=sys.stderr)
        return 2
    print("đã ghi %s vào: %s" % (args[0], ", ".join(bump(root, args[0]))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
