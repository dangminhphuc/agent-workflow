"""Stopping a command the engine started, with everything it started itself. Imports nothing of the engine: `judge`,
`runner` and `scan` all need it, and `runner` importing `judge` for it closed an import cycle through the checks."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import IO


def kill(proc: "subprocess.Popen[bytes]") -> None:
    """Kill the command and everything it started (its own process group / tree). Called only before
    the command is reaped, so that its id cannot have gone to another process."""
    if sys.platform == "win32":
        system = os.environ.get("SystemRoot") or r"C:\Windows"
        try:
            subprocess.run(
                [os.path.join(system, "System32", "taskkill.exe"), "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        proc.kill()
    except OSError:
        pass


def keep_end(stream: IO[bytes], box: bytearray, limit: int) -> None:
    """Read `stream` to its end, so that the command never waits; keep the last `limit` bytes in `box`."""
    try:
        while True:
            chunk = os.read(stream.fileno(), 65536)
            if not chunk:
                return
            box.extend(chunk)
            if len(box) > limit:
                del box[: len(box) - limit]
    except (OSError, ValueError):
        return


def reap(proc: "subprocess.Popen[bytes]") -> None:
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        pass
    for stream in (proc.stdout, proc.stderr):
        if stream is not None:
            try:
                stream.close()
            except OSError:
                pass
