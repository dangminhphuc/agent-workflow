from __future__ import annotations

from pathlib import Path
from typing import Callable, List, Optional

from ..diagnostics import Diagnostic, diag, sort_diags
from ..generated import render_overview
from ..load import GENERATED, read_text
from ..model import Interface
from . import flow, length, refs, values

Check = Callable[[Interface], List[Diagnostic]]

ALL_CHECKS: List[Check] = [
    values.check_values,
    values.check_cell_shapes,
    refs.check_duplicates,
    refs.check_backticks,
    flow.check_inputs,
    flow.check_outputs,
    flow.check_invariant_refs,
    flow.check_job_types,
    flow.check_why,
    flow.check_overview_tables,
    length.check_lengths,
]


def check_generated(iface: Interface, root: Path) -> List[Diagnostic]:
    """G001: `generated/overview.md` under `root` is missing or differs from render_overview.
    Not in ALL_CHECKS: it reads the disk. Read normalised like every input (no BOM, LF, NFC),
    so a checkout's line endings alone never make it stale."""
    shown = iface.root + "/" + GENERATED if iface.root else GENERATED
    try:
        current: Optional[str] = read_text(root / GENERATED)
    except FileNotFoundError:
        return [diag("G001", shown, 1, detail="file không có, chạy generate")]
    except UnicodeDecodeError as e:
        return [diag("G001", shown, 1, detail="không đọc được UTF-8 (%s)" % e.reason)]
    except OSError as e:
        return [diag("G001", shown, 1, detail="không đọc được file (%s)" % e.strerror)]
    if current != render_overview(iface):
        return [diag("G001", shown, 1, detail="nội dung đã cũ, chạy generate")]
    return []


def run_checks(iface: Interface) -> List[Diagnostic]:
    """Diagnostics of every cross-file rule on a built model, sorted."""
    out: List[Diagnostic] = []
    for check in ALL_CHECKS:
        out.extend(check(iface))
    return sort_diags(out)
