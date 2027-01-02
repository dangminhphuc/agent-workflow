"""Pack a released engine as a Claude Code plugin (spec SP24 §3): one command that installs `aw` into a repo.

    python tools/plugin.py --pyz aw.pyz --out dist/plugin

`--pyz` is the file of the Release. The wrapper that `init` puts in the repo fetches that same version later and refuses
any other bytes, so a file built here for a version that is published would leave the repo stuck.

The plugin holds no hook: Claude Code runs the hooks of a plugin next to those of the project, and those `aw start`
writes are already there. This only writes files; publishing them is the person's.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional, Sequence

NAME = "aw"
MARKET = "agent-workflow"
ENGINE = "engine/aw.pyz"
_VERSION = re.compile(r"[0-9]+(?:\.[0-9]+)*(?:\.?(?:dev|a|b|rc)[0-9]+)?")

INSTALL = """---
description: Cài aw vào repo này, hay lấy lại lệnh /aw cho máy vừa clone
disable-model-invocation: true
---

Bạn cài engine `aw` cho repo đang mở. Chỉ làm các bước dưới, không điền lời khai và không duyệt gì.

1. Chạy `git rev-parse --show-toplevel`. Không phải git repo, hay thư mục đang mở không phải gốc của repo: dừng và nói với người.
2. Đã có file `aw/aw.py`: repo này cài rồi. Chạy `python3 aw/aw.py adapter claude`, rồi sang bước 4.
3. Chưa có: chạy `python3 "${CLAUDE_PLUGIN_ROOT}/engine/aw.pyz" init`. Lệnh tạo nhánh `aw/setup`, commit file của engine lên đó và viết nháp
   `aw/repo.md`. Lệnh báo lỗi thì in nguyên văn lỗi và dừng.
4. In đúng một câu: “Mở phiên Claude Code mới ở thư mục này rồi gõ `/aw-setup` (repo mới cài) hay `/aw <việc bạn muốn>` (repo đã cài).”
   Hook chỉ nạp lúc phiên bắt đầu, nên không làm tiếp ở phiên này.
"""


def version_of(pyz: Path) -> str:
    done = subprocess.run([sys.executable, "-I", "-S", str(pyz), "--version"], stdout=subprocess.PIPE, timeout=60, check=True)
    found = _VERSION.search(done.stdout.decode("utf-8", "replace"))
    if found is None:
        raise SystemExit("không đọc được phiên bản của %s" % pyz)
    return found.group(0)


def _json(data: object) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def semver(version: str) -> str:
    """`2.0.0.dev12` as the version of a plugin: `2.0.0-dev12`; `2027.01.4`: `2027.1.4`, no number may start with 0."""
    version = re.sub(r"(?<![0-9])0+(?=[0-9])", "", version)
    return re.sub(r"\.?(dev|a|b|rc)([0-9]+)$", r"-\1\2", version)


def files(pyz: bytes, version: str) -> Dict[str, bytes]:
    """Relative path -> content: a marketplace holding the one plugin."""
    described = "Đi từ ý tưởng tới merge với cổng duyệt của người: cài engine aw %s vào repo" % version
    return {
        ".claude-plugin/marketplace.json": _json(
            {"name": MARKET, "owner": {"name": MARKET}, "description": "Engine aw", "plugins": [{"name": NAME, "source": "./" + NAME, "description": described}]}
        ),
        NAME + "/.claude-plugin/plugin.json": _json({"name": NAME, "version": semver(version), "description": described, "author": {"name": MARKET}}),
        NAME + "/skills/install/SKILL.md": INSTALL.encode("utf-8"),
        "%s/%s" % (NAME, ENGINE): pyz,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Đóng gói một bản engine đã phát hành thành plugin Claude Code.")
    parser.add_argument("--pyz", type=Path, required=True, help="file `aw.pyz` lấy từ trang Release")
    parser.add_argument("--out", type=Path, required=True, help="thư mục mới sẽ ghi")
    args = parser.parse_args(argv)
    if args.out.exists() and any(args.out.iterdir()):
        if not (args.out / ".claude-plugin" / "marketplace.json").is_file():
            raise SystemExit("%s không rỗng và không phải plugin cũ; chọn thư mục khác" % args.out)
        shutil.rmtree(args.out)
    data = args.pyz.read_bytes()
    version = version_of(args.pyz)
    for rel, content in files(data, version).items():
        path = args.out.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print("đã ghi %s: aw %s, sha256 %s" % (args.out, version, hashlib.sha256(data).hexdigest()))
    print("sha256 phải trùng file `aw.pyz.sha256` của Release; khác thì đừng phát hành plugin này")
    return 0


if __name__ == "__main__":
    sys.exit(main())
