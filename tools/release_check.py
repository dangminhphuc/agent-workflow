"""Spec SP4d4 §3: a release tag must be `v<aw.__version__>`; the release workflow stops here when it is not."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

SRC = Path(__file__).resolve().parents[1] / "src"


def check_tag(tag: str, version: str) -> Optional[str]:
    """None when `tag` is `v<version>`, else what to say."""
    if tag == "v" + version:
        return None
    return "thẻ `%s` không khớp phiên bản của engine: cần `v%s`" % (tag, version)


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("dùng: release_check.py <thẻ>", file=sys.stderr)
        return 2
    sys.path.insert(0, str(SRC))
    from aw import __version__

    said = check_tag(args[0], __version__)
    if said is not None:
        print("release: %s" % said, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
