"""Checks everything before a person runs `aw approve declaration` (spec SP4d4 §5, D-182 follow-up).

It does not approve anything: approval is typed by a person in an interactive terminal. It builds the `.pyz` of
the current commit, compares its sha256 with the `Engine` pin in `aw/repo.md`, and prints the command to run.

    python tools/prepare_declaration_approval.py [--out dist/aw.pyz]
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parent.parent
PIN = re.compile(r"^- Engine: (\S+) sha256:([0-9a-f]{64})\s*$", re.M)


def git(*args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise SystemExit("git %s: %s" % (" ".join(args), proc.stderr.strip()))
    return proc.stdout.strip()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="dist/aw.pyz")
    args = parser.parse_args(argv)
    problems: List[str] = []

    if git("status", "--porcelain", "--", "aw/repo.md", "src", "tools", "interface"):
        problems.append("có thay đổi chưa commit trong aw/repo.md, src, tools hoặc interface: commit trước đã")
    branch = git("branch", "--show-current")
    head = git("rev-parse", "HEAD")

    repo_md = (ROOT / "aw" / "repo.md").read_text(encoding="utf-8")
    match = PIN.search(repo_md)
    if match is None:
        problems.append("aw/repo.md không có dòng `- Engine: <phiên bản> sha256:<64 hex>`")
        pinned_version = pinned_sha = ""
    else:
        pinned_version, pinned_sha = match.group(1), match.group(2)

    out = ROOT / args.out
    build = subprocess.run([sys.executable, str(ROOT / "tools" / "build.py"), "--out", str(out)], cwd=ROOT)
    if build.returncode != 0:
        problems.append("dựng .pyz thất bại")
    else:
        built_sha = hashlib.sha256(out.read_bytes()).hexdigest()
        if match is not None and built_sha != pinned_sha:
            problems.append(
                "sha256 của .pyz vừa dựng (%s) khác pin (%s): pin chưa đúng với commit %s"
                % (built_sha, pinned_sha, head[:9])
            )
        version = subprocess.run(
            [sys.executable, "-I", "-S", str(out), "--version"], capture_output=True, text=True, check=False
        ).stdout.strip()
        if match is not None and pinned_version not in version:
            problems.append("`--version` của .pyz là %r, pin ghi %r" % (version, pinned_version))

    if problems:
        print("KHÔNG nên duyệt lúc này:")
        for line in problems:
            print("  - " + line)
        return 1

    print("Sẵn sàng duyệt.")
    print("  nhánh: %s   commit: %s" % (branch, head[:9]))
    print("  .pyz : %s" % out)
    print("  sha256 khớp pin: %s" % pinned_sha)
    print()
    print("Người chạy (terminal tương tác, gõ `yes` khi được hỏi):")
    print("  python -I -S %s approve declaration" % out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
