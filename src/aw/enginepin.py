"""The engine pinned by `Engine` in `aw/repo.md`: when running from a `.pyz`, its sha256 must be the pinned one (spec SP4d4 §5)."""

from __future__ import annotations

import hashlib
import zipimport
from pathlib import Path
from typing import Optional

import aw
from aw.console import Refused
from aw.formats.declaration import PATH


def running_sha256(archive: Optional[Path] = None) -> Optional[str]:
    """Hex sha256 of the `.pyz` that runs; None when running from source."""
    if archive is None:
        loader = getattr(aw, "__loader__", None)
        if not isinstance(loader, zipimport.zipimporter):
            return None
        archive = Path(loader.archive)
    return hashlib.sha256(archive.read_bytes()).hexdigest()


class PinDiffers(Refused):
    """The `.pyz` running is not the one `Engine` pins. Its own kind, so that a reader of the refusal can tell
    the hash from the version (the way past the closed gate, D-185)."""


def check_pin(pin_sha256: str, archive: Optional[Path] = None) -> None:
    """Refuse when the running `.pyz` is not the pinned one. Silent from source."""
    running = running_sha256(archive)
    if running is not None and running != pin_sha256:
        raise PinDiffers("%s khai engine sha256 khác bản đang chạy; chạy đúng bản đã khai hoặc sửa mục `Engine`" % PATH)
