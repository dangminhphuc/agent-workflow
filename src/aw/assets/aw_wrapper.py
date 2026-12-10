"""aw/aw.py: run the engine (`aw.pyz`) that `aw/repo.md` pins, and no other (spec SP4d4 §4).

Standard library only. Written into a target repo by `aw init`; run as `python3 aw/aw.py <aw command…>`.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Mapping, Optional, Sequence, Tuple

DEFAULT_BASE = "https://github.com/dangminhphuc/agent-workflow/releases/download"
MAX_BYTES = 64 * 1024 * 1024
TIMEOUT = 30
CHUNK = 64 * 1024
_ENGINE_LINE = re.compile(r"^- Engine: (.*)$", re.MULTILINE)
_PIN = re.compile(r"([0-9A-Za-z][0-9A-Za-z.+-]*) sha256:([0-9a-f]{64})")


class WrapperError(Exception):
    """Something to say to the person; the wrapper then exits with 1 and runs nothing."""


def parse_pin(repo_md: str) -> Tuple[str, str]:
    """`(version, sha256)` of the `- Engine:` line."""
    m = _ENGINE_LINE.search(repo_md)
    if m is None:
        raise WrapperError("aw/repo.md không có dòng `- Engine:`; chạy `aw init` hay khai `Engine` rồi thử lại")
    found = _PIN.fullmatch(m.group(1).strip())
    if found is None:
        raise WrapperError("`Engine` ở aw/repo.md chưa khai hay sai dạng; phải là `<phiên bản> sha256:<64 chữ số hex>`")
    return found.group(1), found.group(2)


def cache_dir(env: Mapping[str, str]) -> Path:
    if env.get("AW_CACHE"):
        return Path(env["AW_CACHE"])
    if env.get("XDG_CACHE_HOME"):
        return Path(env["XDG_CACHE_HOME"]) / "aw"
    return Path.home() / ".cache" / "aw"


def release_base(env: Mapping[str, str]) -> str:
    return (env.get("AW_RELEASE_BASE") or DEFAULT_BASE).rstrip("/")


def _safe_url(url: str) -> str:
    """`url` without any user name or password."""
    parts = urllib.parse.urlsplit(url)
    host = parts.netloc.rpartition("@")[2]
    return urllib.parse.urlunsplit((parts.scheme, host, parts.path, "", ""))


def _sha256_of(path: Path) -> Optional[str]:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(CHUNK), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def _download(url: str, folder: Path, sha256: str) -> Path:
    """Fetch `url` into a temporary file in `folder`; its path only if the sha256 is `sha256`."""
    shown = _safe_url(url)
    hint = "; đặt AW_CACHE trỏ tới thư mục có sẵn bản engine đã ghim"
    fd, name = tempfile.mkstemp(dir=str(folder), prefix=".aw-download-")
    tmp = Path(name)
    try:
        digest = hashlib.sha256()
        total = 0
        try:
            with os.fdopen(fd, "wb") as out, urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
                for chunk in iter(lambda: resp.read(CHUNK), b""):
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise WrapperError("bản tải về từ %s quá %d MiB; bỏ" % (shown, MAX_BYTES // (1024 * 1024)))
                    digest.update(chunk)
                    out.write(chunk)
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise WrapperError("không tải được %s: %s%s" % (shown, getattr(e, "reason", e), hint)) from e
        if digest.hexdigest() != sha256:
            raise WrapperError("sha256 của %s là %s, khác bản đã ghim %s; không chạy" % (shown, digest.hexdigest(), sha256))
        return tmp
    except BaseException:
        _unlink(tmp)
        raise


def ensure_engine(version: str, sha256: str, cache: Path, base: str) -> Path:
    """The cached `.pyz` with this exact sha256, downloaded when it is not there."""
    target = cache / ("aw-%s-%s.pyz" % (version, sha256))
    if target.is_file():
        if _sha256_of(target) == sha256:
            return target
        _unlink(target)
    try:
        cache.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise WrapperError("không tạo được thư mục đệm %s: %s" % (cache, e.strerror or e)) from e
    tmp = _download("%s/v%s/aw.pyz" % (base, version), cache, sha256)
    try:
        os.replace(str(tmp), str(target))
    except OSError as e:
        _unlink(tmp)
        raise WrapperError("không ghi được %s: %s" % (target, e.strerror or e)) from e
    return target


def main(argv: Sequence[str], env: Mapping[str, str], repo_md: Path) -> int:
    try:
        try:
            text = repo_md.read_text(encoding="utf-8")
        except OSError as e:
            raise WrapperError("không đọc được %s: %s" % (repo_md, e.strerror or e)) from e
        version, sha256 = parse_pin(text)
        pyz = ensure_engine(version, sha256, cache_dir(env), release_base(env))
    except WrapperError as e:
        print("aw.py: %s" % e, file=sys.stderr)
        return 1
    return subprocess.run([sys.executable, "-I", "-S", str(pyz), *argv]).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ, Path(__file__).resolve().parent / "repo.md"))
