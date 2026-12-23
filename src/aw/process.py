"""Stopping a command the engine started, with everything it started itself. Imports nothing of the engine: `judge`,
`runner` and `scan` all need it, and `runner` importing `judge` for it closed an import cycle through the checks."""

from __future__ import annotations

import os
import signal
import subprocess
import sys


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


def reap(proc: "subprocess.Popen[bytes]") -> None:
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        pass
    for stream in (proc.stdout,):
        if stream is not None:
            try:
                stream.close()
            except OSError:
                pass
