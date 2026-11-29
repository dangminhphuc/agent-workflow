"""Spec SP4a §5.8: check `interface/`, then pack the engine into `dist/aw.pyz`.

The same commit gives the same bytes everywhere: entries are stored uncompressed, sorted by name, with a
fixed time, fixed permissions and LF line ends.
"""

from __future__ import annotations

import argparse
import io
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))  # pack with the compiler of this checkout, not an installed one

from aw.contract import ContractError, compile_contract  # noqa: E402
from aw_compiler.cli import main as compiler_main  # noqa: E402
from aw_compiler.contract import dump_json  # noqa: E402

PACKAGES = ("aw", "aw_compiler")
SHEBANG = b"#!/usr/bin/env python3\n"
EPOCH = (1980, 1, 1, 0, 0, 0)
UNIX = 3  # ZipInfo.create_system, which otherwise follows the building OS
MODE = 0o100644  # a regular file, rw-r--r--
MAIN = """from __future__ import annotations

import sys

from aw.__main__ import run

sys.exit(run())
"""


def _entries(contract: str) -> Dict[str, bytes]:
    found = {"__main__.py": MAIN.encode("utf-8"), "aw/contract.json": contract.encode("utf-8")}
    for package in PACKAGES:
        for path in (SRC / package).rglob("*.py"):
            found[path.relative_to(SRC).as_posix()] = path.read_bytes().replace(b"\r\n", b"\n")
    return found


def _archive(entries: Dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    buf.write(SHEBANG)
    with zipfile.ZipFile(buf, "w") as z:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, date_time=EPOCH)
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = UNIX
            info.external_attr = MODE << 16
            z.writestr(info, entries[name])
    return buf.getvalue()


def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="build.py", description="Dựng aw.pyz.")
    parser.add_argument("--out", default=str(ROOT / "dist" / "aw.pyz"), help="file ra (mặc định: dist/aw.pyz)")
    out = Path(parser.parse_args(argv).out)
    interface = ROOT / "interface"
    if compiler_main(["check", "--root", str(interface)]) != 0:
        print("build: interface/ không đạt kiểm, không dựng", file=sys.stderr)
        return 1
    try:
        contract = dump_json(compile_contract(interface))
    except ContractError as e:
        print("build: %s" % e, file=sys.stderr)
        return 1
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(_archive(_entries(contract)))
    except OSError as e:
        print("build: không dựng được %s: %s" % (out, e.strerror or e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
