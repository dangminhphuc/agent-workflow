"""Process entry point (`python -m aw`, `python aw.pyz`): check Python, then run the CLI."""

from __future__ import annotations

import io
import sys

MINIMUM = (3, 9)


def run() -> int:
    # a piped stream may take a locale encoding (Windows) that cannot hold Vietnamese
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    if sys.version_info < MINIMUM:
        print(
            "aw: cần Python %d.%d trở lên, đang chạy %d.%d. Cài Python mới hơn (https://www.python.org/downloads/)"
            " rồi chạy lại bằng bản đó." % (MINIMUM + (sys.version_info[0], sys.version_info[1])),
            file=sys.stderr,
        )
        return 1
    from .cli import main

    return main()


if __name__ == "__main__":
    sys.exit(run())
