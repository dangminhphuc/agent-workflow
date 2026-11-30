"""Output that never fails, for every command line here: messages are Vietnamese."""

from __future__ import annotations

import io
import sys


def utf8_output() -> None:
    """Make stdout and stderr write UTF-8, whatever the locale gave them (Windows pipes: cp1252).

    What UTF-8 cannot hold either (a file name that is not UTF-8, kept as surrogates) is written
    escaped. Standard input is left as it is.
    """
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            try:
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
            except (OSError, ValueError):  # closed or detached: nothing can be written to it anyway
                pass
