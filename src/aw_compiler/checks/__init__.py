from __future__ import annotations

from typing import Callable, List

from ..diagnostics import Diagnostic, sort_diags
from ..model import Interface
from . import refs, values

Check = Callable[[Interface], List[Diagnostic]]

ALL_CHECKS: List[Check] = [
    values.check_values,
    values.check_cell_shapes,
    refs.check_duplicates,
    refs.check_backticks,
]


def run_checks(iface: Interface) -> List[Diagnostic]:
    """Diagnostics of every cross-file rule on a built model, sorted."""
    out: List[Diagnostic] = []
    for check in ALL_CHECKS:
        out.extend(check(iface))
    return sort_diags(out)
