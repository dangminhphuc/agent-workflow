from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import List, Optional, Tuple

from .diagnostics import Diagnostic, diag
from .model import Interface, InvariantsFile, JobTypesFile, Overview, Stage
from .parse_invariants import parse_invariants
from .parse_job_types import parse_job_types
from .parse_overview import parse_overview
from .parse_stage import parse_stage

OVERVIEW = "overview.md"
INVARIANTS = "invariants.md"
JOB_TYPES = "job-types.md"
STAGES = "stages"
# allowed besides the files above and the stage pages (spec §6.1 Thư mục); not read here
GENERATED = "generated/overview.md"

_STAGE_NO = re.compile(r"^(\d{2})-")


def normalise_text(text: str) -> str:
    """Controller ruling (spec §11): a leading BOM is dropped, CRLF and lone CR become LF, NFC.
    An editor's encoding choices then never change what the compiler sees."""
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return unicodedata.normalize("NFC", text)


def decode_error_line(data: bytes, err: UnicodeDecodeError) -> int:
    """1-based line of the first undecodable byte, counting line breaks like normalise_text."""
    prefix = data[: err.start].replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return prefix.count(b"\n") + 1


def read_text(path: Path) -> str:
    """Bytes of `path` decoded as UTF-8 and normalised; raises OSError / UnicodeDecodeError."""
    return normalise_text(path.read_bytes().decode("utf-8"))


def load_interface(root: Path, display_root: str) -> Tuple[Optional[Interface], List[Diagnostic]]:
    """Read every file of `root`; diagnostics of all files, `None` if any file has no model."""
    diags: List[Diagnostic] = []

    def shown(rel: str) -> str:
        return display_root + "/" + rel if display_root else rel

    files: List[str] = []
    if root.is_dir():
        files = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())

    stage_rels: List[str] = []
    for rel in files:
        if rel in (OVERVIEW, INVARIANTS, JOB_TYPES, GENERATED):
            continue
        parts = rel.split("/")
        if len(parts) == 2 and parts[0] == STAGES and parts[1].endswith(".md"):
            stage_rels.append(rel)
        else:
            diags.append(diag("P002", shown(rel), 1, detail=rel))

    def read(rel: str) -> Optional[str]:
        if rel not in files:
            diags.append(diag("P010", shown(rel), 1, detail="file " + rel))
            return None
        try:
            data = (root / rel).read_bytes()
        except OSError as e:
            diags.append(diag("P001", shown(rel), 1, detail="không đọc được file (%s)" % e.strerror))
            return None
        try:
            return normalise_text(data.decode("utf-8"))
        except UnicodeDecodeError as e:
            line = decode_error_line(data, e)
            diags.append(diag("P001", shown(rel), line, detail="không đọc được UTF-8 (%s)" % e.reason))
            return None

    ok = True

    overview: Optional[Overview] = None
    text = read(OVERVIEW)
    if text is not None:
        overview, ds = parse_overview(shown(OVERVIEW), text)
        diags.extend(ds)

    invariants: Optional[InvariantsFile] = None
    text = read(INVARIANTS)
    if text is not None:
        invariants, ds = parse_invariants(shown(INVARIANTS), text)
        diags.extend(ds)

    job_types: Optional[JobTypesFile] = None
    text = read(JOB_TYPES)
    if text is not None:
        job_types, ds = parse_job_types(shown(JOB_TYPES), text)
        diags.extend(ds)

    if not stage_rels:
        diags.append(diag("P010", shown(STAGES), 1, detail="thư mục stages/ rỗng hoặc không có"))
        ok = False
    stages: List[Stage] = []
    expected = 0
    for rel in stage_rels:  # sorted: by NN for well-named pages
        text = read(rel)
        if text is None:
            ok = False
            continue
        stage, ds = parse_stage(shown(rel), text)
        diags.extend(ds)
        if stage is None:
            ok = False
        else:
            stages.append(stage)
        m = _STAGE_NO.match(rel.split("/")[1])
        if m is None:
            continue  # bad file name: S001 from parse_stage
        if int(m.group(1)) != expected:
            diags.append(
                diag("S002", shown(rel), 1, detail="%s, cần %02d" % (m.group(1), expected))
            )
        expected = int(m.group(1)) + 1

    if not ok or overview is None or invariants is None or job_types is None:
        return None, diags
    return (
        Interface(
            root=display_root,
            stages=tuple(stages),
            invariants=invariants,
            job_types=job_types,
            overview=overview,
        ),
        diags,
    )
